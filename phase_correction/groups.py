# Motor groups: steppers that always turn together (AWD pairs, a second
# motor on the same axis).  The accelerometer sees the sum of their errors,
# so a group is calibrated and verified as one unit: the probe corrections
# go to every member at once and every member gets the group's table.
#
# Frames.  The C helper shifts the stepper's commanded position by
#   mag * sin(h * angle + phase), angle = the stepper's own electrical angle,
# and picks the table by the commanded direction.  Members of one group get
# the same commanded position, so their angles are related:
#   same dir_sign:      angle_m = angle_l + offset       (offset = delta)
#   opposite dir_sign:  angle_m = offset - angle_l       (offset = kappa)
# "own" frame (same dir_sign): every member applies the table to its own
#   angle.  For alike motors that cancels each motor's error at its source,
#   whatever the offset is or later becomes.
#   That holds for the part of the error both motors share; where the
#   motors differ the pair's sum depends on the offset, so the shared table
#   fits less when the offset moves (#35: an endstop per motor, every
#   homing).  A change is reported as a note (own_offset_verdict).
# "leader" frame: the member applies exactly the leader's shift; its table
#   is the leader's rewritten into its own angle (needed with opposite
#   dir_sign, where the own frame does not respond linearly).  Valid only
#   while the offset stays as calibrated.
# "split" frame (SPLIT=1, split.py): every member has its own table that
#   cancels its own error, measured at two offsets: independent of the
#   offset.  Also for opposite dir_sign (rel -1: the offset is kappa).
#
# No klippy or numpy imports: unit-tested offline.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import cmath
import math
import re

from .links import trouble

LINK = trouble("motor-group-angle-offset-changed")

ROW_TOL = 1e-6          # identical kinematic rows (mm per mm)
# a leader-frame member's table is wrong by h * (offset change); 4 of 1024
# microsteps (0.025 rad) cost at most 0.2 rad at H8
OFFSET_TOL = 2.0 * math.pi * 4.0 / 1024.0
# Above OFFSET_TOL the change is weighed against the tables: the part of
# the group's correction it moves (offset_effect).  Up to EFFECT_TOL the
# correction stays on with a warning, above it the group is switched off.
# Measured on a 4-motor hybrid CoreXY (#7): a change moving 11-12 % of the
# Y pair's correction took its verified -77 % to -76 % (mid speeds -88 % to
# -80 %).
EFFECT_TOL = 0.20


class GroupError(ValueError):
    pass


def rail_of(name):
    """stepper_x1 -> stepper_x: Klipper names the extra motors of one rail
    after the rail with a number appended."""
    return re.sub(r"\d+$", "", name)


def kin_rows(steppers, center):
    """{name: (dx, dy, dz)} motor mm per toolhead mm of every stepper that
    moves the toolhead (finite differences of its own position function,
    as measure.motor_vector).  Steppers without a trapq (an inactive dual
    carriage) or that do not move with X/Y/Z are left out."""
    rows = {}
    for s in steppers:
        if s.get_trapq() is None:
            continue
        p0 = s.calc_position_from_coord(list(center))
        row = []
        for i in range(3):
            at = list(center)
            at[i] += 1.0
            row.append(s.calc_position_from_coord(at) - p0)
        if max(abs(x) for x in row) > 1e-12:
            rows[s.get_name()] = tuple(row)
    return rows


def same_row(a, b, tol=ROW_TOL):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def detect(rows, order=None):
    """Automatic groups: steppers of one rail (stepper_y, stepper_y1, ...)
    with identical kinematic rows.  The rail rule keeps an IDEX copy mode
    (stepper_x and dual_carriage share a row) apart.  -> [[names]] with
    two or more members, in 'order' (default: sorted names)."""
    names = [n for n in (order or sorted(rows)) if n in rows]
    groups, seen = [], set()
    for i, a in enumerate(names):
        if a in seen:
            continue
        g = [a] + [b for b in names[i + 1:] if b not in seen
                   and rail_of(b) == rail_of(a) and same_row(rows[a], rows[b])]
        if len(g) > 1:
            groups.append(g)
            seen.update(g)
    return groups


