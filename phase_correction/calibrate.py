# Phase correction calibration (runs inside klippy)
#
# Calibration = influence-coefficient identification per motor / speed /
# direction (all harmonics at once), like rotor balancing:
#   run 0: correction b (base, 0 at first)          -> a0
#   run k: probe b + p_k, p_k = m*exp(+-j*2pi*k/3)  -> a_k
#   least squares  a = d_b + G*p                    -> c1 = b - d_b/G
#   run r1 at c1; while the residual still matters: c_k+1 = c_k - r_k/G,
#   measured, kept only if the point as a whole measured better (at most
#   REFINE_MAX steps).  Every correction a point keeps was measured; the
#   model (models.py) then builds the tables from the points.
# Neighbouring harmonics use opposite probe sequences (with 1,2,4,8: H1+H4
# one way, H2+H8 the other), so a linear cross-coupling between neighbours
# averages out of the fit.  A rejected point is measured once more with the
# accepted harmonics of that point held at their corrections and only the
# rejected ones probed, which linearises a point dominated by one large
# harmonic.
# Each run is a constant-speed cruise of ONE motor (the toolhead moves along
# that motor's direction; the other motors stand still), recorded with the
# accelerometer; the response is a lock-in at h * electrical frequency.
# The + and - points of a speed are measured in turn (ping-pong): each
# stroke starts where the previous one ended, no travel back in between.
# Motors that always turn together (a motor group, groups.py: AWD pairs)
# are one unit: every probe goes to all members at once, the response is
# the group's, and every member gets the group's tables in its own frame.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import json
import math
import os
import time

import numpy as np

from . import groups
from . import merge
from . import metrics
from . import models
from .actuators import has_field
from .links import trouble
from .measure import (
    FIT_RMS_MAX,
    SNR_PROBE,
    Runner,
    coolstep_possible,
    displacement_um,
    fit_line,
    parse_speeds,
    project,
    response_axis)
from .speeds import CAL_FE, CAL_SEC_PER_SPEED, MAX_SPEEDS

PROBE_MAG = 0.010      # rad probe amplitude
SNR_DIST = 3.0
CAP = models.CAP       # rad per harmonic, others models.CAP_OTHER (.02)
RETRY_WHY = ("inconsistent probes", "no improvement", "little improvement")
# An accepted point whose measured residual stays above both of these is
# not kept ("little improvement"): the table interpolates there from its
# neighbours instead.  Seen at a frame resonance, where the point's
# uncorrected displacement is several times its neighbours' and the probes
# fit a correction the motor does not have.  pc-report PC-HH7Z-X5U4
# (TinyT 185, H2 resonance near 30 mm/s): X 31 mm/s+ kept 12.35 -> 9.37 um
# (0.040 rad at -2 deg, neighbours 0.027-0.030 at +17..22 deg) and the
# verification at 33 mm/s left 2.10 of 7.86 um, Y 31 mm/s failed in the same
# run and verified 9.12 -> 0.14 um; the next calibration the other way
# round (Y 29 mm/s+ kept 13.88 -> 9.89 um, Y 30.4 mm/s verified 12.00 ->
# 5.06; X interpolated, 12.91 -> 0.60).  In 28 other calibrations no
# accepted point is above both (the largest residual is 2.0 um).
POOR_FRAC = 0.5        # share of the uncorrected displacement
# failed after the corrected run was measured (check_refine)
MEASURED_WHY = ("no improvement", "little improvement")
POOR_MIN_UM = 3.0      # um
RETRY_MIN_UM = 0.5     # re-measure a rejected point once if it matters
# a refine step runs while the residual is above both thresholds; they are
# low because the mid speeds otherwise stop at c1, 2-4x above what a refine
# reaches (measured on the test printer); a step costs one run
REFINE_MIN_UM = 0.05   # um residual displacement
REFINE_MIN_FRAC = 0.03  # share of the uncorrected displacement d
REFINE_MAX = 3         # refine steps at most (each measured, kept if better)
# WARM=1: start from the response G of the previous calibration (no probes)
# where it was fitted reliably; a harmonic whose measured residual is not
# below this share of its uncorrected displacement is probed after all
WARM_RATIO = 0.25
WARM_G_OK = ("", "below noise", "correction too large", "no improvement")
WARM_SKIP = ("weak probe response",)   # not measurable last time: skipped
# A harmonic in WEAK_HARMONICS skipped as "weak probe response" while its
# uncorrected displacement matters (>= RETRY_MIN_UM) is measured once more
# with a larger probe and a longer cruise.  That is H1 at 20-30 mm/s on
# every printer so far: the largest error (3-5 um), the frame barely
# responds at 25-40 Hz.  2.5x the probe and ~3x the cruise give ~4x the
# probe SNR (inferred from the reports: the TMC2240 printer clears the gate
# with 12-20 mrad).  25 mrad = 3.2 um at a 0.8 mm period, inside the range
# of the corrections it has to find (10-30 mrad).
WEAK_HARMONICS = (1,)
WEAK_PROBE_MAG = 0.025
WEAK_CRUISE_S = 3.0


def probe_sign(harmonics, h):
    """+1 / -1 probe rotation, alternating over the sorted harmonics."""
    return 1 if sorted(harmonics).index(h) % 2 == 0 else -1


def high_plan_note(m, speeds, current=None):
    """Warning text when a calibration plan starts above the speeds a
    table may be held down from (models.hold_max): it replaces the motor's
    whole profile and leaves the slow speeds uncorrected.  current: the
    motor's tables now ({d: {h: [...]}}), to say what is replaced."""
    vh = models.hold_max(m.period)
    if not speeds or vh is None or min(speeds) <= vh + 1e-6:
        return None
    lo = min(speeds)
    knots = sorted(p[0] for t in (current or {}).values()
                   for pts in t.values() for p in pts or () if p[1] > 0)
    old = knots and knots[0] < lo - 1e-6
    return ("%s: the speeds start at %g mm/s. A calibration replaces the "
            "motor's whole profile%s, and below about %.0f mm/s nothing is "
            "measured, so the correction is off there. Calibrate slow and "
            "fast speeds in one run (PHASE_CORRECTION_RESTORE brings the "
            "previous profile back)." % (
                m.label, lo, " (now it reaches down to %g mm/s)" % knots[0]
                if old else "", lo / models.TAPER))


