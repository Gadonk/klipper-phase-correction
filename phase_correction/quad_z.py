# Four independently levelled, belt-driven Z motors. Unlike an AWD pair
# their relative electrical angles change on *every* gantry adjustment.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import math

from . import groups, models

NAMES = ("stepper_z", "stepper_z1", "stepper_z2", "stepper_z3")
MODEL = "quad-z-v1"


class QuadZ:
    def __init__(self, pc):
        self.pc = pc
        self.qgl = pc.printer.lookup_object("quad_gantry_level", None)
        self.batch = pc.debug and bool(
            pc.printer.get_start_args().get("debugoutput"))
        self.probing = self.in_sync = False
        self.session = None
        self.links = None
        self.checked = None
        rows = pc.kin_rows
        moving_z = {n for n, r in rows.items() if abs(r[2]) > groups.ROW_TOL}
        if (self.qgl is None or moving_z != set(NAMES)
                or list(NAMES) not in pc.groups
                or any(not groups.same_row(rows[n], (0., 0., 1.))
                       for n in NAMES)):
            raise pc.printer.config_error(
                "phase_correction: quad Z needs [quad_gantry_level] and "
                "four identical pure Z axes in order stepper_z, stepper_z1, "
                "stepper_z2, stepper_z3 with groups: auto")
        self.motors = [pc.steppers[n] for n in NAMES]
        self.rel = [s.dir_sign() * self.motors[0].dir_sign()
                    for s in self.motors]

    def offsets(self):
        return [0.] + [self.pc.group_offset(NAMES[0], n, r)
                       for n, r in zip(NAMES[1:], self.rel[1:])]

    def ready(self):
        # Called from the flush callback. No I/O, waits or driver reads.
        # Klipper takes the steppers off the toolhead trapq one by one.
        # Check *all* four, including those already reconnected. Once back,
        # CorrectedStepper.reconcile maps each motor's own reference through
        # its updated MCU-to-commanded-position offset.
        pc = self.pc
        if not self.qgl.get_status(pc.reactor.monotonic())["applied"]:
            return False
        tq = pc.toolhead.get_trapq()
        return all(s.stepper.get_trapq() == tq and s.reference() is not None
                   for s in self.motors)

    def link_ok(self):
        guard = self.pc.guard
        if guard is None:
            return False
        if self.links is None:
            self.links = [guard.of_mcu.get(s.stepper.get_mcu().get_name())
                          for s in self.motors]
        return all(g is not None and not g.failed and not (
            self.probing and (g.hold_over or g.hold_peak > g.base))
                   for g in self.links)

    def valid_profile(self):
        # A partial import, hand-edited single direction or TRIM must not
        # leave three motors compensating for a fourth. Recheck on table
        # replacement, not on every step generation.
        pc = self.pc
        keys = tuple(pc.store.tables[n] for n in NAMES)
        if self.checked and all(a is b for a, b in zip(self.checked, keys)):
            return True
        common = None
        for t in keys:
            for d in (0, 1):
                bands = [(h, pts) for h, pts in t[d].items() if pts]
                if len(bands) != 1:
                    return False
                h, pts = bands[0]
                if len(pts) != 4:
                    return False
                v, mag, phase = zip(*pts)
                if (mag[0] or mag[-1] or not 0 < mag[1] == mag[2] <= models.cap(h)
                        or len(set(phase)) != 1
                        or not 5.-1e-8 <= v[0]/.8 <= 40.+1e-8
                        or any(not math.isclose(x, v[0] * k / .8)
                               for x, k in zip(v, (.8, .97, 1.03, 1.2)))):
                    return False
                if common is not None and common != (h, v):
                    return False
                common = h, v
        self.checked = keys
        return True

    def active(self):
        pc = self.pc
        if pc.broken:
            return False
        if self.probing:
            return self.ready() and self.link_ok()
        if not pc.enabled:
            return False
        if self.batch:
            return pc.admitted(NAMES[0]) and self.ready()
        # FORCE=1 and an XY calibration may never bypass these checks.
        if not pc.store.has(NAMES[0]) or not self.link_ok() or not self.ready():
            return False
        session = None
        for n, rel in zip(NAMES, self.rel):
            p = pc.store.provenance[n] or {}
            g = p.get("group") or {}
            if (n in pc.profile_problems or not pc.store.has(n)
                    or p.get("model") != MODEL or not p.get("source")
                    or not p.get("fingerprint") or p.get("adopted")
                    or p.get("joint") or g.get("frame") != "split"
                    or g.get("leader") != NAMES[0] or g.get("rel") != rel
                    or g.get("members") != list(NAMES)
                    or pc.store.trim_gain(n) != 1.):
                return False
            if session is not None and session != p["source"]:
                return False
            session = p["source"]
        return self.valid_profile()
