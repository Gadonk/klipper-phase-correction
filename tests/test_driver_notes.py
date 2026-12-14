# Driver settings the data sheets warn against (stepper.driver_notes):
#   python3 -m unittest tests/test_driver_notes.py
import os
import sys
import types
import unittest

try:
    import numpy
except ImportError:
    numpy = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if "chelper" not in sys.modules:              # core imports it (klippy)
    sys.modules["chelper"] = types.ModuleType("chelper")
from _pc import load  # noqa: E402

stepper = load("stepper")


class Fields:
    def __init__(self, values):
        self.values = values

    def lookup_register(self, f, default=None):
        return "REG" if f in self.values else default

    def get_field(self, f, reg=None):
        return self.values[f]


def fake(module, values, period=0.8, settings=None, autotune=False):
    tmc_cls = type("TMC", (), {"__module__": "klippy.extras." + module})
    tmc = tmc_cls()
    tmc.fields = Fields(values)
    tmc.get_phase_offset = lambda: (0, 1024)
    cf = types.SimpleNamespace(
        get_status=lambda t: {"settings": settings or {}})
    pc = types.SimpleNamespace(
        printer=types.SimpleNamespace(
            lookup_object=lambda n, d=None: cf if n == "configfile" else (
                object() if autotune and n.startswith("autotune_tmc")
                else d)),
        reactor=types.SimpleNamespace(monotonic=lambda: 0.0))
    st = types.SimpleNamespace(tmc=tmc, period=lambda: period,
                               name="stepper_x", pc=pc)
    cls = stepper.CorrectedStepper
    st.driver_name = lambda: cls.driver_name(st)
    for f in ("_stealth_threshold", "stealth_mode", "stealth_everywhere",
              "_threshold_speed", "_toff_tbl"):
        setattr(st, f, getattr(cls, f).__get__(st))
    return st


def notes(st):
    return stepper.CorrectedStepper.driver_notes(st)


def infos(st):
    return stepper.CorrectedStepper.driver_infos(st)


