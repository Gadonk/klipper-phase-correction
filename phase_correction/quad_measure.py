# Supervised measurements of synchronous Z strokes. The operator positions
# the carriage and runs QGL separately. Never issue an XY or single-corner
# move here. Keep the existing XY measurement planner out of this path.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import cmath
import math
import time

import numpy as np

from . import groups, measure, quad_fit
from .calibrate import PROBE_MAG
from .quad_z import MODEL, NAMES

# Klipper delivers ADXL345 data in 100 ms batches. The length check needs
# samples at rest on both ends, including the final deceleration.
CAPTURE_TAIL = .250

ZERO = (0j,) * 4
PROBES = [ZERO] + [tuple(sign * PROBE_MAG if j == i else 0j
                         for j in range(4))
                   for i in range(4) for sign in (1, -1)]


def check_angles(quad):
    # This can yield to read the TMC over UART. Only at a drained standstill.
    for s in quad.motors:
        try:
            if s.reference() is None:
                raise ValueError("no angle")
            err = s.mscnt_error()[2]
        except Exception as e:
            raise ValueError("cannot read %s phase (%s)" % (s.name, e))
        if s.reference() is None or not math.isfinite(err) or abs(err) > .5:
            raise ValueError("check %s phase reference" % s.name)


def band(speed, c):
    # Do not extrapolate a single-speed result to slow mesh moves or rapid
    # lifts. The extra plateaus accommodate the velocity estimator.
    phase = cmath.phase(c)
    return [(speed * k, abs(c) * gain, phase)
            for k, gain in ((.8, 0), (.97, 1), (1.03, 1), (1.2, 0))]


def stack(sites, direction):
    """Same probe, same alignment, XYZ channels in the same site order."""
    out = []
    for row in zip(*(s[direction] for s in sites)):
        offsets, c = row[0][:2]
        if any(c != r[1] or any(groups.offset_change(a, b) > 1e-6
                                for a, b in zip(offsets, r[0])) for r in row):
            raise ValueError("motor alignment changed between locations")
        out.append((offsets, c, np.concatenate([r[2] for r in row]),
                    max(r[3] for r in row)))
    return out


class Session:
    def __init__(self, settings):
        self.settings = settings
        self.training = {}
        self.checks = {}
        self.verified = set()
        self.candidate = None
        self.source = "quad-z-%s" % time.time_ns()

    def plan(self, action, point):
        if action == "TRAIN":
            if self.checks or point in self.training:
                raise ValueError("use a new training location or RESET")
            return [(c, c) for c in PROBES]
        if len(self.training) < 2 or point not in self.training:
            raise ValueError("repeat a trained location after training at "
                             "least two distinct XY locations")
        if action == "CHECK":
            if point in self.checks:
                raise ValueError("already checked here, use RESET to restart")
            return [(ZERO, ZERO)]
        if action != "VERIFY" or self.candidate is None:
            raise ValueError("CHECK all training locations after QGL first")
        self.verified.discard(point)
        return [(ZERO, ZERO), self.candidate]

    def record(self, action, point, data, rel):
        if action == "TRAIN":
            self.training[point] = data
        elif action == "CHECK":
            self.checks[point] = data
            if len(self.checks) == len(self.training):
                holdout = [self.checks[p] for p in self.training]
                self.candidate = tuple(quad_fit.fit(
                    stack(self.training.values(), d), stack(holdout, d),
                    self.settings[1], rel) for d in (0, 1))
        else:
            self.verified.discard(point)
            for d in (0, 1):
                old, new = data[d]
                ref = self.checks[point][d][0]
                for row in (old, new):
                    if (len(row) != 5 or len(row[0]) != 4 or len(row[2]) != 3
                            or not all(np.isfinite(v).all() for v in row)
                            or row[3] <= 0. or row[4] < 0.):
                        raise ValueError("invalid verification data")
                if any(groups.offset_change(a, b) > 1e-6
                       for row in (old, new) for a, b in zip(row[0], ref[0])):
                    raise ValueError("alignment changed since CHECK")
                before, after = np.linalg.norm(old[2]), np.linalg.norm(new[2])
                noise = max(old[3], new[3]) * math.sqrt(3.)
                if (before - after <= max(3. * noise, .1 * before)
                        or new[4] > 1.05 * old[4]):
                    raise ValueError("no repeatable reduction at this site")
            self.verified.add(point)

    def publish(self, quad):
        if not self.candidate or self.verified != self.training.keys():
            raise ValueError("VERIFY all training locations first")
        pc = quad.pc
        speed, h, _, _, fps, _ = self.settings
        snapshot = pc.store.snapshot(NAMES)
        try:
            for i, n in enumerate(NAMES):
                tables = {d: {h: band(speed, self.candidate[d][i])}
                          for d in (0, 1)}
                group = dict(members=list(NAMES), leader=NAMES[0],
                             rel=quad.rel[i], frame="split")
                pc.store.replace(n, tables, dict(
                    calibrated=time.strftime("%Y-%m-%d %H:%M:%S"),
                    model=MODEL, source=self.source, group=group,
                    fingerprint=fps[i]))
            pc.check_profile()
            if any(n in pc.profile_problems for n in NAMES):
                raise ValueError("profile check failed")
        except Exception:
            pc.store.restore(snapshot)
            pc.check_profile()
            raise


