"""Sensor acquisition and cleanup, simulated gantry and ADXL345."""
import json
import os
import sys
import unittest
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _pc import load  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    qm, tables = load("quad_measure", "tables")


def noop(*args, **kwargs):
    pass


@unittest.skipIf(np is None, "needs numpy")
class Capture(unittest.TestCase):
    def setUp(self):
        self.moves = []
        self.rate = 3200
        self.torn = False
        self.lost = False
        self.sign = 1
        self.store = tables.TableStore(qm.NAMES, [4])
        self.store.set_constant(qm.NAMES[1], {4: .01j})
        self.old = self.store.snapshot()
        self.motor = NS(
            name=qm.NAMES[0], attached=True, reference=lambda: (0, 0.),
            period=lambda: .16, phases=lambda: 256, dir_sign=lambda: -1,
            mscnt_error=lambda: (0, 0, 10 if self.lost else 0),
            speed_params=lambda: (.1, .48, 0., 0., .48),
            stepper=NS(get_step_dist=lambda: 1/1600.,
                       get_past_mcu_position=self.position))
        self.quad = NS(motors=[self.motor] * 4, probing=False,
                       active=lambda: self.quad.probing,
                       offsets=lambda: [0., .1, .2, .3])
        self.toolhead = NS(dwell=noop, wait_moves=noop, manual_move=self.move,
                           get_position=lambda: [100., 100., 10., 0.])
        client = NS(finish_measurements=noop, get_samples=self.samples)
        chip = NS(start_internal_client=lambda: client)
        pc = NS(toolhead=self.toolhead, idle=noop, store=self.store, broken=None,
                step_history="last-edge", set_live=noop, clear_recent=noop,
                printer=NS(lookup_object=lambda name, default: chip),
                fade_start=None, set_progress=noop, stop_request=False)
        self.r = r = qm.Measurement.__new__(qm.Measurement)
        r.pc, r.toolhead, r.printer = pc, pc.toolhead, pc.printer
        r.gcmd = NS(error=ValueError, respond_info=noop)
        r.cs_min, r.stealth_seen = {}, {}
        r.prepare(self.quad, (20., 4, 16., "adxl345", [], 10.))

    def move(self, coord, speed):
        self.moves.append((coord, speed))
        self.sign = 1 if coord[2] == 26. else -1

    def position(self, t):
        p = round(min(.8, max(0., t-.1)) * 32000)
        return p if self.sign > 0 else 25600-p

    def samples(self):
        t = np.arange(self.rate)/self.rate
        if self.torn:
            t = np.delete(t, slice(900, 1100))
        rng = np.random.default_rng(16)
        p = np.array([self.position(s) for s in t])
        a = rng.normal(size=(len(t), 3))
        a[:, 0] += 100 * np.cos(4 * 2*np.pi*p/256)
        return list(zip(t, *a.T))

    def collect(self):
        try:
            return self.r.collect(self.quad, [(qm.ZERO, qm.ZERO)])
        finally:
            self.assertEqual(self.store.snapshot(), self.old)
            self.assertFalse(self.quad.probing)
            self.assertIsNone(self.r.pc.calibrating)

    def test_up_and_down_band(self):
        data = self.collect()
        self.assertEqual(self.moves, [([None, None, 26.], 20.),
                                      ([None, None, 10.], 20.)])
        for rows in data:
            self.assertAlmostEqual(abs(rows[0][2][0]), 100., delta=1.)

    def track_clients(self):
        state = NS(open=0, peak=0, starts=0)

        def start():
            if not state.open:
                state.starts += 1
            state.open += 1
            state.peak = max(state.peak, state.open)
            client = NS(closed=False, get_samples=self.samples)

            def finish():
                self.assertFalse(client.closed)
                client.closed = True
                state.open -= 1
            client.finish_measurements = finish
            return client

        self.r.motor.chip.start_internal_client = start
        return state

    def test_one_clock_per_command_and_no_clients_between_commands(self):
        state = self.track_clients()
        with self.assertLogs(level="INFO") as log:
            self.r.collect(self.quad, [(qm.ZERO, qm.ZERO)] * 3)
        self.assertEqual((state.starts, state.peak, state.open), (1, 2, 0))
        strokes = [json.loads(r.getMessage().split("stroke ")[1])
                   for r in log.records if "quad_z stroke " in r.getMessage()]
        self.assertEqual([s["direction"] for s in strokes], [1, -1] * 3)
        self.assertEqual(set(strokes[0]["tones"]), {"2", "4", "8"})
        self.collect()
        self.assertEqual((state.starts, state.peak, state.open), (2, 2, 0))

    def test_stop_during_warmup(self):
        state = self.track_clients()
        def stop(t):
            if t == qm.CLOCK_WARMUP:
                self.r.pc.stop_request = True
        self.toolhead.dwell = stop
        with self.assertRaisesRegex(ValueError, "stopped on request"):
            self.collect()
        self.assertEqual((self.moves, state.open), ([], 0))

    def test_clock_released_after_read_error(self):
        state = self.track_clients()
        self.torn = True
        with self.assertRaisesRegex(ValueError, "gap"):
            self.collect()
        self.assertEqual(state.open, 0)

    def test_reconnect_between_strokes(self):
        state = self.track_clients()
        # Fail before the second motion, even though no single stroke
        # straddled the connection change.
        counts = iter([0, 0, 0, 0, 1])
        self.r._drops = lambda chip: next(counts)
        with self.assertRaisesRegex(ValueError, "reconnected"):
            self.collect()
        self.assertEqual((len(self.moves), state.open), (1, 0))

    def test_sensor_gap(self):
        self.torn = True
        with self.assertRaisesRegex(ValueError, "gap"):
            self.collect()
        self.assertEqual(len(self.moves), 1)

    def test_batched_sensor_covers_end_of_stroke(self):
        # Feed only batches delivered before the client closes. Motion
        # ends at 0.9 s. The last 0.1 s batch can still be outstanding.
        waits = []
        self.toolhead.dwell = waits.append
        def batched_samples():
            end = .9 + waits[-1] - .1
            return [row for row in self.samples() if row[0] < end]
        self.r.motor.chip.start_internal_client().get_samples = batched_samples
        self.collect()
        self.assertEqual(len(self.moves), 2)

    def test_incomplete_stroke_is_rejected(self):
        client = self.r.motor.chip.start_internal_client()
        client.get_samples = lambda: self.samples()[:2800]
        with self.assertRaisesRegex(ValueError, "sampled Z travel.*16.00000"):
            self.collect()
        self.assertEqual(len(self.moves), 1)

    def test_bad_counter(self):
        self.lost = True
        with self.assertRaisesRegex(ValueError, "reference"):
            self.collect()

    def test_sensor_rate_changed(self):
        self.rate = 800
        with self.assertRaisesRegex(ValueError, "sample rate"):
            self.collect()
