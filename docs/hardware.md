# Supported hardware

Status words used below:

* **tested**: measured on a real printer, data in the project;
* **expected to work, untested**: the interface is there, nobody has run it
  yet. Reports welcome;
* **not possible**: cannot work with this method.

## Stepper drivers

The plugin needs the motor's **electrical angle**. It takes it from
Klipper's TMC phase tracking plus a direct read of the driver's microstep
counter (MSCNT). Trinamic drivers with register read access qualify, over
SPI or UART:

| Driver | Interface | MSCNT | Microstep table (`CALIBRATE_LUT`) | Status |
|---|---|---|---|---|
| TMC5160 | SPI | yes | yes | **tested** (Voron Trident 16/32/64 µsteps, Voron 2.4 32 µsteps; spreadCycle) |
| TMC2160 | SPI (configured as `[tmc5160]`, reported as `tmc5160`: same chip version) | yes | yes | expected to work, untested |
| TMC5262 | SPI (Klipper master / Kalico since Oct 2026, spreadCycle only, no sensorless homing yet) | yes | yes | expected to work, untested |
| TMC2240 | SPI or UART | yes | yes | **tested by users** (Voron 2.4 350 Monolith 2WD, Voron Trident 350 Siboor 2WD; [results](results.md)) |
| TMC2130 | SPI | yes | yes (table registers write-only) | expected to work, untested |
| TMC2209 / TMC2226 | UART | yes | no (fixed table) | **tested by users** (Voron 0.2, 2.4, Trident, Sovol SV08; [results](results.md)) |
| TMC2208 / TMC2224 / TMC2225 | UART (must be wired, one pin per driver) | yes | no (fixed table) | expected to work, untested |
| TMC2660 | SPI | MSTEP | no (fixed table) | expected to work, untested |
| standalone/STEP-DIR only (A4988, DRV8825, TMC in standalone mode, external drivers) | – | no | – | **not possible** |

`PHASE_CORRECTION_STATUS` lists per motor what the driver offers
(`lut_static` for the microstep table) and notes driver settings the data
sheets warn against.

Driver details that matter here:

* **TMC2208/2224/2225:** no StallGuard and no CoolStep. On the 2224/2225 a
  SPREAD pin wired high inverts `en_spreadcycle`: Klipper then reports
  spreadCycle while the driver runs stealthChop. The measurements read the
  driver's own mode bit and print a note when that happens.
* **TMC2209/2226:** CoolStep only works in stealthChop, so in spreadCycle
  `semin` changes nothing. The same SPREAD pin note applies.
* **TMC2660:** no stealthChop. Its interpolation to 256 microsteps works
  only at 16 microsteps. The measurements read its `SE` value for the
  CoolStep check.
* **TMC2240:** with stealthChop enabled (any `stealthchop_threshold`, also
  `0`), `sg4_angle_offset` (Klipper default 1) carries a phase offset
  into spreadCycle at each switch; untested whether that matters here. It is
  part of the fingerprint while stealthChop is enabled.
* **TMC2240/5262 `OFFSET_SIN90`:** shifts the second coil's wave (a small
  cosine-phase H2 change, ~3 mrad per count). `CALIBRATE_LUT` and `lut:`
  arms are refused while it is set.

Recommendations:

* **spreadCycle on X/Y.** Leave `stealthchop_threshold` unset (spreadCycle
  is the default). stealthChop and spreadCycle produce different motor
  errors; if the driver switches mode inside the printing speed range, one
  calibration cannot fit both. An explicit `stealthchop_threshold: 0` is
  not "off" on Kalico/Klipper: it enables stealthChop with the threshold at
  its maximum, i.e. stealthChop at standstill only (harmless while moving;
  `[autotune_tmc]` with `tuning_goal: performance` clears it anyway). The
  fingerprint includes `en_pwm_mode`, `en_spreadcycle` and `tpwmthrs`.
* **Keep current and chopper settings fixed after calibration.** That
  includes `run_current`, what `[autotune_tmc]` applies and `driver_*`
  fields. The fingerprint detects changes (run current with 2 % tolerance)
  and blocks auto-enable for that motor.