def parse(value):
    """[phase_correction] groups: 'auto' (default), 'none', or explicit
    'stepper_x+stepper_x1, stepper_y+stepper_y1'.  -> 'auto', 'none' or
    [[names]]."""
    v = (value or "auto").strip()
    if v.lower() in ("auto", "none"):
        return v.lower()
    out, seen = [], set()
    for part in v.split(","):
        if not part.strip():
            continue
        members = [m.strip() for m in part.split("+") if m.strip()]
        if len(members) < 2:
            raise GroupError("groups: '%s' needs two or more steppers joined "
                             "with + (or auto / none)" % part.strip())
        for m in members:
            if m in seen:
                raise GroupError("groups: %s is in more than one group" % m)
            seen.add(m)
        out.append(members)
    if not out:
        raise GroupError("groups: empty (use auto or none)")
    return out


def resolve(names, setting, rows):
    """Groups among the configured steppers 'names' (leader = the first in
    'names' order) and the partners that turn with them but are not
    configured.  -> ([[configured members]] for every name, singletons
    included; {leader: [unconfigured partners]})."""
    if setting == "none":
        found = []
    elif setting == "auto":
        found = detect(rows, list(names) + sorted(set(rows) - set(names)))
    else:
        found = setting
        for g in found:
            for m in g:
                if m not in rows:
                    raise GroupError("groups: %s is not a motor that moves "
                                     "the toolhead" % m)
            for m in g[1:]:
                if not same_row(rows[g[0]], rows[m]):
                    raise GroupError("groups: %s and %s do not turn together "
                                     "(different kinematics)" % (g[0], m))
    out, partners, done = [], {}, set()
    for n in names:
        if n in done:
            continue
        g = next((g for g in found if n in g), [n])
        members = [m for m in names if m in g]
        out.append(members)
        done.update(members)
        rest = [m for m in g if m not in names]
        if rest:
            partners[members[0]] = rest
    return out, partners


# frames ----------------------------------------------------------------------
def frame_of(leader_sign, member_sign):
    return "own" if leader_sign == member_sign else "leader"


def offset_of(angle_leader, angle_member, rel):
    """delta (rel +1) or kappa (rel -1), wrapped to [0, 2pi)."""
    x = angle_member - angle_leader if rel > 0 else angle_member + angle_leader
    return x % (2.0 * math.pi)


def offset_change(a, b):
    """Smallest angle between two offsets (rad)."""
    d = (a - b) % (2.0 * math.pi)
    return min(d, 2.0 * math.pi - d)


def offset_effect(lead, member, rel, offset, change):
    """Fraction of a group's correction that an offset change moves.

    lead, member: the tables {d: {h: [(speed, mag, phase)]}} the leader and
    the member apply (each in its own angle); rel, offset: the member's
    relation and the offset at the calibration; change: rad.  The member's
    part turns by h * change in the leader's angle, which moves
    2 mag sin(h change / 2) of it whatever the frame.  -> rms of that over
    directions, harmonics and the member's speeds (a point the leader lacks
    counts with no leader part: a harmonic only the member corrects moves
    whole), divided by the rms of the pair's correction (leader + member,
    in the leader's angle); None without a correction."""
    num = den = 0.0
    for d, t in member.items():
        for h, pts in t.items():
            at = {round(v, 6): (m, p) for v, m, p in lead.get(d, {}).get(h, [])}
            for v, m, p in pts:
                # the leader without this point: no part of its own
                lp = at.get(round(v, 6), (0.0, 0.0))
                # the member's term as sin(h * angle_leader + phase')
                pm = p + h * offset if rel > 0 else math.pi - h * offset - p
                c = cmath.rect(lp[0], lp[1]) + cmath.rect(m, pm)
                den += abs(c) ** 2
                num += (2.0 * m * math.sin(h * change / 2.0)) ** 2
    if den <= 0.0:
        return None
    return math.sqrt(num / den)


