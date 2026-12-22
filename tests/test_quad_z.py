"""Quad Z interlocks. No Klipper, stepper hardware or NumPy needed."""
import os
import sys
import unittest
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _pc import load  # noqa: E402

qz, tables = load("quad_z", "tables")


def table(v=20.):
    return {d: {4: [(v * f, mag, .1)
                    for f, mag in ((.8, 0), (.97, .01), (1.03, .01), (1.2, 0))]}
            for d in (0, 1)}


class Guard(unittest.TestCase):
    def setUp(self):
        self.level = {"applied": True}
        qgl = NS(get_status=lambda now: self.level)
        printer = NS(lookup_object=lambda name, default: qgl,
                     config_error=ValueError, get_start_args=lambda: {})
        names = list(qz.NAMES)
        motor = NS(get_trapq=lambda: 1, get_mcu=lambda: NS(get_name=lambda: "m"))
        sts = {n: NS(stepper=motor, reference=lambda: (0, 0), dir_sign=lambda: 1)
               for n in names}
        self.link = NS(failed=None, hold_over=0, hold_peak=2, base=2)
        pc = self.pc = NS(printer=printer, reactor=NS(monotonic=lambda: 0.),
                          toolhead=NS(get_trapq=lambda: 1),
                          groups=[names], steppers=sts, broken=None,
                          kin_rows={n: (0., 0., 1.) for n in names},
                          debug=True, enabled=True, forced=False,
                          guard=NS(of_mcu={"m": self.link}),
                          profile_problems={}, store=tables.TableStore(names, [4]))
        for n in names:
            pc.store.replace(n, table(), dict(
                model=qz.MODEL, fingerprint={"mres": 2}, source="one",
                group=dict(leader=names[0], members=names, frame="split", rel=1)))
        self.quad = qz.QuadZ(pc)
        self.assertTrue(self.quad.active())

    def test_partial_or_mixed_axis(self):
        self.pc.groups = [list(qz.NAMES[:3])]
        with self.assertRaises(ValueError):
            qz.QuadZ(self.pc)
        self.pc.groups = [list(qz.NAMES)]
        self.pc.kin_rows["stepper_z"] = (1., 0., 1.)
        with self.assertRaises(ValueError):
            qz.QuadZ(self.pc)

    def test_qgl_failed_pending_and_done(self):
        self.level["applied"] = False
        self.assertFalse(self.quad.active())
        self.level["applied"] = True
        self.assertTrue(self.quad.active())
        for motor in self.quad.motors:
            saved = motor.stepper
            motor.stepper = NS(get_trapq=lambda: None)
            self.assertFalse(self.quad.active())
            motor.stepper = saved
            self.assertTrue(self.quad.active())

    def test_failure_disables_entire_group_even_under_force(self):
        self.pc.forced = True
        self.assertFalse(self.quad.batch)
        for n in qz.NAMES:
            self.pc.profile_problems[n] = ["current changed"]
            self.assertFalse(self.quad.active())
            self.pc.profile_problems.clear()
            motor = self.pc.steppers[n]
            motor.reference = lambda: None
            self.assertFalse(self.quad.active())
            motor.reference = lambda: (0, 0)
            self.assertTrue(self.quad.active())
        self.link.failed = "no link"
        self.assertFalse(self.quad.active())

    def test_one_missing_direction_or_other_speed(self):
        n = qz.NAMES[1]
        for bad in (table(10.), {1: table()[1]}, {}, {d: {4: [(0., .02, 0.)]}
                                                       for d in (0, 1)}):
            self.pc.store.replace(n, bad)
            self.assertFalse(self.quad.active())
        self.pc.store.replace(n, table())
        self.assertTrue(self.quad.active())
        self.pc.store.provenance[n]["source"] = "different scan"
        self.assertFalse(self.quad.active())

    def test_link_under_load(self):
        self.quad.probing = True
        self.assertTrue(self.quad.active())
        self.link.hold_over = 1
        self.assertFalse(self.quad.active())
        self.link.hold_over = 0
        self.link.hold_peak = 3
        self.assertFalse(self.quad.active())
