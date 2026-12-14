# Troubleshooting

## What this plugin does, and what it leaves alone

Stepper motors do not turn perfectly evenly, and that shakes the toolhead.
This plugin measures the unevenness once with the printer's accelerometer.
While printing, it shifts the timing of the step pulses a tiny amount so the
shaking cancels out. It does not change your driver settings. It only reads
them, because a calibration fits only the settings it was measured with.
Some messages mention a setting of Klipper or klipper_tmc_autotune. They
describe your configuration and are not bug reports against those projects.
The full text is in the
[README](../README.md#what-this-plugin-does-and-what-it-leaves-alone).

## How to read the messages

Console messages of the plugin start with one of three words:

| Prefix | Meaning | Do you need to act? |
|---|---|---|
| `info:` | Something worth knowing. Shown only in `PHASE_CORRECTION_STATUS` and `klippy.log`. | No. |
| `advice:` | A recommended or optional change. The printer and the correction work. | Your choice. |
| `WARNING:` | The correction is off, or a result is unreliable. The message ends with what to do. | Yes, if you want the correction. |

Advice notes at startup can be hidden from the console. Use **Startup
notes** in the web panel's **Settings** tab, or this line:

```ini
[phase_correction]
startup_notes: False
```

Hidden notes stay in `klippy.log` and in `PHASE_CORRECTION_STATUS`.

## Find your problem

**The correction is off**

* [Correction is off: a driver setting changed](#correction-is-off-a-driver-setting-changed)
* [Profile not loaded](#profile-not-loaded)
* [A print starts without the correction](#a-print-starts-without-the-correction)
* [Motor group: angle offset changed](#motor-group-angle-offset-changed)
* [Correction disabled: firmware mismatch](#correction-disabled-firmware-mismatch)
* [`PHASE_CORRECTION_ENABLE` is refused](#phase_correction_enable-is-refused)

**A note about a driver setting**

* [Advice: stealthChop below a speed](#advice-stealthchop-below-a-speed)
* [Advice: CoolStep is on](#advice-coolstep-is-on)
* [Info: chopper off time 1 with a short blank time](#info-chopper-off-time-1-with-a-short-blank-time)
* [Info: step filter with double-edge stepping](#info-step-filter-with-double-edge-stepping)

**Klipper does not start**

* [Klipper does not start: configuration error](#klipper-does-not-start-configuration-error)
* [C build failed](#c-build-failed)

**A motor has no angle reference**: see [Angle reference](#angle-reference).

**A calibration or verification stops, or its result looks wrong**: see
[Measurements](#measurements).

**While printing**

* [Link cannot carry the full correction](#link-cannot-carry-the-full-correction)
* [`Timer too close` shutdown at high speed](#timer-too-close-shutdown-at-high-speed)

**Other**: [PNG graphs](#png-graphs), [Updates](#updates),
[After an experimental command](#after-an-experimental-command),
[Reporting a problem](#reporting-a-problem).

## At startup

### Correction is off: a driver setting changed

> phase_correction: WARNING: correction off for stepper_x - profile does not
> match the current driver setup (stepper_x: run_current 1.2->1.0). The
> printer works normally without it. Set the setting back, or recalibrate:
> PHASE_CORRECTION_CALIBRATE.

Later, while the printer stands still, the same thing is reported as
`phase_correction: WARNING: driver setup changed - correction off for stepper_x (...)`.

**What it means:** The calibration only fits the driver settings it was
measured with. One of them is different now, so the plugin switched the
correction off for that motor. The printer works normally, just without the
correction on that motor.

**Do you need to act?** Yes, if you want the correction back.

**What to do:** The text in brackets shows what changed, as
`setting old->new`. Pick one:

1. **You did not mean to change it.** Set it back and restart. The correction
   comes back on by itself.
2. **You want to keep the new setting.** Home the printer and recalibrate that
   motor:

   ```
   PHASE_CORRECTION_CALIBRATE STEPPER=stepper_x
   ```

3. **You are sure the change does not affect the motor.** Use the old
   calibration until the next restart:

   ```
   PHASE_CORRECTION_ENABLE FORCE=1
   ```

   To keep it, record the current settings in the profile:

   ```
   PHASE_CORRECTION_SAVE ADOPT=1
   ```

   `ADOPT=1` accepts the current settings of **every** calibrated motor, so
   read all the listed differences first.

Motors that share a belt or axis are switched off together. Other motors keep
their correction.

This is not a bug in Klipper or klipper_tmc_autotune. The plugin only
compares the settings with the ones it saw at the calibration.

<details><summary>Details</summary>

**Settings the calibration remembers:** driver type, microsteps,
interpolation, run current, chopper settings, stealthChop and CoolStep
settings, the driver's microstep table, step distance and motor direction.
A run current change of up to 2 % is ignored.

**Common causes:** a new `run_current`, a changed `[autotune_tmc]` option, or
an update of klipper_tmc_autotune that computes different chopper values.

**When the plugin checks:** at startup, and every few seconds while the
printer stands still and no G-code command is running. So the message can
also appear after a `SET_TMC_CURRENT` or `SET_TMC_FIELD` from the console or
a macro, if the changed setting stays changed. A macro that changes a setting
and puts it back before it ends is not seen. An example is a sensorless
`homing_override` at a lower homing current. A change made during a print is
noticed when the print has ended.

When the setting matches again, the console says
`setup matches the profile again for stepper_x` and the correction is back.

</details>

### Profile not loaded

> phase_correction: WARNING: profile not loaded (...) - correction off, the
> printer works normally without it. Fix or delete the file, or recalibrate.

**What it means:** The file with your calibration could not be used. The
text in brackets gives the reason: the file is damaged, comes from a newer
plugin version, is not a profile, or contains values outside the safe limits.

**Do you need to act?** Yes, if you want the correction. Klipper starts and
prints normally without it.

**What to do:** Pick one:

1. Restore the file from a backup, or update the plugin if the file comes
   from a newer version. Then restart Klipper.
2. Delete the file and recalibrate: `PHASE_CORRECTION_CALIBRATE`. `PHASE_CORRECTION_STATUS` shows the file's path.

### A print starts without the correction

> phase_correction: info: this print runs without the correction so far
> (...). It switches on by itself once the checks pass.

**What it means:** A print started right after a restart, before the plugin
could switch the correction on. The text in brackets names what it is still
waiting for.

**Do you need to act?** Usually no. The correction switches on by itself and
the console then says `correction is on now`.

**What to do:**

1. If the brackets say `no homing since the restart`: nothing. The
   correction comes on at the end of the homing.
2. If the brackets name a setting, as `setting old->new`: that setting really
   differs from the calibration. Follow
   [Correction is off: a driver setting changed](#correction-is-off-a-driver-setting-changed).
   Until this print ends, the correction then stays off for all motors.
3. If the brackets say `profile not loaded`: see
   [Profile not loaded](#profile-not-loaded).

<details><summary>Details</summary>

Normally the correction is switched on a moment after Klipper starts, while
the printer stands still. When a homing or a print follows the restart at
once, it is switched on at the end of the homing. If a setting does not match
yet, it is switched on as soon as every calibrated motor matches the profile.
In the middle of a move it fades in.

The message appears after one minute of printing without the correction.

Why all motors stay off in case 2: in the middle of a macro, the plugin
cannot tell a lasting difference from a temporary one such as a homing
current. So it waits for the end of the print.

</details>

### Motor group: angle offset changed

Note (the correction stays on):

> angle offset to stepper_x changed by 0.050 rad since the calibration (a
> driver restarted, e.g. after a power cycle, or a motor moved alone); it
> moves about 14 % of the group's correction, so the correction stays on. No
> action needed; to clear this note, recalibrate in this state or run
> PHASE_CORRECTION_SAVE ADOPT=1

Problem (the group is switched off):

> angle offset to stepper_x changed by ... rad since the calibration (...);
> it moves about ... % of the group's correction - recalibrate (or accept it
> with PHASE_CORRECTION_SAVE ADOPT=1)

**What it means:** Two motors work as a group, for example two motors on one
belt. Their rotors now sit at a slightly different angle to each other than
at the calibration. This happens after a driver started again, for example
after a power cycle, or after one motor moved alone.

**Do you need to act?**

* Note variant: No. The change is small and the correction stays on.
* Problem variant: Yes, if you want the correction back. The change is too
  large, so the group is switched off. The printer works normally.

**What to do:**

1. Power-cycle the printer if you want to calibrate in the usual state, then
   home it.
2. Recalibrate the group: `PHASE_CORRECTION_CALIBRATE STEPPER=<motor>`.
3. Or accept the new angle without measuring: `PHASE_CORRECTION_SAVE ADOPT=1`.
   This also records the current driver settings of every motor, so check
   `PHASE_CORRECTION_STATUS` for other differences first.

If the message comes back after every power-on, see
[The correction makes a harmonic worse than off](#the-correction-makes-a-harmonic-worse-than-off).

<details><summary>Details</summary>

The message concerns groups whose tables depend on the angle between the
motors. These are pairs with opposite `dir_pin` senses and groups from a
joint calibration.

The limit between note and problem is 20 % of the group's correction. The
percentage in the message is the part of the correction that the new angle
moves. The angle is given in radians of the electrical period.

A group that shares one table can print a third variant: `the group shares
one table, which fits a new angle only as far as both motors have the same
error`. It is a note and the correction stays on. If
`PHASE_CORRECTION_VERIFY` then shows less effect, calibrate with `SPLIT=1`
for a table per motor.

More about motor groups: [hardware.md](hardware.md#awd).

</details>

### `PHASE_CORRECTION_ENABLE` is refused

> profile does not match the driver setup (...); recalibrate or use FORCE=1

**What it means:** You switched the correction off by hand with
`PHASE_CORRECTION_DISABLE`. A plain `PHASE_CORRECTION_ENABLE` is refused
while any motor's settings differ from the calibration.

**Do you need to act?** Yes, if you want the correction back.

**What to do:** Restart Klipper to get the startup behaviour back. Then
follow [Correction is off: a driver setting changed](#correction-is-off-a-driver-setting-changed)
if the message appears.

### Advice: stealthChop below a speed

> phase_correction: advice: stepper_x, stepper_y: stealthChop below 80 mm/s -
> the motor error differs between stealthChop and spreadCycle, and near that
> speed the driver may switch back and forth. Recommended: calibrate and
> print in one mode (spreadCycle: leave stealthchop_threshold unset).

**What it means:** Your driver runs in the quiet stealthChop mode below this
speed and in spreadCycle above it. The motor's unevenness is different in the
two modes, so one calibration cannot fit both equally well.

**Do you need to act?** Recommended, not required. The printer works and the
correction stays on.

**What to do:**

1. Use one mode for the speeds you calibrate and print at. The plugin is
   tested with spreadCycle. For spreadCycle, remove this line from the
   motor's `[tmc...]` section, or set it to `0`:

   ```ini
   stealthchop_threshold: 80
   ```

2. If you did not set that line yourself, the value comes from somewhere
   else: klipper_tmc_autotune or a `SET_TMC_FIELD` in a macro. With autotune,
   look at its tuning goal and its documentation.
3. Restart Klipper, home, and recalibrate: `PHASE_CORRECTION_CALIBRATE`.

This is not a bug in Klipper or klipper_tmc_autotune. It is a choice in your
configuration.

<details><summary>Details</summary>

The plugin reads the threshold from the driver's registers, not from the
config file. So it shows what is set now, whoever set it. Motors with the
same note are listed in one line.

Why the driver may switch back and forth: the correction moves the step rate
a few percent up and down. Close to the threshold, the rate then crosses it
many times.

`stealthchop_threshold: 0` is Klipper's default. The driver can then use
stealthChop at a standstill only, which is fine.

The stealthChop settings are part of what the calibration remembers. After
changing them the correction is off for that motor until you recalibrate.

</details>

### Info: chopper off time 1 with a short blank time

Shown per motor in `PHASE_CORRECTION_STATUS` and in `klippy.log`, not on the
console at startup:

> driver info: chopper off time TOFF=1 with blank time TBL=1 is outside the
> data sheet's range; optional: tbl: 2 in the motor's [autotune_tmc] section
> (or driver_TBL: 2 without autotune), then recalibrate.

**What it means:** Two chopper timing values of this driver are set to a
combination its data sheet does not allow. The plugin only reports it. It did
not change anything, and the correction stays on.

**Do you need to act?** No. The printer and the correction work as they are.
Nobody has measured whether this combination affects the correction. Change
it only if you want the driver inside its data sheet range.

**What to do (optional):**

1. With klipper_tmc_autotune, add this to the autotune section of the motor:

   ```ini
   [autotune_tmc stepper_x]
   tbl: 2
   ```

   A `driver_TBL` line in the `[tmc...]` section does not help here, because
   autotune overwrites it at every start.

2. Without autotune, set this in the motor's `[tmc...]` section:

   ```ini
   driver_TBL: 2
   ```

   `driver_TOFF: 3` also works.

3. Restart Klipper.
4. Recalibrate: `PHASE_CORRECTION_CALIBRATE STEPPER=stepper_x`. The chopper
   timing is part of what the calibration remembers, so the correction stays
   off for this motor until you do.

This is not a bug in klipper_tmc_autotune. It is a value you can override, so
please do not report it there.

<details><summary>Details</summary>

`TOFF` is the chopper off time and `TBL` is the comparator blank time. Both
are in the driver's `CHOPCONF` register. The TMC data sheets allow `TOFF=1`
only with `TBL` of 2 or more, for example TMC2209 data sheet Rev 1.09,
page 34. On the TMC2660 the limit is `TBL` of 1 or more.

klipper_tmc_autotune can arrive at `TOFF=1` with `TBL=1` on some drivers, for
example on a TMC2209 at its default target frequency.

</details>

### Info: step filter with double-edge stepping

Shown in `PHASE_CORRECTION_STATUS` and in `klippy.log` only:

> driver info: nothing to do: multistep_filt with dedge (Klipper's default)
> is a data sheet remark with no known effect on the correction; the filter
> acts above ~150 mm/s.

**What it means:** Klipper turned on two features of your TMC2208 or TMC2209
driver at the same time. This is Klipper's normal default.

**Do you need to act?** No. No effect on the correction or on prints is known.

**What to do:** Nothing. This is not a bug in Klipper or in
klipper_tmc_autotune, so please do not report it there.

<details><summary>Details</summary>

The two features are the step filter (`multistep_filt`) and stepping on both
edges of the STEP signal (`dedge`). The driver's data sheet advises against
using them together. The filter only acts at high speed, above about 150 mm/s
on a typical 1.8° motor with a 40 mm rotation distance. The line shows the
speed for your motor.

The step filter setting is part of what the calibration remembers. If you
turn it off anyway, the correction switches off for that motor until you
recalibrate.

</details>

### Klipper does not start: configuration error

**What it means:** The `[phase_correction]` section cannot work as it is, so
Klipper stops with a configuration error from `phase_correction`.

**Do you need to act?** Yes. Klipper does not start until the cause is fixed.

**What to do:** To get the printer back at once, comment out the
`[phase_correction]` section. Then fix the cause named in the message:

| Message | Cause and fix |
|---|---|
| `this Klipper/Kalico is too old` or `unsupported firmware` | The firmware is older than the plugin needs. Update it, see below. |
| `needs a Trinamic driver with register access` | The motor's driver has no SPI or UART connection. Standalone and STEP/DIR-only drivers cannot be supported, because the plugin cannot read the motor's electrical angle from them. See [hardware.md](hardware.md). |
| `unknown stepper` | A name in `steppers:` is not a motion stepper. Correct the name. |
| `speed_full ... must be above speed_min` | In `[phase_correction]`, `speed_full` must be higher than `speed_min`. |

Updating the firmware:

1. The plugin needs Klipper v0.14 or newer, or Kalico v2026.11 or newer. The
   message shows the version that runs now.
2. Update Klipper or Kalico in the update manager of Mainsail or Fluidd. It
   restarts Klipper for you.
3. Or update by hand:

   ```
   cd ~/klipper && git pull
   sudo systemctl restart klipper
   ```

   A `RESTART` in the console is not enough. It does not load new host code.

<details><summary>Details</summary>

The plugin needs the step generator of Klipper v0.14+. On Klipper's `master`
branch that is `v0.13.0-283` or newer. Kalico's `bleeding-edge-v2` branch has
it if it was updated since October 2026.

Danger Klipper and other forks without this step generator are not
supported. The oldest working versions are listed in
[hardware.md](hardware.md#firmware).

</details>

### C build failed

> phase_correction: C build failed

**What it means:** The plugin's small C helper could not be compiled. The
message is in `klippy.log`.

**Do you need to act?** Yes. The plugin does not work without the helper.

**What to do:** Check the usual causes:

1. The compiler is missing. Install it: `sudo apt install gcc`
2. The plugin directory is not writable by the Klipper user. Fix the owner or
   the permissions.
3. The firmware's internal headers changed incompatibly. Update the plugin.

Running `install.sh` again does not fix it by itself.

### Correction disabled: firmware mismatch

> phase_correction: WARNING: correction DISABLED until the next restart, the
> printer runs without it: stepper_kinematics layout mismatch - the plugin
> does not match this firmware. Update the plugin and Klipper.

**What it means:** An internal data structure of this Klipper or Kalico
version is not the one the plugin was built for. To stay safe, the plugin
switched itself off. The printer runs as it would without the plugin.

**Do you need to act?** Yes, if you want the correction. Printing is safe
without it.

**What to do:**

1. Update the plugin, and Klipper or Kalico, in the update manager.
2. Restart Klipper.
3. If the message stays, the plugin does not support that firmware version
   yet. Remove the `[phase_correction]` section until it does, and
   [report it](#reporting-a-problem).

<details><summary>Details</summary>

`PHASE_CORRECTION_STATUS` shows the state as `broken`.

The same `DISABLED until the next restart` prefix is used in two rare cases
after a measurement: `could not restore the tables ...` and
`could not restore the microstep table ...`. Restart Klipper, home, and
check `PHASE_CORRECTION_STATUS`. Report it with `klippy.log` if it happens
again.

</details>

## Angle reference

The plugin must know each motor's electrical angle. It takes it from the
driver's microstep counter, a register called `MSCNT`. A motor without this
reference is not corrected. `PHASE_CORRECTION_CALIBRATE` and
`PHASE_CORRECTION_VERIFY` refuse to start for it.

### Status shows "reference unknown"

> reference unknown (motor never enabled)

**What it means:** The firmware has not read the driver's angle yet. This is
normal before the first motor enable after a restart.

**Do you need to act?** No.

**What to do:** Home the printer. The status then shows `reference ok`.

### Status shows "reference MSCNT mismatch"

> reference MSCNT mismatch

> stepper_x1: no electrical angle reference (MSCNT does not match the tracked
> phase)

**What it means:** The driver's microstep counter disagrees with the angle
the firmware tracks. That motor is not corrected.

**Do you need to act?** Only if it stays. After a single glitch it recovers
by itself at the next homing or `PHASE_CORRECTION_ENABLE`.

**What to do:**

1. Run `FIRMWARE_RESTART` and home. This reads everything again.
2. If it stays, check that each driver's `cs_pin` or `uart_pin` belongs to
   the same board slot as the motor's `step_pin` and `dir_pin`.
3. Check that the motors have power before Klipper starts. If the motor
   supply is switched separately, run `FIRMWARE_RESTART` after switching it
   on.
4. Check that `microsteps` and `interpolate` are the same for both motors of
   a pair.
5. If none of this fits, home and run `PHASE_CORRECTION_STATUS MSCNT=1`. It
   shows the error per motor. Post it with `klippy.log`, see
   [Reporting a problem](#reporting-a-problem).

<details><summary>Details</summary>

**A `cs_pin` or `uart_pin` that reads another motor's driver.** The
`[tmc...]` section then compares the steps of one motor with the counter of
another. In an AWD pair that turns the same way, such as `stepper_x` and
`stepper_x1`, this stays unnoticed as long as both motors move together. It
shows up as soon as one moves alone, for example with motors_sync or an
endstop per motor. With a driver of another belt it shows almost at once: as
this message, or as "runs against the steps" below when the directions
differ. With the pins wrong, `klippy.log` shows
`Stepper stepper_x1 phase change (was .. now ..)` at homing.

**A driver that loses power after Klipper started.** This happens with a
separate or relay-switched motor supply, or with an undervoltage. The
driver's counter restarts at 0 while Klipper keeps the old angle.

</details>

### Microstep counter runs against the steps

> phase_correction: stepper_x: the driver's microstep counter (MSCNT) runs
> against the steps: the [tmc] section reads another driver (cs_pin /
> uart_pin swapped, e.g. within an AWD pair) or the driver direction is
> inverted (shaft). Correction off for this motor

**What it means:** The driver's counter moved the opposite way to the motor's
steps. The `[tmc...]` section talks to a different driver than the one that
turns the motor with the same name.

**Do you need to act?** Yes. The printer still runs, but that motor is not
corrected, and the config reads the wrong driver.

**What to do:**

1. Check `cs_pin` (SPI) or `uart_pin` (UART) of the driver. Most often they
   are swapped between the two motors of an AWD pair. Match each driver's
   `cs_pin` or `uart_pin` to the board slot of its `step_pin` and `dir_pin`.
   Use your board's pin diagram or its example config.
2. If the pins are right, check for `driver_SHAFT: 1` in the `[tmc...]`
   section. This may also cause the message. Remove it and invert the
   direction with `dir_pin: !...` instead.
3. Restart Klipper and home. The motor is corrected again once a later read
   matches the steps.

<details><summary>Details</summary>

The plugin reads the counter twice at a standstill and compares the change
with the steps made in between.

With swapped pins the printer still runs, because both drivers of a pair get
the same current and settings. But each section reads its partner, whose
counter runs the other way.

Klipper and Kalico show the same thing in `klippy.log`, also without this
plugin: `Stepper stepper_x phase change (was .. now ..)` at every homing.

</details>

### Microstep counter does not move with the steps

> phase_correction: stepper_x: the driver's microstep counter (MSCNT) does
> not move with the steps ...

**What it means:** The motor moved, but the driver's counter stayed the same.
A healthy driver's counter always follows the steps. So the `[tmc...]`
section is not looking at the driver that turns this motor.

**Do you need to act?** Yes. That motor is not corrected. In the first case
below, Klipper also cannot see driver faults.

**What to do:** The message names the likely cause:

1. **"reads do not come back from the driver"**: the driver gives no valid
   answer. Check the driver's data output wiring (SDO, MISO on the SPI bus),
   the `cs_pin` wiring, the SPI pins in the config, and the power of the
   module's logic side. Fix this before printing at high current. Klipper
   reads the driver the same way to catch overtemperature and shorts.
2. **"although the driver answers"**: `cs_pin` or `uart_pin` reach a working
   driver, but not the one wired to this motor's `step_pin` and `dir_pin`.
   It may be an empty slot, another slot, or an external module wired to
   other pins. Correct the pins.
3. Check by hand:

   ```
   G28
   DUMP_TMC STEPPER=stepper_x
   ```

   Move the axis a few mm and run `DUMP_TMC STEPPER=stepper_x` again.
   `MSCNT` must have changed.

<details><summary>Details</summary>

The plugin reads the counter twice at a standstill. It picks the cause from
the driver's `IOIN` register. A value of 0 or all ones means no valid answer.
Otherwise `IOIN` shows the chip version: `0x30` on a TMC5160, `0x21` on a
TMC2209, `0x40` on a TMC2240.

Such a motor may have shown "reference ok" before. Klipper and Kalico take
their phase offset from the same counter at every homing, so a counter that
never moves always "matches". `klippy.log` shows
`Stepper stepper_x phase change (was .. now ..)` with a different value at
every homing.

</details>

### `PHASE_CORRECTION_STATUS MSCNT=1` shows a non-zero error

**What it means:** The angle reference is wrong.

**Do you need to act?** Yes.

**What to do:** Run `FIRMWARE_RESTART`, which reads everything again, and
home. If the error stays, report it with `klippy.log`. Possible causes: the
driver was reset while running, for example by a power glitch, or a driver
with an unusual direction setup.

## Measurements

These messages come from `PHASE_CORRECTION_CALIBRATE`,
`PHASE_CORRECTION_VERIFY` and the other measuring commands.

### Home all axes first

> home all axes first (G28)

**What it means:** The measurements need X, Y and Z homed.

**Do you need to act?** Yes.

**What to do:** Run `G28`, then repeat the command.

### No electrical angle reference

> stepper_x: no electrical angle reference (motor not enabled yet - home the
> printer)

**What it means:** The angle reference is read when the motor is enabled.

**Do you need to act?** Yes.

**What to do:** Home first. If the brackets say something else, see
[Angle reference](#angle-reference).

### Not while printing

> phase correction: not while printing

**What it means:** A print is running or paused.

**Do you need to act?** Yes.

**What to do:** Finish or cancel the print first.

### No accelerometer found

> no accelerometer found - set accel_chip ...

> accelerometer '...' not found

**What it means:** The plugin does not know which accelerometer to use, or
the named one does not exist.

**Do you need to act?** Yes.

**What to do:** Pick one:

1. Choose it in the web panel: **Settings** > *Accelerometer*, for all motors
   or per motor.
2. Set it in the config. Use `accel_chip_<stepper>:` for one motor:

   ```ini
   [phase_correction]
   accel_chip: adxl345 toolhead
   ```

3. Pass `ACCEL_CHIP=` to the command.

The panel's Profile card shows which chip each motor uses and where that
comes from. See [hardware.md](hardware.md#accelerometers).

### Calibration centre is outside the limits

> calibration centre X=... is outside ...

**What it means:** The point the measuring moves start from lies too close to
the edge of the axis.

**Do you need to act?** Yes.

**What to do:** Move `calibration_center`, or `CENTER_X` / `CENTER_Y` of the
command, inside the axis limits minus `calibration_margin`.

### The correction makes a harmonic worse than off

> WARNING stepper a0 + stepper a1: the correction (on) makes H1 at 40 mm/s
> 0.90 -> 3.80 um worse than off - the motor's error changed since the
> calibration (...). Check again after a restart, then recalibrate this motor.

**What it means:** `PHASE_CORRECTION_VERIFY` found one part of the motor
vibration clearly larger with the correction than without it. H1, H2 and H4
are the parts of the vibration that repeat 1, 2 and 4 times per four full
steps. The motor's error is no longer what was calibrated, so the correction
adds vibration there instead of cancelling it.

**Do you need to act?** Yes. Until it is fixed, the correction makes this
motor worse at the listed speeds.

**What to do:**

1. If the message ends with `outside the calibrated speeds ...: calibrate
   these speeds`, the speeds were never measured. Calibrate them and stop
   here.
2. Find out whether the result changes between motor enables. Run this three
   or four times:

   ```
   M84
   G28
   PHASE_CORRECTION_VERIFY STEPPER=<motor> SPEEDS=20,30,40 REPEATS=2
   ```

3. **The warning stays every time:** recalibrate that motor.
4. **The warning comes and goes, and the printer has `motors_sync`:** call
   `SYNC_MOTORS RESTORE_SYNC=1` in your homing macro after `G28`, before any
   `PHASE_CORRECTION_*` command. Make sure the plugin is up to date. Repeat
   step 2. The result should no longer change. Then recalibrate the pair.
5. **The warning comes and goes, without `motors_sync`:** align the pair
   mechanically. This is the usual AWD procedure:
   1. `G28`, then park the toolhead in the middle.
   2. Keep the motors enabled. Raise `idle_timeout` if needed.
   3. Loosen the grub screws of one motor's pulley.
   4. Move the carriage gently by hand a little each way so the belt settles.
   5. Tighten the screws again.

   Repeat step 2. The result should no longer change. Then recalibrate the
   pair.
6. Report anything else with the `verify-*.json` files. They hold the raw
   measured values per speed.

<details><summary>Details</summary>

**Why a pair flips.** This concerns a motor pair on one belt or axis (AWD).
The two rotors are not mechanically aligned with their electrical angle. They
sit about half an electrical period apart. When the motors are enabled, the
pair snaps to one of two positions and stays preloaded against itself, one
way or the other. Each state has its own H1 and H4 and its own response. A
calibration made in one state does not fit the other.

After the mechanical alignment both rotors sit where their drivers hold
them. The drivers keep that relation after every power-on.

**motors_sync.** The motors_sync module (MRX8024) measures and saves the
offset between the two motors of a pair. It applies it only with
`SYNC_MOTORS RESTORE_SYNC=1` or a new `SYNC_MOTORS`. Without that call after
every power-on and motor enable, the drivers start at the same microstep and
the pair flips as described. Early versions of this plugin also shifted a
synced pair a little at every `G28`, which is why the plugin should be up to
date.

**Measured on one AWD printer.** Ten enables in a row alternated exactly
between the two states, with Klipper restarts and with `M84` + `G28` alike.
H1 without correction at 40 mm/s was 3.8-4.7 um in one state and 0.8-1.0 um
in the other, with the phase about 90 degrees apart. H4 at 30 mm/s differed
3x. The calibrated table raised H1 2-4x in the other state. The other two
pairs of the same printer did not change.

The `verify-*.json` rows keep the complex lock-in value `z_h`, which is what
a developer needs to tell the states apart.

</details>

### No usable calibration speed

> stepper_x: no usable calibration speed - all N speeds skipped, the lowest
> one (10 mm/s) because: ... Fix: ...

**What it means:** Every speed of the run was skipped. The message gives the
reason for the lowest speed, and the console has a `skipping` line for each
one. Usually there is not enough straight travel around the point the moves
start from.

**Do you need to act?** Yes. Nothing was measured.

**What to do:**

1. If the reason is `not enough travel`: set the centre to the middle of the
   bed.

   ```ini
   [phase_correction]
   calibration_center: 150, 150
   ```

   Or pass `CENTER_X=` and `CENTER_Y=` to the command.
2. Lower `calibration_margin`. The default keeps 10 mm from the axis limits
   on both sides.
3. Raise `ACCEL=` or `calibration_accel`. A very low acceleration makes the
   ramps long.
4. If the reason is the speed (`toolhead speed ... > max_velocity`): lower
   the speeds, or raise `MAX_SPEED=` or `max_velocity`.

<details><summary>Details</summary>

`PHASE_CORRECTION_CALIBRATE`, `PHASE_CORRECTION_VERIFY` and
`PHASE_CORRECTION_LIVE` plan their moves the same way.

The centre is `calibration_center`, or `CENTER_X` / `CENTER_Y` of the
command. Without them it is the first `probe_points` entry of
`[resonance_tester]`, else the middle of the axis limits. A probe point near
an edge leaves no room.

Each move of a CoreXY motor runs diagonally, so the room in X and in Y both
count.

</details>

### A speed is skipped

> stepper_x: skipping 280 mm/s - ...

**What it means:** That one speed does not fit. Either the toolhead speed is
above `MAX_SPEED` / `max_velocity`, or there is not enough travel on this
bed.

**Do you need to act?** Optional. The other speeds are measured. Unmeasured
top speeds are not corrected.

**What to do:** For more travel: raise `ACCEL=`, set `CENTER_X` / `CENTER_Y`
to the middle of the free area, or lower `calibration_margin`. Or accept it.

### No accelerometer data

> no accelerometer data from [adxl345] (N samples in 0.4 s)

> accelerometer [adxl345] delivers only N samples/s (at least 400 needed)

**What it means:** Before any motion, the plugin reads the accelerometer for
a moment at a standstill. It delivered nothing, or too little. "delivers
only" means the data is too sparse to measure the motor vibration.

**Do you need to act?** Yes.

**What to do:**

1. Test the chip: `ACCELEROMETER_QUERY`
2. Check its wiring and its MCU.
3. With several chips, check that the right one is used: `ACCEL_CHIP=`
4. For "delivers only": look for a chip configured for a low data rate, or a
   lossy connection.

### Axes check warning

> WARNING: stepper_x: the motor harmonics are 2.3x stronger across the
> motor's direction than along it (N strokes without correction). The
> accelerometer's axes_map of [...] may be wrong ...

**What it means:** A motor's vibration should point along the direction that
motor moves the toolhead. The measurement saw most of it in another
direction. The accelerometer's `axes_map` is probably wrong, so the
measurement looks the wrong way.

**Do you need to act?** Yes. A calibration made with a wrong `axes_map` is
unreliable.

**What to do:**

1. Check the `axes_map` of the accelerometer. Run `ACCELEROMETER_QUERY` while
   you tilt or push the toolhead along +X. The X reading should change in the
   positive direction. Do the same for Y and Z.
2. Fix `axes_map`, restart Klipper, and calibrate again.
3. If the warning stays with a correct `axes_map`: look for a loose
   accelerometer mount, or a toolhead that rocks around its carriage.

A calibration without this warning is a good sign, not a proof. Swapped X and
Y on CoreXY are not reported, and very strong Z vibration can hide a Z
mix-up.

<details><summary>Details</summary>

The moves without correction are split into three directions: along the
motor's toolhead direction, across it, and Z. On CoreXY the motor directions
are the diagonals. The motor error acts along the motor, so a working setup
has most of it there. The numbers are in the report under `axes_check`.

The ratios are taken over all moves without correction, so the strong
low-speed moves count most.

Measured on a test printer by replaying the raw data of one verification
with each of the 48 possible `axes_map` values: the correct maps gave a ratio
of at most 0.92. Every wrong map that changes the measurement gave at least
1.62 on one of the motors. That includes all mix-ups with Z.

Swapped X and Y on CoreXY are not reported because the motor diagonals map
onto themselves or their negative. That does not change the measurement.

</details>

### Cruise too short

> cruise too short (N samples)

**What it means:** The accelerometer delivered too few samples for one move.

**Do you need to act?** Yes.

**What to do:** Check that the chip streams data (`ACCELEROMETER_QUERY`) and
that the bed is big enough for the speed.

### No calibration to verify

> stepper_y has no calibration to verify (use STEPPER=)

**What it means:** `PHASE_CORRECTION_VERIFY` needs a loaded calibration for
every motor it verifies.

**Do you need to act?** Yes.

**What to do:** Verify only the calibrated motor:
`PHASE_CORRECTION_VERIFY STEPPER=stepper_x`

### Many "(skip)" points

**What it means:** Some calibration points were not stored because their
signal was too small to measure reliably. Some skips are normal: on a test
printer 55 to 63 of 84 points per motor are accepted, and the skipped ones
are mostly tiny vibrations.

**Do you need to act?** Only if far fewer points are accepted. That means low
signal.

**What to do:**

1. Check that the accelerometer is rigidly mounted.
2. Check that the right chip is used. The console prints its name.

On LIS2DW and LIS3DH accelerometers (1344-1600 Hz), the fast vibrations at
high speed are above what the chip can measure. They are always skipped.

### Advice: CoolStep is on

> advice: CoolStep is on for stepper_x (semin=4): the current, and with it
> the motor error, changes with load. Recommended: semin: 0 in
> [autotune_tmc stepper_x] (or remove driver_SEMIN), then calibrate again.

**What it means:** CoolStep lets the driver lower the motor current when the
load is light. The correction is calibrated for one current. If the current
changes while printing, the correction fits less well.

**Do you need to act?** Recommended, not required. The calibration continues
and is saved either way.

**What to do:** Turn CoolStep off for the corrected motors, then calibrate
again.

1. With klipper_tmc_autotune, add `semin: 0` to each motor's autotune section:

   ```ini
   [autotune_tmc stepper_x]
   semin: 0

   [autotune_tmc stepper_y]
   semin: 0
   ```

   A `driver_SEMIN` line in the `[tmc...]` section does not help here, because
   autotune overwrites it.

2. Without autotune, remove the `driver_SEMIN` line from the `[tmc...]`
   section.
3. Restart Klipper, home, and run `PHASE_CORRECTION_CALIBRATE`.

**If you see a second note**, `CoolStep lowered the coil current while
measuring: ...`, the current really did drop during this run. Turn CoolStep
off and calibrate again before you rely on the result.

**If you see only the first note**, the current held steady during the
measurement. It can still drop during a print under a different load, so
turning CoolStep off remains the safe choice.

This is not a bug in klipper_tmc_autotune. Autotune turns CoolStep on by
design, and `semin: 0` is its own option for turning it off.

<details><summary>Details</summary>

The plugin reads the driver's actual current during every measured move. The
register is `CS_ACTUAL`, on the TMC2660 the `SE` value. The second note lists
the speeds where it fell below the run current.

On TMC2209 and TMC2226, CoolStep only works in stealthChop, so in spreadCycle
you will not see this note. TMC2208 and TMC2225 have no CoolStep.

The CoolStep setting is part of what the calibration remembers. That is why
a new calibration is needed after changing it.

</details>

### The driver reported stealthChop while measuring

> note: the driver reported stealthChop while measuring: stepper_x at 20, 30
> mm/s. The motor error differs between stealthChop and spreadCycle ...

**What it means:** During a measured move the driver itself said it was in
stealthChop mode. A calibration made in one mode does not fit the other.

**Do you need to act?** Recommended. Use one mode for the speeds you
calibrate and print at.

**What to do:**

1. Check `stealthchop_threshold` in the `[tmc...]` section. If it lies above
   the calibrated speeds, remove the line for spreadCycle.
2. On TMC2224, TMC2225, TMC2209 and TMC2226, check the driver's SPREAD pin. A
   SPREAD pin wired high inverts the mode setting. It should be low.
3. Restart Klipper, home, and calibrate again.

See also [Advice: stealthChop below a speed](#advice-stealthchop-below-a-speed).

<details><summary>Details</summary>

The plugin reads the driver's own status bit about 4 times per second, on
every motor that has the bit. The setting the SPREAD pin inverts is
`en_spreadcycle`.

stealthChop regulates the coil voltage, not the current. The motor error
then depends on speed and temperature.

A motor set to stealthChop at every speed does not get this note.

</details>

### Verification shows little change in "all vibration"

**What it means:** Above about 100 mm/s the frame's own resonances dominate
the total vibration. The correction does not act on those.

**Do you need to act?** No. This is expected.

**What to do:** Read the "motor harmonics" row. That is the part the
correction controls.

### Little or no improvement below 20 mm/s

**What it means:** Below the lowest calibrated speed, the correction keeps
using that speed's value. This can miss or overshoot.

**Do you need to act?** Optional. It matters if you print slow moves and your
calibration starts at 20 mm/s.

**What to do:**

1. If your calibration starts at 20 mm/s, add the slow speeds. Use *Add
   speeds* in the panel's Calibrate dialog, or:

   ```
   PHASE_CORRECTION_CALIBRATE SPEEDS=10,14.5 MERGE=1
   ```

   A new calibration with the default speeds starts at 10 mm/s.
2. If it is still weak and your driver has a microstep table, try
   `PHASE_CORRECTION_CALIBRATE_LUT`.

Points that cannot be measured at these speeds stay held. The cause is a weak response to the test signal, or a signal below the
noise.

### HTTP 504 or a timeout when calling commands via curl

**What it means:** Moonraker's proxy or a reverse proxy gave up waiting
before the measurement ended. The command keeps running.

**Do you need to act?** No.

**What to do:** Do not send the command again. Watch the console and check
`PHASE_CORRECTION_STATUS` first.

## PNG graphs

### The report has no PNG

You see "matplotlib missing", "no PNG", or a 404 page from an older panel's
PNG link.

**What it means:** The PNG is drawn on the printer with matplotlib, which is
optional and not installed. `PHASE_CORRECTION_STATUS` also says when the PNG
graphs are off.

**Do you need to act?** Optional. Everything else works without the PNG.

**What to do:**

1. Check whether matplotlib is there:

   ```
   ~/klippy-env/bin/python -c "import matplotlib.pyplot"
   ```

2. If that fails, install it:

   ```
   ~/klippy-env/bin/pip install matplotlib
   ```

   `install.sh --matplotlib` does the same.
3. Draw the graph: *Draw PNG* in the panel, or `PHASE_CORRECTION_PLOT`. No
   restart is needed.

### PNG failed

> PNG failed

**What it means:** Drawing the graph stopped with an error.

**Do you need to act?** Optional. The measurement itself is fine.

**What to do:** Open `report.log` in the results folder. The panel shows it
and links the file. The last line is the reason, and the lines above it hold
the traceback. Attach the file to an issue.

## Updates

### Moonraker does not offer an update

A manual `git pull` works, but the update manager shows nothing.

**What it means:** Moonraker either has not looked yet, or something stops it
from updating this checkout.

**Do you need to act?** Yes, if you want updates from the update manager.

**What to do:** Run the check. It tests the usual causes and lets Moonraker
look for an update once:

```
~/klipper-phase-correction/install.sh --check
```

The usual causes:

* **Moonraker has not looked yet.** By itself it looks only every
  `refresh_interval`, by default 672 h, which is four weeks. Press the
  refresh button in the update manager of Mainsail or Fluidd.
* **`[update_manager phase_correction]` is missing in `moonraker.conf`.**
  This happens after `install.sh --no-moonraker`, or when the section was
  deleted. Run `./install.sh` again.
* **`origin:` in that section differs from the checkout's git remote.**
  Moonraker then marks the repo invalid. Use the remote shown by
  `git remote get-url origin` and restart Moonraker.
* **`git fetch` in the checkout fails.** There is no network, or it asks for
  a login. Then Moonraker cannot fetch either. `./install.sh --check` tests
  it.
* **Local changes in the checkout.** Moonraker does not update a modified
  repository. `git status` shows them.
* **You are on a commit past the newest release.** With `channel: stable` or
  `beta`, which is the default, Moonraker offers releases only. It offers
  only a release that comes after the commit you are on. After
  `--version main` or a time on the `dev` channel, the list stays empty until
  the next release. That is expected. `./install.sh --channel dev` follows
  every commit instead, see [update channels](releasing.md).

## While printing

### Link cannot carry the full correction

> phase_correction: advice: the link 'mcu' (can) cannot carry the full
> correction (...); step compression coarsened to 3.5 us instead of a 'Timer
> too close' shutdown. The print continues.

**What it means:** The correction needs more step data than usual. The
connection to this board, usually a CAN bus, could not carry all of it at
this speed. The plugin made the data coarser for a moment so the print does
not stop. The correction is a little weaker while this lasts.

**Do you need to act?** No. The print continues, and the plugin goes back to
fine data when the load drops. A few such changes per minute are normal on a
busy CAN link.

**What to do:** Nothing during the print. If you want the full correction at
high speed, or if the printer still stops with `Timer too close`, see the
next entry.

<details><summary>Details</summary>

This is the link guard, `link_guard: True` by default. When a link cannot
keep up, it coarsens the step compression of the corrected motors on that
link and lowers it again when the load drops. The log and the console show
each change as `link ... step compression 2.0 -> 5.3 us`. At 150 mm/s, 5 µs
still keeps about 85 % of the correction.

**What it watches.** A CAN bus is watched as a whole, because all its MCUs
share it. The limit is `link_budget`. Its automatic value is 85 % of 33 KB/s
per Mbit/s. A UART MCU is watched against its baud rate. On every link the
guard also watches the host's send backlog. The MCU that is itself the
USB-CAN bridge talks to the host over USB and is not limited. Over USB a
backlog counts only when it lasts 0.25 s. The first data of a new batch of
moves is a short burst, not a slow link.

**Where to see it.** `PHASE_CORRECTION_STATUS` and the panel's overview show
the current value, the peak, how much of the time it was raised, the data
rate and the send backlog.

**What is normal.** On a busy CAN link: a few changes per minute between 2
and about 3.5 µs, as the print moves between fast and slow features. Tools
that sample the send queue once a second, such as `ready_bytes` in the
`Stats` lines of `klippy.log`, often show 1-3 KB on a busy, healthy link.
Steps leave the host in a chunk per motion flush. The guard reads the queue
just before each flush, which is what did not get out in time. It counts it
only when it stays over 1 KB while the link is busy, or keeps growing.

**During measurements.** During calibration, verification and the other
measurements the guard holds `compression_error`, so that they measure the
correction as configured. Only a severe backlog still raises it. The
measurement then says so in its warnings.

</details>

### `Timer too close` shutdown at high speed

> Timer too close

**What it means:** The board received a step too late and Klipper shut down.
With this plugin the usual cause is a CAN bus that cannot carry the step data
of the corrected motors. It typically happens a few seconds into bed mesh
travel or infill at 150-250 mm/s, while slower and faster moves are fine.

**Do you need to act?** Yes. The print is lost each time it happens.

**What to do:** Try these in order. Run `PHASE_CORRECTION_VERIFY` first: it
prints the data rate per speed and MCU and warns from which speed the link
gets close to its limit.

1. Make sure the link guard is on. It is by default. Do not set
   `link_guard: False`.
2. Make the guard react earlier with a lower budget. This works on CAN and
   UART links only:

   ```ini
   [phase_correction]
   link_budget: 20000
   ```

3. End the correction below the speed where the warning starts:

   ```ini
   [phase_correction]
   fade_start: 100
   fade_end: 130
   ```

4. Connect the board over USB, or run it as the USB-CAN bridge.
5. Send coarser data at all speeds, then verify again. `0.00001` is coarser
   still:

   ```ini
   [phase_correction]
   compression_error: 0.000005
   ```

The link guard is a mitigation, not a guarantee. A link that cannot carry the
data even at Klipper's stock setting still stops with `Timer too close`. So
does a host that falls behind for other reasons.

<details><summary>Details</summary>

The correction needs the step data of the corrected motors at a fine
tolerance, `compression_error`, 2 µs by default. Klipper's stock value is
25 µs. With the fourth harmonic (H4) in the profile, a CoreXY sends 20-40x
the stock amount between about 130 and 260 mm/s. That is 35-45 KB/s for X and
Y on one MCU.

A CAN bus at 1 Mbit/s carries about 33 KB/s through an MCP2515 HAT. The bus
never carries "1 MB/s" of payload: each 8-byte frame costs about 130 bits.
When the link falls behind, the host's queue grows until a step arrives late.

On Kalico, `high_precision_step_compress` also limits how coarse the
compression can get.

The numbers per link type are in [hardware.md](hardware.md#link-budget).

</details>

## After an experimental command

### After `PHASE_CORRECTION_DIRECT_TEST`

This command exists only with `debug: True`.

**What it means:** The test drives one motor directly through its driver.
Afterwards the position may be off by up to two full steps.

**Do you need to act?** Yes, before printing.

**What to do:** Run `G28`. If the command stopped with an error, run
`FIRMWARE_RESTART` first so the driver is set up again, then `G28`.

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
