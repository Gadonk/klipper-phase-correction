# Auto-enable of the saved calibration when the printer gets work right
# after a restart (11 Dec 2026: G28 and moves at once, the correction stayed
# off without a word).
#   python3 -m unittest tests/test_auto_enable.py
import json
import os
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_homing_mute import plugin_module  # noqa: E402

X, Y = "stepper_x", "stepper_y"
NEVER = 1e30


class Auto(unittest.TestCase):
    def setUp(self):
        mod = plugin_module()
        cls = next(v for v in vars(mod).values()
                   if isinstance(v, type) and hasattr(v, "_auto_enable"))
        self.now, self.said = 10.0, []
        self.moving, self.busy, self.printing = False, True, True
        self.diff = {}                      # the drivers now, per motor
        pc = self.pc = cls.__new__(cls)
        pc.reactor = types.SimpleNamespace(
            NEVER=NEVER, monotonic=lambda: self.now,
            register_timer=lambda *a: None)
        pc.printer = types.SimpleNamespace(
            get_start_args=lambda: {})
        pc.toolhead = types.SimpleNamespace(check_busy=lambda t: (
            t + 1.0 if self.moving else t - 1.0, t, not self.moving))
        pc.store = types.SimpleNamespace(has=lambda n=None: True)
        pc.names = [X, Y]
        pc.steppers = {n: types.SimpleNamespace(
            attached=False, last_read=None, reference=lambda: (0, 0.0))
            for n in pc.names}
        pc.homing_moves, pc.homing_rails = 0, False
        pc.user_choice = pc.progress = pc.background = pc.calibrating = None
        pc.enabled = pc.broken = pc._watching = pc._auto_done = False
        pc.auto_enable, pc.auto_deadline = True, 0.0
        pc._measuring = False
        pc._auto_print_t = pc._auto_why = pc.profile_error = None
        pc.profile_problems, pc.profile_notes = {}, {}
        pc.driver_diffs, pc.profile_path = {}, "profile.json"
        pc.measure_fine_all = lambda: self.reads.append(self.now)
        self.reads = []
        pc.is_printing = lambda: self.printing
        pc.gcode_busy = lambda: self.busy
        pc._respond = self.said.append
        pc.driver_note_text = lambda infos=False: ""
        pc.admitted = lambda n: n not in pc.profile_problems
        pc.problem_text = lambda: "; ".join(
            "%s: %s" % (n, ", ".join(d))
            for n, d in sorted(pc.profile_problems.items()))

        def check(drivers=True):
            if drivers:
                pc.driver_diffs = dict(self.diff)
            pc.profile_problems = dict(pc.driver_diffs)
        pc.check_profile = check

    def tick(self, dt=0.5):
        self.now += dt
        return self.pc._auto_enable(self.now)

    def home(self, *names):
        pc = self.pc
        pc._home_rails_begin()
        for n in names:
            pc.steppers[n].last_read = (0, 0)
        pc._home_rails_end()

    def test_print_at_once(self):
        # no quiet moment at all: on after the first homing
        self.moving = True
        self.tick()
        self.assertFalse(self.pc.enabled)
        self.home(X)
        self.assertTrue(self.pc.enabled)
        self.assertFalse(self.pc.homing_muted())
        self.assertEqual(self.reads, [])    # no yielding read in a command
        self.assertEqual(self.tick(), NEVER)
        self.assertTrue(self.pc._watching)
        self.assertEqual(self.said, [])

    def test_not_before_the_angles_are_measured(self):
        self.tick()
        self.assertFalse(self.pc.enabled)

    def test_homing_current(self):
        # issue #38: at a homing current in a homing_override.  No verdict,
        # nothing said, and on once the current is back
        self.diff = {X: ["run_current 1.3 -> 0.5"]}
        self.home(X, Y)
        self.assertFalse(self.pc.enabled)
        self.assertEqual((self.pc.profile_problems, self.pc.driver_diffs),
                         ({}, {}))
        self.diff, self.pc.homing_moves = {}, 1
        self.tick()
        self.assertFalse(self.pc.enabled)   # not during a probe move
        self.pc.homing_moves = 0
        self.tick()
        self.assertTrue(self.pc.enabled)
        self.assertEqual(self.said, [])

    def test_not_during_a_measurement(self):
        # VERIFY / TRIM in a start macro: it puts back "off" at its end, the
        # auto-enable would be done and the print without its correction
        self.pc._measuring = True
        self.home(X, Y)
        self.tick()
        self.assertFalse(self.pc.enabled or self.pc._auto_done)
        self.pc._measuring = False
        self.tick()
        self.assertTrue(self.pc.enabled)

    def test_drivers_set_after_the_homing(self):
        # Phoenix MINI: a [delayed_gcode] sets the drivers between G28 and
        # the first move, then the print never stands still
        self.diff = {X: ["toff 3->2"], Y: ["toff 3->2"]}
        self.home(X, Y)
        self.moving = True
        self.diff = {Y: ["toff 3->2"]}      # half way through the macro
        self.tick()
        self.assertFalse(self.pc.enabled)
        self.diff = {}
        self.tick()
        self.assertTrue(self.pc.enabled)
        self.assertEqual((self.said, self.reads), ([], []))

    def test_says_why_once_and_when_it_is_on(self):
        self.diff = {X: ["run_current 1.3 -> 1.0"]}
        self.home(X, Y)
        for _ in range(400):
            again = self.tick()
        self.assertGreater(again - self.now, 2.0)   # looks less often
        self.assertFalse(self.pc.enabled)
        self.assertEqual(len(self.said), 1)
        self.assertIn("run_current 1.3 -> 1.0", self.said[0])
        self.diff = {}
        self.tick()
        self.assertTrue(self.pc.enabled)
        self.assertEqual(len(self.said), 2)

    def test_lasting_difference_after_the_print(self):
        # the quiet check as before: the other motor on, the message
        self.diff = {X: ["run_current 1.3 -> 1.0"]}
        self.home(X, Y)
        self.printing = self.busy = False
        self.assertEqual(self.tick(), NEVER)
        self.assertTrue(self.pc.enabled)
        self.assertIn(X, self.pc.profile_problems)
        self.assertIn("correction off for stepper_x", self.said[-1])

    def test_left_off(self):
        def user():
            self.pc.user_choice = False

        def config():
            self.pc.auto_enable = False

        def broken():
            self.pc.broken = "layout"

        def measuring():
            self.pc.progress = {"mode": "verify"}
        for f in (user, config, broken, measuring):
            self.setUp()
            f()
            self.home(X, Y)
            self.assertFalse(self.pc.enabled, f.__name__)
            if f is not measuring:
                for _ in range(200):
                    self.tick()
                self.assertFalse(self.pc.enabled, f.__name__)
                self.assertEqual(self.said, [], f.__name__)

    def test_quiet_start_as_before(self):
        self.printing = self.busy = False
        self.assertEqual(self.tick(), NEVER)
        self.assertTrue(self.pc.enabled)
        self.assertEqual(len(self.reads), 1)

    def test_only_once(self):
        # switched off later by something else than ENABLE / DISABLE: a
        # homing does not bring it back
        self.printing = self.busy = False
        self.tick()
        self.pc.enabled = False
        self.home(X, Y)
        self.assertFalse(self.pc.enabled)