* **Microsteps:** with `interpolate: true` the setting made no difference on
  the test printer (TMC5160, recalibrated per setting, 3 Dec 2026): 16, 32
  and 64 microsteps gave the same vibration without correction and the same
  result with it (motor harmonics RSS 20–280 mm/s with correction X 1.89 /
  1.78 / 1.99 µm, Y 1.55 / 1.83 / 1.51 µm, within the
  calibration-to-calibration scatter; H8 was corrected equally well at 16),
  and the same host→MCU step data with correction on (8–9.5 kB per 1 s test
  move). Other drivers and motors are untested; without interpolation 64 or
  more is the safe choice (untested).
* `interpolate: true` is fine. It is part of the fingerprint. The
  driver's step interpolator (MicroPlyer) splits each input step into
  256/microsteps internal steps (4 at 64 microsteps, none at 256) spread
  over the *previous* step interval, so a correction reaches the motor
  about one input step late; the calibration measures this delay with
  everything else.
* **klipper_tmc_autotune:** works (the test printer uses it, `tuning_goal:
  performance`).
  * At every start it sets the chopper fields (`toff`, `hstrt`, `hend`,
    `tbl`, `tpfd`) and the CoolStep and stealthChop fields, overriding
    `driver_*` lines for them in the `[tmc...]` section. It computes them
    from its motor database, `voltage` and the run current, so an autotune
    update can change them; the fingerprint notices and the motor stays
    uncorrected until you recalibrate.
  * It turns on **CoolStep** on every motor, also with `tuning_goal:
    performance` (by design): between about 0.75 rotations per second and
    its high-speed threshold (30 to 360 mm/s motor speed on the test
    printer), allowed down to a quarter of the run current. The motor error
    depends on the current. On the test printer CoolStep never lowered it
    (`CS_ACTUAL` 31 in every sample of a full verification, 20–280 mm/s:
    `SG_RESULT` stayed below 75, the driver lowers the current only above
    224), but that depends on motor, load and temperature. Recommended for
    corrected motors: `semin: 0` in `[autotune_tmc stepper_x]` and
    `[autotune_tmc stepper_y]`, restart, calibrate again (`semin` is part of
    the fingerprint). `driver_SEMIN: 0` has no effect with autotune, and
    `AUTOTUNE_TMC ... SEMIN=0` is ignored.
  * Calibration and verification record `CS_ACTUAL` (TMC2660: `SE`)
    during every measured cruise where CoolStep can act and print a note if
    it dropped below the run current.
  * On TMC2209 at its default target frequency autotune computes `toff: 1`
    with `tbl: 1`; the data sheets allow `TOFF=1` only with `TBL` 2 or more.
    The plugin notes it at startup; set `tbl: 2` (or `toff: 3`) in
    `[autotune_tmc ...]` and recalibrate.
  * Autotune does not touch the microstep table, so `CALIBRATE_LUT` tables
    and autotune coexist.
* **Microstep table (MSLUT):** drivers with `lut_static` can additionally
  carry a static H4 correction in the driver
  (`PHASE_CORRECTION_CALIBRATE_LUT`). A custom table is part of the
  fingerprint (`wavetable`); recalibrate after changing it. It stays in the
  driver while homing: on a sensorless axis check the homing (StallGuard
  threshold) after installing it.

## Kinematics

The calibration moves **one motor at a time**: the toolhead travels along
the direction where only that motor turns. The direction is solved from the
kinematics, so *linear* kinematics with motors moving in the XY plane
qualify.

