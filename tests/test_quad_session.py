"""Offline quad Z session from trial strokes through the saved profile."""
import cmath
import json
import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _pc import load  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    qm, profiles, tables = load("quad_measure", "profiles", "tables")


A, B = (40., 70.), (180., 120.)
START, END = (0., .7, .3, .9), (0., 1.1, 2.2, .5)
REL = (1, -1, 1, -1)


@unittest.skipIf(np is None, "needs numpy")
class QuadSession(unittest.TestCase):
    def setUp(self):
        self.fps = [{"mres": 2, "index": i} for i in range(4)]
        self.s = qm.Session((20., 4, 16., "adxl345", self.fps, 12.))
        self.store = tables.TableStore(["stepper_x"] + list(qm.NAMES),
                                       [1, 2, 4])
        self.store.set_constant("stepper_x", {2: .012j})
        pc = SimpleNamespace(store=self.store, check_profile=lambda: None,
                             profile_problems={})
        self.quad = SimpleNamespace(pc=pc, rel=REL)
        self.errors = np.array([[.008j, .011-.004j, -.021+.01j, .013+.009j],
                                [.01+.003j, .01j, -.009j, -.007-.003j]])
        rng = np.random.default_rng(42)
        self.gain = {p: rng.normal(size=(3, 4)) for p in (A, B)}

    def strokes(self, action, point, angles):
        rows = ([], [])
        for trial in self.s.plan(action, point):
            for d, c in enumerate(trial):
                u = self.errors[d] + c
                response = np.where(np.array(REL) > 0, u, u.conj())
                turn = np.exp(4j * np.array(REL) * angles)
                z = self.gain[point] @ (turn * response)
                rms = float(np.linalg.norm(z)) + .02
                rows[d].append((angles, c, z, 1e-5, rms))
        return rows

    def record(self, action, point, angles=END):
        data = self.strokes(action, point, angles)
        self.s.record(action, point, data, REL)

    def train(self):
        for p in (A, B):
            self.record("TRAIN", p, START)

    def checked(self):
        self.train()
        # CHECK may visit the points in reverse order.
        for p in (B, A):
            self.record("CHECK", p)

    def test_round_trip(self):
        before = self.store.snapshot()
        self.checked()
        np.testing.assert_allclose(self.s.candidate, -self.errors)
        self.record("VERIFY", A)
        with self.assertRaises(ValueError):
            self.s.publish(self.quad)
        self.record("VERIFY", B)
        self.assertEqual(self.store.snapshot(), before)
        self.s.publish(self.quad)
        store = self.store
        self.assertEqual(store.snapshot()["stepper_x"], before["stepper_x"])
        raw = profiles.build(store.names, store.harmonics, store.tables,
                             store.provenance)
        out, warnings = profiles.parse(json.loads(json.dumps(raw)),
                                      store.names, store.harmonics)
        self.assertFalse(warnings)
        for i, n in enumerate(qm.NAMES):
            entry = out[n]
            self.assertEqual(entry["source"], self.s.source)
            self.assertEqual(entry["model"], qm.MODEL)
            self.assertEqual(entry["fingerprint"], self.fps[i])
            self.assertEqual(entry["group"]["members"], list(qm.NAMES))
            self.assertEqual(entry["group"]["rel"], REL[i])
            self.assertEqual(entry["group"]["frame"], "split")
            for d in (0, 1):
                band = entry["tables"][d][4]
                self.assertEqual([band[0][1], band[-1][1]], [0., 0.])
                self.assertLess(band[1][0], 20.)
                self.assertGreater(band[-2][0], 20.)
                for _, mag, phase in band[1:-1]:
                    self.assertAlmostEqual(cmath.rect(mag, phase),
                                           -self.errors[d, i])

    def test_order_and_locations(self):
        self.record("TRAIN", A, START)
        for action in ("TRAIN", "CHECK", "VERIFY"):
            with self.assertRaises(ValueError):
                self.s.plan(action, A)
        self.record("TRAIN", B, START)
        self.record("CHECK", A)
        for action, point in (("CHECK", A), ("CHECK", (0., 0.)),
                              ("TRAIN", (0., 0.)), ("VERIFY", A)):
            with self.assertRaises(ValueError):
                self.s.plan(action, point)

    def test_unchanged_phase(self):
        self.train()
        self.record("CHECK", A, START)
        with self.assertRaises(ValueError):
            self.record("CHECK", B, START)
        self.assertIsNone(self.s.candidate)

    def test_precheck_cannot_authorize_verification(self):
        self.train()
        self.s.check_training(REL)
        self.assertIsNone(self.s.candidate)
        with self.assertRaisesRegex(ValueError, "CHECK"):
            self.s.plan("VERIFY", A)

    def test_shifted_probe_rejected_before_qgl(self):
        self.train()
        self.s.training[A][1][1][2][:] *= cmath.exp(1j * .95)
        with self.assertRaisesRegex(ValueError, "up training: inconsistent"):
            self.s.check_training(REL)
        self.assertIsNone(self.s.candidate)
        self.assertFalse(self.s.checks)

    def test_inconsistent_sites(self):
        self.train()
        self.record("CHECK", A)
        with self.assertRaises(ValueError):
            self.record("CHECK", B, START)
        self.assertIsNone(self.s.candidate)

    def test_each_direction_must_improve(self):
        self.checked()
        self.record("VERIFY", B)
        for d in (0, 1):
            for bad in ("tone", "rms", "angle", "invalid", "noise"):
                with self.subTest(d=d, bad=bad):
                    self.record("VERIFY", A)
                    rows = self.strokes("VERIFY", A, END)
                    old, new = rows[d]
                    row = list(new)
                    if bad == "tone":
                        row[2] = .98 * old[2]
                    elif bad == "rms":
                        row[4] = 1.1 * old[4]
                    elif bad == "angle":
                        row[0] = START
                    elif bad == "invalid":
                        row[4] = float("nan")
                    else:
                        row[3] = 0.
                    rows[d][1] = tuple(row)
                    with self.assertRaises(ValueError):
                        self.s.record("VERIFY", A, rows, REL)
                    self.assertNotIn(A, self.s.verified)
                    with self.assertRaises(ValueError):
                        self.s.publish(self.quad)

    def test_failed_publication_restores_previous_tables(self):
        self.checked()
        for p in (A, B):
            self.record("VERIFY", p)
        self.store.set_constant(qm.NAMES[1], {2: .005j})
        before = self.store.snapshot()
        self.quad.pc.profile_problems[qm.NAMES[3]] = "driver changed"
        with self.assertRaises(ValueError):
            self.s.publish(self.quad)
        self.assertEqual(self.store.snapshot(), before)