class Measurement(measure.Runner):
    def prepare(self, quad, settings):
        speed, h, span, chip_name, _, _ = settings
        chip = self.printer.lookup_object(chip_name, None)
        if chip is None or not hasattr(chip, "start_internal_client"):
            raise ValueError("provide ACCEL_CHIP= for the toolhead")
        self.motor = m = measure.Motor(NAMES[0], quad.motors[0],
                                       np.array([0., 0., 1.]), chip_name,
                                       chip, NAMES)
        self.speed, self.h, self.span = speed, h, span
        self._watch_mcu(chip)
        m.fs = self._sample_rate(m)
        if not m.measurable(h, speed):
            raise ValueError("harmonic exceeds the accelerometer bandwidth")
        for s in quad.motors:
            vmin, vfull, fade, end, blend = s.speed_params()
            if (speed <= max(vmin, vfull, blend) or
                    (self.pc.fade_start is not None and end > fade
                     and speed > fade)):
                raise ValueError("speed within configured fade or blend")
        self.z = self.toolhead.get_position()[2]

    def stroke(self, quad, sgn, c):
        self.progress(NAMES[0], self.speed, sgn)
        th, m = self.toolhead, self.motor
        self.pc.idle()
        if (self.pc.broken or not quad.active()
                or not all(s.attached for s in quad.motors)):
            raise ValueError("quad Z lost its motion or phase reference")
        offsets = quad.offsets()
        drops = self._drops(m.chip)
        client = m.chip.start_internal_client()
        try:
            th.dwell(measure.SETTLE_PRE)
            target = self.z + (self.span if sgn > 0 else 0.)
            th.manual_move([None, None, target], self.speed)
            th.dwell(CAPTURE_TAIL)
        finally:
            client.finish_measurements()
        self.pc.idle()
        if (drops != self._drops(m.chip) or not quad.active()
                or not all(s.attached for s in quad.motors)):
            raise ValueError("connection or reference lost during stroke")
        samples = np.asarray(list(client.get_samples() or []), dtype=float)
        if (len(samples) < 100 or not np.isfinite(samples).all()
                or samples.shape[1:] != (4,)):
            raise ValueError("missing or invalid accelerometer samples")
        t = samples[:, 0]
        if np.any(np.diff(t) <= 0.) or np.max(np.diff(t)) > .005:
            raise ValueError("gap in accelerometer samples")
        st = m.st
        pos = measure.past_positions(st.stepper, t, self.speed,
                                     self.pc.step_history)
        ref, angle = st.reference()
        theta = angle + st.dir_sign() * 2 * math.pi * (pos-ref) / st.phases()
        cap = measure.CaptureData(t, samples[:, 3], theta,
                                  (pos-pos[0]) * st.stepper.get_step_dist())
        cap.xyz = samples[:, 1:]
        m.fs = cap.fs
        if not m.measurable(self.h, self.speed):
            raise ValueError("sample rate %.1f Hz too low for H%d"
                             % (cap.fs, self.h))
        expected = sgn * self.span
        if abs(cap.pos[-1] - expected) > 2 * st.stepper.get_step_dist():
            raise ValueError("sampled Z travel %.5f mm, expected %.5f mm"
                             % (cap.pos[-1], expected))
        values, noise, idx = self.lockin3(m, cap, self.speed, [self.h])
        if (len(idx) < 100 or not np.isfinite(noise) or noise <= 0.
                or (cap.pos[idx[-1]] - cap.pos[idx[0]]) * sgn
                < measure.MIN_PERIODS_HARD * m.period
                or not np.isfinite(values[self.h]).all()):
            raise ValueError("insufficient usable data")
        rms = float(np.linalg.norm(np.std(cap.xyz[idx], axis=0)))
        self.p_done += 1
        self.check_stop()
        return offsets, c, values[self.h], noise, rms

    def collect(self, quad, plan):
        pc = self.pc
        snap = pc.store.snapshot(NAMES)
        self.progress_start("quad_z", len(plan) * 2)
        data = ([], [])
        pc.stop_request = False
        pc.calibrating = NAMES[0]
        try:
            for trial in plan:
                for i, n in enumerate(NAMES):
                    pc.store.replace(n, {d: {self.h: band(self.speed, trial[d][i])}
                                         for d in (0, 1)}, None)
                quad.probing = True
                for d in (1, 0):
                    data[d].append(self.stroke(quad, 2*d-1, trial[d]))
                check_angles(quad)
                self.check_stop()
        finally:
            quad.probing = False
            pc.calibrating = None
            pc.set_progress()
            pc.stop_request = False
            try:
                pc.idle()
                pc.store.restore(snap)
                pc.idle()
            except Exception:
                pc.fatal("quad Z could not restore the previous tables")
                raise
        return data


