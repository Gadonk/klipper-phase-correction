# Offline identification of four Z motors on one gantry.
#
# All four move together. At each XY location the accelerometer reads a
# mixture of their errors. Measure the effect of a small phase correction
# on each motor separately, with the same gantry alignment throughout.
# A common response matrix G links motor errors and probes to the readings:
#
#     z = G @ (R * D(error + c))
#     R[j] = exp(i h rel[j] offset[j])
#
# As in split.py, offset[j] = theta[j] - rel[j] theta[0] and D conjugates
# a coefficient for an opposite-sense motor. The sign of its sine is
# absorbed in G. The columns of A = G * R follow from the probes. Only
# when the spatial measurements separate all four columns can we infer
# each motor's error from a single alignment. Test that assumption on
# fresh, uncorrected measurements after QGL, with R changed and G fixed.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import numpy as np

from . import models
from .calibrate import SNR_DIST
from .measure import SNR_PROBE
from .split import COND_MAX


def _rms(x):
    rms = np.linalg.norm(x) / np.sqrt(x.size)
    if not np.isfinite(rms):
        raise ValueError("invalid quad Z response")
    return rms


def _own(c, rel):
    # This change of frame is its own inverse.
    return np.where(rel > 0, c, c.conj())


def _read(run, h, rel):
    offsets, c, z, noise = run
    offsets, noise = np.asarray(offsets), np.asarray(noise)
    c, z = np.asarray(c, dtype=complex), np.asarray(z, dtype=complex)
    if (offsets.shape != (4,) or c.shape != (4,) or z.ndim != 1
            or z.size < 4 or noise.ndim != 0
            or offsets.dtype.kind not in "iuf" or noise.dtype.kind not in "iuf"
            or not all(np.isfinite(v).all() for v in (offsets, c, z, noise))
            or noise <= 0 or abs(offsets[0]) > 1e-8
            or np.any(abs(c) > models.cap(h))):
        raise ValueError("invalid quad Z measurement")
    turn = np.exp(1j * h * rel * (offsets % (2 * np.pi)))
    return turn, _own(c, rel), z, float(noise)


def _identify(runs, h, rel):
    if (not isinstance(h, (int, np.integer)) or isinstance(h, bool)
            or not 1 <= h <= 16 or rel.shape != (4,) or rel[0] != 1
            or rel.dtype.kind not in "iuf" or not np.isin(rel, (-1, 1)).all()):
        raise ValueError("invalid harmonic or motor senses")
    rows = [_read(run, h, rel) for run in runs]
    base = [r for r in rows if not r[1].any()]
    if not base:
        raise ValueError("missing uncorrected baseline")
    R, _, z0, _ = base[0]
    probes = [[] for _ in range(4)]
    nz = max(r[3] for r in rows)
    for turn, c, z, _ in rows:
        if z.shape != z0.shape or not np.allclose(turn, R, atol=1e-8, rtol=0):
            raise ValueError("alignment or channels changed during probes")
        motors = np.flatnonzero(c)
        if len(motors) > 1:
            raise ValueError("probe only one motor per measurement")
        if len(motors):
            i = motors[0]
            probes[i].append((c[i], z))
    cols, mags = [], []
    for pair in probes:
        if len(pair) != 2 or not np.isclose(pair[0][0], -pair[1][0],
                                            atol=0, rtol=1e-8):
            raise ValueError("each motor needs an opposite pair of probes")
        (p, plus), (_, minus) = pair
        cols.append((plus - minus) / (2 * p))
        mags.append(abs(p))
    A = np.column_stack(cols)
    for _, c, z, _ in rows:
        residual = _rms(z - z0 - A @ c)
        if residual > SNR_PROBE * nz:
            raise ValueError("inconsistent probes (motor %d, RMS %.2f > %.2f)"
                             % (np.argmax(abs(c)), residual, SNR_PROBE * nz))
    x, _, rank, sv = np.linalg.lstsq(A, z0, rcond=None)
    if rank != 4 or sv[0] > COND_MAX * sv[-1]:
        raise ValueError("cannot separate all four Z motors")
    # Use the least visible combination of motors for both SNR checks.
    gain = sv[-1] / np.sqrt(z0.size)
    if gain * min(mags) <= SNR_PROBE * nz:
        raise ValueError("weak probe response")
    if not np.isfinite(x).all() or max(abs(x)) > models.cap(h):
        raise ValueError("correction too large")
    # Each transfer column is the difference of two readings divided
    # by twice the probe. Its noise is amplified when |x| > |probe|.
    fit_noise = nz * np.sqrt(1 + .5 * np.sum(abs(x / mags) ** 2))
    if gain * min(abs(x)) <= SNR_DIST * fit_noise:
        raise ValueError("motor error below noise")
    if _rms(z0 - A @ x) > SNR_PROBE * fit_noise:
        raise ValueError("unexplained baseline vibration")
    return tuple(map(complex, -_own(x, rel))), A, x, R, fit_noise


def fit_candidate(runs, h, rel):
    """Training diagnostic only. No check that the solution survives QGL."""
    return _identify(runs, h, np.asarray(rel))[0]


def fit(runs, holdout, h, rel):
    """One speed, direction and harmonic. Return four complex corrections
    in the steppers' own frames (rad), or raise ValueError.

    Each run is (offsets, c, z, noise): four groups.offset_of angles in
    radians (first 0), four complex probe coefficients in the motors' own
    frames, a flat vector of complex lock-ins on motor 0 in fixed axis
    and XY location order, and positive RMS noise per channel. rel gives
    the four direction senses (+1 or -1) relative to motor 0.
    Supply a baseline and +/- probes per motor in runs, and at least one
    new baseline after a change of alignment in holdout. This checks model
    transfer only. Measure actual improvement before using any tables.
    """
    rel = np.asarray(rel)
    result, A, x, R, fit_noise = _identify(runs, h, rel)
    checked = False
    for run in holdout:
        turn, c, z, noise = _read(run, h, rel)
        if c.any() or z.size != A.shape[0]:
            raise ValueError("expected the same channels without correction")
        pred = A @ (turn / R * x)
        tol = SNR_PROBE * np.hypot(fit_noise, noise)
        if _rms(pred - A @ x) <= 2 * tol:
            raise ValueError("QGL phase change too small to verify")
        if _rms(pred - z) > tol:
            raise ValueError("post-QGL baseline mismatch")
        checked = True
    if not checked:
        raise ValueError("missing post-QGL baseline")
    return result
