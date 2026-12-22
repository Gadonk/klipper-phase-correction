"""Four synchronized Z motors. Simulate the sine on each motor's own angle
and demodulate the mixed accelerometer signals on the first motor."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _pc import load  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    quad = load("quad_fit")


@unittest.skipIf(np is None, "needs numpy")
class QuadFit(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(42)
        self.h = 4
        self.rel = np.array([1, -1, 1, -1])
        self.start = np.array([0., .3, 1.8, .91])
        self.end = np.array([0., .75, .85, 2.01])
        self.error = np.array([.008j, .011-.004j, -.021+.01j, .013+.009j])
        self.mix = self.rng.normal(size=(6, 4))
        self.noise = 1e-5

    def run_at(self, angles, c=None):
        if c is None:
            c = np.zeros(4, complex)
        theta = 2 * np.pi * np.arange(256) / 256
        own = angles[:, None] + self.rel[:, None] * theta
        ripple = ((self.error + c)[:, None] * np.exp(1j * self.h * own)).imag
        signal = self.mix @ ripple
        z = 2 * np.mean(signal * np.exp(-1j * self.h * theta), axis=1)
        z += self.noise * self.rng.normal(size=len(z))
        return angles, c, z, self.noise

    def runs(self):
        return [self.run_at(self.start)] + [
            self.run_at(self.start, sign * p)
            for p in np.eye(4) * (.008 + .006j) for sign in (-1, 1)]

    def solve(self):
        return quad.fit(self.runs(), [self.run_at(self.end)], self.h, self.rel)

    def test_change_of_phase_after_qgl(self):
        for rel in ([1, -1, 1, -1], [1, 1, 1, 1]):
            self.rel = np.array(rel)
            for self.h in (1, 2, 4):
                c = self.solve()
                np.testing.assert_allclose(c, -self.error, atol=1e-4)
                for _ in range(5):
                    off = self.rng.uniform(-np.pi, np.pi, 4)
                    off[0] = 0
                    self.assertLess(max(abs(self.run_at(off, c)[2])), .0003)

    def test_independent_fit_after_releveling(self):
        before = self.solve()
        self.start, self.end = self.end, self.start
        after = self.solve()
        np.testing.assert_allclose(before, after, atol=1e-4)

    def test_unobservable(self):
        self.mix[:, 3] = self.mix[:, 1] + .0001 * self.mix[:, 3]
        with self.assertRaisesRegex(ValueError, "separate"):
            self.solve()

    def test_single_accelerometer_position(self):
        self.mix = self.mix[:3]
        with self.assertRaises(ValueError):
            self.solve()

    def test_unusable_signals(self):
        self.noise = .01
        with self.assertRaisesRegex(ValueError, "weak probe"):
            self.solve()
        self.noise = 1e-5
        self.error[1] = 0
        with self.assertRaisesRegex(ValueError, "below noise"):
            self.solve()
        self.error[1] = .08
        with self.assertRaisesRegex(ValueError, "too large"):
            self.solve()

    def test_unexplained_component(self):
        # A non-motor tone in an independent accelerometer channel.
        self.mix[-1] = 0
        runs = self.runs()
        for row in runs:
            row[2][-1] += .005
        with self.assertRaisesRegex(ValueError, "unexplained"):
            quad.fit_candidate(runs, self.h, self.rel)

    def test_probes(self):
        runs = self.runs()
        for bad in (runs[1:], runs[:-1], runs[:-1] + [runs[-2]]):
            with self.assertRaises(ValueError):
                quad.fit_candidate(bad, self.h, self.rel)
        runs[-1][2][0] += .02j
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            quad.fit_candidate(runs, self.h, self.rel)
        runs[-1] = self.run_at(self.end, runs[-1][1])
        with self.assertRaisesRegex(ValueError, "alignment"):
            quad.fit_candidate(runs, self.h, self.rel)

    def test_validation(self):
        runs = self.runs()
        quad.fit_candidate(runs, self.h, self.rel)
        for val in ([], runs[:1], runs[1:2],
                    [self.run_at(self.start + [0, np.pi / 2, 0, 0])]):
            with self.assertRaises(ValueError):
                quad.fit(runs, val, self.h, self.rel)
        # A baseline with the old phases cannot pass as a fresh one.
        stale = (self.end,) + runs[0][1:]
        with self.assertRaisesRegex(ValueError, "mismatch"):
            quad.fit(runs, [self.run_at(self.end), stale], self.h, self.rel)

    def test_nonfinite_and_bad_references(self):
        runs = self.runs()
        for h, rel in ((0, self.rel), (4, [-1, 1, 1, 1]), (4, [1, 1, 0, 1])):
            with self.assertRaises(ValueError):
                quad.fit_candidate(runs, h, rel)
        for i in range(4):
            hold = list(self.run_at(self.end.copy()))
            if i == 3:
                hold[i] = np.inf
            else:
                hold[i][2] = np.nan
            with self.assertRaises(ValueError):
                quad.fit(runs, [hold], self.h, self.rel)