def run(pc, gcmd):
    quad = pc.quad_z
    session = quad.session
    action = gcmd.get("ACTION", "STATUS").upper()
    if action == "STATUS":
        gcmd.respond_info("quad Z: %s, trained/checks/verified: %s" % (
            "active" if quad.active() else "off",
            (len(session.training), len(session.checks), len(session.verified))
            if session else (0, 0, 0)))
        return
    if action == "RESET":
        quad.session = None
        gcmd.respond_info("Discarded measurement session. Tables unchanged.")
        return
    if action not in ("TRAIN", "CHECK", "VERIFY", "APPLY"):
        raise gcmd.error("expected STATUS, RESET, TRAIN, CHECK, VERIFY or APPLY")
    if not gcmd.get_int("CONFIRM", 0, minval=0, maxval=1):
        raise gcmd.error("read docs/quad_z.md and confirm with CONFIRM=1")
    if pc.broken or not pc.guard or pc.measuring() or pc.forced:
        raise gcmd.error("requires an idle plugin, link guard and no FORCE")
    pc.idle()
    th = pc.toolhead
    status = th.get_status(pc.reactor.monotonic())
    if not quad.ready() or not quad.link_ok() or status["homed_axes"] != "xyz":
        raise gcmd.error("home XYZ and complete a full QGL first")
    for s in quad.motors:
        s.measure_fine()
        if pc.store.trim_gain(s.name) != 1.:
            raise gcmd.error("clear Z trim first")
    fps = [s.fingerprint() for s in quad.motors]
    try:
        check_angles(quad)
        if action == "APPLY":
            if not session or fps != session.settings[4]:
                raise ValueError("no session for this hardware")
            session.publish(quad)
            pc.idle()
            gcmd.respond_info("Z tables installed in RAM. Global enable is %s. "
                              "Use PHASE_CORRECTION_SAVE to persist." % pc.enabled)
            return
        if session is None and action != "TRAIN":
            raise ValueError("TRAIN first")
        default = session.settings if session else (20., 4, 16., "adxl345")
        speed = gcmd.get_float("SPEED", default[0], minval=5., maxval=40.)
        h = gcmd.get_int("H", default[1], minval=1, maxval=16)
        span = gcmd.get_float("SPAN", default[2], minval=8., maxval=40.)
        chip = gcmd.get("ACCEL_CHIP", default[3])
        x, y, z = th.get_position()[:3]
        settings = (speed, h, span, chip, fps, round(z, 2))
        if session and settings != session.settings:
            raise ValueError("measurement settings changed, use RESET")
        if (not math.isfinite(speed + span) or h not in pc.harmonics_of(NAMES[0])
                or speed > pc.printer.lookup_object("configfile").get_status(
                    pc.reactor.monotonic())["settings"]["printer"]["max_z_velocity"]):
            raise ValueError("unsupported speed or harmonic")
        if z < 10. or z + span > status["axis_maximum"][2] - 1.:
            raise ValueError("check Z clearance and axis limits")
        point = (round(x, 2), round(y, 2))
        if not all(math.isfinite(a) for a in (x, y, z)):
            raise ValueError("invalid starting position")
        session = session or Session(settings)
        plan = session.plan(action, point)
        runner = Measurement(pc, gcmd)
        runner.prepare(quad, settings)
        data = runner.collect(quad, plan)
        if action == "VERIFY":
            for d, direction in enumerate(("down", "up")):
                old, new = data[d]
                gcmd.respond_info(
                    "quad Z %s H%d amplitude %.2f -> %.2f, "
                    "3-axis RMS %.2f -> %.2f mm/s^2" % (
                        direction, h, np.linalg.norm(old[2]),
                        np.linalg.norm(new[2]), old[4], new[4]))
        session.record(action, point, data, quad.rel)
        quad.session = session
        gcmd.respond_info("quad Z %s complete at %s" % (action, point))
    except (ValueError, np.linalg.LinAlgError) as e:
        raise gcmd.error("quad Z: %s" % e)
