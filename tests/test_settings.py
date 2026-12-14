# Unit tests for phase_correction/settings.py (no klippy, no numpy):
#   python3 -m unittest tests/test_settings.py
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _pc import load  # noqa: E402

settings = load("settings")
E = settings.SettingsError


class Validate(unittest.TestCase):
    def test_speeds(self):
        self.assertEqual(settings.validate("calibration_speeds", "40, 20,20 280"),
                         [20.0, 40.0, 280.0])
        self.assertEqual(settings.validate("verify_speeds", [64, 20.5]),
                         [20.5, 64.0])
        for bad in ("a,b", [0.5], list(range(1, 33)), [2000]):
            with self.assertRaises(E):
                settings.validate("calibration_speeds", bad)

    def test_auto(self):
        self.assertIsNone(settings.validate("calibration_speeds", "auto"))
        self.assertIsNone(settings.validate("calibration_center", None))
        with self.assertRaises(E):
            settings.validate("calibration_max_speed", None)

    def test_numbers(self):
        self.assertEqual(settings.validate("calibration_max_speed", "200"), 200.0)
        with self.assertRaises(E):
            settings.validate("calibration_max_speed", 10)
        self.assertEqual(settings.validate("live_strokes", "24"), 24)
        for bad in ("2.5", 1, 401):
            with self.assertRaises(E):
                settings.validate("live_strokes", bad)

    def test_other(self):
        self.assertEqual(settings.validate("calibration_center", "150, 120"),
                         [150.0, 120.0])
        self.assertIs(settings.validate("keep_raw", "1"), True)
        self.assertIs(settings.validate("keep_raw", False), False)
        self.assertEqual(settings.validate("accel_chip", " adxl345   toolhead"),
                         "adxl345 toolhead")
        self.assertEqual(settings.validate("plot_theme", "dark"), "dark")
        with self.assertRaises(settings.SettingsError):
            settings.validate("plot_theme", "blue")
        self.assertEqual(settings.validate("vibration_test", "wobblescope"),
                         "wobblescope")
        for key, bad in (("vibration_test", "both"), ("vibration_test", None),
                         ("calibration_model", "cubic"), ("keep_raw", "maybe"),
                         ("calibration_center", "1"), ("nope", 1)):
            with self.assertRaises(E):
                settings.validate(key, bad)


class Hostile(unittest.TestCase):
    # values from a POST request: anything JSON can carry.  Each must give
    # a SettingsError (a request error), never another exception - Klipper
    # shuts down on an unexpected webhook exception (audit 0.12.2).
    BAD = (float("nan"), float("inf"), -float("inf"), "nan", "inf",
           "-Infinity", [], {}, [{}], {"a": []}, True, False, [1, [2]],
           ["nan", 1], ["1", "inf"], 1e309, object())

    def test_every_setting(self):
        for key in settings.SCHEMA:
            for v in self.BAD:
                try:
                    out = settings.validate(key, v)
                except E:
                    continue
                # accepted: must be a plain, finite, JSON-safe value
                json.dumps(out, allow_nan=False)
                self.assertIn(key, ("keep_raw", "startup_notes", "motor_accel_chips",
                                "accel_chip"),
                              (key, v, out))

    def test_numbers_finite(self):
        for key in ("calibration_travel_speed", "calibration_accel",
                    "calibration_z_height", "live_speed"):
            for v in ("nan", float("nan"), "inf", 1e400):
                with self.assertRaises(E):
                    settings.validate(key, v)
        with self.assertRaises(E):
            settings.validate("calibration_center", ["nan", 10])
        with self.assertRaises(E):
            settings.validate("calibration_speeds", [20, "nan"])

    def test_bad_keys(self):
        for key in ([], {}, None, 3, "x" * 500):
            with self.assertRaises(E):
                settings.validate(key, 1)


class VibrationTool(unittest.TestCase):
    def test_pick(self):
        pick = settings.pick_vibration_tool
        both = {"shaketune": {"ok": True}, "wobblescope": {"ok": True}}
        self.assertEqual(pick("auto", both), "wobblescope")
        self.assertEqual(pick("auto", {"shaketune": {"ok": True},
                                       "wobblescope": {"ok": False}}),
                         "shaketune")
        self.assertIsNone(pick("auto", {"shaketune": {"ok": False},
                                        "wobblescope": {"ok": False}}))
        # a named tool is not second-guessed (its command explains)
        self.assertEqual(pick("shaketune", {}), "shaketune")


class MergeAndFile(unittest.TestCase):
    def test_merge(self):
        base = {"calibration_max_speed": (250.0, False),
                "calibration_accel": (3000.0, True), "keep_raw": (False, False)}
        v, src = settings.merge(base, {"keep_raw": True})
        self.assertEqual(v, {"calibration_max_speed": 250.0,
                             "calibration_accel": 3000.0, "keep_raw": True})
        self.assertEqual(src, {"calibration_max_speed": "default",
                               "calibration_accel": "printer.cfg",
                               "keep_raw": "panel"})

    def test_roundtrip_and_bad_entries(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sub", settings.FILE)
            self.assertEqual(settings.load(p), ({}, None))
            settings.save(p, {"calibration_speeds": [20.0, 40.0],
                              "calibration_center": None})
            self.assertEqual(settings.load(p)[0],
                             {"calibration_speeds": [20.0, 40.0],
                              "calibration_center": None})
            with open(p, "w") as f:
                json.dump({"settings": {"keep_raw": True, "live_strokes": 1,
                                        "bogus": 3}}, f)
            ov, problem = settings.load(p)
            self.assertEqual(ov, {"keep_raw": True})
            self.assertIn("live_strokes", problem)
            self.assertIn("bogus", problem)
            with open(p, "w") as f:
                f.write("{broken")
            self.assertEqual(settings.load(p)[0], {})

    def test_cfg_line(self):
        self.assertEqual(settings.cfg_line("calibration_speeds", [20.0, 40.5]),
                         "calibration_speeds: 20, 40.5")
        self.assertEqual(settings.cfg_line("keep_raw", True), "keep_raw: True")
        self.assertEqual(settings.cfg_line("calibration_center", None),
                         "#calibration_center:")


if __name__ == "__main__":
    unittest.main()
