# Configuration reference

Only `steppers` is normally needed. Everything else has defaults derived from
the hardware.

```ini
[phase_correction]
steppers: stepper_x, stepper_y
#   Motion steppers to correct. Each needs a Trinamic driver with register
#   access. Default: stepper_x, stepper_y

#groups: auto
#   Motor groups: motors that always turn together (AWD: stepper_x and
#   stepper_x1, stepper_y and stepper_y1) are calibrated and verified as
#   one unit and get the same correction (see hardware.md, AWD). "auto"
#   groups the motors of one rail (same name with a number appended) that
#   move the toolhead identically; "none" turns grouping off; or list them:
#   "stepper_x+stepper_x1, stepper_y+stepper_y1". List every motor of a
#   group in steppers: a partner left out gets no corrected pulses, and
#   the listed motor then compensates the whole belt alone. A stepper
#   defined but not wired to a motor (spare driver sockets) can be left
#   out.

#accel_chip:
#   Accelerometer for all measurements, e.g. "adxl345 toolhead". Default:
#   from [resonance_tester], chosen per motor axis (see hardware.md).
#accel_chip_stepper_y:
#   Accelerometer for one motor (accel_chip_<stepper>), e.g.
#   "adxl345 bed" for a bed slinger's Y motor; before accel_chip.

#harmonics: 1, 2, 4
#   Harmonics of the electrical period to correct (H4 = 4 cycles per
#   electrical period = one per full step), at most 8 distinct values,
#   each 1..16. On the tested hardware 3 and 6 gave nothing measurable.
#   8 was in the default until 0.13.0-beta.8: it removed 0-1 % of the
#   motor vibration on both test printers but made the corrected step
#   stream about a quarter denser (more step commands for the MCU, see
#   hardware.md). Add it (1, 2, 4, 8) when your verification shows H8. A
#   profile with H8 tables still loads; without 8 here they are ignored.
#harmonics_stepper_y: 1, 2
#   Harmonics of one motor (harmonics_<stepper>; "stepper a0" of
#   generic_cartesian: harmonics_stepper_a0): a selection from `harmonics`.
#   Default: all of `harmonics`. For motors that turn together (an AWD
#   pair, a dual-Y gantry) give it for the first motor of the group; it
#   holds for the whole group. See "Harmonics per motor" below.

#auto_enable: True
#   Enable at startup when a profile exists (with work right after a
#   restart: at the end of the first homing). Motors whose fingerprint does
#   not match the current driver setup stay uncorrected. The driver setup is
#   checked again every few seconds while the printer stands still and no
#   G-code command runs (not during a print or inside a macro): a later
#   SET_TMC_CURRENT / SET_TMC_FIELD that changes the fingerprint switches
#   the correction off for that motor (and on again when the setup matches
#   again), with a console message. A macro that lowers the current and
#   restores it before it ends (sensorless homing) does not count.

#results_dir: <directory of printer.cfg>/phase_correction
#   Where reports (JSON, PNG for calibration/verification) are written.
#   Old reports are not deleted (50-270 kB each); remove them by hand. The
#   web panel only finds reports inside the config directory.
#profile: <results_dir>/profile.json
#   Calibration profile (tables + driver fingerprint). Overwritten by every
#   calibration and by PHASE_CORRECTION_SAVE.

# --- calibration motion (all can be overridden per command) ---------------
#calibration_center:
#   X, Y of the calibration moves. Default: the first [resonance_tester]
#   probe point, else the middle of the axis limits.
#calibration_z_height:
#   Z during calibration. Default: [resonance_tester] probe point Z,
#   else 20.
#calibration_speeds:
#   Motor speeds (mm/s, comma separated, at most 31). Default: electrical
#   frequencies 12.5..350 Hz x electrical period, 14 points (= 10, 14.5,
#   20, 30, 40, 52, 64, 80, 100, 120, 150, 180, 220, 280 mm/s for 1.8 deg
#   motors with rotation_distance 40).
#verify_speeds:
#   Same for PHASE_CORRECTION_VERIFY. Default: 12.5..350 Hz, 10 points
#   (10, 14.5, 21, 30.4, 44, 63.7, 92.2, 133.5, 193.4, 280 mm/s: a
#   constant ratio of about 1.45).
#calibration_max_speed: 250
#   Toolhead speed limit (mm/s, above 10) of calibration and verification;
#   faster speeds are skipped. The printer's max_velocity also applies. The
#   speeds above are motor speeds: on CoreXY the toolhead runs at motor
#   speed x 0.71 while one motor runs. See calibration.md "Choosing the
#   speeds"; above the highest calibrated speed the correction fades out.
#calibration_accel: 4000
#   Acceleration of the measuring moves, in motor mm/s^2, capped so the
#   toolhead stays within the printer's max_accel.
#calibration_travel_speed: 150
#   Speed of positioning moves (mm/s).
#calibration_margin: 10
#   Distance (mm) kept from the axis limits. Config only (no command
#   parameter).
#calibration_model: table
#   How measured points become tables: table (one point per speed) or
#   static (H1/H2 constant per direction, H4/H8 tables). On the test
#   printer static was slightly worse. See calibration.md.
#end_prompt: True
#   After a calibration or verification, show the result as a pop-up
#   (Klipper's action:prompt: Mainsail, Fluidd and KlipperScreen) with a
#   Verify / Disable button. False: console messages only.
#plot_theme: light
#   Colours of the report PNGs: light or dark (for a dark interface).
#   Also in the web panel (Settings, Advanced), which redraws the recent
#   PNGs when it changes; or PHASE_CORRECTION_PLOT THEME=dark.
#keep_raw: False
#   Keep the raw accelerometer data of every measurement (RAW=1 on each
#   command) as raw-<type>-<session>.npz next to the report, for a later
#   analysis with tools/raw_lockin.py. About 5-15 MB per calibration;
#   at most 160 MB are held per run. Old files are not deleted.
#startup_notes: True
#   Print driver advice in the console after every Klipper start (for
#   example stealthChop below a speed). False: only in klippy.log and
#   PHASE_CORRECTION_STATUS. Warnings that switch the correction off always
#   show. Also in the web panel (Settings, Advanced).
#live_speed: 40
#live_strokes: 24
#   Defaults of PHASE_CORRECTION_LIVE (motor mm/s, strokes 2..400).
#vibration_test: auto
#   Tool of PHASE_CORRECTION_VIBRATION_TEST and the panel's Vibration test
#   button: shaketune, wobblescope, or auto (Wobblescope when its daemon
#   answers on the printer, else Shake&Tune). docs/shaketune.md.

# --- runtime behaviour (advanced; defaults scale with the motor) -----------
#speed_min:
#speed_full:
#   The correction fades in between these motor speeds (mm/s). Below
#   speed_min it is exactly zero (standstill, slow probing). speed_full
#   must be above speed_min. Homing and probing moves are never corrected
#   (since 0.12.0), at any speed.
#   Default: 0.625 Hz and 3 Hz electrical (0.5 and 2.4 mm/s at a 0.8 mm
#   electrical period; 2.5 and 12.5 Hz before 0.13.1).
#blend_band:
#   Speed band (mm/s) around zero where the positive and negative direction
#   tables are blended. Default: 3 Hz electrical (2.4 mm/s; 12.5 Hz before
#   0.13.1).
#fade_start:
#fade_end:
#   The correction fades out between these motor speeds. Default: 1.05x
#   and 1.25x the highest calibrated speed of that motor. Give both, or
#   set both to 0 to disable the fade-out.
#compression_error: 0.000002
#   Step compression tolerance (s) of corrected steppers while the
#   correction is attached, 0.0000005..0.000025 (stock Klipper: 0.000025).
#   The correction moves each step by (shift / speed): about 60 us at
#   20 mm/s but only 4-5 us at 280 mm/s, less than the stock tolerance,
#   which would flatten it at high speed. The finer tolerance makes the
#   host send about 10x more step data for these motors (20-40x with H4
#   at 130-260 mm/s). The link guard (below) raises it by itself while a
#   link cannot keep up.
#link_guard: True
#   Watches the link of every MCU with a corrected motor (a CAN bus with
#   all its MCUs counts as one link) and coarsens the step compression of
#   those motors (up to the stock 25 us) while the link cannot carry the
#   step data, instead of a "Timer too close" shutdown; it comes back down
#   when the load drops. It reacts to the data rate (link_budget, CAN and
#   UART) and to a lasting send backlog on the host (every link). Measurements
#   run at compression_error unless a severe backlog forces it up (the run
#   warns). A group of motors on several links uses the largest of their
#   tolerances. PHASE_CORRECTION_STATUS shows its state. See
#   troubleshooting.md, "Timer too close".
#link_budget: auto
#   Step data rate (bytes/s) the guard keeps each CAN bus and UART MCU
#   below. auto: 85 % of what the link carries: 33 KB/s per Mbit/s of CAN
#   bus speed (CANBUS_FREQUENCY of the firmware; the slowest MCU on the
#   bus), baud / 10 x 90 % for UART. USB and the USB-CAN bridge MCU itself
#   have no rate budget (backlog only). A number applies to every CAN bus
#   and UART MCU; 0 = no rate budget (backlog only). In batch mode
#   (klippy -o) auto means no guard; a number still acts there.

#debug: False
#   Enables PHASE_CORRECTION_SET / _TABLE / _REF / _DIRECT_TEST (manual
#   tables, batch tests); see below.
```