class Calibration(Runner):
    joint_run = False   # JointCalibration: a JOINT=1 run
    merges = {}     # MERGE=1 (load_merge); empty: a normal calibration
    gaps = False    # GAPS=1: measure the flagged gaps in the same run
    gap_points = {}     # leader -> speeds added that way
    suggested = None    # SPEEDS=suggested: leader -> speeds
    # the tables and the correction state before the run, until the result
    # is final (measure_motors .. finish): rollback() puts them back, once
    saved = flags = None
    rolled = False
    # WARM=1 (prior_points): leader -> {(speed, dir): {h: session that
    # probed the reused response}}, leader -> {session: its setup}
    prior_origin = {}
    prior_setups = {}

    def __init__(self, pc, gcmd):
        Runner.__init__(self, pc, gcmd)
        suggest = (gcmd.get("SPEEDS", None)
                   or "").strip().lower() == "suggested"
        if suggest:
            # the speeds the previous calibration's interval check asks
            # for, per motor (load_suggested, below)
            if not gcmd.get_int("MERGE", 0):
                raise gcmd.error("SPEEDS=suggested needs MERGE=1 (the "
                                 "suggested speeds are merged into the "
                                 "current calibration)")
            self.given_speeds = None
        else:
            # table=True: the speeds become table points (0.01 mm/s)
            self.given_speeds = parse_speeds(gcmd, "SPEEDS",
                                             self.cfg["speeds"], table=True)
        # AXES=3d (experimental): read each harmonic along the direction
        # the probes move the accelerometer (all three axes) instead of
        # along the motor direction - independent of axes_map.  AXES=auto:
        # per point and harmonic whichever of the two stands higher above
        # its own noise (the noise differs per axis)
        axes = gcmd.get("AXES", "along").lower()
        if axes not in ("along", "3d", "auto"):
            raise gcmd.error("AXES must be along, 3d or auto")
        self.axes3d = axes in ("3d", "auto")
        self.axes_auto = axes == "auto"
        hs = gcmd.get("HARMONICS", None)
        try:
            self.hs = sorted(set(int(x) for x in hs.split(",")
                                 if x.strip())) if hs else list(pc.harmonics)
        except ValueError:
            raise gcmd.error("HARMONICS: comma separated integers")
        if not self.hs or any(h not in pc.harmonics for h in self.hs):
            raise gcmd.error("HARMONICS must be a subset of %s"
                             % pc.harmonics)
        # Tables of a JOINT=1 calibration are written as a whole only: by
        # a JOINT=1 run of all their motors and harmonics.  Any other
        # calibration of such a motor (on its own, SPLIT=1, MERGE=1,
        # WARM=1, some harmonics) is refused here, before anything is
        # read or moved
        check = getattr(pc, "joint_write", None)
        why = check(getattr(self, "names", ()), list(self.hs)
                    if self.joint_run else None) if check else None
        if why:
            raise gcmd.error(why)
        self.warm = bool(gcmd.get_int("WARM", 0, minval=0, maxval=1))
        # SPLIT=1: a group of two gets a table per motor (split_calibrate)
        self.split = bool(gcmd.get_int("SPLIT", 0, minval=0, maxval=1))
        self.split_results = {}
        self.prior = {}
        self.prior_origin, self.prior_setups = {}, {}
        # MERGE=1: measure only SPEEDS= and merge them into the calibration
        # the current tables come from (merge.py); leader -> load_merge()
        self.merge = bool(gcmd.get_int("MERGE", 0, minval=0, maxval=1))
        self.merges = {}
        # GAPS=1 (default): where the interval check flags the main pass
        # ("the correction changes fast between 75-90 mm/s ... add 83 to
        # SPEEDS="), the suggested speeds are measured right away - one
        # round, at most models.GAP_MAX per motor.  Not with SPLIT=1 / JOINT=1
        # (the whole command: a single motor next to a split group gets
        # none either, as documented)
        self.gaps = bool(gcmd.get_int("GAPS", 1, minval=0, maxval=1)) \
            and not self.split
        self.gap_points = {}
        if self.merge and gcmd.get("SPEEDS", None) is None:
            # the configured speeds would measure (nearly) all of it again
            raise gcmd.error("MERGE=1 needs SPEEDS= (the speeds to measure "
                             "again or to add)")
        self.model = gcmd.get("MODEL", self.cfg.get("model", "table")).lower()
        if self.model not in models.MODELS:
            raise gcmd.error("MODEL must be one of %s"
                             % ", ".join(models.MODELS))
        # SOURCE=<session> (with MERGE=1): the calibration the caller saw
        # when it chose the speeds.  The panel's button sends it: between
        # its confirmation and this command another one can run (a queued
        # PHASE_CORRECTION_RESTORE, a calibration), and speeds chosen
        # for one calibration replace points of another
        self.source = gcmd.get("SOURCE", None)
        if self.source is not None:
            if not self.merge:
                raise gcmd.error("SOURCE= belongs to MERGE=1")
            # every selected motor, the followers of a group too, and
            # before SPEEDS=suggested leaves any of them out
            for mb in self.names:
                now = (pc.store.provenance.get(mb) or {}).get("source")
                if now != self.source:
                    raise gcmd.error(
                        "%s: the tables come from calibration %s, not from "
                        "%s (SOURCE=): they changed since the speeds were "
                        "chosen. Nothing was measured; open the current "
                        "calibration report and choose again" % (
                            mb, now or "an unknown source", self.source))
        # harmonics per motor (harmonics_<stepper>): HARMONICS= selects
        # within each motor's own list - a motor it leaves nothing for
        # would run without measuring anything.  Every selected motor,
        # before SPEEDS=suggested leaves the ones without a suggestion out
        for n in getattr(self, "leaders", ()):
            if not self.hs_of(n):
                raise gcmd.error(
                    "HARMONICS=%s: %s has none of them (its harmonics: %s). "
                    "Nothing was measured; name the motors to calibrate "
                    "(STEPPER=) or leave HARMONICS= out" % (
                        ",".join("%d" % h for h in self.hs),
                        groups.label(pc.group_of(n)) if hasattr(
                            pc, "group_of") else n,
                        ", ".join("%d" % h for h in self.own_hs(n))))
        if suggest:
            self.suggested = self.load_suggested()

    def own_hs(self, m):
        """The harmonics of a motor (group): harmonics_<leader>, else the
        configured ones.  m: a Motor or a stepper name."""
        pc = getattr(self, "pc", None)
        own = getattr(pc, "harmonics_of", None)
        if own is None:
            return list(getattr(pc, "harmonics", self.hs))
        return list(own(getattr(m, "name", m)))

    def hs_of(self, m):
        """The harmonics this run calibrates on a motor (group): the
        command's (HARMONICS=, default all) that the motor has."""
        own = getattr(getattr(self, "pc", None), "harmonics_of", None)
        if own is None:
            return list(self.hs)
        mine = own(getattr(m, "name", m))
        return [h for h in self.hs if h in mine]

    def nothing_at(self, m, v):
        """None of the motor's harmonics of this run can be measured at
        this speed (all above the accelerometer's band): strokes there
        would give no row."""
        return not any(m.measurable(h, v) for h in self.hs_of(m))

    def measurable_plans(self, plans):
        """Checks the plans {leader: [(speed, delta)]} for speeds where
        a motor has nothing to measure: a motor with no other speed is
        refused, before anything moves; else the console says which ones
        get no strokes.  The plans stay as they are: a speed without
        strokes is still a plan speed for the tables (they taper to zero
        towards a speed without an accepted point, and vtop is the
        plan's), exactly as when its strokes ran and gave no row."""
        for n, plan in plans.items():
            m = self.motors[n]
            skip = [v for v, _ in plan if self.nothing_at(m, v)]
            hs = ", ".join("H%d" % h for h in self.hs_of(m))
            if skip and len(skip) == len(plan):
                raise self.gcmd.error(
                    "%s: nothing to measure - at %s mm/s %s %s above what "
                    "the accelerometer measures. Nothing was moved; give "
                    "lower speeds (SPEEDS=) or leave the motor out "
                    "(STEPPER=)" % (
                        m.label, merge.fmt(skip) or "these speeds", hs,
                        "is" if len(self.hs_of(m)) == 1 else "are"))
            if skip:
                self.info("%s: no strokes at %s mm/s - %s %s above what "
                          "the accelerometer measures there" % (
                              m.label, merge.fmt(skip), hs,
                              "is" if len(self.hs_of(m)) == 1 else "are"))
        return plans

    def hs_text(self):
        """The harmonics of this run for the console: one list, or per
        motor where they differ."""
        per = {n: self.hs_of(n) for n in self.leaders}
        if all(hs == list(self.hs) for hs in per.values()):
            return str(list(self.hs))
        return ", ".join("%s %s" % (self.motors[n].label, per[n])
                         for n in self.leaders)

    def set_group(self, m, cs):
        """The constant correction cs on every member of the group."""
        for name in m.members:
            self.pc.store.set_constant(name, m.member_cs(name, cs))

    def run_at(self, m, v, sgn, delta, cs, active, kind=None):
        """One cruise with the correction cs applied; lock-in of active.
        kind: probe / check / refine (run log)."""
        self.pc.idle()
        self.set_group(m, cs)
        cap = self.cruise(m, v, sgn, delta, tag={"cs": {
            str(h): [c.real, c.imag] for h, c in cs.items()}})
        # the probes without any correction also feed the axes check
        bare = not any(abs(c) > 0 for c in cs.values())
        if getattr(self, "axes_auto", False):
            z, nz, idx = self.lockin3(m, cap, v, active, axes=bare,
                                      per_axis=True)
            self.log_run(m, v, sgn, cap, idx, {m.name: cs},
                         float(np.sqrt(np.mean(nz ** 2))), kind,
                         noise3=[float(x) for x in nz])
            return z, nz
        lock = self.lockin3 if self.axes3d else self.lockin
        z, nz, idx = lock(m, cap, v, active, axes=bare)
        self.log_run(m, v, sgn, cap, idx, {m.name: cs}, nz, kind)
        return z, nz

    def point(self, m, v, sgn, delta, base=None, d0=None, targets=None):
        """Identify harmonics at one speed/direction (runs one after the
        other; calibrate_motor() measures + and - in turn)."""
        gen = self.point_steps(m, v, sgn, delta, base, d0, targets)
        res = self.drive(m, v, delta, {sgn: gen})[sgn]
        self.pc.idle()
        self.set_group(m, {})
        return res

    def drive(self, m, v, delta, gens):
        """Run the measurement generators {sgn: gen} (point_steps /
        point_retry), alternating the directions while both still want
        runs, so every stroke starts where the previous one ended.
        -> {sgn: result}"""
        want, out = {}, {}

        def step(sgn, value):
            try:
                want[sgn] = gens[sgn].send(value)
            except StopIteration as e:
                out[sgn] = e.value
                want.pop(sgn, None)
        for sgn in sorted(gens, reverse=True):
            step(sgn, None)
        while want:
            for sgn in sorted(want, reverse=True):
                cs, active, kind, *length = want[sgn]
                step(sgn, self.run_at(m, v, sgn, length[0] if length
                                      else delta, cs, active, kind))
        return out

    def point_steps(self, m, v, sgn, delta, base=None, d0=None,
                    targets=None, probe=PROBE_MAG, length=None):
        """Identify harmonics at one speed/direction - a generator: yields
        (corrections, harmonics, kind[, stroke length]) for every run it
        wants, receives (lock-in, noise), returns the result per harmonic.
        probe: probe amplitude (rad); length: stroke length of every run
        (default: the speed's).
        base: corrections {h: complex} held during the runs; harmonics in
        targets (default: all measurable) are probed around their base value
        (0 if none), all others stay at their base value.  d0: uncorrected
        response from an earlier attempt, reported as "before" and used for
        the gates (the baseline of this call already has other harmonics
        corrected)."""
        base = dict(base or {})
        hs = self.hs_of(m)
        active = [h for h in hs if m.measurable(h, v)]
        fit = [h for h in active if targets is None or h in targets]
        held = {h: base[h] for h in active if h not in fit and h in base}
        run = (length,) if length else ()
        probes = {h: [0j] + [probe * np.exp(
            probe_sign(hs, h) * 2j * math.pi * k / 3) for k in range(3)]
            for h in fit}
        zs = {h: [] for h in fit}
        noise = []
        for k in range(4):
            cs = dict(held)
            cs.update({h: base.get(h, 0j) + probes[h][k] for h in fit})
            z, nz = yield (cs, fit, "probe") + run
            noise.append(nz)
            for h in fit:
                zs[h].append(z[h])
        auto = getattr(self, "axes_auto", False)
        if auto:
            sig = np.median(np.array(noise, dtype=float), axis=0)
            nz = float(np.sqrt(np.mean(sig ** 2)))
        else:
            nz = float(np.median(noise))
        nzh = {h: nz for h in fit}
        # AXES=3d / auto: one read-out direction per harmonic, from the
        # probes
        dirs, chosen = {}, {}
        if self.axes3d:
            along = [m.u[0], m.u[1], 0.0]
            for h in fit:
                A = np.array([[1.0, x] for x in probes[h]], dtype=complex)
                (dv, Gv), *_ = np.linalg.lstsq(
                    A, np.array(zs[h], dtype=complex), rcond=None)
                e = response_axis(dv, Gv, m.u)
                if e is None:
                    e = response_axis(dv, along, m.u)
                if auto:
                    ea = response_axis(dv, along, m.u)

                    def snr(e):
                        n = float(np.sqrt(np.sum(np.abs(e) ** 2 * sig ** 2)))
                        return abs(project(Gv, e)) / max(n, 1e-30), n
                    (s3, n3), (sa, na) = snr(e), snr(ea)
                    if sa >= s3:
                        e, n3 = ea, na
                        chosen[h] = "along"
                    else:
                        chosen[h] = "3d"
                    nzh[h] = n3
                dirs[h] = e
                zs[h] = [project(z, e) for z in zs[h]]

        def axes(z):
            return {h: project(z[h], dirs[h]) for h in fit} if dirs else z
        res, c1 = {}, dict(held)
        for h in fit:
            nz = nzh[h]
            db, G, rr = fit_line(probes[h], zs[h])
            b = base.get(h, 0j)
            d = d0[h] if (d0 and h in d0) else db
            c = b - db / G if abs(G) > 0 else 0j
            why = None
            if abs(G) * probe <= SNR_PROBE * nz:
                why = "weak probe response"
            elif abs(d) <= SNR_DIST * nz:
                why = "below noise"
            elif rr > FIT_RMS_MAX * abs(G) * probe:
                why = "inconsistent probes"
            elif abs(c) > CAP.get(h, .02):
                why = "correction too large"
            res[h] = {"d": d, "G": G, "fit_rms": rr, "noise": nz, "c": c,
                      "ok": why is None, "why": why, "refined": False,
                      "base": b}
            if h in dirs:
                # share of the response along x, y, z (axes check)
                res[h]["axes3d"] = [round(float(abs(x)) ** 2, 3)
                                    for x in dirs[h]]
            if h in chosen:
                res[h]["axes"] = chosen[h]
            c1[h] = c if why is None else 0j
        return (yield from self.check_refine(m, v, fit, res, c1, axes,
                                             length))

    def check_refine(self, m, v, fit, res, c1, axes, length=None):
        """Measure the fitted corrections c1, refine them, judge them
        against the uncorrected displacement; a generator like
        point_steps().  -> res"""
        # r1: measure the fitted correction
        run = (length,) if length else ()
        z1 = axes((yield (c1, fit, "check") + run)[0])

        def rss(z):
            return sum(displacement_um(z[h], h, v, m.period) ** 2
                       for h in fit if res[h]["ok"])
        # refine: c_k+1 = c_k - r_k/G while a residual still matters; each
        # step is measured and kept only if the point as a whole measured
        # better, so the stored combination is always one that was measured
        # (points near a frame resonance need more than one step)
        best_c, best_z = c1, z1
        for _ in range(REFINE_MAX):
            nxt, refine = dict(best_c), []
            for h in fit:
                r = res[h]
                if not r["ok"]:
                    continue
                lim = max(REFINE_MIN_UM, REFINE_MIN_FRAC * displacement_um(
                    r["d"], h, v, m.period))
                if displacement_um(best_z[h], h, v, m.period) > lim:
                    cand = best_c[h] - best_z[h] / r["G"]
                    if abs(cand) <= CAP.get(h, .02):
                        nxt[h] = cand
                        refine.append(h)
            if not refine:
                break
            z = axes((yield (nxt, fit, "refine") + run)[0])
            if rss(z) >= rss(best_z):
                break
            best_c, best_z = nxt, z
        for h in fit:
            res[h]["resid"] = best_z[h]
            if res[h]["ok"] and best_c[h] != c1[h]:
                res[h].update(c=best_c[h], refined=True)
        for h in fit:
            r = res[h]
            if r["ok"] and abs(r["resid"]) >= abs(r["d"]):
                # the measured result with the correction is not better
                # than no correction: do not keep this point
                r["ok"], r["why"] = False, "no improvement"
            elif r["ok"] and displacement_um(r["resid"], h, v, m.period) > max(
                    POOR_MIN_UM,
                    POOR_FRAC * displacement_um(r["d"], h, v, m.period)):
                r["ok"], r["why"] = False, "little improvement"
        return res

    def point_warm(self, m, v, sgn, delta, prior):
        """WARM=1: one uncorrected run, the correction from the previous
        calibration's response G, then check and refine as usual.  prior:
        {h: G or a reason string}.  A generator like point_steps()."""
        active = [h for h in self.hs_of(m) if m.measurable(h, v)]
        z, nz = yield {}, active, "warm"
        fit = [h for h in active if not isinstance(prior.get(h), str)]
        res, c1 = {}, {}
        for h in active:
            d = z[h]
            G = prior.get(h)
            if isinstance(G, str):
                res[h] = {"d": d, "G": 0j, "fit_rms": 0.0, "noise": nz,
                          "c": 0j, "ok": False, "why": G, "refined": False,
                          "base": 0j, "resid": d, "warm": True}
                continue
            c = -d / G
            why = None
            if abs(d) <= SNR_DIST * nz:
                why = "below noise"
            elif abs(c) > CAP.get(h, .02):
                why = "correction too large"
            res[h] = {"d": d, "G": G, "fit_rms": 0.0, "noise": nz, "c": c,
                      "ok": why is None, "why": why, "refined": False,
                      "base": 0j, "warm": True}
            c1[h] = c if why is None else 0j
        if not fit:
            return res
        return (yield from self.check_refine(m, v, fit, res, c1,
                                             lambda z: z))

    def warm_failed(self, r, h, v, m):
        """A warm-started harmonic that has to be probed after all."""
        if not r.get("warm") or r["why"] == "below noise" or (
                r["why"] or "").endswith("(previous calibration)"):
            return False
        if not r["ok"]:
            return True
        lim = max(REFINE_MIN_UM, WARM_RATIO * displacement_um(
            r["d"], h, v, m.period))
        return displacement_um(r["resid"], h, v, m.period) > lim

    def load_prior(self):
        """WARM=1: {leader: {(speed, dir): {h: G or reason}}} from the
        calibration report the current tables come from, if they still
        match the driver setup and were measured the same way."""
        pc = self.pc
        pc.check_profile()
        out = {}
        for n in self.leaders:
            m = self.motors[n]
            prov = pc.store.provenance.get(n) or {}
            why = None
            if any(mb in pc.profile_problems for mb in m.members):
                why = "the driver setup changed"
            elif prov.get("joint"):
                why = "the tables come from a joint calibration"
            elif (prov.get("group") or {}).get("frame") == "split":
                why = "the tables come from a SPLIT=1 calibration"
            elif not prov.get("source"):
                why = "no calibration report recorded"
            rep = None
            if why is None:
                path = os.path.join(pc.results_dir, "calibration-%s.json"
                                    % prov["source"])
                try:
                    with open(path) as f:
                        rep = json.load(f)
                    entries = rep["steppers"][n]["report"]
                except (OSError, ValueError, KeyError, TypeError):
                    why = "report %s not readable" % os.path.basename(path)
                else:
                    if rep.get("session") != prov["source"]:
                        # another calibration's report under this name:
                        # its "weak probe response" rows would switch
                        # points off that this motor measures well
                        why = "report %s is of another calibration" \
                            % os.path.basename(path)
                    elif rep.get("axes", "along") != "along":
                        why = "it was read with AXES=%s" % rep.get("axes")
            if why is not None:
                self.info("%s: WARM=1 not possible (%s): full calibration"
                          % (m.label, why))
                continue
            try:
                p, other = self.prior_points(
                    m, rep["steppers"][n], entries, rep.get("session"))
            except (KeyError, TypeError, ValueError, AttributeError,
                    ArithmeticError, IndexError):
                # a row without its numbers, a response abs() overflows
                # on: an internal error here would shut Klipper down
                self.info("%s: WARM=1 not possible (report %s not "
                          "readable): full calibration" % (
                              m.label, os.path.basename(path)))
                continue
            if other:
                self.info("%s: WARM=1: %d point(s) of calibration %s were "
                          "measured with another accelerometer or driver "
                          "setup - probed again" % (m.label, other,
                                                    prov["source"]))
            out[n] = p
            self.info("%s: WARM=1 starts from calibration %s" % (
                m.label, prov["source"]))
        return out

    def prior_points(self, m, st, entries, session=None):
        """WARM=1: ({(speed, dir): {h: G or reason}}, rows left out) of a
        report's rows (session: the report's).  A response G, and just as
        much a "weak probe response" that says not to probe again, belongs
        to the accelerometer and the driver setup that probed it: rows
        of another accelerometer, of a setup outside the plugin's
        tolerances against the live one (merge.check_setup) or of an
        unknown one are left out, and their points are probed in full.
        The session that probed a row is its "probed" (a WARM=1 row: the
        session its start came from, however many warm runs ago), else
        its "measured" (a carried row of a merged report), else the
        report's; all but the last have their setup in "sources".  A
        current can drift from run to run, each step within the
        tolerance, and the profile check only sees the last.
        Also fills self.prior_origin[leader][(speed, dir)][h] (that
        session) and self.prior_setups[leader][session]."""
        chip = getattr(m, "chip_name", None)
        st = st if isinstance(st, dict) else {}
        srcs = st.get("sources") if isinstance(st.get("sources"),
                                               dict) else {}
        steppers = getattr(self.pc, "steppers", None)
        fits = {}
        # the instance's own (the class attributes are shared defaults)
        origins = self.__dict__.setdefault(
            "prior_origin", {}).setdefault(m.name, {})
        setups = self.__dict__.setdefault(
            "prior_setups", {}).setdefault(m.name, {})

        def origin(e):
            """(session that probed the row, its setup or None)"""
            if "probed" in e:
                s = e["probed"]
            elif merge.inherited(e):
                # a WARM=1 row from before "probed" was written: taken
                # over from some earlier calibration, nothing says which
                # (the row's own session would be a false origin)
                return None, None
            elif e.get("carried"):
                s = e.get("measured")
            else:
                return session, st
            if not s or not isinstance(s, str):
                return None, None       # not recorded: probe again
            return s, (st if s == session and not e.get("carried")
                       else srcs.get(s))

        def usable(s, then):
            if not isinstance(then, dict) or not then:
                return False
            if chip and then.get("accel_chip") != chip:
                return False
            if steppers is None:
                return True
            if s not in fits:
                try:
                    merge.check_setup(
                        then, list(m.members),
                        {mb: steppers[mb].fingerprint()
                         for mb in m.members},
                        {mb: m.group_entry(mb) for mb in m.members[1:]},
                        s)
                    fits[s] = True
                except merge.MergeError:
                    fits[s] = False
            return fits[s]
        p, other = {}, 0
        for e in entries:
            key = (float(e["speed"]), int(e["dir"]))
            h = int(e["h"])
            s, then = origin(e)
            if not usable(s, then):
                other += 1
                continue
            why = (e.get("why") or "").replace(
                " (previous calibration)", "")
            if e.get("ok") or (why in WARM_G_OK and not e.get("warm")):
                G = complex(*e["G"])
                if not 0 < abs(G) <= merge.PAIR_MAX:
                    continue
                p.setdefault(key, {})[h] = G
            elif why in WARM_SKIP:
                p.setdefault(key, {})[h] = "%s (previous calibration)" \
                    % why
            else:
                continue
            origins.setdefault(key, {})[h] = s
            if s is not None and s not in setups:
                setups[s] = merge.setup_of(then, m.name)
        return p, other

    def load_suggested(self):
        """SPEEDS=suggested (with MERGE=1): {leader: [speeds]} from the
        interval check of the calibration report each motor's tables come
        from (models.suggested: what its note names, checked again against
        its intervals, its plan and the free places of the table).  Every
        selected motor's report is read and checked in full first
        (merge.entry_of, rows included): one that is missing or damaged
        refuses the whole command - it could not be merged either, and
        leaving the motor out silently would start the others.  Then the
        motors whose report suggests nothing are taken out of this run;
        refused when no motor has a suggestion.  Called from __init__:
        nothing is set up yet."""
        pc = self.pc
        out, none, bad = {}, [], []
        for g in self.groups:
            n = g[0]
            src = (pc.store.provenance.get(n) or {}).get("source")
            if not src:
                bad.append("%s (no calibration report recorded)"
                           % groups.label(g))
                continue
            name = "calibration-%s.json" % src
            try:
                with open(os.path.join(pc.results_dir, name)) as f:
                    rep = json.load(f)
            except (OSError, ValueError):
                bad.append("%s (report %s not readable)" % (
                    groups.label(g), name))
                continue
            try:
                st = merge.entry_of(rep, n, src, merge.effective_model(
                    (pc.store.provenance.get(n) or {}).get("model"), rep))
                chk = st.get("interval_checks")
                if chk is None or not isinstance(chk.get("intervals"),
                                                 list):
                    raise merge.MergeError("it has no interval checks")
                plan = [float(v) for v in st["speeds"]]
                mids = models.suggested(chk, plan, MAX_SPEEDS - len(plan))
            except merge.MergeError as e:
                bad.append("%s (report %s: %s)" % (groups.label(g), name, e))
                continue
            except (KeyError, TypeError, ValueError, AttributeError,
                    ArithmeticError) as e:
                bad.append("%s (report %s: interval checks not readable, "
                           "%s)" % (groups.label(g), name,
                                    type(e).__name__))
                continue
            if mids:
                out[n] = mids
            else:
                none.append("%s (%s %s)" % (
                    groups.label(g), name,
                    "has all %d speeds a table holds" % MAX_SPEEDS
                    if len(plan) >= MAX_SPEEDS else
                    "flags no interval that a speed fits into"))
        if bad:
            raise self.gcmd.error(
                "SPEEDS=suggested: no suggestions can be read for %s. "
                "Nothing was measured; name the motors with a calibration "
                "report (STEPPER=) or calibrate in full" % ", ".join(bad))
        if not out:
            raise self.gcmd.error(
                "SPEEDS=suggested: no speed is suggested for %s. The "
                "suggestions are the calibration's \"the correction "
                "changes fast between ... add ... to SPEEDS=\" note; "
                "without one give the speeds yourself (SPEEDS=<list> "
                "MERGE=1)" % ", ".join(none))
        for txt in none:
            self.info("SPEEDS=suggested: nothing for %s - not measured"
                      % txt)
        self.groups = [g for g in self.groups if g[0] in out]
        self.leaders = [g[0] for g in self.groups]
        self.names = [n for g in self.groups for n in g]
        return out

    def load_merge(self, plans):
        """MERGE=1: {leader: {"from": session, "rows": the previous
        report's rows, "plan": merge.plan(), "model"}} from the
        calibration report the current tables come from.  Refuses (before
        anything moves) what cannot be merged; sets the model to the one
        the tables were built with."""
        pc = self.pc
        if self.split:
            raise self.gcmd.error("MERGE=1 is not available with SPLIT=1 "
                                  "yet")
        pc.check_profile()
        axes = "auto" if self.axes_auto else (
            "3d" if self.axes3d else "along")
        out = {}
        for n in self.leaders:
            m = self.motors[n]
            prov = pc.store.provenance.get(n) or {}
            src = prov.get("source")
            new = [v for v, _ in plans[n]]
            try:
                # what shows without the report: the rule the status
                # object (the panel's dialog) uses too
                why = merge.refusal(
                    prov, pc.store.has(n),
                    any(mb in pc.profile_problems for mb in m.members),
                    [(pc.store.provenance.get(mb) or {}).get("source")
                     for mb in m.members])
                if why:
                    raise merge.MergeError(why)
                name = merge.report_name(src)
                try:
                    with open(os.path.join(pc.results_dir, name)) as f:
                        rep = json.load(f)
                except (OSError, ValueError):
                    raise merge.MergeError("report %s not readable" % name)
                try:
                    model = merge.effective_model(prov.get("model"), rep)
                    st = merge.prior_entry(
                        rep, n, m.members, self.hs_of(m), m.period, axes,
                        {mb: pc.steppers[mb].fingerprint()
                         for mb in m.members},
                        {mb: m.group_entry(mb) for mb in m.members[1:]},
                        src, new, model, m.chip_name, m.where(),
                        own=self.own_hs(m) if hasattr(pc, "harmonics_of")
                        else None)
                except merge.MergeError as e:
                    raise merge.MergeError("report %s: %s" % (name, e))
            except merge.MergeError as e:
                raise self.gcmd.error(
                    "%s: MERGE=1 not possible (%s). Nothing was measured; "
                    "calibrate in full (omit MERGE=1)" % (m.label, e))
            try:
                p = merge.plan(st["speeds"], new, label=m.label)
            except merge.MergeError as e:
                raise self.gcmd.error(str(e))
            out[n] = {"from": src, "file": name, "rows": st["report"],
                      "st": st,
                      "plan": p, "model": model}
        # the merged tables are rebuilt as a whole: by the model the
        # current ones were built with (a REFIT may have changed it since
        # the report), not by this run's default
        used = sorted(set(x["model"] for x in out.values()))
        given = self.gcmd.get("MODEL", None)
        if len(used) > 1:
            raise self.gcmd.error(
                "MERGE=1: the motors were calibrated with different models "
                "(%s); merge them one at a time (STEPPER=)" % ", ".join(
                    "%s %s" % (self.motors[n].label, out[n]["model"])
                    for n in self.leaders))
        if given is not None and given.lower() != used[0]:
            raise self.gcmd.error(
                "MERGE=1 keeps the model of the current calibration (%s); "
                "omit MODEL= (PHASE_CORRECTION_REFIT changes the model)"
                % used[0])
        self.model = used[0]
        return out

    def merged(self, m, plan, report):
        """MERGE=1: this run's rows merged into the previous report's ->
        (tables, merged rows, notes), built like a calibration's from all
        the rows and the merged plan speeds."""
        mg = self.merges[m.name]
        # no accepted point in this run (accelerometer, a stop ...): the
        # previous calibration is kept, like in a full calibration
        mg["usable"] = any(x["ok"] for x in report)
        try:
            report = merge.rows(mg["rows"], report, [v for v, _ in plan],
                                mg["from"], self.hs_of(m))
            tables, notes = merge.build(
                self.model, report, sorted(
                    mg["plan"]["speeds"] + self.gap_points.get(m.name, [])),
                self.pc.steppers[m.name].fingerprint(), m.period,
                self.hs_of(m))
        except (KeyError, TypeError, ValueError, IndexError) as e:
            # load_merge checked the rows (merge.check_rows); whatever
            # still fails must end as a command error (the previous tables
            # come back), not as an internal error (Klipper shuts down)
            raise self.gcmd.error(
                "%s: MERGE=1: the rows of %s cannot be merged (%s: %s) - "
                "the previous calibration is kept" % (
                    m.label, mg["file"], type(e).__name__, e))
        return tables, report, notes

    def plan_speeds(self, n, plans):
        """The speeds a motor's tables are built from (report "speeds"):
        this run's plan, with MERGE=1 the merged one; plus the gap points
        measured on top."""
        base = self.merges[n]["plan"]["speeds"] if n in self.merges \
            else [v for v, _ in plans[n]]
        return sorted(list(base) + self.gap_points.get(n, []))

    def gap_plan(self, m, plan, report):
        """GAPS=1: [(speed, delta)] to measure on top of the plan - the
        speeds the interval check suggests for the points so far (with
        MERGE=1: for the merged points), as far as they fit under
        MAX_SPEEDS and the speed / travel limits."""
        if not self.gaps:
            return []
        rows, speeds = report, [v for v, _ in plan]
        mg = self.merges.get(m.name)
        if mg:
            rows = merge.rows(mg["rows"], report, speeds, mg["from"],
                              self.hs_of(m))
            speeds = mg["plan"]["speeds"]
        deltas = {}

        def fits(v):
            # a speed where nothing can be measured still takes its place
            # (and is a speed of the plan the tables are built from); it
            # only gets no strokes (calibrate_motor)
            deltas[v], why = self.plan(m, v)
            if deltas[v] is None:
                self.info("%s: %g mm/s (between calibration speeds) not "
                          "measured - %s" % (m.name, v, why))
            return deltas[v] is not None
        # a speed that cannot be measured takes no place: the next
        # suggestion is tried (the caps count what is measured)
        try:
            checks = models.interval_checks(rows, m.period)
            out = [(v, deltas[v]) for v in models.gap_speeds(
                checks, speeds, MAX_SPEEDS - len(speeds), fits=fits)]
        except (ArithmeticError, ValueError, TypeError, KeyError) as e:
            # the strokes are done: no gap points rather than an internal
            # error (Klipper shuts down on one)
            self.info("%s: no gap points (the interval check failed: %s)"
                      % (m.label, type(e).__name__))
            return []
        if out:
            self.info("%s: the correction changes fast between calibration "
                      "speeds (%s): measuring %s mm/s as well, about %.0f s "
                      "(GAPS=0 switches this off)" % (
                          m.label, ", ".join(
                              "%g-%g mm/s" % (x["from"], x["to"])
                              for x in sorted(
                                  checks["intervals"],
                                  key=lambda x: -x["stake_um"])[:3]),
                          merge.fmt(v for v, _ in out),
                          len(out) * CAL_SEC_PER_SPEED))
        return out

    def warm_prior(self, m, v, sgn):
        """{h: G or reason} for a point when every measurable harmonic has
        one, else None (full point)."""
        p = getattr(self, "prior", {}).get(m.name, {}).get(
            (float(v), int(sgn)))
        if not p:
            return None
        if any(h not in p for h in self.hs_of(m) if m.measurable(h, v)):
            return None
        return p

    def point_retry(self, m, v, sgn, delta):
        """point_steps() plus one more measurement of rejected harmonics
        that matter, around the corrected state of the ones that passed (a
        large harmonic corrected first makes the others behave more
        linearly).  With WARM=1 and a usable previous response: the
        warm-started point, and the probes only for the harmonics that do
        not converge from it.  A generator like point_steps()."""
        prior = self.warm_prior(m, v, sgn)
        if prior is not None:
            res = yield from self.point_warm(m, v, sgn, delta, prior)
            redo = [h for h, r in res.items()
                    if self.warm_failed(r, h, v, m)]
            if not redo:
                return (yield from self.weak_retry(m, v, sgn, res))
            base = {h: r["c"] for h, r in res.items()
                    if r["ok"] and h not in redo}
            self.info("%s %.0f mm/s %s: %s not converged from the previous "
                      "response, probing" % (
                          m.name, v, "+" if sgn > 0 else "-",
                          ", ".join("H%d" % h for h in redo)))
            res2 = yield from self.point_steps(
                m, v, sgn, delta, base=base,
                d0={h: r["d"] for h, r in res.items()}, targets=redo)
            for h in redo:
                if h in res2:
                    res2[h]["warm_fallback"] = True
                    res[h] = res2[h]
            return (yield from self.weak_retry(m, v, sgn, res))
        res = yield from self.point_steps(m, v, sgn, delta)
        res = yield from self.weak_retry(m, v, sgn, res)
        # a failure of weak_retry's long probe is not retried on the short
        # stroke: it would be judged against the long stroke's baseline
        retry = [h for h, r in res.items()
                 if not r["ok"] and r["why"] in RETRY_WHY
                 and r.get("weak_retry") != "failed"
                 and displacement_um(r["d"], h, v, m.period) >= RETRY_MIN_UM]
        if not retry:
            return res
        base = {h: r["c"] for h, r in res.items() if r["ok"]}
        self.info("%s %.0f mm/s %s: re-measuring %s%s" % (
            m.name, v, "+" if sgn > 0 else "-",
            ", ".join("H%d" % h for h in retry),
            " around %s" % ", ".join("H%d" % h for h in sorted(base))
            if base else ""))
        res2 = yield from self.point_steps(
            m, v, sgn, delta, base=base,
            d0={h: r["d"] for h, r in res.items()}, targets=retry)
        for h in retry:
            r2 = res2.get(h)
            if r2 is not None and r2["ok"]:
                r2["retried"] = True
                res[h] = r2
            else:
                res[h]["why"] += " twice"
        return res

    def weak_retry(self, m, v, sgn, res):
        """Harmonics of WEAK_HARMONICS skipped as "weak probe response"
        (this time or, with WARM=1, last time) whose displacement matters:
        probed once more with WEAK_PROBE_MAG on a WEAK_CRUISE_S cruise,
        around the corrections that passed.  A generator like
        point_steps().  -> res"""
        weak = [h for h, r in res.items()
                if h in WEAK_HARMONICS and not r["ok"]
                and (r["why"] or "").startswith("weak probe response")
                and displacement_um(r["d"], h, v, m.period) >= RETRY_MIN_UM]
        if not weak:
            return res
        length, _ = self.plan(m, v, cruise_s=WEAK_CRUISE_S)
        base = {h: r["c"] for h, r in res.items() if r["ok"]}
        self.info("%s %.0f mm/s %s: %s weak, re-measuring with a %.0f mrad "
                  "probe on a longer cruise" % (
                      m.name, v, "+" if sgn > 0 else "-",
                      ", ".join("H%d" % h for h in weak), WEAK_PROBE_MAG * 1e3))
        # no d0: the long cruise measures the baseline better than the
        # first run did (the corrected harmonics barely change H1)
        res2 = yield from self.point_steps(
            m, v, sgn, None, base=base, targets=weak, probe=WEAK_PROBE_MAG,
            length=length)
        for h in weak:
            r2 = res2.get(h)
            if r2 is not None and r2["ok"]:
                r2["weak_retry"] = True
                res[h] = r2
            elif r2 is not None and str(r2["why"]).startswith(MEASURED_WHY):
                # the long probe fitted a correction and its measured result
                # failed: a failed correction, not a weak signal (the table
                # ramps in from zero there instead of holding across it)
                r2["weak_retry"] = "failed"
                res[h] = r2
            else:
                res[h]["weak_retry"] = "failed"
        return res

    def calibrate_motor(self, m, plan):
        if self.split and len(m.members) > 1:
            from . import split_calibrate
            tables, report, notes, info = split_calibrate.calibrate_group(
                self, m, plan)
            self.split_results[m.name] = {"tables": tables, "notes": notes,
                                          "info": info}
            return tables[m.name], report, notes[m.name]
        self.pc.idle()
        for name in m.members:
            self.pc.store.clear(name)
        hs = self.hs_of(m)
        measured = {(h, d): [] for h in hs for d in (0, 1)}
        report = []
        count = [0, 2 * len(plan)]      # strokes done, in all
        shown = [p[0] for p in plan]    # the panel's speed axis

        def speed(v, delta, gap=False):
            if self.nothing_at(m, v):
                # nothing to lock in on: no strokes (the speed stays in
                # the plan the tables are built from)
                count[0] += 2
                self.p_done = getattr(self, "p_done", 0) + 2
                return
            self.progress(m.name, v, 1, speeds=list(shown))
            both = self.drive(m, v, delta, {
                sgn: self.point_retry(m, v, sgn, delta) for sgn in (1, -1)})
            self.pc.idle()
            self.set_group(m, {})
            for sgn in (1, -1):
                res = both[sgn]
                count[0] += 1
                d = 1 if sgn > 0 else 0
                parts = []
                live = {}
                for h in hs:
                    r = res.get(h)
                    if r is None:
                        continue
                    before = displacement_um(r["d"], h, v, m.period)
                    after = displacement_um(r["resid"], h, v, m.period)
                    tag = ""
                    if r["ok"]:
                        tag = "".join(t for t, on in (
                            ("(retry)", r.get("retried")),
                            ("(long probe)", r.get("weak_retry") is True),
                            ("(ref)", r.get("refined"))) if on)
                    else:
                        tag = "(skip: %s)" % r["why"]
                    parts.append("H%d %.2f->%.2f%s" % (h, before, after, tag))
                    report.append({
                        "stepper": m.name, "speed": v, "dir": sgn, "h": h,
                        "d": [r["d"].real, r["d"].imag],
                        "G": [r["G"].real, r["G"].imag],
                        "c": [r["c"].real, r["c"].imag],
                        "base": [r["base"].real, r["base"].imag],
                        "resid": [r["resid"].real, r["resid"].imag],
                        "noise": r["noise"], "ok": r["ok"],
                        "why": r["why"], "fit_rms": r["fit_rms"],
                        "retried": bool(r.get("retried")),
                        "refined": bool(r.get("refined")),
                        "disp_um": before, "resid_um": after})
                    for k in ("axes3d", "axes", "warm", "warm_fallback",
                              "weak_retry"):
                        if k in r:
                            report[-1][k] = r[k]
                    if r.get("warm") or (r["why"] or "").endswith(
                            "(previous calibration)"):
                        # WARM=1: the response, or the decision not to
                        # probe, is the previous calibration's - the
                        # session that really probed it stays with the
                        # row (None: unknown, the next WARM=1 probes)
                        report[-1]["probed"] = self.prior_origin.get(
                            m.name, {}).get((float(v), sgn), {}).get(h)
                    if gap:
                        report[-1]["gap"] = True
                    live[str(h)] = [round(before, 3), round(after, 3),
                                    bool(r["ok"])]
                    if r["ok"]:
                        weight = models.point_weight(r["G"], r["noise"])
                        measured[(h, d)].append((v, r["c"], weight))
                self.progress_step({"m": "cal", "s": m.name, "v": v,
                                    "d": sgn, "h": live})
                self.info("%s [%d/%d] %.0f mm/s %s: %s um" % (
                    m.name, count[0], count[1], v, "+" if sgn > 0 else "-",
                    ", ".join(parts)))

        for v, delta in plan:
            speed(v, delta)
        # one round only: the gap points are not checked for gaps again
        extra = self.gap_plan(m, plan, report)
        self.gap_points = dict(self.gap_points,
                               **{m.name: [v for v, _ in extra]})
        if extra:
            count[1] += 2 * len(extra)
            self.p_total = getattr(self, "p_total", 0) + 2 * len(extra)
            shown[:] = sorted(shown + [v for v, _ in extra])
            for v, delta in extra:
                speed(v, delta, True)
            plan = sorted(plan + extra)
        if m.name in self.merges:
            return self.merged(m, plan, report)
        vtop = max(v for v, _ in plan)
        tables, notes = models.build(
            self.model, measured, [v for v, _ in plan], vtop,
            models.low_hold(self.pc.steppers[m.name].fingerprint()),
            models.failed_from_report(report, hs),
            models.hold_max(m.period))
        return tables, report, notes

    def run(self):
        self.check_ready()
        plans = self.prepare()
        results, kept = self.measure_motors(plans)
        self.finish(plans, results, kept)

    def prepare(self):
        """Checks, plan and announcement: {stepper: [(speed, delta)]}."""
        pc = self.pc
        # a motor that keeps some of its harmonics' tables (HARMONICS=)
        part = [mb for n in self.leaders
                if len(self.hs_of(n)) < len(self.own_hs(n))
                for mb in self.motors[n].members]
        if part:
            pc.check_profile()
            bad = [n for n in part if n in pc.profile_problems]
            if bad:
                raise self.gcmd.error(
                    "%s: the saved calibration does not match the driver "
                    "setup; recalibrate all harmonics (omit HARMONICS=)"
                    % ", ".join(bad))
            self.check_kept_angle(part)
        plans = {n: self.speeds_for(
            self.motors[n], self.suggested[n] if self.suggested
            else self.given_speeds, CAL_FE) for n in self.leaders}
        plans = self.measurable_plans(plans)
        if self.merge:
            # before WARM=1: a merge refuses what WARM=1 only notes
            self.merges = self.load_merge(plans)
        if self.warm:
            if self.axes3d:
                raise self.gcmd.error("WARM=1 needs AXES=along")
            self.prior = self.load_prior()
        if self.split:
            self.check_split()
        est = sum(len(p) * CAL_SEC_PER_SPEED for p in plans.values())
        self.info("phase correction calibration: %s, harmonics %s, model %s, "
                  "centre %s Z%.1f, about %.0f min" % (
                      ", ".join("%s %s mm/s" % (self.motors[n].label,
                                                ",".join("%g" % v for v, _
                                                         in plans[n]))
                                for n in self.leaders), self.hs_text(),
                      self.model,
                      "per motor group (IDEX)" if self.idex is not None
                      else "%.1f,%.1f" % (self.center[0], self.center[1]),
                      self.z, est / 60.0))
        for n in self.leaders:
            if n in self.merges:
                self.info(merge.describe(
                    self.motors[n].label, self.merges[n]["from"],
                    self.merges[n]["plan"]))
        for n in self.leaders:
            note = high_plan_note(self.motors[n], self.plan_speeds(n, plans),
                                  pc.store.copy(n) if pc.store.has(n)
                                  else None)
            if note:
                self.info("WARNING " + note)
                pc.prompt_lines.append("WARNING " + note)
        for n in self.leaders:
            if len(self.motors[n].members) > 1 and not self.split:
                self.info("%s turn together: calibrated as one group (the "
                          "same correction on every motor)"
                          % self.motors[n].label)
        for note in pc.group_notes:
            self.info("note: " + note)
        for n in self.names:
            tmc = pc.steppers[n].tmc
            semin = tmc.fields.get_field("semin") \
                if has_field(tmc, "semin") else 0
            # TMC2209/2226 in spreadCycle: CoolStep cannot act
            if semin and coolstep_possible(pc.steppers[n]):
                self.info("advice: CoolStep is on for %s (semin=%d): the "
                          "current, and with it the motor error, changes "
                          "with load. Recommended: semin: 0 in "
                          "[autotune_tmc %s] (or remove driver_SEMIN), then "
                          "calibrate again. %s" % (
                              n, semin, n,
                              trouble("advice-coolstep-is-on")))
        return plans

    def check_abort(self):
        """A stop request or a Klipper shutdown ends the calibration
        through the error path (the previous tables come back)."""
        self.check_stop()
        if getattr(self.printer, "is_shutdown", lambda: False)():
            raise self.gcmd.error("Klipper shut down during the "
                                  "calibration - the previous calibration "
                                  "is kept")

    def measure_motors(self, plans):
        """Calibrate motor after motor; a motor's new tables replace its
        old ones as soon as it is done.  On an error, a stop or a shutdown
        every motor gets its previous tables back (rollback) - up to the
        end of the way back (end(): the last waits, on an IDEX the
        carriages), which can fail or take a stop as well.  The result is
        final only in finish(), after its last wait.
        -> ({stepper: results}, [steppers kept])"""
        pc = self.pc
        self.saved = pc.store.snapshot()
        self.flags = (pc.enabled, pc.forced)
        self.rolled = False
        self.refused = {}
        saved = self.saved
        results = {}
        self.progress_start("calibration",
                            sum(2 * len(p) for p in plans.values()))
        kept = []
        ok = False
        try:
            self.begin()
            for name in self.leaders:
                m = self.motors[name]
                # before the next motor moves (on an IDEX enter() moves
                # the carriages): a stop in the previous motor's last
                # point, e.g. a gap point
                self.check_abort()
                self.enter(m)
                pc.idle()
                pc.calibrating = name
                pc.calibrating_members = set(m.members)
                tables, report, notes = self.calibrate_motor(m, plans[name])
                results[name] = {"tables": tables, "report": report,
                                 "notes": notes}
                pc.idle()
                pc.calibrating = None
                pc.calibrating_members = set()
                if self.nothing_usable(name, tables):
                    # nothing usable measured: keep the previous calibration
                    kept.append(name)
                    pc.store.restore({n: saved[n] for n in m.members})
                    continue
                try:
                    self.install(m, tables, saved)
                except Exception as e:
                    if not getattr(e, "table_limits", False):
                        raise
                    # outside the limits (e.g. speeds too close together):
                    # this motor keeps its old tables, the others and the
                    # report of this one are not lost with it
                    self.refused[name] = str(e)
                    kept.append(name)
                    pc.store.restore({n: saved[n] for n in m.members})
                    self.info(self._warn(
                        "%s: the new tables were refused (%s) - the previous "
                        "calibration is kept" % (m.label, e)))
            self.check_abort()      # a stop in the last point: keep the old
            ok = True
        finally:
            pc.calibrating = None
            pc.calibrating_members = set()
            if not ok:
                self.cleanup([self.rollback, self.end], False)
        # the way back belongs to the calibration: until it is done
        # without an error or a stop, the new tables are not final
        try:
            self.cleanup([pc.idle, self.end, pc.idle], True)
            self.check_abort()
        except Exception:
            self.rollback()
            raise
        return results, kept

    def rollback(self):
        """The tables and the correction state from before the run, once
        (from measure_motors' first move to finish()'s last wait every
        failure ends here).  Each step is attempted whatever the one
        before it did: a wait that fails (the reason for the rollback may
        be just that) must not leave the new tables in place."""
        if self.rolled or self.saved is None:
            return
        self.rolled = True
        pc = self.pc

        def restore():
            try:
                pc.store.restore(self.saved)
            except Exception:
                pc.fatal("could not restore the tables after the "
                         "calibration - restart Klipper")
                raise
            pc.enabled, pc.forced = self.flags
            pc.check_profile()
        self.cleanup([pc.idle, restore, pc.idle], False)

    def check_kept_angle(self, names):
        """HARMONICS=: the harmonics not calibrated now keep their tables
        and get the angle offset of this run as theirs.  Tables of the
        frames "leader" and "joint" fit only the offset they were made at,
        also where the change is small enough to keep the correction on (a
        note, groups.offset_verdict)."""
        pc = self.pc
        for n in names:
            g = (pc.store.provenance[n] or {}).get("group") or {}
            if g.get("frame") not in ("leader", "joint") \
                    or n == g.get("leader"):
                continue
            then = g.get("offset")
            now = pc.group_offset(g["leader"], n, g.get("rel", 1))
            if now is None or not isinstance(then, (int, float)):
                continue
            ch = groups.offset_change(now, then)
            if ch > groups.OFFSET_TOL:
                raise self.gcmd.error(
                    "%s: the angle offset to %s changed by %.3f rad since "
                    "the calibration; the tables HARMONICS= would keep do "
                    "not fit it - recalibrate all harmonics (omit "
                    "HARMONICS=)" % (n, g["leader"], ch))

    def check_split(self):
        """SPLIT=1: refuse what the split calibration does not support."""
        from . import split_calibrate
        if self.axes3d or self.warm:
            raise self.gcmd.error("SPLIT=1 needs AXES=along and no WARM=1")
        grouped = [n for n in self.leaders
                   if len(self.motors[n].members) > 1]
        if any(len(self.hs_of(n)) < len(self.own_hs(n)) for n in grouped):
            # the group's frame covers all its tables: the harmonics kept
            # from before would lose their angle check.  All of the
            # group's own list (harmonics_<leader>) is what it takes
            raise self.gcmd.error("SPLIT=1 calibrates all harmonics (omit "
                                  "HARMONICS=)")
        frames = self.pc.group_frames()
        if not grouped:
            raise self.gcmd.error("SPLIT=1: no motor group to split (it "
                                  "is for motors that turn together)")
        for n in grouped:
            why = split_calibrate.check(self, self.motors[n], frames)
            if why:
                raise self.gcmd.error(why)

    def nothing_usable(self, name, tables):
        """Keep the previous calibration: no usable point, or (SPLIT=1) a
        member without any - a group is corrected as a whole or not at
        all."""
        split = self.split_results.get(name)
        if name in self.merges and not self.merges[name].get("usable"):
            # MERGE=1 without a new accepted point: the merged tables would
            # only lose what was measured again
            return True
        if split is None:
            return not any(tables.values())
        return not all(any(t.values()) for t in split["tables"].values())

    def publish(self, plans, results, kept, checks, ids):
        """Write the calibration report -> its path (or "NOT WRITTEN").
        It comes before the profile, which names it as the source of the
        tables (REFIT, WARM=1 and MERGE=1 read it).  When it cannot be
        written (disk full, a read-only results directory): MERGE=1 fails,
        the previous tables come back - merged tables are nothing without
        the rows they were built from.  A plain calibration keeps and
        saves its tables without a source, with a warning (as before
        9. 12. 2026, when the profile then named a report that did not
        exist): the measurement is worth more than its report."""
        pc = self.pc
        before = self.saved or {}
        try:
            return self.write_json("calibration", {
                # all that were calibrated; per motor: its entry's
                # "harmonics" (harmonics_<stepper>)
                "session": self.session, "harmonics": sorted(set(
                    h for n in results for h in self.hs_of(n))) or self.hs,
                "tables_id": ids,
                "runs": self.run_log,
                "axes": "auto" if getattr(self, "axes_auto", False) else (
                    "3d" if self.axes3d else "along"),
                "warm": sorted(self.prior) if self.prior else None,
                "model": self.model,
                "center": list(self.center), "accel": self.accel,
                "groups": {n: self.motors[n].members for n in self.leaders
                           if len(self.motors[n].members) > 1},
                "steppers": {n: self.stepper_report(
                    n, r, plans, n in kept, checks[n],
                    ((before.get(n) or (None, None))[1] or {}).get("source"))
                    for n, r in results.items()}})
        except self.printer.command_error as e:
            if self.merges:
                raise self.gcmd.error(
                    "calibration report not written (%s): the previous "
                    "calibration is kept. Free the disk / fix the results "
                    "directory and merge again" % e)
            for n in results:
                if n in kept:
                    continue
                for mb in self.motors[n].members:
                    prov = pc.store.provenance.get(mb)
                    if prov:
                        pc.store.provenance[mb] = dict(prov, source=None)
            # said by finish(), after the profile: whether they are
            # saved is known only then
            self.no_report = str(e)
            return "NOT WRITTEN (%s)" % e

    def stepper_report(self, n, r, plans, kept, checks, source_before):
        """One motor's entry of the report.  A motor that kept its
        previous calibration (no usable point; MERGE=1: no new one): what
        was measured goes under "rejected_*", and "report" / "speeds" /
        "tables" stay empty.  A reader that does not know "kept" (a
        plugin from before 9. 12. 2026, same report format) then finds no
        accepted point and refuses to REFIT it, instead of installing the
        discarded attempt."""
        pc, m = self.pc, self.motors[n]
        key = "%d-%s"
        tabs = {key % (h, "pos" if d else "neg"): t
                for (h, d), t in r["tables"].items()}
        notes = {key % (h, "pos" if d else "neg"): t
                 for (h, d), t in r["notes"].items()}
        st = {
            "members": m.members,
            # the harmonics calibrated on this motor (group) in this run
            "harmonics": self.hs_of(m),
            # ... and the motor's whole list then (harmonics_<stepper>;
            # with HARMONICS= more than was calibrated): the panel offers
            # a merge only while it is still the motor's list
            "motor_harmonics": self.own_hs(m),
            "member_frames": {
                mb: dict(m.group_entry(mb), **(
                    {"frame": "split"}
                    if n in self.split_results else {}))
                for mb in m.members[1:]},
            "speeds": self.plan_speeds(n, plans),
            "merged": self.merge_report(n, plans),
            "sources": self.sources_report(n, r["report"]),
            "gap_points": self.gap_points.get(n, []),
            "kept": kept,
            "effective_source": source_before if kept else self.session,
            "period_mm": m.period,
            "accel_chip": m.chip_name,
            "where": m.where(),
            "accel": m.accel,
            "fingerprint": pc.steppers[n].fingerprint(),
            "fingerprints": {mb: pc.steppers[mb].fingerprint()
                             for mb in m.members},
            "report": r["report"], "tables": tabs, "notes": notes,
            "interval_checks": checks,
            "split": self.split_report(n)}
        if kept:
            for k in ("report", "speeds", "tables", "notes",
                      "interval_checks"):
                st["rejected_" + k] = st[k]
            st.update(report=[], speeds=[], tables={}, notes={},
                      interval_checks={"intervals": [], "dips": [],
                                       "suggested": []})
        return st

    def sources_report(self, n, rows):
        """The report's "sources" entry of a merged motor (None without
        MERGE=1): per session that measured some of its rows, the
        accelerometer, its placement, the driver setups and the group
        frames (merge.setup_of).  The entry's own are this run's."""
        mg = self.merges.get(n)
        out = None
        if mg is not None:
            m = self.motors[n]
            out = merge.sources(mg["st"], mg["from"], self.session, {
                "accel_chip": m.chip_name, "where": m.where(),
                "accel": m.accel,
                "fingerprints": {mb: self.pc.steppers[mb].fingerprint()
                                 for mb in m.members},
                "member_frames": {mb: m.group_entry(mb)
                                  for mb in m.members[1:]}}, rows, n)
        # WARM=1 (with or without MERGE=1): the setup of every session a
        # row's start came from ("probed"), for the next WARM=1
        for s in sorted(set(x["probed"] for x in rows if x.get("probed"))):
            setup = self.prior_setups.get(n, {}).get(s)
            if setup is not None and s != self.session:
                out = dict(out or {})
                out.setdefault(s, setup)
        return out

    def merge_report(self, n, plans):
        """The report's "merged" entry of a motor (None without MERGE=1):
        the report merged into and the speeds measured in this run; the
        rows say which ones were carried over ("carried")."""
        mg = self.merges.get(n)
        if mg is None:
            return None
        return {"from": mg["file"], "speeds": [v for v, _ in plans[n]],
                "replaced": [o for o, _ in mg["plan"]["replaced"]]}

    def split_report(self, n):
        """The report's "split" entry of a group (None without SPLIT=1)."""
        r = self.split_results.get(n)
        if r is None:
            return None
        return dict(r["info"], tables={
            mb: {"%d-%s" % (h, "pos" if d else "neg"): t
                 for (h, d), t in tabs.items()}
            for mb, tabs in r["tables"].items()})

    def install(self, m, tables, saved):
        """The group's new tables on every member.  Harmonics of the
        motor's own list that were not calibrated now (HARMONICS=) keep
        each member's tables; harmonics outside its list (harmonics_
        <stepper>) get none - an old table there is gone, not kept."""
        pc = self.pc
        when = time.strftime("%Y-%m-%d %H:%M:%S")
        hs, own = self.hs_of(m), self.own_hs(m)
        new = {d: {h: tables.get((h, d), []) for h in hs}
               for d in (0, 1)}
        split = self.split_results.get(m.name)
        for name in m.members:
            if split:
                mine = {d: {h: split["tables"][name].get((h, d), [])
                            for h in hs} for d in (0, 1)}
            else:
                mine = m.member_tables(name, new)
            old = saved[name][0]
            prov = {"fingerprint": pc.steppers[name].fingerprint(),
                    "calibrated": when, "model": self.model,
                    "source": self.session}
            group = m.group_entry(name)
            if group and split:
                # each motor its own table: independent of the angle
                # between them (offset: the one at the calibration, for
                # information)
                # ("rel": that offset is member - leader, or member +
                # leader for a pair turning in opposite senses)
                group.update(frame="split")
            if group:
                prov["group"] = group
            pc.store.replace(name, {d: {h: (
                mine[d][h] if h in hs else old[d][h])
                for h in own} for d in (0, 1)}, prov)

    def finish(self, plans, results, kept):
        """Enable and save the profile, write the report, summarise.  The
        correction is switched on when new tables were accepted; when every
        motor kept its previous calibration it stays as it was (off after a
        DISABLE)."""
        pc = self.pc
        accepted = [n for n in results if n not in kept]
        # Everything up to the last wait can fail or take a stop: until
        # then the previous tables and flags come back (rollback).  After
        # it nothing yields any more: the report is written, then the
        # profile that names it.
        try:
            # where interpolation between the calibration speeds is a guess
            try:
                checks = {n: models.interval_checks(r["report"],
                                                    self.motors[n].period)
                          for n, r in results.items()}
                for n in checks:
                    # the speeds the note names; SPEEDS=suggested and the
                    # panel's button take them from here (one rule, on the
                    # host): no more than the table still has places for
                    plan = self.plan_speeds(n, plans)
                    checks[n]["suggested"] = sorted(models.interval_mids(
                        checks[n], models.GAP_MAX, plan)[
                            :max(0, MAX_SPEEDS - len(plan))])
            except (ArithmeticError, ValueError, TypeError, KeyError) as e:
                # a command error (the previous tables come back), never
                # an internal one
                raise self.gcmd.error(
                    "the interval check of the calibration failed (%s: %s)"
                    " - the previous calibration is kept" % (
                        type(e).__name__, e))
            # a motor that kept its previous calibration: this report is
            # not the source of any tables (no tables_id, "kept")
            ids = dict(pc.tables_ids())
            for n in kept:
                for mb in self.motors[n].members:
                    ids[mb] = None
            pc.idle()
            pc.forced = False
            pc.check_profile()
            if accepted:
                pc.enabled = pc.store.has()
            pc.idle()
            self.check_abort()
            rep = self.publish(plans, results, kept, checks, ids)
        except Exception:
            self.rollback()
            raise
        self.rolled = True      # final: nothing to roll back any more
        saved, path = self.save_result()
        no_report = None
        if getattr(self, "no_report", None):
            no_report = self._warn(
                "WARNING calibration report NOT WRITTEN (%s). The new "
                "tables are in use%s, but without their report: WARM=1, "
                "MERGE=1 and PHASE_CORRECTION_REFIT cannot work from this "
                "calibration (fix the results directory and calibrate "
                "again for those)" % (
                    self.no_report, " and saved in the profile" if saved
                    else "; the profile was not saved either (above)"))
        lines = ["phase correction calibration %s; profile %s, report %s "
                 "(+ .png)" % (("saved" if saved else "done") + (
                     ", correction enabled" if pc.enabled
                     else ", correction off"), path, rep)]
        for n, r in results.items():
            # MERGE=1: the summary is of the points measured in this run
            rows = [x for x in r["report"] if not x.get("carried")]
            ok_pts = [x for x in rows if x["ok"]]
            label = self.motors[n].label
            if n in kept:
                why = "no usable point"
                if n in getattr(self, "refused", {}):
                    why = "new tables refused (%s)" % self.refused[n]
                lines.append("%s: %s - previous calibration kept" % (
                    label, why))
                pc.prompt_lines.append("%s: %s, previous calibration kept"
                                       % (label, why.split(" (")[0]))
            elif ok_pts:
                k = metrics.calibration_summary(rows)
                pc.prompt_lines.append(
                    "%s: motor vibration %+.0f%% estimated during the run "
                    "(%d/%d points)" % (label, 100.0 * k["change"], k["ok"],
                                        k["n"]))
                lines.append("%s: %d/%d points corrected (%d refined)\n"
                             "  in-run estimate %+.0f%% (%g-%g mm/s, %.2f -> "
                             "%.2f um, skipped points unchanged), weakest "
                             "%g mm/s %+.0f%%" % (
                                 label, k["ok"], k["n"], k["refined"],
                                 100.0 * k["change"], k["lo"], k["hi"],
                                 k["off_um"], k["on_um"],
                                 k["worst"]["speed"],
                                 100.0 * k["worst"]["change"]))
            if n in self.merges and n not in kept:
                carried = sorted(set(x["speed"] for x in r["report"]
                                     if x.get("carried")))
                note = ("%s: merged into calibration %s: %d speed(s) "
                        "measured now, %d carried over (%s mm/s). The "
                        "carried-over points were measured at another time: "
                        "run PHASE_CORRECTION_VERIFY to check that they "
                        "still fit together" % (
                            label, self.merges[n]["from"], len(plans[n])
                            + len(self.gap_points.get(n, [])), len(carried),
                            merge.fmt(carried) or "none"))
                lines.append(note)
                pc.prompt_lines.append(note)
            if self.gap_points.get(n):
                lines.append(
                    "%s: %s mm/s measured as well, between calibration "
                    "speeds where the correction changes fast" % (
                        label, merge.fmt(self.gap_points[n])))
            note = models.interval_note(label, checks[n])
            if note:
                if not self.split:
                    note += (" (SPEEDS=<those> MERGE=1 measures only them "
                             "and merges them into this calibration)")
                lines.append(self._warn(note))
            if self.model != "table":
                lines += ["  %s %s: %s" % (n, "H%d%s" % (
                    h, "+" if d else "-"), t)
                    for (h, d), t in sorted(r["notes"].items())
                    if t.startswith("static")]
        if pc.profile_problems:
            lines.append("correction stays off for %s (profile mismatch)"
                         % pc.problem_text())
        for note in (self.current_note(), self.mode_note(),
                     self.driver_note(),
                     self.axes_note()):
            if note:
                lines.append(note)
        if no_report:
            lines.append(no_report)
        lines.append("PHASE_CORRECTION_VERIFY measures the real effect "
                     "(on vs off).")
        self.info("\n".join(lines))
