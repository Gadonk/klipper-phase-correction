# Link guard: keep the corrected step stream within what each MCU link
# can carry.
#
# The correction moves each step by a few microseconds and the corrected
# steppers are compressed with a fine tolerance (compression_error, 2 us by
# default, stock Klipper 25 us) so that the shift survives compression.  The
# price is step data: with H4 in the profile, a CoreXY at 150-250 mm/s sends
# 20-40x the stock amount, about 35-45 KB/s per MCU with two corrected
# motors.  A CAN bus (an MCP2515 HAT tops out near 33 KB/s at 1 Mbit/s) or a
# slow UART cannot keep up: the host's send queue grows until a step command
# arrives after its time and the MCU shuts down with "Timer too close"
# (issue #26, pull request #28).
#
# One governor per link, checked once per WINDOW of print time from the
# motion flush callback.  A link is one MCU on USB or UART, or one CAN bus
# with every MCU on it (they share its capacity).  The USB-CAN bridge MCU
# talks to the host over USB: it is a USB link of its own, not part of the
# bus it bridges.  Each check reads the serial statistics of the link's
# MCUs:
#   * the data generated per second of print time (bytes sent plus bytes
#     still queued), against a budget: BUDGET_FRAC of the link's capacity
#     for CAN (from the bus frequency) and UART (from the baud rate), none
#     for USB;
#   * the host's send backlog (ready_bytes: messages due now but not yet
#     sent), read in the flush callback, before the steps of the coming
#     flush are queued: what is still there did not get out during the last
#     flush interval.  Read at any other moment the queue holds the chunk of
#     the current flush, 1-3 KB on a busy healthy link.  (upcoming_bytes is
#     not a backlog: it also holds messages kept back on purpose.)
#     On the printer that reported #26, slow sections (10-15 KB/s) showed a
#     standing 2-3 KB queue with a 4-5 ms round trip that did not shrink when
#     the tolerance went from 2 to 10.6 us: not step data.  A version that
#     sampled the queue on a timer chased it and ran a whole print at an
#     average of 11.9 us.  So a backlog counts only when it stays over
#     BACKLOG_HIGH for two checks and the link is also busy (rate over
#     BACKLOG_RATE_FRAC of the budget) or, without a budget, the backlog
#     keeps growing.  A backlog over BACKLOG_SEVERE that is growing or on a
#     busy link counts at once.
#     Over USB it has to last BACKLOG_LAST_S of real time as well.  The
#     checks are spaced in print time, and the host plans a new batch of
#     moves (a second and more of print time) within milliseconds: the
#     second check of a batch finds the steps of the first still queued,
#     4-5 KB that USB carries in about 10 ms (Phoenix, 11 Dec 2026: raised
#     on strokes at 30-45 KB/s with a round trip under 1 ms).  While such a
#     queue is pending it is read again at every flush, so that one that
#     drained between two batches is not taken for a lasting one.
# Over budget or with a backlog it raises the compression tolerance of the
# corrected steppers on the link (RAISE per window, at most the stock
# tolerance).  When the rate is well under budget and the backlog is gone
# (or standing still on a link that is not busy) for CALM_S, it lowers it
# again towards compression_error.  A coarser tolerance keeps most of the
# correction (at 150 mm/s: 4 us keeps ~90 %, 10 us ~75 %) and costs a
# fraction of the data, instead of a shutdown.  It is a mitigation, not a
# guarantee: a link that cannot carry the data even at the stock tolerance,
# or a host that falls behind for other reasons, still shuts down.
#
# During a measurement (calibration, verification and the other commands
# that move the printer and measure) the guard holds the configured
# tolerance, so that the measurement sees the correction as configured.
# Only a severe backlog still raises it; the measurement then gets a
# warning with the tolerance it ran at.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import logging
import math

from .links import trouble

WINDOW = 0.5            # s of print time between checks
GAP = 3 * WINDOW        # longer without a check (idle, no flushes): the
                        # rate restarts instead of averaging over the gap
RAISE = 1.3             # tolerance factor per window when over budget
SETTLE = 1              # windows without a change after one (the data of
                        # the next window was partly generated before it)
MAX_RATIO = 1.5         # rate/budget ratios above this are treated as 1.5
MAX_STEP = 2.5          # largest tolerance factor in one window
LOWER = 0.85            # tolerance factor per window when calm
LOW_FRAC = 0.7          # "well under budget": rate below this x budget
CALM_S = 4.0            # s of calm before the tolerance comes down again
                        # (2 s made it follow every short slow feature)