### Settings from the web panel

The measurement settings (`calibration_speeds`, `verify_speeds`,
`calibration_max_speed`, `calibration_accel`, `calibration_travel_speed`,
`calibration_margin`, `calibration_center`, `calibration_z_height`,
`calibration_model`, `accel_chip`, the per motor accelerometers
(`motor_accel_chips`, in `printer.cfg` the `accel_chip_<stepper>` lines),
`keep_raw`, `startup_notes`, `live_speed`, `live_strokes`,
`vibration_test`) can also be changed in the web panel's **Settings** tab or
with `PHASE_CORRECTION_SETTINGS`. They are saved in
`<results_dir>/settings.json` and apply from the next measurement, without
a restart. Order: a command parameter (e.g. `SPEEDS=`) > the panel's
setting > `printer.cfg` > the default. A value equal to `printer.cfg` is
not stored; *Reset all* (or `PHASE_CORRECTION_SETTINGS RESET=1`) removes
them all. A broken or invalid `settings.json` is ignored with a warning,
it never stops Klipper. Everything that changes the correction itself
(steppers, harmonics, fade, ...) stays in `printer.cfg`.

### Harmonics per motor

`harmonics` is the list for every motor. A motor can get a shorter one
with `harmonics_<stepper>`, when a harmonic helps on one motor and not on
another. Issue #35 (NSO2, Cartesian: one X motor, two Y motors with their
own correction each, `SPLIT=1`): H4 took X from −89 % to −94 % of the
motor vibration (at 50 and 60 mm/s from −60 to −92 % and from −44 to
−83 %), and did nothing for the Y pair:

```ini
[phase_correction]
steppers: stepper_x, stepper_y, stepper_y1
harmonics: 1, 2, 4
harmonics_stepper_y: 1, 2
#   stepper_x: 1, 2, 4 (all of harmonics)
#   stepper_y and stepper_y1 (one group): 1, 2
```

* The list is a selection from `harmonics`; a harmonic that is not there
  is refused at start (add it to `harmonics` first), and so is the
  option for a stepper that is not in `steppers`.
* Motors that turn together are calibrated together and have one list.
  Give it for the group's first motor (the one `PHASE_CORRECTION_STATUS`
  names first in `motor group ...`); for another motor of the group it is
  refused with the name of the option to use.
* Every calibration measures a motor with its own list: the normal one,
  `SPLIT=1`, `WARM=1`, `MERGE=1` and the speeds added between calibration
  speeds. `HARMONICS=` on the command selects within each motor's list
  and is refused when it leaves a selected motor nothing. `JOINT=1` is
  refused while any `harmonics_<stepper>` is configured (below).
* A harmonic outside a motor's list has no table on that motor, so it is
  not corrected there. After a restart with a shorter list the profile's
  table for it is not loaded (`STATUS` and the panel say so in a note);
  the next calibration of that motor removes it from the profile. Until
  then a save keeps it in the file together with the calibration it came
  from (driver setup, report), so taking the line out again brings the
  table back without a new calibration. "Until then" means: the motor's
  tables are still the loaded ones, of the same calibration and model; a
  new calibration or a `PHASE_CORRECTION_REFIT` with another model drops
  the table even when it arrives at the same points, and so does
  `PHASE_CORRECTION_CLEAR` of the motor. (This applies while a
  `harmonics_<stepper>` is configured; without one a harmonic left out
  of `harmonics` is kept as before.)
  `MERGE=1` into a calibration that still measured the harmonic is
  refused: calibrate that motor in full once.
