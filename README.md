<p align="center">
  <img src="docs/img/banner.webp" width="880" alt="klipper-phase-correction: step-timing phase correction for Klipper and Kalico">
</p>

<h3 align="center">Take the microstep buzz out of your X/Y motors.</h3>

<p align="center">
  Removes 57–94 % of the motor vibration, one cause of fine vertical banding (VFA), on the 15 printers tested so far.<br>
  About 20 minutes from the Mainsail panel, then you measure the difference on your own printer.<br>
  No firmware flashing, no new hardware: Trinamic drivers and the accelerometer you use for input shaping.
</p>

<p align="center">
  <a href="https://github.com/tetsu97/klipper-phase-correction/releases"><img alt="release" src="https://img.shields.io/github/v/release/tetsu97/klipper-phase-correction"></a>
  <img alt="status: public test release" src="https://img.shields.io/badge/status-public%20test%20release-orange">
  <img alt="Kalico v2026.11+" src="https://img.shields.io/badge/Kalico-v2026.11%2B-blue">
  <img alt="Klipper v0.14+" src="https://img.shields.io/badge/Klipper-v0.14%2B-blue">
  <a href="LICENSE"><img alt="license GPLv3" src="https://img.shields.io/badge/license-GPLv3-green"></a>
</p>

<p align="center">
  <a href="#results">Results</a> •
  <a href="#how-it-works">How it works</a> •
  <a href="#will-it-work-on-my-printer">Compatibility</a> •
  <a href="#quick-start">Quick start</a> •
  <a href="#help-test-it">Help test it</a> •
  <a href="#faq">FAQ</a> •
  <a href="#documentation">Docs</a>
</p>

Stepper motors do not follow the commanded microstep angle perfectly: the rotor runs a
little ahead or behind, periodically, with every electrical cycle. That ripple shakes the
toolhead and is one cause of fine vertical banding (VFA) on walls. Prusa cancels it with
phase stepping. This plugin applies the same kind of correction on Klipper printers with
Trinamic drivers and an accelerometer, through step timing instead of coil currents.