def offset_verdict(leader, lead, member, rel, then, now):
    """A leader-frame or joint member whose angle offset to its leader is
    'now' instead of 'then' (rad) -> (None | "note" | "problem", text).

    "note": the correction stays on (a small change, see EFFECT_TOL);
    "problem": the group is switched off.  The usual cause on printers
    without motor sync is a driver that started again (a power cycle resets
    its microstep counter) or a motor that moved alone."""
    ch = offset_change(now, then)
    if ch <= OFFSET_TOL:
        return None, ""
    eff = offset_effect(lead, member, rel, then, ch)
    what = ("angle offset to %s changed by %.3f rad since the calibration "
            "(a driver restarted, e.g. after a power cycle, or a motor moved "
            "alone)" % (leader, ch))
    if eff is not None and eff <= EFFECT_TOL:
        return "note", ("%s; it moves about %.0f %% of the group's "
                        "correction, so the correction stays on. No action "
                        "needed; to clear this note, recalibrate in this "
                        "state or run PHASE_CORRECTION_SAVE ADOPT=1. %s"
                        % (what, 100.0 * eff, LINK))
    return "problem", ("%s%s - recalibrate (or accept it with "
                       "PHASE_CORRECTION_SAVE ADOPT=1). %s" % (
                           what, "" if eff is None else
                           "; it moves about %.0f %% of the group's "
                           "correction" % (100.0 * eff), LINK))


def own_offset_verdict(leader, then, now):
    """An own-frame member (one table for the whole group) whose angle
    offset to its leader is 'now' instead of 'then' -> (None | "note",
    text).  How much that costs depends on how much the motors differ,
    which this calibration did not measure: a note, the correction stays
    on."""
    ch = offset_change(now, then)
    if ch <= OFFSET_TOL:
        return None, ""
    return "note", (
        "angle offset to %s changed by %.3f rad since the calibration; "
        "the group shares one table, which fits a new angle only as far as "
        "both motors have the same error - if PHASE_CORRECTION_VERIFY "
        "shows less effect, calibrate with SPLIT=1 (a table per motor)"
        % (leader, ch))


def member_phase(phase, h, frame, rel, offset):
    """A table phase of the leader as the member applies it."""
    if frame == "own":
        return phase
    if rel > 0:
        return phase - h * offset
    return math.pi - phase - h * offset


def member_const(c, h, frame, rel, offset):
    """A constant correction (complex rad) of the leader for the member."""
    if frame == "own" or c == 0:
        return c
    return cmath.rect(abs(c), member_phase(cmath.phase(c), h, frame, rel,
                                           offset))


def member_tables(tables, frame, rel, offset):
    """Leader tables {d: {h: [(speed, mag, phase)]}} for the member.

    phase_sk.c interpolates the phase linearly between speeds, so the
    member's phases must stay continuous like the leader's: only the first
    point is wrapped to [-pi, pi), the others keep their distance to the
    previous point (wrapping each point alone made the member's correction
    turn the long way round - up to the opposite sign - between two
    speeds whose phases straddle +-pi)."""
    if frame == "own":
        return {d: {h: list(pts) for h, pts in t.items()}
                for d, t in tables.items()}
    return {d: {h: _continuous([(v, m, member_phase(p, h, frame, rel, offset))
                                for v, m, p in pts])
                for h, pts in t.items()}
            for d, t in tables.items()}


def _continuous(pts):
    out, prev = [], None
    for v, m, p in pts:
        if prev is None:
            p = _wrap(p)
        else:
            p += 2.0 * math.pi * round((prev - p) / (2.0 * math.pi))
        out.append((v, m, p))
        prev = p
    return out


def _wrap(p):
    return (p + math.pi) % (2.0 * math.pi) - math.pi


def label(members):
    return " + ".join(members)