* Lists per motor and `JOINT=1` do not mix. A `JOINT=1` calibration
  solves each harmonic over the motors together, and a motor's list would
  take or leave one motor's part of it. While any `harmonics_<stepper>`
  is configured (for whichever motor):
  * every motor with tables from a `JOINT=1` calibration shows a profile
    mismatch in `STATUS` (`harmonics_<stepper> cannot be combined with
    tables from a JOINT=1 calibration: remove the override, or
    recalibrate without JOINT`) and its correction stays off;
  * `JOINT=1` is refused, and so is everything that would measure for or
    change those motors' tables: a calibration of them (also `MERGE=1`,
    `WARM=1`), `PHASE_CORRECTION_REFIT`, `PHASE_CORRECTION_TRIM` and a
    `VERIFY ARMS=file:` arm with joint tables;
  * a save writes their entries exactly as they were loaded.

  So taking the `harmonics_<stepper>` lines out again gives back the
  profile as it was. To keep the lists instead, clear the joint tables
  (`PHASE_CORRECTION_CLEAR STEPPER=<motor>` clears all motors of that
  joint calibration) and calibrate those motors without `JOINT=1`.
* A speed where none of a motor's harmonics is within the accelerometer's
  band gets no strokes for that motor (with only H4, the fast speeds). It
  stays a speed of the plan, so the tables are the same as if the strokes
  had run. A motor (with `JOINT=1`: a run) without any measurable speed is
  refused before anything moves.
* `PHASE_CORRECTION_VERIFY ARMS=h4` (or `h1+h4`) is refused when a
  selected motor does not have H4 in its list: verify the motors that
  have it with `STEPPER=`.
* Going back to 0.15.2: see the changelog.
* The verification, `PHASE_CORRECTION_TRIM` and the live view count a
  motor's own harmonics as its motor vibration. The verification still
  measures every harmonic of `harmonics` on every motor and, for a motor
  with a shorter list, also says the change with the others counted, so
  two lists can be compared on the same numbers (see
  [calibration.md](calibration.md#phase_correction_verify)).


## Debug commands (`debug: True`)

For tests only; they change the live tables without a calibration and are
refused while printing.

| Command | |
|---|---|
| `PHASE_CORRECTION_SET STEPPER= H= [DIR=POS\|NEG\|BOTH] MAG=<rad> [PHA=<rad>]` | one constant (speed-independent) correction for one harmonic; `MAG=0` clears it |
| `PHASE_CORRECTION_TABLE STEPPER= H= [DIR=] SPEEDS=.. MAGS=.. PHAS=..` or `... CLEAR=1` | a full speed table for one harmonic |
| `PHASE_CORRECTION_REF STEPPER= MSCNT=0..1023` | replace the hardware angle reference by a fixed one (batch mode without drivers) |
| `PHASE_CORRECTION_DIRECT_TEST STEPPER= CONFIRM=1 [CURRENT=0.5]` | Experimental, TMC5160 only, **moves one motor**: bench test of the driver's direct mode (coil currents written over SPI, `XTARGET`). Research for a future MCU-side current control, not a feature. `CURRENT` 0.2–0.7 A RMS with IHOLD = IRUN, at standstill; checks the coil mapping, entry/exit without a jump and that MSCNT keeps counting STEP pulses. Report `direct-<date>.json`. Afterwards run `G28` before printing; the configured run/hold currents are restored. If it stops with an error, restart Klipper (`FIRMWARE_RESTART`) and home before using the printer. |

## Example: Voron Trident (tested)

```ini
[phase_correction]
steppers: stepper_x, stepper_y

[resonance_tester]
accel_chip: adxl345
probe_points: 150, 150, 20
```

## Example: bed-slinger (cartesian, untested)

```ini
[phase_correction]
steppers: stepper_x, stepper_y
calibration_max_speed: 200

[resonance_tester]
accel_chip_x: adxl345 toolhead
accel_chip_y: adxl345 bed
probe_points: 110, 110, 20
```

Without these lines in `[resonance_tester]` (or to use other chips), set
them for phase correction only:

```ini
[phase_correction]
accel_chip_stepper_x: adxl345 toolhead
accel_chip_stepper_y: adxl345 bed
```