class DriverNotes(unittest.TestCase):
    def test_short_blank_time(self):
        # a remark (STATUS, klippy.log): the effect is not measured
        st = fake("tmc2209", {"toff": 1, "tbl": 1})
        self.assertEqual(notes(st), [])
        self.assertEqual(len(infos(st)), 1)
        self.assertIn("TBL>=2", infos(st)[0])
        self.assertIn("tbl: 2 in the motor's [autotune_tmc]", infos(st)[0])
        self.assertIn("driver_TBL: 2", infos(st)[0])
        self.assertIn("#info-chopper-off-time-1-with-a-short-blank-time",
                      infos(st)[0])
        # the same text on every motor, with or without autotune: one line
        self.assertEqual(infos(st), infos(fake("tmc2209", {"toff": 1,
                                                           "tbl": 1},
                                               autotune=True)))
        self.assertEqual(infos(fake("tmc2209", {"toff": 1, "tbl": 2})), [])
        self.assertEqual(infos(fake("tmc2209", {"toff": 3, "tbl": 1})), [])
        self.assertEqual(infos(fake("tmc5160", {"toff": 1, "tbl": 0}))[0][:14],
                         "chopper off ti")
        # the 2660: TOFF=1 needs >=24 blank clocks, TBL>=1
        self.assertIn("TBL>=1", infos(fake("tmc2660", {"toff": 1,
                                                       "tbl": 0}))[0])
        self.assertEqual(infos(fake("tmc2660", {"toff": 1, "tbl": 1})), [])

    def test_multistep_filter_with_dedge(self):
        # a remark (STATUS, klippy.log), not a warning for the console
        st = fake("tmc2209", {"toff": 3, "tbl": 2, "multistep_filt": 1,
                              "dedge": 1})
        self.assertEqual(notes(st), [])
        self.assertEqual(len(infos(st)), 1)
        self.assertIn("150 mm/s", infos(st)[0])
        self.assertTrue(infos(st)[0].startswith("nothing to do"))
        self.assertEqual(infos(fake("tmc2209", {"multistep_filt": 1,
                                                "dedge": 0})), [])
        self.assertEqual(infos(fake("tmc2209", {"dedge": 1})), [])
        # other families describe the filter differently
        self.assertEqual(infos(fake("tmc5160", {"multistep_filt": 1,
                                                "dedge": 1})), [])

    def test_group_notes(self):
        g = stepper.merge_motor_notes
        self.assertEqual(g([]), [])
        self.assertEqual(g([("stepper_x", "a"), ("stepper_x1", "a"),
                            ("stepper_y", "b"), ("stepper_y1", "a")]),
                         ["stepper_x, stepper_x1, stepper_y1: a",
                          "stepper_y: b"])
        self.assertEqual(g([("x", "a"), ("x", "a")]), ["x: a"])

    def test_stealth_threshold(self):
        # registers, not the config: Klipper's tstep at 80 mm/s, 0.8 mm
        thr80 = int(12e6 * 0.8 / 1024 / 80 + .5)
        out = notes(fake("tmc2209", {"toff": 3, "tbl": 2, "tpwmthrs": thr80,
                                     "en_spreadcycle": 0}))
        self.assertEqual(len(out), 1)
        self.assertIn("below 80 mm/s", out[0])
        self.assertIn("#advice-stealthchop-below-a-speed", out[0])
        out = notes(fake("tmc5160", {"tpwmthrs": thr80, "en_pwm_mode": 1}))
        self.assertIn("below 80 mm/s", out[0])
        # spreadCycle; standstill only (0xfffff); everywhere (0)
        for v in ({"tpwmthrs": thr80, "en_spreadcycle": 1},
                  {"tpwmthrs": 0xfffff, "en_spreadcycle": 0},
                  {"tpwmthrs": 0, "en_spreadcycle": 0},
                  {"tpwmthrs": thr80, "en_pwm_mode": 0}):
            self.assertEqual(notes(fake("tmc2209", v)), [], v)
        # a config value the driver does not carry (autotune) is ignored
        sec = {"tmc2209 stepper_x": {"stealthchop_threshold": 80.0}}
        self.assertEqual(notes(fake("tmc2209", {"tpwmthrs": 0xfffff,
                                                "en_spreadcycle": 1},
                                    settings=sec)), [])


    def test_stealth_everywhere(self):
        self.assertTrue(fake("tmc5160", {"en_pwm_mode": 1, "tpwmthrs": 0})
                        .stealth_everywhere())
        self.assertFalse(fake("tmc2209", {"en_spreadcycle": 0,
                                          "tpwmthrs": 117})
                         .stealth_everywhere())
        self.assertFalse(fake("tmc2209", {"en_spreadcycle": 1,
                                          "tpwmthrs": 0})
                         .stealth_everywhere())


@unittest.skipIf(numpy is None, "numpy needed")
class CurrentSource(unittest.TestCase):
    def setUp(self):
        self.measure = load("measure")

    def test_sources(self):
        m = self.measure
        self.assertEqual(m.current_source(fake("tmc5160", {
            "cs_actual": 0, "irun": 31}).tmc),
            ("DRV_STATUS", "cs_actual", "irun"))
        self.assertEqual(m.current_source(fake("tmc2660", {
            "se": 0, "cs": 31}).tmc), ("REG", "se", "cs"))
        self.assertIsNone(m.current_source(fake("tmc2208", {}).tmc))

    def test_cs_from_mode_read(self):
        # DRV_STATUS read for the mode also yields CS_ACTUAL (2208/2209)
        m = self.measure
        self.assertEqual(m.current_source(fake("tmc2209", {
            "cs_actual": 0, "irun": 31, "stealth": 0}).tmc)[0], "DRV_STATUS")

    def test_coolstep_possible(self):
        m = self.measure
        self.assertTrue(m.coolstep_possible(fake("tmc5160", {"semin": 2})))
        self.assertFalse(m.coolstep_possible(fake("tmc5160", {"semin": 0})))
        self.assertFalse(m.coolstep_possible(fake("tmc2208", {})))
        # TMC2209: CoolStep needs stealthChop
        self.assertFalse(m.coolstep_possible(fake("tmc2209", {
            "semin": 2, "en_spreadcycle": 1})))
        self.assertTrue(m.coolstep_possible(fake("tmc2209", {
            "semin": 2, "en_spreadcycle": 0})))
        # no coolstep_threshold: TCOOLTHRS 0, CoolStep never acts
        self.assertFalse(m.coolstep_possible(fake("tmc5160", {
            "semin": 2, "tcoolthrs": 0})))
        self.assertTrue(m.coolstep_possible(fake("tmc5160", {
            "semin": 2, "tcoolthrs": 500})))


if __name__ == "__main__":
    unittest.main()
