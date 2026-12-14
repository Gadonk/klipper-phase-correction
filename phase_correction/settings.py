# Measurement settings changed from the web panel (or
# PHASE_CORRECTION_SETTINGS), kept in <results_dir>/settings.json
#
# Precedence: a command parameter > this file > printer.cfg > the default.
# Only the measurement settings can be changed here; everything that changes
# the correction itself (steppers, harmonics, fade, ...) stays in printer.cfg.
# No numpy here (loaded at every start).
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import json
import math
import os

FILE = "settings.json"
MAX_POINTS = 31         # = speeds.MAX_SPEEDS (no import: keep this light)
MODELS = ("table", "static")
VIBRATION_TOOLS = ("auto", "shaketune", "wobblescope")
PLOT_THEMES = ("light", "dark")     # = plots.THEMES (no import)


class SettingsError(ValueError):
    pass


def _speeds(v):
    if isinstance(v, str):
        v = [x for x in v.replace(" ", ",").split(",") if x.strip()]
    try:
        vals = sorted(set(_float(x) for x in v))
    except (TypeError, ValueError):
        raise SettingsError("speeds must be numbers (mm/s)")
    if not vals:
        raise SettingsError("at least one speed is needed")
    if len(vals) > MAX_POINTS:
        raise SettingsError("at most %d speeds" % MAX_POINTS)
    if vals[0] < 1.0 or vals[-1] > 1000.0:
        raise SettingsError("speeds must be within 1..1000 mm/s")
    return [round(x, 2) for x in vals]


def _float(v):
    """float() for a setting: no bool, no NaN / infinity (they pass every
    range comparison)."""
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise TypeError("not a number")
    x = float(v)
    if not math.isfinite(x):
        raise ValueError("not finite")
    return x


def _num(lo=None, above=None, hi=None, integer=False):
    def check(v):
        try:
            f = _float(v)
            x = int(f) if integer else f
        except (TypeError, ValueError):
            raise SettingsError("must be a number")
        if integer and f != x:
            raise SettingsError("must be a whole number")
        if lo is not None and x < lo:
            raise SettingsError("must be at least %g" % lo)
        if above is not None and x <= above:
            raise SettingsError("must be above %g" % above)
        if hi is not None and x > hi:
            raise SettingsError("must be at most %g" % hi)
        return x
    return check


def _center(v):
    if isinstance(v, str):
        v = [x for x in v.split(",") if x.strip()]
    try:
        x, y = (_float(a) for a in v)
    except (TypeError, ValueError):
        raise SettingsError("centre needs X,Y")
    return [x, y]


def _chip_map(v):
    """{stepper: chip}; also "stepper_x=adxl345, stepper_y=adxl345 bed".
    An empty / "auto" chip removes the motor's entry."""
    if isinstance(v, str):
        pairs = {}
        for part in v.split(","):
            if not part.strip():
                continue
            if "=" not in part:
                raise SettingsError("stepper=chip expected")
            k, c = part.split("=", 1)
            pairs[k.strip()] = c
        v = pairs
    if not isinstance(v, dict):
        raise SettingsError("{stepper: accelerometer} expected")
    out = {}
    for k, c in v.items():
        k = str(k).strip()
        # generic_cartesian names have a space ("stepper a0"); "=" and ","
        # would break the "name=chip, ..." form
        if not k or len(k) > 64 or any(c in k for c in "=,\"\n\r\t"):
            raise SettingsError("bad stepper name %r" % k)
        if c is None or str(c).strip().lower() in ("", "auto", "none"):
            continue
        out[k] = _chip(c)
    return dict(sorted(out.items()))


def _bool(v):
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    raise SettingsError("must be true or false")


def _choice(options):
    def check(v):
        if not isinstance(v, str) or v not in options:
            raise SettingsError("must be one of %s" % ", ".join(options))
        return v
    return check


def _chip(v):
    if not isinstance(v, str):
        raise SettingsError("accelerometer name expected")
    s = " ".join(v.split())
    if not s or len(s) > 64:
        raise SettingsError("accelerometer name expected")
    return s