BACKLOG_HIGH = 1000     # bytes due but unsent on the host (healthy: 0-100;
                        # the TTC logs: 1.3 KB 2 s before the shutdown)
BACKLOG_LOW = 200       # bytes: link keeping up
BACKLOG_SEVERE = 4000   # bytes: counts at once; blocks lowering always
BACKLOG_GROW = 300      # bytes per window: the backlog is growing
BACKLOG_LAST_S = 0.25   # s of real time a backlog has to last over USB
BACKLOG_RATE_FRAC = 0.5  # with a budget: a backlog counts above this part
BUDGET_FRAC = 0.85      # budget = this x the link's capacity
CAN_KBS_PER_MBIT = 33.0  # payload over a 1 Mbit/s bus (MCP2515 HAT ~33;
                         # each 8-byte frame costs ~130 bits)
UART_KBS_PER_BAUD = 0.9e-4   # baud / 10 bits per byte, 90 %
USB_KBS = 500.0         # USB full speed: never the limit for step data
USB_KINDS = ("USB", "USB-CAN bridge")


def parse_stats(text):
    """key=value pairs of an MCU statistics line, numbers only."""
    out = {}
    for part in text.split():
        k, sep, v = part.partition("=")
        if not sep:
            continue
        try:
            out[k] = float(v)
        except ValueError:
            pass
    return out


def parse_budget(value):
    """link_budget option: 'auto' -> None (from each link's capacity), else
    bytes/s for every CAN and UART link (0 = no rate budget)."""
    v = (value or "auto").strip().lower()
    if v == "auto":
        return None
    try:
        b = float(v)
    except ValueError:
        raise ValueError("link_budget: 'auto' or bytes per second")
    if not math.isfinite(b) or b < 0:
        raise ValueError("link_budget must be a number >= 0")
    return b


def link_kind(sec, consts=None):
    """(kind, KB/s the link carries) of an MCU from its [mcu] settings and
    firmware constants: CAN (canbus_uuid; from CANBUS_FREQUENCY, 1 Mbit/s
    if unknown), USB (serial over USB, or the USB-CAN bridge MCU itself:
    CANBUS_BRIDGE, its own messages go over USB), UART (baud); ("unknown",
    None) without settings."""
    consts = consts or {}
    if not sec:
        return "unknown", None      # the [mcu] settings could not be read
    if sec.get("canbus_uuid"):
        if consts.get("CANBUS_BRIDGE"):
            return "USB-CAN bridge", USB_KBS
        try:
            freq = float(consts.get("CANBUS_FREQUENCY", 0))
        except (TypeError, ValueError):
            freq = 0.0
        if not freq > 0:
            freq = 1e6
        return "CAN", round(CAN_KBS_PER_MBIT * freq / 1e6, 1)
    serial = str(sec.get("serial", ""))
    if "usb" in serial.lower() or "ttyACM" in serial:
        return "USB", USB_KBS
    try:
        baud = float(sec.get("baud", 250000))
    except (TypeError, ValueError):
        baud = 250000.0
    return "UART", round(baud * UART_KBS_PER_BAUD, 1)


def auto_budget(kind, kbs):
    """Default rate budget (bytes/s) of a link: CAN and UART only."""
    if kind in ("CAN", "UART"):
        return BUDGET_FRAC * kbs * 1000.0
    return None


