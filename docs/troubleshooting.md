# Troubleshooting

## At startup

**"phase_correction: profile does not match the current driver setup,
correction off for stepper_x: ..."**
Something the fingerprint records changed since the calibration: driver
type, microsteps, interpolation, run current (more than 2 %), chopper,
stealthChop or CoolStep settings, the microstep table, step distance or
direction. The message lists the differences. Only the listed motors (and
the other motors of their group) stay uncorrected; the others work. Either:

* restore the old settings;
* recalibrate the changed motor: `PHASE_CORRECTION_CALIBRATE STEPPER=<name>`;
* if you know the change is harmless, `PHASE_CORRECTION_ENABLE FORCE=1` to
  use the calibration anyway (until the next restart), and
  `PHASE_CORRECTION_SAVE ADOPT=1` to record the current setup in the
  profile. `ADOPT=1` applies to **every** motor with tables; read all
  listed differences first.

The check runs at startup and again while the printer stands still and no
G-code command runs, so the message also appears after a `SET_TMC_CURRENT`
or `SET_TMC_FIELD` (from the console or a macro) that changed a recorded
setting and left it changed. A macro that changes the current for a while
and restores it before it ends (a sensorless `homing_override` at a homing
current) is not seen. A change made during a print is noticed when the
print has ended.

**"phase_correction: this print runs without the correction so far (...)"**
The correction is switched on a moment after Klipper starts, while the
printer stands still. When a homing or a print follows the restart at once,
it is switched on at the end of the homing, or as soon after it as every
calibrated motor's setup matches the profile (in the middle of a move it
fades in). The message appears after a minute of a print without it and names
what does not match; once it is on, the console says so. A setup that
really differs needs one of the steps above: until the print ends the
correction then stays off for all motors, because in the middle of a macro
a lasting difference cannot be told from a homing current.