# option (as in printer.cfg) -> (validator, may be null = automatic)
SCHEMA = {
    "calibration_speeds": (_speeds, True),
    "verify_speeds": (_speeds, True),
    "calibration_max_speed": (_num(above=10.0, hi=2000.0), False),
    "calibration_accel": (_num(above=0.0, hi=100000.0), False),
    "calibration_travel_speed": (_num(above=0.0, hi=2000.0), False),
    "calibration_center": (_center, True),
    "calibration_z_height": (_num(lo=0.0, hi=2000.0), True),
    "calibration_margin": (_num(lo=0.0, hi=500.0), False),
    "calibration_model": (_choice(MODELS), False),
    "accel_chip": (_chip, True),
    "motor_accel_chips": (_chip_map, False),
    "keep_raw": (_bool, False),
    "startup_notes": (_bool, False),
    "live_speed": (_num(above=0.0, hi=1000.0), False),
    "live_strokes": (_num(lo=2, hi=400, integer=True), False),
    "vibration_test": (_choice(VIBRATION_TOOLS), False),
    "plot_theme": (_choice(PLOT_THEMES), False),
}


def pick_vibration_tool(tool, tools):
    """The tool a vibration test uses.  tools: {"shaketune"|"wobblescope":
    {"ok": bool, ...}}.  auto: Wobblescope when its daemon answers (it is
    installed on purpose, usually after Shake&Tune), else Shake&Tune;
    None when neither works.  A named tool is used as it is (its command
    then says why it cannot run)."""
    if tool != "auto":
        return tool
    for t in ("wobblescope", "shaketune"):
        if (tools.get(t) or {}).get("ok"):
            return t
    return None


def validate(key, value):
    """-> the normalised value; null means "automatic" where allowed."""
    if not isinstance(key, str) or key not in SCHEMA:
        raise SettingsError("unknown setting %.64r" % (key,))
    check, nullable = SCHEMA[key]
    if value is None or (isinstance(value, str) and
                         value.strip().lower() in ("auto", "none", "")):
        if not nullable:
            raise SettingsError("%s: a value is needed" % key)
        return None
    try:
        return check(value)
    except SettingsError as e:
        raise SettingsError("%s: %s" % (key, e))
    except Exception:
        # whatever a request may contain: a bad value, never a crash
        raise SettingsError("%s: invalid value" % key)


def merge(base, overrides):
    """Effective values: base (printer.cfg / defaults) with the panel's
    overrides, and the source of each ("panel", "printer.cfg" or
    "default").  base: {key: (value, from_config)}."""
    values, sources = {}, {}
    for key, (value, from_cfg) in base.items():
        if key in overrides:
            values[key], sources[key] = overrides[key], "panel"
        else:
            values[key] = value
            sources[key] = "printer.cfg" if from_cfg else "default"
    return values, sources


def load(path):
    """-> (overrides, problem or None).  Invalid entries are dropped (and
    reported), never fatal: a broken file must not stop Klipper."""
    try:
        with open(path) as f:
            raw = json.load(f)
    except FileNotFoundError:
        return {}, None
    except (OSError, ValueError) as e:
        return {}, "%s not read (%s)" % (path, e)
    if not isinstance(raw, dict) or not isinstance(raw.get("settings"),
                                                   dict):
        return {}, "%s: no settings object" % path
    out, bad = {}, []
    for key, value in raw["settings"].items():
        try:
            out[key] = validate(key, value)
        except SettingsError as e:
            bad.append(str(e))
    return out, ("%s: ignored %s" % (path, "; ".join(bad))) if bad else None


def save(path, overrides):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"version": 1, "settings": overrides}, f, indent=1,
                  sort_keys=True, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def cfg_line(key, value):
    """The printer.cfg line for a value (for copying it there)."""
    if value is None:
        return "#%s:" % key
    if isinstance(value, bool):
        return "%s: %s" % (key, "True" if value else "False")
    if isinstance(value, dict):
        # one printer.cfg line per motor
        # "stepper a0" (generic_cartesian) -> accel_chip_stepper_a0
        return "\n".join("accel_chip_%s: %s" % (k.replace(" ", "_"), c)
                         for k, c in sorted(value.items())) or \
            "#accel_chip_<stepper>:"
    if isinstance(value, list):
        return "%s: %s" % (key, ", ".join("%g" % x for x in value))
    if isinstance(value, float):
        return "%s: %g" % (key, value)
    return "%s: %s" % (key, value)