class Guard:
    """Tolerance governor of the corrected steppers on one link."""

    def __init__(self, name, steppers, base_error, max_error, budget,
                 stats_fn, use_backlog=True, kind="", mcus=(), apply=None,
                 clock=None):
        self.name = name
        self.kind = kind
        self.mcus = list(mcus)
        self.steppers = steppers        # objects with set_max_error(), attached
        self.base = base_error
        self.max = max_error
        self.budget = budget or None    # bytes/s or None
        self.stats_fn = stats_fn        # () -> dict of serial statistics
        self.use_backlog = use_backlog  # off in batch mode (file output)
        self.apply_fn = apply           # () -> None: re-apply everywhere
        # USB: () -> real time in s; a backlog counts only when it lasts
        self.clock = clock if kind in USB_KINDS else None
        self.high_since = None          # real time the backlog went high
        self.settle = 0
        self.changes = 0
        self.error = base_error
        self.peak_error = base_error
        self.last_poll = None
        self.last_t = None
        self.last_total = None
        self.last_backlog = None
        self.grow_n = 0
        self.calm_since = None
        self.rate = 0.0
        self.backlog = 0
        self.stats_ok = None            # None: not read yet
        self.windows = 0
        self.raised = 0                 # windows spent above base
        self.failed = None
        self.holding = False
        self.hold_over = 0              # windows over budget while held
        self.hold_peak = base_error     # highest tolerance while held
        self.hold_rate = 0.0            # highest rate while held

    def raise_factor(self, over_rate):
        """Step data scales roughly with error**-1/3 (measured), so a rate
        r times the budget needs about r**3 more tolerance.  Clamp it so a
        single noisy window cannot jump far."""
        if not over_rate:
            return RAISE
        ratio = min(self.rate / self.budget, MAX_RATIO)
        return min(MAX_STEP, max(RAISE, ratio ** 3))

    def attached(self):
        return [st for st in self.steppers if st.attached]

    def _apply(self):
        if self.apply_fn is not None:
            self.apply_fn()
        else:
            for st in self.attached():
                st.set_max_error(self.error)

    def _set(self, err, print_time, reason):
        old = self.error
        if err == old:
            return None
        self.error = err
        self._apply()
        self.settle = SETTLE
        self.changes += 1
        self.peak_error = max(self.peak_error, err)
        if self.holding:
            self.hold_peak = max(self.hold_peak, err)
        return old, err, reason

    # measurements ----------------------------------------------------------
    def hold(self):
        """A measurement starts: back to the configured tolerance and no
        changes (but a severe backlog) until release()."""
        self.holding = True
        self.hold_over = 0
        self.hold_rate = 0.0
        self.calm_since = None
        self.grow_n = 0
        ch = self._set(self.base, None, "measurement")
        self.hold_peak = self.base
        self.settle = 0
        return ch

    def release(self):
        """The measurement ended: a note for it, or None."""
        self.holding = False
        if self.hold_peak > self.base:
            return ("link '%s' (%s): the step compression of the corrected "
                    "motors had to be raised to %.1f us during the "
                    "measurement (configured %.1f us) - the link could not "
                    "keep up; results at high speed are measured with less "
                    "correction" % (self.name, self.kind,
                                    self.hold_peak * 1e6, self.base * 1e6))
        if self.hold_over:
            return ("link '%s' (%s): the step data went over the link "
                    "budget (%.1f of %.1f KB/s); the measurement kept the "
                    "configured tolerance. While printing the link guard "
                    "will coarsen it at those speeds" % (
                        self.name, self.kind, self.hold_rate / 1000.0,
                        self.budget / 1000.0 if self.budget else 0.0))
        return None

    # the check -------------------------------------------------------------
    def _lasting(self, backlog):
        """Over USB: has the backlog been high for BACKLOG_LAST_S of real
        time?  True on the other links."""
        if self.clock is None:
            return True
        if backlog <= BACKLOG_HIGH:
            self.high_since = None
            return False
        now = self.clock()
        if self.high_since is None:
            self.high_since = now
        return now - self.high_since >= BACKLOG_LAST_S

    def update(self, print_time):
        """One check; returns (old, new, reason) when the tolerance
        changed, else None."""
        if self.last_poll is not None and \
                0 <= print_time - self.last_poll < WINDOW:
            if self.high_since is not None:
                # a high backlog over USB: has it drained since?
                st = self.stats_fn() or {}
                self._lasting(int(st.get("ready_bytes", 0)))
            return None
        self.last_poll = print_time
        st = self.stats_fn()
        if st is None or "bytes_write" not in st:
            if self.stats_ok is not False:
                logging.info("phase_correction: link '%s': no serial "
                             "statistics, link guard idle", self.name)
            self.stats_ok = False
            self.last_t = None
            self.high_since = None
            return None
        self.stats_ok = True
        has_backlog = self.use_backlog and "ready_bytes" in st
        backlog = int(st.get("ready_bytes", 0))
        # generated data: sent + still waiting (due now or later)
        total = st["bytes_write"] + backlog + st.get("upcoming_bytes", 0)
        prev_t, prev_total = self.last_t, self.last_total
        prev_b = self.last_backlog
        self.last_t, self.last_total = print_time, total
        self.last_backlog = backlog
        self.backlog = backlog
        lasting = self._lasting(backlog)
        if prev_t is None or print_time <= prev_t or total < prev_total \
                or print_time - prev_t > GAP:
            # first sample, a reconnect, or after an idle gap: restart
            self.grow_n = 0
            return None
        self.rate = (total - prev_total) / (print_time - prev_t)
        self.windows += 1
        if self.error > self.base:
            self.raised += 1
        if self.holding:
            self.hold_rate = max(self.hold_rate, self.rate)
        # Nothing corrected right now (a probing move of a bed mesh, the
        # correction off): keep the tolerance for the next attach - a mesh
        # detaches at every point and would start each travel at the fine
        # tolerance again - and only let it come down when calm.
        active = bool(self.attached())
        self.grow_n = self.grow_n + 1 if (
            prev_b is not None and backlog - prev_b >= BACKLOG_GROW) else 0
        growing = self.grow_n >= 2
        busy = self.budget is not None and \
            self.rate > BACKLOG_RATE_FRAC * self.budget
        standing = prev_b is not None and min(prev_b, backlog) > BACKLOG_HIGH
        if self.clock is not None:      # USB
            severe = has_backlog and backlog > BACKLOG_SEVERE and lasting
            growing = growing and lasting
        else:
            severe = has_backlog and backlog > BACKLOG_SEVERE and (
                busy or self.grow_n >= 1)
        over_rate = active and self.budget is not None and \
            self.rate > self.budget
        over_backlog = active and has_backlog and (
            severe or (standing and (busy if self.budget else growing)))
        if over_rate or over_backlog:
            self.calm_since = None      # also inside a settle window
        if self.holding:
            if over_rate or over_backlog:
                self.hold_over += 1
            if not (active and severe):
                return None
        if self.settle > 0:
            self.settle -= 1
            return None
        old = self.error
        if over_rate or over_backlog:
            new = min(self.max, old * self.raise_factor(over_rate))
            if new <= old:
                return None
            reason = ("backlog %d B" % backlog) if over_backlog else \
                ("%.1f KB/s over %.1f KB/s" % (self.rate / 1000.0,
                                                self.budget / 1000.0))
            if over_backlog and over_rate:
                reason += ", %.1f KB/s" % (self.rate / 1000.0)
            return self._set(new, print_time, reason)
        backlog_ok = not has_backlog or backlog < BACKLOG_LOW or (
            backlog < BACKLOG_SEVERE and self.grow_n == 0 and not busy)
        rate_ok = self.budget is None or self.rate < LOW_FRAC * self.budget
        if not (backlog_ok and rate_ok):
            self.calm_since = None
            return None
        if self.calm_since is None:
            self.calm_since = print_time
            return None
        if old > self.base and print_time - self.calm_since >= CALM_S:
            new = max(self.base, old * LOWER)
            if new <= self.base * 1.0001:
                new = self.base
            return self._set(new, print_time, "calm")
        return None

    def status(self):
        return {"kind": self.kind,
                "mcus": self.mcus,
                "error_us": round(self.error * 1e6, 2),
                "base_us": round(self.base * 1e6, 2),
                "peak_us": round(self.peak_error * 1e6, 2),
                "rate_kbs": round(self.rate / 500.0) / 2.0,
                "budget_kbs": None if not self.budget
                else round(self.budget / 1000.0, 1),
                "backlog": int(round(self.backlog, -2)),
                "changes": self.changes,
                "raised_pct": round(100.0 * self.raised / self.windows)
                if self.windows else 0,
                "holding": self.holding,
                "stats": self.stats_ok,
                "failed": self.failed}