**"angle offset to stepper_y changed by ... rad since the calibration"**:
a motor pair whose tables depend on the angle between its motors (opposite
`dir_pin` senses, or a joint calibration) after a driver started again
(power cycle) or a motor moved alone. Below 20 % of the pair's correction
it is only a note and the correction stays on; above it the pair is
switched off. Recalibrate after a power cycle and homing, or
`PHASE_CORRECTION_SAVE ADOPT=1` to accept the new angle (it also records
the current driver setup of every motor). See
[hardware.md](hardware.md#awd).

After a manual `PHASE_CORRECTION_DISABLE`, a plain `ENABLE` is refused
while any motor mismatches ("profile does not match the driver setup
(...)"); restart Klipper to get the startup behaviour back.

**"phase_correction: profile not loaded (...) - correction off"**
The profile file is damaged, from a newer plugin version, not a profile, or
contains values outside the safe limits. Klipper starts normally with the
correction off. Fix or delete the file, or recalibrate.

**"driver setup: stepper_x: TOFF=1 with TBL=1 ..."**
The chopper off time `TOFF=1` is allowed only with a blank time `TBL` of 2
or more (TMC2209 Rev 1.09 p.34 and the other current TMC data sheets; the
TMC2660 needs `TBL` 1 or more).
klipper_tmc_autotune computes exactly that 1/1 pair on some drivers
(TMC2209 at its default target frequency). With autotune, set `tbl: 2` in
its `[autotune_tmc stepper_x]` section (autotune rewrites the `[tmc...]`
values at every start; the note names the section when autotune is
loaded); without it, `driver_TBL: 2` (or `driver_TOFF: 3`) in the
`[tmc...]` section. Restart and recalibrate. The note is a data-sheet check; whether
the pair weakens the correction on your printer is not measured.

**"driver setup: stepper_x: stealthChop below N mm/s ..."**
The driver switches between stealthChop (below) and spreadCycle (above)
at this speed: `stealthchop_threshold` in the `[tmc...]` section, or a
value set by klipper_tmc_autotune or `SET_TMC_FIELD` (the note reads the
driver's registers). The motor error is
different in the two modes, and the correction moves the step rate a few
percent up and down, so close to the threshold the driver may switch back
and forth. Calibrate and print in one mode: spreadCycle (leave
`stealthchop_threshold` unset; `0` means stealthChop at a standstill only,
also fine) is what the plugin is tested with.

**`driver info: multistep_filt with dedge ...` (PHASE_CORRECTION_STATUS)**
Nothing to do. TMC2208/2209 only: Klipper switches on the step filter and
stepping on both edges, a pair the data sheet advises against. No effect on
the correction is known. It is a remark in the status and klippy.log, not a
console warning (until 0.16.0 it was one).

**Klipper does not start: a configuration error from `phase_correction`**
The section itself cannot work, so Klipper stops until it is fixed or
removed (comment out `[phase_correction]` to get the printer back):

* "this Klipper/Kalico is too old" / "unsupported firmware": the plugin
  needs the step generator of Klipper v0.14+ (`master` since
  `v0.13.0-283`) or Kalico v2026.11+. The message shows the version that
  runs; the oldest versions are in [hardware.md](hardware.md#firmware). Kalico's `bleeding-edge-v2` branch
  has it since its sync of October 2026: update the branch in the Mainsail /
  Fluidd update manager (it restarts Klipper), or `git pull` in
  `~/klipper` and then `sudo systemctl restart klipper` (`RESTART` does not
  load new host code).
  Danger Klipper and other forks without it are not supported; see
  [hardware.md](hardware.md#firmware);
* "needs a Trinamic driver with register access": see
  [hardware.md](hardware.md). Standalone and STEP/DIR-only drivers cannot
  be supported because the electrical angle is unknown;
* "unknown stepper": a name in `steppers:` is not a motion stepper;
* "speed_full ... must be above speed_min".

**`phase_correction: C build failed` in `klippy.log`**
The helper could not be compiled. Usual causes: `gcc` missing
(`sudo apt install gcc`), the plugin directory not writable by the Klipper
user, or the firmware's chelper headers changed incompatibly (then update
the plugin). Re-running `install.sh` does not fix it by itself.

**"phase_correction DISABLED: stepper_kinematics layout mismatch"**
The firmware's internal struct changed. The printer runs stock (`broken` in
the status). Update the plugin, or remove the section until it supports
that firmware version.

## Angle reference

**`PHASE_CORRECTION_STATUS` shows "reference unknown"**
The firmware has not yet read the driver phase. This happens before the first
motor enable after a restart. Home the printer and it becomes "ok".

**`PHASE_CORRECTION_STATUS` shows "reference MSCNT mismatch"** / **"stepper_x1:
no electrical angle reference (MSCNT does not match the tracked phase)"**
The driver's microstep counter disagrees with the phase the firmware
tracks, so that motor is not corrected (and CALIBRATE / VERIFY refuse to
start). Once, after a glitch, it recovers on its own when the next check
(homing, ENABLE) matches again; `FIRMWARE_RESTART` re-reads everything. If
it stays, the usual causes are:

* **A `cs_pin` / `uart_pin` that reads another motor's driver.** The
  `[tmc...]` section then compares the steps of one motor with the counter
  of another. Within an AWD pair turning the same way (`stepper_x` /
  `stepper_x1`) that stays unnoticed as long as both motors move together,
  and shows up as soon as one moves alone (motors_sync, an endstop per
  motor); with a driver of another belt it shows almost at once (this
  message, or "runs against the steps" below when the directions differ).
  Match each driver's `cs_pin` / `uart_pin` to the slot of its
  `step_pin` / `dir_pin`. `klippy.log` then shows `Stepper stepper_x1
  phase change (was .. now ..)` at homing.
* The driver loses power after Klipper started (a separate or
  relay-switched motor supply, an undervoltage): its counter restarts at
  0 while Klipper keeps the old phase. Power the motors before Klipper
  starts or run `FIRMWARE_RESTART` after switching them on.
* `microsteps` / `interpolate` differ between the motors of a pair.

`PHASE_CORRECTION_STATUS MSCNT=1` after `G28` shows the error per motor;
post it with `klippy.log` if none of the above fits.

**"the driver's microstep counter (MSCNT) runs against the steps"**
Two reads of the driver's counter at a standstill moved the opposite
way to the steps between them. The `[tmc...]` section talks to a
different driver than the `[stepper...]` section with the same name
drives:

* `cs_pin` (SPI) or `uart_pin` (UART) swapped, most often between the
  two motors of an AWD pair. The printer still runs, because both
  drivers of a pair get the same current and settings, but each section
  reads its partner, whose counter runs the other way. Match each
  driver's `cs_pin` / `uart_pin` to the motor slot of its
  `step_pin` / `dir_pin` (your board's pin diagram or the example
  config of the board).
* Possibly also a direction inverted inside the driver
  (`driver_SHAFT: 1`): invert it with `dir_pin: !...` instead.

Kalico and Klipper show the same thing in `klippy.log`: `Stepper
stepper_x phase change (was .. now ..)` at every homing, also without
this plugin. The motor stays uncorrected until a later read matches
the steps again (after the fix: restart and home).

**"the driver's microstep counter (MSCNT) does not move with the steps"**
Two reads of the counter at a standstill gave the same value although the
motor moved between them. A healthy driver's counter always follows the
steps, so the `[tmc...]` section is not looking at the driver that turns
this motor. It may also have passed as "reference ok" before: Kalico and
Klipper take their phase offset from the same counter at every homing, so
a counter that never moves always "matches". `klippy.log` shows `Stepper
stepper_x phase change (was .. now ..)` with a different value at every
homing. The message names the likely cause from the driver's `IOIN`
register:

* **"reads do not come back from the driver"** (`IOIN` 0 or all ones):
  no valid answer from the driver. Usual suspects: the driver's data
  output (SDO, MISO on the SPI bus) or `cs_pin` wiring, the SPI pins in
  the config, or the module's logic side without power. Klipper reads the
  same way to catch overtemperature and shorts, so fix this before
  printing at high current.
* **"although the driver answers"**: `cs_pin` / `uart_pin` reach a working
  driver, but not the one wired to this motor's `step_pin` / `dir_pin`
  (an empty or other slot, an external module wired to other pins).

To check by hand: home, `DUMP_TMC STEPPER=stepper_x`, move the axis a few
mm, `DUMP_TMC STEPPER=stepper_x` again. `MSCNT` must change, and `IOIN`
shows the chip version (`0x30` on a TMC5160, `0x21` on a TMC2209, `0x40`
on a TMC2240).

**`PHASE_CORRECTION_STATUS MSCNT=1` shows a non-zero error**
The angle reference is wrong. Report it with `klippy.log`. Possible causes:
the driver was reset while running (power glitch), or a driver with an
unusual direction setup. `FIRMWARE_RESTART` re-reads everything.

## Measurements

**"home all axes first (G28)"**
The measurements need X, Y and Z homed.

**"stepper_x: no electrical angle reference (motor not enabled?)"**
Home first; the reference is read when the motor is enabled.

**"phase correction: not while printing"**
A print is running or paused. Finish or cancel it first.

**"no accelerometer found - set accel_chip ..." / "accelerometer '...' not found"**
Choose it in the web panel (**Settings** > *Accelerometer*, for all motors
or per motor), or set `accel_chip:` / `accel_chip_<stepper>:` in
`[phase_correction]` (e.g. `adxl345 toolhead` for a named chip), or pass
`ACCEL_CHIP=`. The panel's Profile card shows which chip each motor uses
and where that comes from; see [hardware.md](hardware.md#accelerometers).

**"calibration centre X=... is outside ..."**
`calibration_center` or `CENTER_X`/`CENTER_Y` lies outside the axis limits
minus `calibration_margin`.

**"WARNING stepper a0 + stepper a1: the correction (on) makes H1 at ... worse than off"**
VERIFY found a harmonic that is clearly larger with the correction than
without it: the motor's own error at that harmonic is no longer what was
calibrated, so the table adds a wrong correction instead of cancelling.
The usual cause on a motor pair (AWD: two motors on one belt or axis) is
that the two rotors are not mechanically aligned with their electrical
angle: about half an electrical period apart. When the motors are
enabled, the pair snaps to one of two positions and stays preloaded
against itself, one way or the other. Each state has its own H1 and H4
and its own response, so a calibration made in one state does not fit
the other. Seen on Phoenix (pair a, 5. 12. 2026): ten enables in a row
(Klipper restarts and `M84` + `G28` alike) alternated exactly between
the two states; H1 without correction at 40 mm/s was 3.8-4.7 um in one
and 0.8-1.0 um in the other (phase about 90 degrees apart), H4 at 30
mm/s 3x different, and the calibrated table raised H1 2-4x in the other
state. Pairs b and y of the same printer did not change.

What to do:

If the printer has `motors_sync` (MRX8024): it measures and saves the
offset between the two motors of a pair, but applies it only with
`SYNC_MOTORS RESTORE_SYNC=1` (or a new `SYNC_MOTORS`). Without that call
after every power-on and motor enable, the drivers start at the same
microstep and the pair flips as above (Phoenix MINI, 5 Dec 2026). Call it in
your homing macro after `G28` (before `PHASE_CORRECTION_*`), check that
the state no longer changes, then recalibrate the pair. Versions of this
plugin before 0.12.0 (the homing fix) also shifted a synced
pair a little at every `G28`; update first.

Without motors_sync:

1. Check: `M84`, `G28`, `PHASE_CORRECTION_VERIFY STEPPER=<motor>
   SPEEDS=20,30,40 REPEATS=2`, three or four times. If the warning comes
   and goes, it is this.
2. Align the pair mechanically (the usual AWD procedure): `G28`, park the
   toolhead in the middle, keep the motors enabled (raise
   `idle_timeout` if needed), loosen the grub screws of one motor's
   pulley, move the carriage gently by hand a little each way so the
   belt settles, tighten the screws again. Both rotors now sit where
   their drivers hold them, and the drivers keep that relation after
   every power-on.
3. Repeat the check (the state should no longer change), then
   recalibrate the pair.
4. If the warning stays without changing between enables, recalibrate
   that motor. Report anything else with the `verify-*.json` files (the
   rows keep the complex lock-in `z_h`).

**"stepper_x: no usable calibration speed"**
Every speed of the run was skipped (CALIBRATE, VERIFY and LIVE plan their
strokes the same way); the message gives the reason for the lowest one,
the console has a "skipping" line per speed. Usually there is not enough
straight travel around the centre the strokes start from:

* The centre is `calibration_center`, or `CENTER_X`/`CENTER_Y` of the
  command; without them the first `probe_points` entry of
  `[resonance_tester]`, else the middle of the axis limits. A probe point
  near an edge leaves no room: set `calibration_center` to the middle of
  the bed.
* `calibration_margin` (default 10 mm) is kept from the axis limits on
  both sides. Each stroke of a CoreXY motor runs diagonally, so the room
  in X and in Y both count.
* Very low `ACCEL=` / `calibration_accel` makes the ramps long.

If the reason is the speed ("toolhead speed ... > max_velocity"), lower
the speeds or raise `MAX_SPEED=` / `max_velocity`.

**"stepper_x: skipping 280 mm/s - ..."**
That speed does not fit: either the toolhead speed is above `MAX_SPEED` /
`max_velocity`, or there is not enough travel on this bed. For travel:
raise `ACCEL=`, set `CENTER_X`/`CENTER_Y` to the middle of the free area,
lower `calibration_margin`, or accept it. Unmeasured top speeds are not
corrected.

**"no accelerometer data from [adxl345] (N samples in 0.4 s)"**
The accelerometer was read for a moment at standstill before any motion
and delivered nothing. Check it with `ACCELEROMETER_QUERY` and its wiring
/ MCU; with several chips, check that the right one is used (`ACCEL_CHIP=`).
"delivers only N samples/s" means the data is too sparse to measure the
motor harmonics (a chip configured for a low rate, or a lossy connection).

### Axes check warning
"WARNING: stepper_x: the motor harmonics are 2.3x stronger across the
motor's direction than along it ... axes_map ... may be wrong". The
strokes without correction are split into three directions: along the
motor's toolhead direction (on CoreXY the diagonals), across it and Z. The
motor error acts along the motor, so a working setup has most of it
there. Check the accelerometer's `axes_map` (e.g. with
`ACCELEROMETER_QUERY` while you tilt or push the toolhead along +X: the X
reading should change in the positive direction), fix it, restart and
calibrate again. A loose accelerometer mount or a toolhead that rocks
around its carriage can also cause it; then the warning stays with a
correct `axes_map`. The numbers are in the report under `axes_check`.

The ratios are taken over all strokes without correction, so the strong
low-speed strokes count most. On the test printer (raw data of a
verification, every one of the 48 possible `axes_map` values replayed)
the correct maps gave at most 0.92, and every wrong map that changes the
measurement at least 1.62 on one of the motors, also all mix-ups with Z.
Swapped X and Y on CoreXY are not reported: the motor diagonals map onto
themselves (or their negative), which does not change the measurement. A
toolhead with very strong Z vibration can still hide a Z mix-up, so a
quiet check is a good sign, not a proof.

**"cruise too short (N samples)"**
The accelerometer delivered too few samples for one move. Check that the
chip streams (`ACCELEROMETER_QUERY`) and that the bed is big enough for the
speed.

**"stepper_y has no calibration to verify (use STEPPER=)"**
VERIFY needs a loaded calibration for every verified motor. Verify the
calibrated motor only with `STEPPER=`.

**Many "(skip)" points**
Some are normal: on the test printer 55–63 of 84 points per motor are
accepted, the skipped ones are mostly tiny harmonics. Much fewer accepted
points mean low signal: check that the accelerometer is rigidly mounted and
that the right chip is used (the console prints it). On LIS2DW/LIS3DH
(1344–1600 Hz) high harmonics at high speed are above the band and are
always skipped.

**"note: CoolStep is on for stepper_x (semin=...)"**
CoolStep (`semin` > 0, e.g. from `[autotune_tmc]`) may lower the coil
current under light load, and the motor error changes with the current.
The measurements record `CS_ACTUAL` and add a second note ("CoolStep
lowered the coil current ...") only if it really dropped. Recommended
either way: with `[autotune_tmc]` set `semin: 0` in that section (a
`driver_SEMIN` line is overwritten by autotune); without it remove
`driver_SEMIN`. Restart and calibrate again. On TMC2209/2226 CoolStep
only works in stealthChop, so in spreadCycle there is no note; the
TMC2208/2225 have no CoolStep; on the TMC2660 the measurements read its
`SE` value instead of `CS_ACTUAL`.

**"note: the driver reported stealthChop while measuring: ..."**
The driver's own status bit said stealthChop during a measured cruise
(read about 4 times per second, every motor that has the bit). stealthChop
regulates the coil voltage, not the current, and the motor error then
depends on speed and temperature, so a calibration made in one mode does
not fit the other. Usual causes: `stealthchop_threshold` above the
calibrated speeds, or on TMC2224/2225/2209/2226 a SPREAD pin wired high,
which inverts the `en_spreadcycle` setting. Use spreadCycle
(`stealthchop_threshold` unset, SPREAD low) for the speeds you calibrate
and print at.

**Verification shows little change in "all vibration"**
Expected above ~100 mm/s, where frame resonances dominate. The "motor
harmonics" row is the one phase correction controls.

**Little or no improvement below 20 mm/s**
Calibrations of 0.15.2 and older started at 20 mm/s by default; below the lowest
calibrated speed the correction holds that speed's value, which can miss
or overshoot. Add the slow speeds (*Add speeds* in the panel's Calibrate
dialog, or `PHASE_CORRECTION_CALIBRATE SPEEDS=10,14.5 MERGE=1`); the
defaults start at 10 mm/s now. Points the probes cannot measure there
(weak probe response, below noise) stay held. Try the driver's microstep
table (`PHASE_CORRECTION_CALIBRATE_LUT`) if your driver has one.

**HTTP 504 or a timeout when calling commands via curl**
Moonraker's proxy or a reverse proxy times out before the measurement
ends. The command keeps running; use the console and check the status
before sending it again.

## PNG graphs

**The report has no PNG ("matplotlib missing", "no PNG", or a 404 page from
an older panel's PNG link)**
The PNG is drawn on the printer with matplotlib, which is optional. Check:
`~/klippy-env/bin/python -c "import matplotlib.pyplot"`. If that fails,
`~/klippy-env/bin/pip install matplotlib` (or `install.sh --matplotlib`),
then the panel's *Draw PNG* or `PHASE_CORRECTION_PLOT`; no restart needed.
`PHASE_CORRECTION_STATUS` also says when the PNG graphs are off.

**"PNG failed"**
The reason is the last line of `report.log` in the results folder (the
panel shows it and links the file); the lines above it hold the
traceback. Attach the file to an issue.

## Updates

**Moonraker does not offer an update (manual `git pull` works)**
Run `~/klipper-phase-correction/install.sh --check`. It checks the usual
causes and lets Moonraker look for an update once:

* Moonraker looks for updates by itself only every `refresh_interval`
  (default 672 h, four weeks). Press the refresh button in the update
  manager of Mainsail/Fluidd.
* `[update_manager phase_correction]` is missing in `moonraker.conf`
  (`install.sh --no-moonraker`, or the section was deleted): run
  `./install.sh` again.
* `origin:` in that section differs from the checkout's git remote:
  Moonraker marks the repo invalid. Use the remote (`git remote get-url
  origin`) and restart Moonraker.
* `git fetch` in the checkout fails (no network, or it asks for a login):
  Moonraker cannot fetch either. `./install.sh --check` tests it.
* Local changes in the checkout (`git status`): Moonraker does not update a
  modified repository.
* `channel: stable` or `beta` (the default since the update channels):
  Moonraker offers releases only, and only a release that comes after the
  commit you are on. On a commit past the newest release (e.g. after
  `--version main` or a `dev` period) the list stays empty until the next
  release; that is expected. `./install.sh --channel dev` follows every
  commit instead ([update channels](releasing.md)).

## While printing

**`Timer too close` / MCU overload at high speed, CAN (link guard)**
The correction needs the step data of the corrected motors at a fine
tolerance (`compression_error`, 2 µs). With H4 in the profile a CoreXY
sends 20-40x the stock amount between about 130 and 260 mm/s: 35-45 KB/s
for X and Y on one MCU. A CAN bus at 1 Mbit/s carries about 33 KB/s
through an MCP2515 HAT (the bus is never "1 MB/s" of payload: each 8-byte
frame costs ~130 bits). When the link falls behind, the host's queue grows
until a step arrives late and the MCU shuts down with `Timer too close`,
typically a few seconds into bed mesh travel or infill at 150-250 mm/s
while slower and faster moves are fine. `PHASE_CORRECTION_VERIFY` prints
the data rate per speed and MCU and warns from which speed it gets close
([link budget](hardware.md#link-budget)).

The link guard (`link_guard: True`, the default) is there for this: when
a link cannot keep up it coarsens the compression of the corrected motors
on it (log and console: `link ... step compression 2.0 -> 5.3 us`) and
lowers it again when the load drops. At 150 mm/s 5 µs still keeps about
85 % of the shift. It watches each CAN bus as a whole (all its MCUs share
it) against `link_budget` (auto: 85 % of 33 KB/s per Mbit/s), a UART MCU
against its baud rate, and on every link the host's send backlog. The
MCU that is itself the USB-CAN bridge talks to the host over USB and is
not limited. Over USB a backlog counts only when it lasts (0.25 s): the
first data of a new batch of moves is a short burst, not a slow link
(0.16.0 and older could report `cannot carry the full correction` and raise
the tolerance to 2.6 µs for some 5 s on it; harmless). `PHASE_CORRECTION_STATUS` and the panel's overview show the
current value, the peak, how much of the time it was raised, the rate and
the send backlog.

Normal on a busy CAN link: a few changes per minute between 2 and ~3.5 µs
as the print moves between fast and slow features. Tools that sample the
send queue once a second (`ready_bytes` in klippy.log `Stats` lines) often
show 1-3 KB on a busy, healthy link: steps leave the host in a chunk per
motion flush. The guard reads the queue just before each flush (what did
not get out in time) and counts it only when it stays over 1 KB while the
link is busy, or keeps growing. During calibration, verification and the
other measurements the guard holds `compression_error`, so that they
measure the correction as configured; only a severe backlog still raises
it, and the measurement then says so in its warnings.

It is a mitigation, not a guarantee: a link that cannot carry the data
even at the stock 25 µs (on Kalico, `high_precision_step_compress` also
limits how coarse the compression gets), or a host that falls behind for
other reasons, still stops with `Timer too close`. If it still happens:

* a lower `link_budget` (e.g. `20000`) reacts earlier (CAN and UART
  links only);
* `fade_start` / `fade_end` below the speed where the warning starts
  ends the correction below the dense band (e.g. `100` / `130`);
* run the MCU as the USB-CAN bridge or over USB;
* raise `compression_error` (e.g. `0.000005`, or `0.00001`) for coarser
  data at all speeds, then verify again.

## After an experimental command

**After `PHASE_CORRECTION_DIRECT_TEST`** (`debug: True` only)
Run `G28` before printing; the position may be off by up to two full steps.
If the command stopped with an error, run `FIRMWARE_RESTART` first so the
driver is reinitialised.

## Reporting a problem

* **Web panel (easiest, no account):** *Past tests* → tick the tests → **Report**
  (with nothing ticked: *Report a problem*). Fill in the printer and a title, tick
  `klippy.log` for an error, look at what is in it and send it **only to the developer**
  (private: the ZIP is deleted after 90 days or when you delete it, and the details in
  the developer's private issue are blanked then; GitHub keeps that issue's edit history,
  which only the developer can see) or **public on GitHub** (after the developer's check,
  without your contact). The panel replaces home directories, IP and MAC addresses,
  serial device names and the printer's host name in the text files, cuts the
  `printer.cfg` in `klippy.log` down to the motor, driver and accelerometer sections,
  and points out anything that looks like a password or token. Images are sent as they
  are: untick any that show something you do not want to send. You get a report code;
  mention it if you write about it. Details: [web panel](web_panel.md).
* **GitHub (results stay findable):**
  [open an issue](https://github.com/tetsu97/klipper-phase-correction/issues/new/choose).
  For a measurement use the *Test report* template; the link in the web panel's
  verification tab fills in the versions, motors and result of that report
  (they go to GitHub with the link when you open it; nothing else is sent).
* **Voron Discord:** the **klipper-phase-correction** thread in the **#voc_works** forum
  (VOC section) of the [Voron Discord](https://discord.gg/voron), for questions and quick
  results.

Attach (drag and drop into the issue or the Discord message; *Report* → *Save ZIP* in the
web panel packs the reports, the plugin's state and a cleaned `klippy.log` into one file):

| File | Where |
|---|---|
| `verify-*.json` / `calibration-*.json` (+ `.png`) | `printer_data/config/phase_correction/`, or *Past tests* in the web panel |
| `klippy.log` (zip it if it is big) | Mainsail: *Machine* → *Logs*; Fluidd: *Configuration* → *logs*; or `printer_data/logs/` |
| `report.log`, if a PNG is missing | `printer_data/config/phase_correction/` |
| The output of `PHASE_CORRECTION_STATUS` | the console |
| Printer, board, drivers, firmware (Klipper/Kalico version) | if the report does not have them already |

For an error, `klippy.log` from the same session matters most: it holds the traceback and
the MCU statistics. A result without improvement is as useful as a good one.

**Issues and Discord are public.** `klippy.log` contains your whole `printer.cfg`
including macros: search it for passwords, API keys and tokens (Telegram, Discord,
webhooks, MQTT) and delete those lines before you attach it. Never attach the whole
config folder or `moonraker.conf`.