class ReportCache(unittest.TestCase):
    """_failed_speeds() runs inside the watch: a report is read once, not
    once per motor and check (Phoenix MINI, six motors: 0.13 s each time)."""

    def setUp(self):
        mod = plugin_module()
        cls = next(v for v in vars(mod).values()
                   if isinstance(v, type) and hasattr(v, "_auto_enable"))
        self.mod, self.reads = mod, []
        pc = self.pc = cls.__new__(cls)
        pc.names, pc.harmonics, pc._failed_cache = [X, Y, "z"], [1, 2], {}
        self.dir = tempfile.TemporaryDirectory()
        self.real = mod.profiles.read

        def read(path):
            self.reads.append(path)
            return self.real(path)
        mod.profiles.read = read

    def tearDown(self):
        self.mod.profiles.read = self.real
        self.dir.cleanup()

    def report(self, name, speed, *motors, at=1000):
        path = os.path.join(self.dir.name, name)
        with open(path, "w") as f:
            json.dump({"steppers": {m: {"members": [m], "report": [
                {"h": 1, "dir": 1, "speed": speed + i, "ok": False,
                 "why": "no improvement"}]}
                for i, m in enumerate(motors)}}, f)
        os.utime(path, (at, at))
        return path

    def test_once_per_report(self):
        a = self.report("a.json", 20.0, X, Y)
        b = self.report("b.json", 50.0, "z")
        first = [self.pc._failed_speeds(n, p)
                 for n, p in ((X, a), (Y, a), ("z", b))]
        for _ in range(5):
            self.assertEqual([self.pc._failed_speeds(n, p) for n, p in (
                (X, a), (Y, a), ("z", b))], first)
        self.assertEqual(self.reads, [a, b])
        speeds = [sorted(v for s in f.values() for v in s) for f in first]
        self.assertEqual(speeds, [[20.0], [21.0], [50.0]])
        self.assertIsNone(self.pc._failed_speeds("z", a))

    def test_changed_missing_and_broken(self):
        a = self.report("a.json", 20.0, X)
        self.pc._failed_speeds(X, a)
        self.report("a.json", 30.0, X, at=2000)
        self.assertEqual([sorted(s) for s in self.pc._failed_speeds(
            X, a).values()], [[30.0]])
        os.unlink(a)
        self.assertIsNone(self.pc._failed_speeds(X, a))
        with open(a, "w") as f:
            f.write("{")
        n = len(self.reads)
        for _ in range(3):
            self.assertIsNone(self.pc._failed_speeds(X, a))
        self.assertEqual(len(self.reads), n + 1)


if __name__ == "__main__":
    unittest.main()
