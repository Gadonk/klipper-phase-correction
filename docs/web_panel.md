# Web panel (Mainsail / Fluidd)

A single HTML page that shows phase correction live and draws the reports
interactively. It runs in any browser and gets its own **Phase correction**
item in the Mainsail sidebar. Mainsail has no API for custom dashboard
panels, so the panel is a separate page with a "← Printer" button. A
native dashboard panel is available as a provisional Mainsail build (see
below).

![sidebar item in Mainsail](img/panel-mainsail.png)
![overview](img/panel-overview.png)

## What it shows

* **Status and buttons**: correction on/off with how many motors it is
  attached to (*on · 2/2 motors*; *on · motors off* until the motors are
  enabled), profile state (mismatch, forced, not calibrated), and the
  **Enable/Disable**, **Live**, **Verify**, **Vibration test** and
  **Calibrate** buttons. *Vibration test* is the OFF/ON comparison with
  Shake&Tune or Wobblescope ([docs](shaketune.md)); its dialog says which
  of them work on the printer. The
  measurement buttons are only active when all axes are homed, nothing
  is printing, numpy is installed and an accelerometer is configured; they
  ask for confirmation first, and the state is checked again at *Start*. Enable/Disable acts at once (not while printing).
* **Next step**: a card on the Overview with what to do now and why a
  button is disabled: home the printer (*Home all axes* sends `G28` after
  a confirmation), calibrate, verify; the button of the next step is the
  highlighted one. The Calibrate dialog can run the
  verification right after it (*Verify afterwards*, one script: the
  verification starts only if the calibration succeeded).
* **Errors and stopping**: a failed command stays on the Overview (with
  *dismiss*) instead of a browser alert. The run card has **Stop after
  this point** (a calibration keeps the previous profile, a verification
  writes no report and restores the correction state) and **Emergency
  stop** (two clicks; Klipper then needs `FIRMWARE_RESTART`). After a run
  the card says how it ended (finished, stopped, failed with the message),
  links the report and shows the run's warnings (status `last_run`).
* **Previous profile**: the Profile card offers *Restore…* when a previous
  profile exists (`PHASE_CORRECTION_RESTORE`; again swaps back).