class LinkGuard:
    """One Guard per link with corrected steppers."""

    def __init__(self, pc, budget_opt):
        self.pc = pc
        self.budget_opt = budget_opt    # None = auto, else bytes/s
        self.guards = {}
        self.of_mcu = {}                # MCU name -> Guard
        self.warned = set()
        self.held = False               # a measurement runs

    def setup(self):
        """At connect: group the corrected steppers by link."""
        pc = self.pc
        mcus = {}
        try:
            for _, mcu in pc.printer.lookup_objects("mcu"):
                mcus[mcu.get_name()] = mcu
        except Exception:
            pass
        corrected = {}
        for st in pc.steppers.values():
            mcu = st.stepper.get_mcu()
            mcus.setdefault(mcu.get_name(), mcu)
            corrected.setdefault(mcu.get_name(), []).append(st)
        kinds = {n: link_kind(pc.mcu_section(n), self._constants(m))
                 for n, m in mcus.items()}
        batch = self.batch_mode()
        links = {}                      # key -> (name, kind, kbs, [mcu])
        for name in sorted(corrected):
            kind, kbs = kinds[name]
            if kind == "CAN":
                bus = str(pc.mcu_section(name).get("canbus_interface",
                                                   "can0"))
                key = "can " + bus
                if key not in links:
                    members = sorted(
                        n for n in mcus if kinds[n][0] == "CAN" and str(
                            pc.mcu_section(n).get("canbus_interface",
                                                  "can0")) == bus)
                    links[key] = (bus, kind, min(kinds[n][1]
                                                 for n in members), members)
            else:
                links[name] = (name, kind, kbs, [name])
        for key, (label, kind, kbs, members) in sorted(links.items()):
            if self.budget_opt is None:
                budget = None if batch else auto_budget(kind, kbs)
            elif kind in ("CAN", "UART"):
                budget = self.budget_opt or None
            else:
                budget = None
            sts = [st for n in members for st in corrected.get(n, [])]
            g = Guard(label, sts, pc.compression_error,
                      pc.max_compression_error, budget,
                      self._stats_fn([mcus[n] for n in members]),
                      use_backlog=not batch, kind=kind, mcus=members,
                      apply=self.apply,
                      clock=pc.printer.get_reactor().monotonic)
            self.guards[label] = g
            for n in members:
                self.of_mcu[n] = g

    def _stats_fn(self, mcus):
        reactor = self.pc.printer.get_reactor()
        failed = []

        def stats_fn():
            out = {}
            try:
                for mcu in mcus:
                    st = parse_stats(mcu.stats(reactor.monotonic())[1])
                    for k in ("bytes_write", "ready_bytes", "upcoming_bytes"):
                        if k in st:
                            out[k] = out.get(k, 0.0) + st[k]
                        elif k == "bytes_write":
                            return None
            except Exception:
                if not failed:      # log once
                    failed.append(True)
                    logging.exception("phase_correction: MCU statistics")
                return None
            return out
        return stats_fn

    def batch_mode(self):
        """klippy -o (file output, no MCU): no link to guard; only an
        explicit link_budget acts there (replays of the guard)."""
        try:
            return bool(self.pc.printer.get_start_args().get("debugoutput"))
        except Exception:
            return False

    @staticmethod
    def _constants(mcu):
        try:
            return mcu.get_constants()
        except Exception:
            return {}

    def error_for(self, st):
        """Tolerance of a corrected stepper: its link's, and for a motor
        group across links the coarsest of them (a group is corrected as a
        whole)."""
        err = self.pc.compression_error
        try:
            names = self.pc.group_of(st.name)
        except Exception:
            names = [st.name]
        for n in names:
            other = self.pc.steppers.get(n)
            if other is None:
                continue
            g = self.of_mcu.get(other.stepper.get_mcu().get_name())
            if g is not None and g.failed is None:
                err = max(err, g.error)
        return err

    def apply(self):
        for st in self.pc.steppers.values():
            if st.attached:
                st.set_max_error(self.error_for(st))

    def _fail(self, g):
        logging.exception("phase_correction: link guard '%s'", g.name)
        g.failed = "error (klippy.log)"
        g.error = g.base
        try:
            self.apply()
        except Exception:
            logging.exception("phase_correction: link guard reset")

    def hold(self):
        self.held = True
        for g in self.guards.values():
            if g.failed is None:
                try:
                    ch = g.hold()
                except Exception:
                    self._fail(g)
                    continue
                if ch is not None:
                    logging.info("phase_correction: link %s measurement - "
                                 "step compression %.1f -> %.1f us", g.name,
                                 ch[0] * 1e6, ch[1] * 1e6)

    def release(self):
        self.held = False
        notes = []
        for g in self.guards.values():
            if g.failed is None:
                try:
                    note = g.release()
                except Exception:
                    self._fail(g)
                    continue
                if note:
                    notes.append(note)
        return notes

    def update(self, print_time):
        for name, g in self.guards.items():
            if g.failed is not None:
                continue
            try:
                ch = g.update(print_time)
            except Exception:
                self._fail(g)
                continue
            if ch is None:
                continue
            old, new, reason = ch
            msg = ("phase_correction: link '%s' %s - step compression "
                   "%.1f -> %.1f us" % (name, reason, old * 1e6, new * 1e6))
            logging.info(msg)
            if new > old and name not in self.warned and not g.holding:
                self.warned.add(name)
                self.pc.notify(
                    "phase_correction: advice: the link '%s' (%s) cannot "
                    "carry the full correction (%s); step compression "
                    "coarsened to %.1f us instead of a 'Timer too close' "
                    "shutdown. The print continues. %s"
                    % (name, g.kind, reason, new * 1e6,
                       trouble("link-cannot-carry-the-full-correction")))

    def status(self):
        return {n: g.status() for n, g in self.guards.items()}