| Kinematics | Status |
|---|---|
| CoreXY | **tested** (Trident). Motors move along the 45° diagonals. |
| limited_corexy | expected to work, untested |
| cartesian, limited_cartesian | expected to work, untested. Bed-slinger Y moves the bed; see accelerometers below. |
| hybrid_corexy (Markforged) | **tested** as hybrid CoreXY IDEX with AWD (Phoenix MINI, mainline Klipper, see [IDEX](#idex)); plain hybrid_corexy expected to work. **Four XY motors** (RatRig V-Core 4 hybrid: two mirrored X motors + a Y pair): no motor turns alone, use `JOINT=1 POSITIONS=2` and `VERIFY MOVES=1` (since 0.13, experimental, see [calibration](calibration.md#machines-where-no-motor-turns-alone-four-motor-hybrid-corexy)) |
| extended_corexy (SnakeOil XY style: `stepper_a` = x+y, `stepper_b` = x−y, `stepper_c` + `stepper_c1` = y) | expected to work, untested on a machine: no motor turns alone, use `JOINT=1 POSITIONS=2` and `VERIFY MOVES=1` as for the four-motor hybrid above; list all four motors in `steppers` (C and C1 are one motor group). The setup from the kinematics is checked offline (`tests/test_extended_corexy.py`). |
| IDEX / dual carriage | **both carriages and the Y motors** in one run (since 0.12): the plugin switches the carriage modes itself, see [IDEX](#idex). Hybrid CoreXY IDEX (generic_cartesian `a = x-y`, `b = u+y`, `y`) tested on one machine. |
| AWD (stepper_x1, stepper_y1…) | the motors of one belt are a **motor group** (`groups: auto`): calibrated and verified together, every probe on all of them at once, the same correction on each. List every motor in `steppers`. Tested on one machine: Phoenix MINI, three two-motor belts (a0+a1, b0+b1, y0+y1, partly with opposite `dir_pin` senses). With [motors_sync](https://github.com/MRX8024/motors-sync) put `SYNC_MOTORS RESTORE_SYNC=1` in the homing macro, see [troubleshooting](troubleshooting.md). See [AWD](#awd) below. |
| CoreXZ, hybrid_corexz | **not possible**: the motors move Z, so the calibration cannot isolate them in XY |
| delta, deltesian, rotary_delta, polar, winch | **not possible** (non-linear) |

Z motors and extruders are not corrected. They rarely move fast enough for
the error to matter.

### IDEX

With `[dual_carriage]` every motor group is measured in the first carriage
mode in which it turns alone, found from the kinematics before anything
moves:

| motors (hybrid CoreXY IDEX) | carriage mode | the other carriage |
|---|---|---|
| `a0+a1` (x−y) | x PRIMARY | u waits at its outer end |
| `b0+b1` (u+y) | u PRIMARY | x waits at its outer end |
| `y0+y1` (y) | x PRIMARY + u MIRROR | both move, mirrored; diagonal strokes |

On a plain IDEX (cartesian dual carriage) the X motors of each carriage get
"PRIMARY" with the other parked, Y needs no change.

* The parked carriage waits at the outer end of its range; the measured one
  keeps `calibration_center` if that leaves room, else the middle of its
  range. For MIRROR both carriages are placed so that the longest stroke
  keeps `safe_distance` (+2 mm) between them; on a 425 mm machine with
  `calibration_margin: 30` that is ±89 mm along X.
* Carriages move one at a time, in an order that keeps them apart, each as
  PRIMARY so Klipper's own `safe_distance` check guards the move too.
* At the end (also after an error or a stop) `RESTORE_DUAL_CARRIAGE_STATE
  MOVE=1` brings back the saved modes and carriage positions.
* `calibration_margin` applies to every carriage, also to Y: keep it large
  enough for anything at the ends of the axes (front motors, parking
  brackets).
* Each carriage needs its own accelerometer for its motors:
  `accel_chip_<first motor of the group>` (spaces as `_`:
  `accel_chip_stepper_b0` for `[stepper b0]`).
* `JOINT=1` (the joint calibration) and `VERIFY MOVES=1` need
  `CARRIAGES=COPY` with `[dual_carriage]` (both carriages move together).
* Kalico (and older Klipper) address the carriages by index
  (`SET_DUAL_CARRIAGE CARRIAGE=0|1`); the plugin handles both forms.
  Kalico refuses COPY for carriage 0, so in COPY the first carriage of the
  config is always the PRIMARY one. Not yet tested on a Kalico IDEX.
* Motor names with a space (`stepper a0` of `generic_cartesian`) work in
  the panel and the settings; on the command line quote them
  (`STEPPER="stepper a0"`) or write `STEPPER=stepper_a0`.

First result (Phoenix MINI, hybrid CoreXY IDEX, mainline Klipper, verify
3 repeats, motor harmonics as displacement OFF → ON): a0+a1 −89 %,
b0+b1 −91 % (H1 36.6 → 2.6 µm at 20 mm/s), y0+y1 −86 % (MIRROR).

```
[phase_correction]
steppers: stepper a0, stepper a1, stepper b0, stepper b1, stepper y0, stepper y1
accel_chip: adxl345 th0                 # carriage x (a0+a1, and the Y motors)
accel_chip_stepper_b0: adxl345 th1      # carriage u
calibration_center: 230, 175
calibration_margin: 30
```

### AWD

The accelerometer sees the sum of both motors of a belt. Up to 0.11 each
motor was calibrated on its own while its partner stood uncorrected, so
each learnt to cancel the error of the pair; with both corrected the pair
was overcorrected about as much as it was uncorrected before. Since 0.12
the motors of a belt are calibrated together and each gets the same
correction:

* motors with the same `dir_pin` sense apply it to their own electrical
  angle ("own" frame). Alike motors then cancel their own error, whatever
  the angle between them is or later becomes. Motors that differ do not:
  the table fits the pair at the calibration's angle, and less after the
  angle changed (#35); `SPLIT=1` gives each motor its own table
  (calibration.md, "SPLIT=1").
* a motor with the opposite `dir_pin` sense (it runs the other way round)
  applies the first motor's correction rewritten to its own angle
  ("leader" frame). This depends on the angle between the two motors; so
  do the tables of a joint calibration (`JOINT=1`), where the split of the
  error within a pair is not measurable.

The angle between the motors of such a pair changes when a driver starts
again (a power cycle resets its microstep counter), when a motor moves on
its own, or when the MCU resets. An MCU reset happens on
`FIRMWARE_RESTART` and on a `RESTART` after a config change (Klipper
resets the MCU only when its configuration changed; a `RESTART` or a
service restart with the same config keeps it running). On black2
(TMC5160, 64 microsteps) each of two `FIRMWARE_RESTART`s made one of the
two drivers count 2 microsteps backwards without any motion (MSCNT −8),
a different driver each time; two plain `RESTART`s changed nothing. That
matches #7, where the Y pair's angle alternated by 2 microsteps (at 32)
between power-cycled and restarted sessions. Without
[motors_sync](https://github.com/MRX8024/motors-sync) the angle after a
power cycle is usually the same every time. At startup, at the end of every homing (still muted, so
also before the first print after a power cycle) and while the printer
stands still the plugin weighs a change against the tables: the part of the pair's correction it
moves. Up to 20 % the correction stays on with a note (console, status
`profile_notes`, the panel's Overview); above that the pair is switched off
as a mismatch. Either way: recalibrate in the state the printer normally
starts in (after a power cycle and homing), or keep the tables and record
the new angle with `PHASE_CORRECTION_SAVE ADOPT=1`. On #7 a change that
moved 14 % of the Y pair's correction took its verified result from −77 %
to −76 % (mid speeds −88 % to −80 %).

A profile calibrated one motor at a time with 0.11 or older is flagged
("calibrated one motor at a time") and not applied to grouped motors:
recalibrate. A group is corrected as a whole or not at all: if one motor's
driver setup changed, every motor of the group stays uncorrected.
`STEPPER=stepper_x1` selects the whole group (CALIBRATE, VERIFY, CLEAR,
REFIT); measurements use the first motor's accelerometer setting
(`accel_chip_stepper_x`). `PHASE_CORRECTION_CALIBRATE_LUT` does not support groups yet.
Motors of a group need the same electrical period (same motor step angle
and rotation_distance); otherwise they are calibrated one by one.

## Accelerometers

Any Klipper accelerometer with an internal client should work. The usable
band is 3/8 of the measured sample rate. Harmonics above it are not
measured, and their table tapers to zero. With an ADXL345 and a 0.8 mm
electrical period, H8 is measurable up to 100 mm/s and H4 up to 220 mm/s,
so those cells stay empty in the reports.

| Chip | Sample rate | Usable band | Status |
|---|---|---|---|
| ADXL345 | 3200 Hz | 1200 Hz | **tested** |
| MPU-9250 / MPU-6050 / ICM-20948 | ~4000 Hz | ~1500 Hz | expected to work, untested |
| LIS2DW | 1600 Hz | 600 Hz | expected to work, untested; fewer high-speed harmonics |
| LIS3DH | 1344 Hz | ~500 Hz | expected to work, untested; fewer high-speed harmonics |
| Beacon (accelerometer revision) | per chip | 3/8 of rate | expected to work, untested |

How the chip is chosen (the console prints the result):

1. the `ACCEL_CHIP_<STEPPER>=` parameter (e.g. `ACCEL_CHIP_STEPPER_Y="adxl345 bed"`),
   then `ACCEL_CHIP=` (all motors);
2. otherwise `accel_chip_<stepper>` in `[phase_correction]` (e.g.
   `accel_chip_stepper_y: adxl345 bed`), then `accel_chip` (all motors,
   e.g. `accel_chip: adxl345 toolhead`). Both can also be set in the web
   panel's **Settings** (*Accelerometer*), which overrides `printer.cfg`;
3. otherwise `[resonance_tester]`: `accel_chip`, or `accel_chip_x/_y` for
   a motor that moves only along that axis, or `accel_chips` (Kalico). A
   CoreXY motor moves both axes: with separate `accel_chip_x` /
   `accel_chip_y` it takes the X one;
4. otherwise the first accelerometer found, in alphabetical order of the
   section names (not the order in the config): set `accel_chip_x` or the
   panel's *Accelerometer* on a printer with several.

The web panel shows which chip each motor uses and why (Profile card,
Settings, status `checks.accel`), and the Calibrate / Verify / Live dialogs
can pick another one for a single run.

On a bed-slinger the Y motor moves the bed, so it needs a bed-mounted
chip: `accel_chip_y` in `[resonance_tester]` (the same as for input
shaper calibration) or `accel_chip_stepper_y` in `[phase_correction]`.

The accelerometer must be rigidly mounted on the toolhead, or on the bed for
bed-slinger Y. The axis mapping (`axes_map`) must be correct; check it with
`ACCELEROMETER_QUERY` or Shake&Tune's `AXES_MAP_CALIBRATION`.

## Printer size

Each measurement is a constant-speed move of one motor around the bed centre:

* acceleration and deceleration ramps of together `v²/accel`;
* 1 s of cruise, at least 30 electrical periods, at most 300 mm of motor
  travel.

The length is fitted to the bed automatically:

1. The cruise is shortened, down to 15 electrical periods and 80 ms.
2. If even that does not fit, the speed is skipped with a message.

Remedies for skipped speeds:

* raise `ACCEL=` (default 4000 motor mm/s², capped by `max_accel`);
* set `CENTER_X`/`CENTER_Y` to the middle of the free area;
* lower `calibration_margin`;
* or accept it: unmeasured top speeds are simply not corrected.

Rough minimum free travel along each motor direction (plus
`calibration_margin`, 10 mm, on each side), computed from the rules above:

| Top motor speed | Minimum motor travel (accel 4000) | CoreXY diagonal on the bed |
|---|---|---|
| 100 mm/s | ~15 mm | ~11 mm |
| 200 mm/s | ~26 mm | ~18 mm |
| 280 mm/s | ~42 mm | ~30 mm |

So a Voron 0 sized bed should fit (computed, untested). Bigger beds give
longer cruises and less noise.

The default speeds are defined as **electrical frequencies**, 12.5–350 Hz
(14 points). They
are converted with the motor's electrical period P, which is 4 full steps
(`P = 4 × rotation_distance / full_steps_per_rotation` on a direct drive; with a
`gear_ratio` the plugin takes Klipper's step distance, which includes it):

* 0.8 mm for a 1.8° motor with a 40 mm rotation distance;
* 0.4 mm for a 0.9° motor.

0.9° motors and other pulleys therefore get sensible speeds automatically.
`calibration_max_speed` (**toolhead** speed, default 250 mm/s) and the
printer's `max_velocity` cap them. On CoreXY 280 mm/s of motor speed is
198 mm/s of toolhead speed; on a cartesian printer toolhead and motor speed
are equal, so the default top point (280 mm/s) is skipped unless you raise
`calibration_max_speed`.

## Firmware

"Firmware" here means the Klipper/Kalico host software; nothing is flashed.

| Firmware | Status |
|---|---|
| Kalico v2026.11.00 | **tested** on a printer and offline |
| Klipper v0.14.0+ | **tested** on a printer (Phoenix MINI, v0.14.0-8: all motor pairs calibrated and verified) and offline (batch mode, nightly against `master`) |
| older Kalico / Klipper (no `motion_queuing`) | Klipper stops at start with "phase_correction: this Klipper/Kalico is too old" or "unsupported firmware"; update, or remove the section |

**Oldest versions that have everything the plugin uses** (checked in the
firmware sources: the `syncemitter_*`, `stepcompress_fill` and
`itersolve_get_*` C functions, the `struct stepper_kinematics` fields,
`motion_queuing` with `can_add_trapq` flush callbacks, the stepper's
`_syncemitter`, `get_past_mcu_position`, the TMC `get_phase_offset`):

| Firmware | Oldest that works | Recommended |
|---|---|---|
| Klipper | `v0.13.0-283` (`3ef4702e`, 24 Sep 2025, "steppersync: Move step generation thread...") - `master` updated since then | v0.14.0+ |
| Kalico `main` | `v2026.10.00-2` (`fdf0d4f3`, 1 Oct 2026, sync of Klipper #7001..#7052); first release v2026.11.00 | v2026.12.00+ |
| Kalico `bleeding-edge-v2` | the same sync (`fdf0d4f3`), updated since October 2026 | updated after v2026.12.00 |

Klipper v0.13.0 and Kalico v2026.10.00 have none of it. Between those
first commits and today's versions the functions and callbacks the plugin
calls kept their signatures. Only these are untested on a printer - the
printers run Klipper v0.14.0-8, Kalico v2026.11.00 and v2026.12.00.

Why the recommended versions: Klipper `56a9c605` (9 Nov 2026,
"stepcompress: Fix possible out-of-bounds memory write", a step far in the
future while the step queue is full) is in Klipper v0.14.0 and Kalico
v2026.12.00, not in Kalico v2026.11.00 nor in `bleeding-edge-v2` as of
18 Nov 2026. It is a bug of the step queue in general, not of the plugin,
but the plugin moves steps and goes through that path.

* The plugin uses the step generator internals shared by both (`syncemitter`,
  `motion_queuing` flush callbacks, `struct stepper_kinematics`). It is
  compiled against the installed headers, adapts to the small struct
  difference between Kalico and Klipper, and checks the struct layout when
  it attaches. A layout mismatch at runtime disables the correction (the
  printer runs stock, `broken` in the status says why).
* On host software with a different step generator Klipper stops at
  start-up with an error from `phase_correction`; remove the section to get
  the printer back. The plugin never generates steps on a step generator it
  does not recognise.
* **MCU load:** the corrected step train varies its intervals within
  each electrical period, which the step compression cannot cover with
  long commands. A corrected motor therefore needs more step commands
  than stock: about 1.5× at print speeds of several hundred mm/s and up
  to about 10× at 50–100 mm/s (simulated, CoreXY, 32 microsteps; with H8
  about a third more again, the reason it is no longer in the default
  `harmonics`). The step compression tolerance (2 µs instead of 25 µs)
  adds to that with the standard compression and hardly matters with
  Kalico's `high_precision_step_compress`, which limits its error to 1/64
  of the step interval anyway.
  * Tested up to about 90 kHz step rate per motor (280 mm/s at 64
    microsteps) on an STM32H723 connected as USB-CAN bridge, without
    problems.
  * The MCU queues at most 1024 step commands for all its steppers
    together (`Configured MCU 'mcu' (1024 moves)` in `klippy.log`). Dense
    commands make that queue cover less time ahead, so a short stall of
    the host or the link can end in `Timer too close`. It shows first
    with many corrected motors on one MCU (AWD), very high speeds and
    accelerations, and a slow host. A VZbot with four corrected motors,
    a Pi 4 and `high_precision_step_compress` hit it; `compression_error:
    0.000005` and dropping H8 are the levers today.
  * Prefer USB to CAN for an MCU with corrected motors: CAN carries far
    fewer messages per second ([link budget](#link-budget)); the link
    guard coarsens the compression while the link cannot keep up instead
    of a shutdown ([troubleshooting](troubleshooting.md#while-printing)).
    The MCU that is itself the USB-CAN bridge talks to the host over USB.
  * Slow MCUs (STM32F103, RP2040 at high microsteps) should watch
    `klippy.log` for `Timer too close`.
* **High microstep counts (256):** up to 0.13.0-beta.5 the correction
  could make Klipper shut down with `stepcompress … Invalid sequence` at
  move junctions (issue #9; `TEST_RESONANCES`, prints with an input
  shaper). Fixed in the next release; on those versions disable the
  correction (`PHASE_CORRECTION_DISABLE`) at 256 microsteps.
* **Host CPU:** step generation for a corrected stepper costs about 2–2.5×
  the host CPU of stock (the wrapper evaluates the motion twice per
  position, and the solver needs more iterations per step); on the test
  printer's CM4 it stayed far from the limit. Recent Klipper and Kalico
  generate each stepper's steps in its own thread, so several corrected
  motors spread over the host's cores.

## Link budget

The corrected step data has to reach the MCU. Over USB that is rarely a
limit. Over CAN, and through an SPI CAN HAT (MCP2515) in particular, it
can be: a 1 Mbit/s CAN bus carries about 60 KB/s of messages at best, an
MCP2515 HAT about 33 KB/s ([#26](https://github.com/tetsu97/klipper-phase-correction/issues/26)).
When the step data needs more, the queue on the host grows until the MCU
stops with `Timer too close`, typically a few seconds into a long move.
It is a band of speeds, not "fast": below it the steps compress well
enough, above `fade_start`/`fade_end` the correction is off.

Host→MCU data of a CoreXY serpentine, both motors on one MCU (Klipper
v0.14.0 batch mode; rotation_distance 40, 16 microsteps, harmonics 1, 2,
4 with H4 = 0.042 rad, no fade-out; ≥: batch mode cut the output short,
the real value is higher):

| speed | correction off | `compression_error` 2 µs (default) | 5 µs | 10 µs | 25 µs |
|---|---|---|---|---|---|
| 100 mm/s | 0.2 KB/s | 34 KB/s | 26 | 17 | 13 |
| 150 mm/s | 0.3 KB/s | ≥ 42 KB/s | 32 | 26 | 16 |
| 200 mm/s | 0.4 KB/s | 51 KB/s | ≥ 33 | 30 | 17 |
| 294 mm/s | 0.6 KB/s | ≥ 61 KB/s | 50 | 37 | 25 |

Finer microsteps make more steps per mm and more data; a 1.8° motor with
`rotation_distance` 40 at 16 microsteps is 80 steps/mm.

**What a looser `compression_error` costs:** each step may land up to
that time off, which is (tolerance × speed) in position. At 150 mm/s,
10 µs allows 1.5 µm against a correction of a few µm; 25 µs (stock
Klipper) removes most of the correction at that speed.

**What the plugin tells you:** `PHASE_CORRECTION_VERIFY` measures the
host→MCU bytes of each stroke, prints what the correction adds per speed
for each MCU (`link to MCU ...`, all corrected motors on it turning) and
warns when that passes 60 % of what the link carries (CAN: 33 KB/s per
Mbit/s, USB 500, UART baud / 10 x 90 %). The panel shows the same warning
in the verification view. An MCU that is itself the USB-CAN bridge
(`CANBUS_BRIDGE` in its firmware) talks to the host over USB, not over the
CAN bus, and counts as USB. The verification measures at
`compression_error` (the link guard holds it during measurements, unless
a severe send backlog forces it up; the run then warns).

**What the plugin does about it:** while printing, the link guard
coarsens the compression of the corrected motors on a link that cannot
keep up, up to the stock 25 µs, and lowers it again when the load drops
([troubleshooting](troubleshooting.md#while-printing)). You keep most of
the correction where the link would otherwise stop the printer, and all
of it where the link keeps up. If it raises the tolerance often
(`PHASE_CORRECTION_STATUS`: raised N % of the time), the steps below get
the full correction back.

**What to do on a slow link**, in this order:

1. USB instead of CAN for the MCU with the corrected motors, if you can
   (or that MCU as the USB-CAN bridge).
2. `fade_start`/`fade_end` below the speed where the warning starts (you
   keep the full correction below it).
3. `compression_error: 0.00001` (10 µs), then verify again: the correction
   gets coarser at high speed, the data rate drops by about a third.