* **Before calibrating**: while the next step is a calibration, the
  Overview lists what the panel can see from the status, live: Klipper and
  the plugin ready, nothing printing or measuring, numpy, the accelerometer
  each motor would use (a warning when it was picked by the config order or
  is not loaded), homed axes, the motors and groups, the kinematics, a
  driver whose phase did not match at startup, the saved profile and the
  time. *To fix* is exactly what keeps *Calibrate* greyed out (one rule for
  the buttons, this list and the check at *Start*); *check* and *note* never
  block. Below it what only you can check (bed clear, accelerometer firm,
  cables), and what Klipper checks when the run starts (accelerometer data
  at standstill, every driver's microstep position).
* **First calibration guide**: offered on the Overview until the printer
  has a profile (*Not now* hides the offer; the guide stays reachable from
  *Before calibrating* and the *How it works* tab). Five steps in the *How
  it works* tab: the motor error, the step timing that cancels it, what the
  calibration will do on this printer (time, motors, speeds, from the
  status), the readiness list above, and how to read the result. The steps
  with charts use an **example** - a real profile from the project's test
  printer and the verification that measured exactly its tables
  (`web/demo/`, `tests/test_web_demo.py` checks the pair) - labelled on
  every view and never shown as your result. The guide sends nothing to the
  printer; its last step opens the usual *Calibrate…* dialog (or *Home all
  axes…*). `?guide=N` opens step N. The same guide as a pop-up for
  Mainsail, Fluidd and KlipperScreen, text only: `PHASE_CORRECTION_GUIDE`
  ([calibration](calibration.md)).

  ![first calibration guide, step 1](img/panel-guide.png)
* **Live progress**: while `PHASE_CORRECTION_CALIBRATE` or
  `PHASE_CORRECTION_VERIFY` runs, from the panel or from the console, you see
  the point, speed, direction, ON/OFF state, remaining time and the console
  output. The graph fills in as points are measured. Mainsail's status line
  shows the same progress (`M117`-style message, needs `[display_status]`).
* **Live view**: the **Live** button runs `PHASE_CORRECTION_LIVE` for one
  motor at one speed (chosen in the dialog) and shows the motor harmonics
  with the correction off and on as bars, updated after every stroke, with
  a *Stop* button ([live view](calibration.md#phase_correction_live)).
* **Settings**: the measurement defaults, edited and saved on the printer
  without a restart: calibration and verification speed points (add,
  remove, generate log-spaced, or automatic; points above the toolhead
  limit shown crossed out, estimated time), toolhead speed limit,
  acceleration, travel speed, margin, centre, Z height, calibration model,
  accelerometer (for all motors or per motor, with the chip each motor
  uses now), raw data, startup notes in the console (on or off) and the
  live view defaults. Only a value that is not
  the default shows where it comes from (*printer.cfg*, *panel*) and can be
  reset; changes stay a draft until *Save*. See
  [configuration](configuration.md#settings-from-the-web-panel).

  ![settings](img/panel-settings.png)
* **Overview**: per motor, the newest verified result with its date and
  95 % interval (*no clear change* when the interval includes zero), or
  the calibration's estimate when there is no verification newer than the
  profile (a verification of other tables is marked as such; with 0.11
  reports this is exact, by `tables_id`, older ones by date), plus an
  off/on graph.
  Only a verified reduction is shown in green.
* **Speed choice**: the Calibrate and Verify dialogs have a *Speeds*
  section (presets, motor speed range, toolhead limit, points to leave
  out, estimated time) that always starts from the printer's defaults
  (Settings / printer.cfg); a change there applies to that run only. See
  [choosing the speeds](calibration.md#choosing-the-speeds).

  ![speed choice](img/panel-speeds.png)

* **Add speeds, motor pairs**: above *Speeds*, the Calibrate dialog
  offers *Add speeds to the current calibration* (`MERGE=1`: measure
  only the chosen speeds, e.g. slow ones below the lowest calibrated
  speed, and merge them into the current tables) once a calibration is
  installed, and on a printer with motor pairs *a table per motor*
  (`SPLIT=1`). What is not possible on this printer is shown with the
  reason instead of failing as a command (status `calibrate`). See
  [choosing the speeds](calibration.md#choosing-the-speeds).

* **Fine sweep**: the Verify dialog's *Fine sweep* switch runs
  `PHASE_CORRECTION_VERIFY SWEEP=`: many speeds, one repeat, to find a
  residual between the calibration speeds. Empty fields are the default
  range (every 2.5 Hz of electrical frequency from 20 to 150 Hz, 53
  speeds, about 8 min per motor); or give a motor speed range and step
  (at most 200 speeds). The speed list does not apply then, the toolhead
  limit does. A sweep report does not count as a verification of the
  profile. See [fine sweep](calibration.md#phase_correction_verify).

* **Numbers**: the headline is the change in motor vibration over the
  whole speed range (negative = less vibration) (the shaded area between off and on), always next to the per-speed
  range and the weakest speed; see
  [calibration.md](calibration.md#phase_correction_verify).
* **Calibration reports**: first one graph of all motor harmonics before
  and after (the in-run estimate, skipped points counted as unchanged);
  under *Per-harmonic detail* the heat maps (harmonic × direction × speed),
  lines per harmonic, the applied correction profile and a table (with the
  last probe of skipped points).
* **PNG**: in the report tabs a link to the report's PNG graph. Without
  one the panel says why (*matplotlib missing*, *PNG failed*) and offers
  **Draw PNG** (`PHASE_CORRECTION_PLOT`): with an explanation and the
  `pip install` command when matplotlib is missing, with the error and a
  link to `report.log` after a failed drawing.
* **Verification reports**: off vs on, change per speed with 95 % confidence
  whiskers, the vibration **spectrum** at any measured speed with the motor
  harmonics marked, and an on/off map in dB over speed and frequency. With
  `ARMS=` of more than two arms the panel shows the first two as "off/on";
  use the JSON or `tools/diag_eval.py` for the others. *Send this result*
  opens the report dialog (below) with this test; a link opens
  the public GitHub test report form prefilled with the versions, motors
  and result of the report (they reach GitHub with the link).
* **Past tests**: every run in the results folder, newest first, with a
  filter by type (calibration, verification, Shake&Tune, ...): its JSON,
  PNG and the run's other files (raw recordings, Shake&Tune comparison)
  to download, a link that opens calibration and verification reports, and
  a name of your own (✎). The names are kept in `labels.json` in the
  results folder (written through Moonraker's file upload); the report
  files are not renamed, so `REFIT REPORT=`, links and older panels keep
  working, and a download gets the name in front of the file name. The
  folder's other files (profiles, settings) are listed below them. Each
  run shows a thumbnail of its report image (hover for a larger one);
  a click opens the image full size, and ← → (or a swipe) browse all the
  images of the listed runs, Esc closes. *Gallery* shows the runs as
  cards with large images instead of the list (remembered per browser).
* **Report**: tick tests in *Past tests* and press *Report* (with no test
  ticked: *Report a problem*). You say what it is (test result, problem
  or question), the printer model (needed to send; remembered in this
  browser) and a one-line title; the panel adds what it finds on the
  printer (plugin and firmware version, kinematics, drivers, microsteps,
  current). The dialog lists every file of the report
  with its size, and *show content* shows exactly what goes into the ZIP:
  the tests' JSON and PNG files, and if you tick them the plugin's current
  state (`status.json`, no file paths), the profile, the measurement
  settings and `klippy.log`. In the text files the panel replaces paths,
  URLs, IP and MAC addresses, serial ports and the printer's network name;
  images go as they are. `klippy.log` is read only when you tick it: the
  last three Klipper starts, at most 4 MB, with each `printer.cfg` copy in
  it cut down to the printer, stepper, driver, MCU, accelerometer, input
  shaper and phase_correction sections (macros and everything else
  removed, a line lists what was removed; serial numbers removed). Raw
  recordings are never included. Your comment goes in as `comment.txt`,
  and `manifest.json` (also shown) lists the files and the fields above;
  text that looks like a password, token, webhook or e-mail address is
  pointed out before you save. *Save ZIP* builds the
  file in the browser (nothing is uploaded) with a `manifest.json` listing
  each file's size and SHA-256; attach it to a GitHub issue or send it on
  Discord. When the panel has a report service (`REPORT_API`, see
  [relay](../relay/README.md)), *Send* uploads the ZIP without any account,
  after you choose **Only the developer** (private; the files and the
  details are deleted after 90 days) or **Public on GitHub** (published
  after the developer's check, without your contact; stays until you
  delete it) and agree; the panel then shows a report code and keeps it,
  with a delete token, in this browser (at this address; the last 1000
  reports) so you can delete the report there. Note the code if you may
  want to delete it from another browser.
* **Axes check**: a report whose axes check points to a wrong `axes_map`
  shows a warning above the numbers
  ([troubleshooting](troubleshooting.md)).
* **Between calibration speeds**: a calibration report whose interval
  check flags speeds shows the note with the suggested speeds. For the
  calibration in use, *Measure these speeds* next to it measures only
  those on that motor and merges them into the calibration
  (`PHASE_CORRECTION_CALIBRATE STEPPER=... MERGE=1 GAPS=0 SOURCE=...
  SPEEDS=...` with the report's `HARMONICS=` and `AXES=`, after a
  confirmation; `SOURCE=` is the report's session, so the plugin refuses
  the command if the tables changed before it runs; see
  [MERGE=1](calibration.md#merge1-re-measure-or-add-some-speeds)). The
  speeds are the ones the plugin stored in the report
  (`interval_checks.suggested`); `GAPS=0` keeps the run to exactly the
  speeds the dialog shows. The button is there while the motor's tables
  come from that report (status `sources`), and only for speeds that
  are safe to add (inside a flagged interval, 5 % from its ends and from
  every calibrated speed, a free place in the table); a report from
  before the plugin stored the suggestions shows the intervals without
  advice. A merged report's tiles, speed count and "before vs after"
  chart are of the points measured in that run (the detail below shows
  all); a report of a run that kept the previous calibration says *Not
  installed* and shows what that run measured. The PNG does the same.
* **Profile view**: tables with up to 32 speed points (the connected
  plugin's capacity; 32 for a profile opened without a printer).

Hover (or tap) any mark for exact values. Reports of another format (pre-release
plugin versions) are not shown; run the command again.

![verification report](img/panel-verify.png)
![calibration report](img/panel-calibration.png)

## How it works tab

![How it works tab](img/panel-how.png)

A live version of the README's "How it works" picture for your own
printer. It is read-only: no G-code, no motion, no setting changes.
Everything is computed in the page from the saved profile with a
JavaScript port of the step generator's formula (`ps_shift` in
`phase_correction/phase_sk.c`; `tests/test_web_shift.py` checks the port
against the compiled C code).

Controls: the **motor** (every motor of the profile, the members of an
AWD group and `stepper a0`-style names included), the **direction** (each
has its own tables), the **motor speed** (log slider over the profile's
range, snapping to calibrated speeds, or type a value) and **Play / Pause**
with a slider for the position in the electrical cycle. The tab opens
paused; after *Play* the point runs slowed down by the factor shown, and it
stops when the tab or the browser tab is hidden.

1. **The motor is not perfect** (*estimate*): commanded position (the
   diagonal) against the estimated actual one over one electrical cycle,
   the gap enlarged by the factor in the chart. The estimate is
   −correction: the error that would explain the vibration the
   accelerometer saw. The rotor angle is never measured; that would need
   an encoder on the motor shaft.
2. **The correction** (*exact*): the shift added to the commanded
   position over one electrical cycle at the chosen speed and direction,
   in µm and in microsteps, the harmonics thin behind their sum.
3. **Cancel it with step timing**: the ideal position, the stock
   microstep staircase and the corrected one, and below them the STEP
   pulses of both (zoom: 8 microsteps to the whole cycle). *Sample of the
   step sequence* lists the next steps with their time shift in µs
   (= shift / speed).
4. **How it changes with speed**: the applied amplitude per harmonic and
   direction over speed; dots are calibrated speeds (between them the
   values are interpolated), hatched where the correction ramps in
   (`speed_min` → `speed_full`) and fades out (`fade_start` → `fade_end`).
5. **Measured: vibration off vs on**: the harmonic amplitudes of the
   newest verification of that motor (for a group: of its leader), per
   speed, correction off and on, one harmonic at a time (it opens on the
   one with the most vibration without the correction; *All* shows them
   together). This is the toolhead's vibration, the only measured part of
   the tab.

*Where the numbers come from* lists every parameter with its source. The
microstep size and the electrical period come from `printer.cfg` as
Klipper parsed it (`configfile.settings`: `rotation_distance`,
`full_steps_per_rotation`, `microsteps`, `gear_ratio`), else from the
profile's fingerprint, else a 0.8 mm period with 16 microsteps is assumed
and said so. `speed_min`, `speed_full`, `fade_start`, `fade_end` and
`blend_band` come from `[phase_correction]` or are the plugin's defaults.

Limits: the tab shows the saved profile file (tables changed with REFIT
or SET but not saved are not in it; a `profile:` outside `results_dir`
cannot be read), and not the absolute phase: position 0 is electrical
angle 0 there, while the plugin anchors the angle to the driver's
microstep counter after homing. A profile of a pre-release format is
drawn with a note (the plugin itself asks for a new calibration). Without
a profile the tab says how to get one.

## Inside another page

The panel also works in an iframe (e.g. a dashboard that embeds pages):
it then drops its own *Printer* button and background, and its links back
to the printer open in the whole window, or call
`window.phaseCorrectionNavigate(path)` if the host page provides it.

In any case the panel follows the light / dark mode and primary colour of
the interface that serves it (Mainsail or Fluidd, from their settings in
Moonraker's database), unless a theme was chosen with `?theme=light|dark`.

## Fluidd

The panel works the same in Fluidd, at `http://<printer>/server/phase-correction/`
on Fluidd's address. When Mainsail and Fluidd are both installed (e.g.
Mainsail on port 80, Fluidd on port 81), both nginx sites get it. Fluidd
has no custom sidebar items, so open the address directly or bookmark it.
With `WEBCAM=1` (see below) Fluidd can also show it as an iframe camera.

## Install

`install.sh` installs the panel together with the plugin (`--no-panel`
skips it). To install it separately, e.g. on another nginx site:

```bash
~/klipper-phase-correction/web/install-panel.sh
```

The script (uses `sudo` for the nginx part):

1. adds `location ^~ /server/phase-correction/` (and the older
   `/phase-correction/`) to every Mainsail and Fluidd nginx site,
   serving `~/klipper-phase-correction/web/`, after backing the site file up
   next to itself (`*.bak-phase-correction-<date>`), then tests and reloads
   nginx (it restores the backup if the test fails);
2. adds a **Phase correction** item to the Mainsail sidebar through
   `~/printer_data/config/.theme/navi.json` (other entries in that file are
   kept). Reload Mainsail to see it.

Open it from the sidebar, or directly at
`http://<printer>/server/phase-correction/`.

**Why under `/server/`:** Mainsail and Fluidd are PWAs. Over HTTPS (e.g. a
reverse proxy such as Caddy with a domain) their service worker answers
every page navigation on that address with the interface's own page,
except the Moonraker API paths. At `/phase-correction/` you then get
Mainsail instead of the panel; over plain `http://<IP>` there is no service
worker, so it worked there. `/server/phase-correction/` is served by nginx
itself (`^~` takes it before the `/server` API location), Moonraker never
sees it. After updating from an older version, run `install-panel.sh` once
more: it adds the new location and moves the sidebar item. On an old
bookmark, Ctrl+Shift+R loads the page past the service worker.
URL parameters: `?theme=light` for the light theme, `?tab=overview|calibration|verify|settings|history|how`,
`?guide=0` for the first calibration guide,
and `?verify=<file>.json` / `?calibration=<file>.json` to open a given report (the overview shows it first).

Options: `NGINX_SITE=/etc/nginx/sites-available/fluidd` (one or more site
files instead of the Mainsail and Fluidd ones),
`CONFIG_DIR=~/printer_data/config`, `MOONRAKER=http://localhost:7125`
(another Moonraker instance), `NO_NAVI=1` (no sidebar item), `WEBCAM=1`
(additionally register it as a Mainsail webcam of type HTML iframe, to show
it inside the dashboard's webcam panel).

Remove with `web/install-panel.sh -u` (removes the nginx blocks, the sidebar
item and the webcam entry).

The page is served straight from the repository, so a Moonraker update of
the plugin updates the panel too. It needs no internet access (no CDN).

## Dashboard panel inside Mainsail (experimental)

There is also a native Mainsail dashboard panel (like the Spoolman or MMU
panels). Mainsail cannot load panels from outside, so it ships as a
complete Mainsail build: Mainsail (base version in
`web/mainsail/build.json`) plus the panel. Its source (Mainsail is GPLv3)
is in [`web/mainsail/source/`](../web/mainsail/source/README.md): a patch
against Mainsail `v2.19.0` with rebuild instructions. Nothing has been
proposed to Mainsail upstream yet.

Before the first calibration the panel offers the first calibration guide:
*Open the guide* opens this page at `?guide=0`, *Guide as pop-up* sends
`PHASE_CORRECTION_GUIDE`.

```bash
~/klipper-phase-correction/web/install-mainsail-panel.sh      # install / update
~/klipper-phase-correction/web/install-mainsail-panel.sh -u   # back to stock
```

* It **replaces the files** in `~/mainsail` (`MAINSAIL_PATH=` for another
  location) with `rsync --delete`; anything else you put in that directory
  is removed. `config.json` is kept, and Mainsail's settings live in
  Moonraker and are kept too. Needs `curl`, `unzip` and `rsync`.
* The build is downloaded from the plugin's GitHub release (URL and
  checksum in `web/mainsail/build.json`); without internet on the printer
  download it elsewhere and run the script with `ZIP=/path/to/the.zip`.
* Each time it replaces a stock (non-panel) Mainsail, that Mainsail is
  saved to `~/mainsail.stock-before-phase-correction` (the previous copy
  is replaced). `-u` restores the latest copy.
* Reload the browser with Ctrl+F5 afterwards. The panel shows up on the
  dashboard when Klipper has a `[phase_correction]` section.
* Mainsail's own **Update** button installs stock Mainsail again and the
  panel disappears. Run the script again after a Mainsail update. It refuses
  to install over a newer Mainsail (that would be a downgrade) unless
  `FORCE=1`; update the plugin to get a panel build for the newer version.
* Fluidd is not supported; use the separate page above.

## Manual setup

If you prefer to edit nginx yourself, add this inside the `server { }` block
of your Mainsail or Fluidd site, before `location / {` (replace `/home/pi`
by your home directory), then `sudo nginx -t && sudo systemctl reload nginx`:

```nginx
# phase_correction panel begin
location ^~ /server/phase-correction/ {
    alias /home/pi/klipper-phase-correction/web/;
    index index.html;
    add_header Cache-Control "no-cache";
}
location = /server/phase-correction {
    absolute_redirect off;
    return 301 /server/phase-correction/;
}
# phase_correction panel end
```

With these marker lines `install-panel.sh -u` can remove the block later.
Then add the sidebar item to `~/printer_data/config/.theme/navi.json`; for a
new file:

```json
[{"title": "Phase correction", "href": "/server/phase-correction/", "target": "_self", "position": 25}]
```

If the file exists, append the object to its array.

## How it talks to the printer

* Moonraker websocket on the same host: subscribes to the `phase_correction`
  status object and sends G-code through `printer.gcode.script`. The live
  view's and the run card's *Stop* call `printer.phase_correction.stop` (a
  Klipper API endpoint that Moonraker forwards); *Save* in Settings calls
  `printer.phase_correction.settings` the same way, and the *Vibration
  test* dialog `printer.phase_correction.vibration_test` (which tools work,
  run times).
* Reports (`calibration-*.json`, `verify-*.json`) are read from
  `results_dir` through Moonraker's file API. That works only when
  `results_dir` is inside the config directory (the default).
* The *How it works* tab reads the profile (`profile.json`) the same way
  and asks once for `configfile.settings` (`printer.objects.query`).

The page does nothing on its own. It only moves the printer when you press
Live, Verify, Vibration test or Calibrate and confirm. It connects to Moonraker without
credentials: if Moonraker requires a login, add your network to
`trusted_clients`, otherwise the page cannot connect.

## Status fields

The page reads the `phase_correction` status object; all fields are in
[status.md](status.md).