> [!NOTE]
> **Public test release.** Results so far are accelerometer measurements, one A/B print
> and one sound measurement. [Test reports](#help-test-it) are very welcome, including
> "it did not help".

## Results

<p align="center">
  <img src="docs/img/print-ab-closeup.jpg" width="880"
       alt="The same facet of a test print without the correction (a diagonal woven texture) and with it (plain lines)">
  <br>
  <sub>The same facet of a test print: without the correction a diagonal, woven texture
  from the motors' ripple; with it only the layer lines. A tester's Voron 2.4 350
  (TMC2240, outer wall 50 mm/s). <a href="docs/results.md#print-comparison-voron-24-350-8-dec-2026">More photos and why only some facets show it</a>.</sub>
</p>

The numbers below are **motor vibration**: the vibration at the motor's own frequencies,
the part the plugin targets, measured with the accelerometer by `PHASE_CORRECTION_VERIFY`
(randomised ON/OFF pairs, 20–280 mm/s motor speed). **All vibration** also contains the
frame's resonances and everything else the accelerometer sees.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/results-dark.png">
    <img src="docs/img/results-light.png" width="880"
         alt="Voron Trident, motor vibration over motor speed with the correction off and on: motor A −84 %, motor B −91 %">
  </picture>
</p>

The developer's Voron Trident: the biggest gains are at 20–70 mm/s, outer-wall speeds
(motor A at 40 mm/s from 9.6 to 1.0 µm, motor B at 20 mm/s from 11.5 to 1.0 µm).

### You can hear it

**Turn the sound on, but start low:** the first half is a loud motor buzz, then the
correction switches on.

https://github.com/user-attachments/assets/bbfb1d0b-34ca-45f6-be2c-7b14bc94c28e

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/sound-dark.png">
    <img src="docs/img/sound-light.png" width="880"
         alt="Voron Trident, loudness over toolhead speed with the correction off and on: up to 6.5 dB(A) quieter in X, up to 9.9 dB(A) in Y">
  </picture>
</p>

The same Voron Trident in front of a measurement microphone. At 64 mm/s its Y moves are
9.9 dB(A) quieter, roughly half as loud. What goes away is the low buzz; the whine above
1 kHz stays. At 20 mm/s the printer is close to the room noise and there is little to
gain.

<sub>Measured with a Sonarworks XREF20 measurement microphone (with its own calibration
file) on a Focusrite Scarlett Solo 4th Gen.
<a href="docs/results.md#sound-voron-trident-11-dec-2026">All numbers and how it was measured</a>.</sub>

**Community test reports**, a selection:

| Printer | Driver | Motor vibration removed (motor A / B) | All vibration ≥20 Hz | Report |
|---|---|---|---|---|
| Monolith Zero 120, CoreXY, Kalico | TMC5160, 32 microsteps | −94 % | −48 % | [#12](https://github.com/tetsu97/klipper-phase-correction/issues/12) |
| Voron 2.4 350 Monolith 2WD, CoreXY, Klipper | TMC2240, 32 microsteps | −93 / −93 % | −45 / −39 % | [#24](https://github.com/tetsu97/klipper-phase-correction/issues/24) |
| Trident 300 Monolith AWD (4 motors), CoreXY, Kalico | TMC5160 external, 32 microsteps | −91 / −94 % (pairs) | −56 / −61 % | [#1](https://github.com/tetsu97/klipper-phase-correction/issues/1) |
| Voron 2.4 300, CoreXY, Klipper | TMC2209 | −85 / −89 % | −13 / −14 % | [#21](https://github.com/tetsu97/klipper-phase-correction/issues/21) |
| Sovol SV08, CoreXY, Kalico | TMC2209, 64 microsteps | −71 % | −11 % | [#5](https://github.com/tetsu97/klipper-phase-correction/issues/5) |
| Voron 2.4 350, CoreXY, Kalico | TMC2209, 32 microsteps | −60 / −57 % | −7 / −10 % | [#2](https://github.com/tetsu97/klipper-phase-correction/issues/2) |

All reports, how to read the numbers, repeatability and low speeds:
[results](docs/results.md).

## How it works

1. **The motor is not perfect.** The rotor runs a little ahead of or behind the commanded
   microstep, repeating every electrical cycle (4 full steps).
2. **It shakes the toolhead** at whole multiples of that cycle's frequency, which rises
   with speed; near a frame resonance that is one cause of fine vertical banding (VFA).
3. **Measure it.** One motor at a time, at 10–280 mm/s, with the printer's own accelerometer.
4. **Cancel it with step timing.** The plugin shifts when each STEP pulse lands, by the
   inverse of the measured error. Nothing is flashed.

<p align="center">
  <a href="docs/img/how-it-works-light.png">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/how-it-works-dark.png">
    <img src="docs/img/how-it-works-light.png" width="880"
         alt="Four steps: the motor's periodic error, the vibration it causes, measuring it with the accelerometer, cancelling it with step timing">
  </picture>
  </a>
  <br><sub>Click the picture for full size.</sub>
</p>

With the correction disabled, the step output is bit-identical to stock.
[More: how it works](docs/how_it_works.md)

## What this plugin does, and what it leaves alone

It changes one thing: the timing of the STEP pulses of the X/Y motors, by
a few microseconds, so the motor's own wobble cancels out. Everything else
stays as you set it up.

* **TMC autotune** has a different job. It sets up the driver: current,
  chopper timing, CoolStep. This plugin does not change any of that, so the
  two work together. Tune the drivers first, then calibrate this plugin on
  top of that setup.
* **Input shaping** has a different job too. It deals with the frame ringing
  after a change of direction. Run `SHAPER_CALIBRATE` first, as usual.
* **Why it reads your driver settings.** The wobble depends on the driver
  setup. At startup the plugin reads the driver registers and compares them
  with the ones from the calibration. If one differs, it switches the
  correction off for that motor and tells you to recalibrate.
* **It only reads them.** In normal use, calibration and verification
  included, the plugin never writes a driver register. The exceptions are
  experimental commands you run on purpose: `PHASE_CORRECTION_CALIBRATE_LUT`
  and a verification with a `lut` arm write the driver's microstep table,
  and the debug command `PHASE_CORRECTION_DIRECT_TEST` switches a driver
  mode while it runs.

Some console notes mention a driver setting, for example a data sheet
remark about a Klipper default. They describe your setup. They are not bugs
in Klipper or in klipper_tmc_autotune, so please don't report them there.
Notes that start with `info:` need nothing from you; `advice:` is optional;
`WARNING:` means the correction is off or a result is not reliable, and the
message says what to do. [Troubleshooting](docs/troubleshooting.md) explains
each one.

## Will it work on my printer?

| | Needs | Status |
|---|---|---|
| Firmware | Kalico v2026.11+ or Klipper v0.14+ | Kalico and Klipper **tested** on printers |
| X/Y drivers | Trinamic with SPI or UART register access | TMC5160 **tested**; TMC2209 and TMC2240 tested by users; TMC2130/2160/5262/2208/2224/2225/2660 expected to work |
| Kinematics | cartesian, CoreXY, hybrid CoreXY | CoreXY and hybrid CoreXY IDEX (with AWD) **tested**; cartesian expected to work |
| Accelerometer | anything that works with `SHAPER_CALIBRATE` | ADXL345 **tested**; LIS2DW, MPU-xxxx, Beacon expected to work |

**Not possible:** drivers without register access (A4988, DRV8825, external drivers wired
for STEP/DIR only) and delta-type kinematics. Only the X/Y motors are corrected. The host
needs `gcc` and `numpy` in the klippy environment (the installer checks).
Full list and recommendations (spreadCycle, `[autotune_tmc]`, microsteps):
[supported hardware](docs/hardware.md).

## Quick start

1. **Install** (links the plugin into Klipper/Kalico, registers it with Moonraker's update
   manager, adds the web panel; `--no-panel` skips the panel):

   ```bash
   cd ~ && git clone https://github.com/tetsu97/klipper-phase-correction.git && ./klipper-phase-correction/install.sh
   ```

2. **Add to `printer.cfg`:**

   ```ini
   [phase_correction]
   steppers: stepper_x, stepper_y
   ```

3. **Restart the Klipper service** while nothing is printing: Mainsail *Power* menu →
   *Service Control* → *Klipper* → *Restart*, or `sudo systemctl restart klipper`.
   (A plain `RESTART` may report `Section 'phase_correction' is not a valid config section`.)

> [!TIP]
> **Finish the driver setup first and turn CoolStep off on X/Y.** With
> [klipper_tmc_autotune](https://github.com/andrewmcgr/klipper_tmc_autotune): `semin: 0`
> in `[autotune_tmc stepper_x]` and `[autotune_tmc stepper_y]`; without it remove
> `driver_SEMIN`. A later change of current, microsteps or chopper switches the correction
> off until it is set back or you recalibrate. [Why](docs/hardware.md)

> [!WARNING]
> The calibration moves the toolhead across the bed at up to 280 mm/s motor speed.
> * Clear the **whole bed** first.
> * It cannot be paused; the panel's *Stop after this point* (or an emergency stop) ends it and keeps the previous calibration.
> * It replaces the previous calibration (kept as a backup: `PHASE_CORRECTION_RESTORE`) and switches the correction on.

4. **Calibrate:** open **Phase correction** in the Mainsail sidebar. The first time, a
   short guide explains what will happen; nothing moves until you confirm. Home the
   printer, then **Calibrate** with *Verify afterwards* ticked: about 20 minutes for two
   motors (12 to calibrate, 7 for the ON/OFF check with graphs).

<p align="center">
  <img src="docs/img/panel-overview.png" width="720" alt="Web panel Overview with the next step, status and the Calibrate button">
</p>

<details>
<summary>The same from the console</summary>

```gcode
G28                             ; all axes
PHASE_CORRECTION_CALIBRATE      ; ~12 min for two motors
PHASE_CORRECTION_VERIFY         ; optional, ~7 min, ON/OFF check with graphs
```

</details>

That is all: the profile loads and the correction switches on at every start. To undo,
remove the `[phase_correction]` section and the printer is stock again.

**Updates** come like Klipper's or Mainsail's, through Moonraker's update manager while
the printer is idle (press refresh first; it looks by itself only every few weeks). The
release notes say when a recalibration is needed; usually it is not.
[Installation, updates, uninstall](docs/installation.md)

## Web panel

<p align="center">
  <img src="docs/img/panel-verify.png" width="720" alt="Web panel: verification report with off/on curves, change per speed and spectra">
</p>

Live progress while calibrating, interactive reports, and enable / verify / calibrate
buttons, as its own item in the Mainsail sidebar (or at
`http://<printer>/server/phase-correction/`). Its *How it works* tab draws the correction
live from your own profile. [Web panel](docs/web_panel.md) ·
[KlipperScreen menu](docs/klipperscreen.md)

## Commands

| Command | What it does |
|---|---|
| `PHASE_CORRECTION_CALIBRATE` | Measure, save the profile, enable the correction |
| `PHASE_CORRECTION_VERIFY` | Randomised ON/OFF check with graphs |
| `PHASE_CORRECTION_TRIM` | Experimental: a 2-minute check of the correction's size, e.g. warm in `PRINT_START` (`ALLOW_PRINT=1`); keeps a new gain only if it measurably helps |
| `PHASE_CORRECTION_STATUS` | State, tables, speed range, driver checks |
| `PHASE_CORRECTION_ENABLE` / `DISABLE` | Switch on / off until the next restart |
| `PHASE_CORRECTION_RESTORE` | Bring back the previous calibration |

Also: an OFF/ON comparison in [Shake&Tune](https://github.com/Frix-x/klippain-shaketune)'s
vibrations profile ([docs](docs/shaketune.md)) and experimental tools. All commands and
options: [calibration and verification](docs/calibration.md#other-commands),
[configuration](docs/configuration.md).

## Help test it

1. Install, calibrate and run `PHASE_CORRECTION_VERIFY`. A result without improvement, or
   an error, is as useful as a good one.
2. If you can, run `PHASE_CORRECTION_VERIFY` again a day later without recalibrating.
3. Send the result:
   * **web panel**, no account: *Past tests* → tick the tests → **Report**, then **only to
     the developer** (private) or **public on GitHub** (after a check);
   * **GitHub:** [open a test report](https://github.com/tetsu97/klipper-phase-correction/issues/new?template=test-report.yml)
     with the newest `verify-*.json` (+ `.png`); *Report* → *Save ZIP* in the panel packs
     them;
   * **Voron Discord:** the **klipper-phase-correction** thread in the **#voc_works** forum
     (VOC section) of the [Voron Discord](https://discord.gg/voron), for questions and
     quick results.

**Issues and Discord are public.** `klippy.log` contains your whole `printer.cfg`: remove
passwords, API keys and tokens before you attach it (the panel's *Report* cuts it down
to the motor, driver and accelerometer sections and points out anything that looks like a
token). What to attach for an error: [reporting a problem](docs/troubleshooting.md#reporting-a-problem).

**Most wanted:**
- more TMC2209 / TMC2240 (UART) printers
- mainline Klipper on CoreXY printers
- cartesian and bed-slinger printers
- other accelerometers (LIS2DW, MPU-xxxx, Beacon)
- print comparisons (`tools/vfa_test.py`, [tools](docs/tools.md))

## FAQ

### Does it replace input shaping?

No. Input shaping suppresses frame resonances excited by the motion; this plugin removes a
source of excitation in the motors themselves. Run `SHAPER_CALIBRATE` first, as usual.

### Does it conflict with TMC autotune?

No. Autotune sets up the drivers; this plugin only moves the step timing
and reads the driver settings to know when a calibration no longer fits.
Run both: autotune first, then calibrate. If you change an autotune option
later, recalibrate. [What the plugin leaves alone](#what-this-plugin-does-and-what-it-leaves-alone)

### Is it safe for homing and printing?

At standstill the correction is zero, and it fades in only from about 0.5 mm/s motor
speed. Homing and probing moves are never corrected, so endstop and probe triggers are not
shifted. Switching it on or off and the measurements are refused during a print unless you
ask for it (`ALLOW_PRINT=1`). [Safety properties](docs/how_it_works.md#safety-properties)

### What if I change motor current or driver settings?

The calibration remembers the driver settings it was measured with. If one changes, the
correction switches off for that motor and the console says which setting changed. Set it
back and the correction comes on again by itself. If you keep the new setting, recalibrate.

### Is this Prusa's phase stepping?

<details>
<summary>No: the idea comes from it, the method is different</summary>

| | Phase stepping (Prusa, RRF `M970`) | This plugin |
|---|---|---|
| How | firmware sets the coil currents directly (TMC XDIRECT over SPI) | the driver keeps its own sine table; the plugin moves *when* each STEP pulse lands |
| Angle resolution | continuous | microsteps, smoothed by the motor's inductance and inertia |
| Host→MCU step data | unchanged | about 10× more for the corrected motors |
| Firmware | dedicated firmware | stock Kalico or Klipper |

Direct mode does it more cleanly and at a finer resolution; step timing does it without a
firmware fork and without a fast driver bus. [Full comparison](docs/how_it_works.md#compared-with-phase-stepping)

</details>

### Where are my results?

In `printer_data/config/phase_correction/` (reports, the profile `profile.json`, images,
raw data); the web panel's *Past tests* lists them with downloads. They stay on the
printer; only a report you send yourself leaves it.

### How do I turn it off?

`PHASE_CORRECTION_DISABLE` (until the next restart), `auto_enable: False` in
`[phase_correction]` (stays off), or remove the section (stock printer). Uninstall:
[installation](docs/installation.md#uninstall).

### Something does not work

[Troubleshooting](docs/troubleshooting.md) covers the console messages, missing PNG graphs
and updates; [reporting a problem](docs/troubleshooting.md#reporting-a-problem) says what
to send.

## Documentation

* **Use:** [Installation and updates](docs/installation.md) ·
  [Supported hardware](docs/hardware.md) ·
  [Calibration and verification](docs/calibration.md) ·
  [Web panel](docs/web_panel.md) ·
  [KlipperScreen](docs/klipperscreen.md) ·
  [Troubleshooting](docs/troubleshooting.md)
* **Reference:** [Configuration](docs/configuration.md) ·
  [Status reference](docs/status.md) ·
  [Results](docs/results.md) ·
  [How it works](docs/how_it_works.md) ·
  [Offline tools](docs/tools.md)
* **Development:** [Upstream hooks](docs/upstream_hooks.md) ·
  [Releases and update channels](docs/releasing.md) ·
  [Tests](tests/README.md) ·
  [Changelog](CHANGELOG.md)

## License

GNU GPLv3, like Klipper/Kalico; see [LICENSE](LICENSE). Parts of the correction model and
calibration follow Prusa's Buddy firmware (GPLv3). The experimental 3-axis read-out and joint
calibration (`AXES=3d`, `JOINT=1`) follow the approach of MRX8024's
[stepper ripple compensation](https://github.com/MRX8024/klipper/blob/work-stepper-ripple-comp-20261015/docs/Stepper_Ripple_Compensation.md)
for Klipper (GPLv3).
