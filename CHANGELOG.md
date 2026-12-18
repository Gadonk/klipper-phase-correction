# Changelog

## 0.16.1 (2026-12-18)

* **Clearer console messages:** messages start with `info:` (nothing to
  do), `advice:` (optional) or `WARNING:` (the correction is off or a
  result is unreliable), say whether the printer works normally, end with
  what to do and link to their troubleshooting entry. Driver notes that
  apply to several motors are one line.
* **Driver remarks off the console:** `multistep_filt with dedge`
  (Klipper's default on TMC2208/2209) and `TOFF=1 with TBL=1` are no longer
  printed at every start. Their effect on the correction is not known, and
  they were read as something to fix in Klipper or klipper_tmc_autotune.
  They show as `driver info` in `PHASE_CORRECTION_STATUS` and in
  klippy.log.
* **New setting `startup_notes`** (panel: Settings, Advanced, *Startup
  notes*): `False` keeps the remaining driver advice at startup out of the
  console (it stays in klippy.log and the status). Warnings that switch
  the correction off always show.
* **Docs:** README explains what the plugin changes and what it leaves
  alone (TMC autotune, input shaping, driver registers); troubleshooting
  rewritten as message, meaning, whether to act, what to do. The default
  calibration speeds in configuration.md and hardware.md were out of date
  (now 12.5–350 Hz, 14 points).
* **Link guard over USB:** the burst of step data at the start of a new
  batch of moves was taken for a link that cannot keep up: `the link 'mcu'
  (USB) cannot carry the full correction`, and the step compression went
  from 2.0 to 2.6 µs for about 5 s. A backlog over USB now counts only when
  it lasts 0.25 s of real time. CAN and UART are unchanged.

## 0.16.0 (2026-12-11)

Everything from the betas below. **No recalibration needed.** Compared with
0.15.3:

* **New:** calibration from 10 mm/s by default (20 mm/s before);
  *Add speeds* (`MERGE=1`) and *a table per motor* (`SPLIT=1`) in the
  panel; `SPLIT=1` for motor pairs that turn in opposite senses;
  `harmonics_<stepper>` for a list per motor.
* **Switching on and off:** a print started right after a restart is
  corrected; a correction that starts or ends while the motors move fades
  in or out instead of jumping.
* **Safer:** a driver whose microstep counter (MSCNT) does not move is
  found and named; a solo move of `SPLIT=1` that the drivers do not
  confirm stops the calibration; motors of a `JOINT=1` calibration are
  written, cleared and switched only together.
* **Fixed:** `PHASE_CORRECTION_TRIM` while printing with a large change of
  the gain could shut Klipper down; pauses of 0.13-0.19 s on printers with
  many motors; errors at the end of `VERIFY MOVES=1` and
  `PHASE_CORRECTION_LIVE`.
* New installations start on the newest stable release, not on `main`.
* **Going back to 0.15.x:** take `harmonics_<stepper>` out of
  `printer.cfg` first (see 0.16.0-beta.1).

## 0.16.0-beta.6 (2026-12-11)

Fixes from two independent reviews of everything that is new since 0.15.3.
**Recommended for everyone on 0.16.0-beta.4 or beta.5.**

* **Switching on while moving could shut Klipper down** ("Invalid
  sequence"; 0.16.0-beta.4 and beta.5, found in a simulation, not reported
  from a printer). It needed an input shaper, in most cases pressure
  advance off, 64 microsteps or finer, and a switch-on within a few
  microseconds of the wrong moment: the plugin then looked for past moves
  the firmware had already dropped, took the correction for zero and put it
  on at once instead of fading it in. The same look could read outside the
  move queue at the first move after a pause of more than a second. The
  plugin now checks first how far back the queue reaches. The C helper is
  rebuilt at the next start by itself.
* **An angle reference that changes while the motor moves** (a driver that
  was reset and read again) no longer makes the correction jump: the old
  one fades out, the new one fades in.
* **`PHASE_CORRECTION_TRIM` could hang Klipper** when the gain in use had
  been set by hand with more than four decimals and the tables were at
  their limits.
* **A measurement right after a restart** (`TRIM` or `VERIFY` in a start
  macro) could leave the correction off until the next restart.
* **`VERIFY ARMS=file:`** with a profile calibrated together with a motor
  that is no longer in `steppers` shut Klipper down; it is now refused with
  a message.
* **`PHASE_CORRECTION_LOAD FILE=`** of a profile with only some of the
  motors of a `JOINT=1` calibration is refused: the other motors' tables
  would not fit any more.
* **`SPLIT=1`** does not start to move a motor on its own when it cannot
  write the file that warns about it after a restart.
* `harmonics_<stepper>` works for stepper names with capital letters
  (`[stepper A0]`).

## 0.16.0-beta.5 (2026-12-11)

* **A print right after a restart, second part:** when a startup macro set
  the drivers only after the homing (a `[delayed_gcode]` waits while `G28`
  runs) and the print then never paused, the correction still stayed off
  until the end of the print. It no longer waits for a standstill: it fades
  in as soon as the setup matches. The console message names the current
  difference.
* **The setup check no longer reads the calibration reports every time.**
  With several motors whose H1 or H2 table starts from zero, the host read
  each motor's report again at every check (every 5 s at a standstill,
  after every homing): on a six-motor Phoenix MINI with a Pi 4 it stopped
  for 0.13-0.19 s each time. Each report is now read once, at startup.

## 0.16.0-beta.4 (2026-12-11)

* **A print started right after a restart is corrected.** The correction
  was switched on only once the printer stood still with no command
  running: a homing and a print sent at once after a restart could run
  without it to the end, with no message. It is now also switched on at the
  end of the homing, or at a later standstill of the print, when the driver
  setup matches the profile. A print that is still without it after a
  minute says so in the console, with the reason.
* **A correction that ends in the middle of a move fades out.** If a motor
  lost its angle reference while moving (for example its driver was reset),
  the correction came off at once; at fine microsteps that could shut
  Klipper down ("Invalid sequence", in a simulation from 64 microsteps on
  with a large correction, from 128 on with a small one). It now goes down
  in steps of a quarter microstep, and comes back the same way. At a
  standstill it still switches at once. The C helper is rebuilt at the
  next start by itself.
* **One motor's refused tables no longer cost the whole calibration.**
  Tables outside the limits (usually two speeds very close together) ended
  the run with an error: the other motors' new tables and the report were
  lost. Now only that motor (with `JOINT=1` the whole unit) keeps its
  previous calibration, and the report is written.
* **`SPLIT=1` rejects points with `little improvement`** like the other
  calibrations: more than 3 µm and more than half of the vibration left
  with both motors corrected. In 18 `SPLIT=1` calibrations this applies to
  3 of 620 accepted points; two of them (28 → 17 µm, 29 → 15 µm) had one
  motor's correction 60-90° off the runs that reached 1.2 µm.
* **`JOINT=1`:** a failure on the way back (carriages, last moves) brings
  the previous tables back. Before, the new ones stayed in use, unsaved.
* **Report relay** (the service behind *Send* in the panel; nothing to
  update on the printer): a sender is slowed down long before the daily
  limits are used up, a report stays deletable when its public issue was deleted by hand,
  a failed publication leaves no public issue behind, and deleted reports
  free their space.
* **Web panel:** deleting a report right after sending it could say
  *deleted* although the relay did not find it yet; it now asks to try
  again in a few minutes and keeps the delete key.

## 0.16.0-beta.3 (2026-12-11)

* **Web panel, security:** a verification report from someone else could
  run a script in the panel (the link table was written into the page
  unescaped). Update before opening reports you did not make yourself.
  Also in 0.15.3.
* **Web panel:** a motor without correction because its driver's counter
  stands still or runs backwards now shows as *on · driver fault*, with
  the reason in the Overview (before: *motors off*, reason only in the
  guide). A `PHASE_CORRECTION_TRIM` gain in effect is shown as well.
* **`CALIBRATE HARMONICS=` on a motor pair** whose angle changed since the
  calibration is refused: the harmonics it would keep do not fit the new
  angle, and the run took it over as theirs. Only pairs whose tables
  depend on the angle (opposite `dir_pin` sense without `SPLIT=1`,
  `JOINT=1`).
* **`JOINT=1`** holds the correction below the lowest calibrated speed by
  the same rule as the other calibrations: a plan of only fast speeds no
  longer applies its value down to a standstill.
* **`VERIFY ARMS=file:...`** runs the file's tables as calibrated, without
  the `TRIM` gain of the tables in use, and refuses tables made at another
  angle between the motors of a pair (`FORCE=1` to verify them anyway).
* **`PHASE_CORRECTION_TRIM GAIN=` / `RESET=1` while printing** could shut
  Klipper down ("Invalid sequence" / "Internal error in stepcompress")
  when a large gain change met a large correction at fine microsteps (in a
  simulation: 0.7 to 1.3, from 64 microsteps on). The gain now changes in
  small steps. Changes of up to 0.1 were not affected.
* **Link guard:** an MCU with capital letters in its name (`[mcu EBB]`) was
  taken for an unknown link: no rate budget on CAN / UART, and MCUs on one
  CAN bus were not counted together.
* **New installations start on the newest stable release.** `install.sh`
  registered Moonraker's `channel: stable` but left the fresh clone on
  `main`, so new users ran the beta. `--channel beta` / `--channel dev`
  install the newest beta / commit. Existing installations are not moved.
* **`PHASE_CORRECTION_TRIM`:** a fitted gain that would take the tables
  over their limits is reduced instead of ending the command with an
  error. The gain of hand-set tables ends with them.
* **Calibration graph (PNG):** points without an accepted correction are
  drawn unchanged under *After calibration*, as in the panel, not with the
  result of the rejected correction.

## 0.16.0-beta.2 (2026-12-11)

* **A driver counter that does not move is caught.** If two standstill
  reads of a driver's microstep counter (MSCNT) give the same value
  although the motor moved between them, that motor gets no angle
  reference (no correction, CALIBRATE / VERIFY refuse) and the console,
  `PHASE_CORRECTION_STATUS`, the guide and the panel say why. Before,
  such a motor could pass as "reference ok": Kalico and Klipper take
  their phase offset from the same counter at every homing, so a counter
  that never moves always matched it, and the correction would have used
  a wrong angle. Seen on Discord: external TMC5160 modules on software
  SPI, MSCNT 0 on X and Y at every homing. One extra read of the
  driver's IOIN register names the likely cause: reads that do not come
  back (version 0 / 0xff: the SDO / MISO line, the module's logic power;
  Klipper then cannot see the driver's faults either) or a section that
  talks to a driver without this motor's step pulses (`cs_pin` /
  `uart_pin`). New status entry `stuck`.

## 0.16.0-beta.1 (2026-12-10)

* **The default calibration starts at 10 mm/s (20 mm/s before).** Two
  more points (12.5 and 18.125 Hz electrical: 10 and 14.5 mm/s at a
  0.8 mm period), 14 in all, about a minute longer. Below the lowest
  calibrated speed the tables hold that speed's value, and that is where
  the verifications showed the largest rest: on a community AWD
  calibration from 20 mm/s the held H1 made 10 mm/s worse (6 → 12 µm);
  on the Phoenix MINI, measuring 10 and 14.5 mm/s took H4 at 10 mm/s
  from 12–27 µm to 0.1–1.1 µm and two AWD pairs from −57 / −60 % to
  −90 / −84 %. On black2 (2WD, 10. 12. 2026) the new defaults against
  20–280 mm/s on the same day: X −85 → −89 %, Y −92 → −92 %; at 10 and
  14.5 mm/s 0.6–0.8 µm less, at no speed more than 0.24 µm worse. A
  point the probes cannot measure there (H1 is often
  below the accelerometer's noise at 10 mm/s) stays held as before.
  Calibrations made with the old defaults keep working; *Add speeds* in
  the panel (or `SPEEDS=10,14.5 MERGE=1`) adds the slow points to them.
  `calibration_speeds:` / `SPEEDS=` are unchanged.

* **Web panel: `SPLIT=1` and `MERGE=1` in the Calibrate dialog.** Both
  were console-only, and users with AWD printers asked on Discord for
  them in the panel. Above *Speeds* the dialog now has:
  * *What to do*: **New calibration** (as before), or **Add speeds to
    the current calibration**: measure only the speeds you pick and
    merge them into the current tables (`MERGE=1`), the other speeds
    keep their values. Per motor it shows the calibrated speeds and a
    list to add, prefilled with the verification speeds below the
    lowest calibrated one and the speeds the report suggests between
    calibration speeds. Slow speeds are what it is for first: below the
    lowest calibrated speed the correction is held from there, and on a
    community AWD calibration from 20 mm/s the held H1 made 10 mm/s
    worse (6 → 12 µm); on the Phoenix MINI a calibration with 10 and
    14.5 mm/s took two AWD pairs from −57 / −60 % to −90 / −84 %. The dialog says which calibrated
    speed a new one replaces (within 5 %), how many table points result
    and how long it takes. Each motor is merged into its own
    calibration (`SOURCE=`), so motors calibrated in different runs
    work too.
  * *Motor pairs* (printers with a group of two motors): **a table per
    motor** (`SPLIT=1`) with a short note on when it is worth it (the
    angle between the two motors changes: a motor sync run again, lost
    steps, AWD without `SYNC_MOTORS RESTORE_SYNC=1`). Ticked when the
    pairs have a table per motor already.
  * What cannot run is shown with its reason instead of failing as a
    command: a motor that cannot be merged into (a table per motor, no
    calibration yet, a changed driver setup or harmonics list) or a
    pair that cannot be split (coarse microsteps, a group that does not
    turn alone). The reasons come from the plugin: the new status entry
    `calibrate` (per motor: `tables`, `merge`, `split`) uses the same
    checks as the commands.

* **Harmonics per motor: `harmonics_<stepper>`.** A harmonic can help on
  one motor and not on another. Issue #35 (NSO2, Cartesian, one X motor
  and a Y pair calibrated with `SPLIT=1`): H4 took X from −89 % to −94 %
  of the motor vibration (50 mm/s: −60 → −92 %, 60 mm/s: −44 → −83 %) and
  did nothing for the Y pair. Until now `harmonics` was one list for all
  motors; the way around was to change it between two calibrations, and
  the next calibration of all motors gave Y its H4 back. Now:

  ```ini
  harmonics: 1, 2, 4
  harmonics_stepper_y: 1, 2
  ```

  X is calibrated and corrected with H1, H2, H4, the Y pair with H1, H2.
  The list is a selection from `harmonics` (anything else is refused at
  start); for motors that turn together it is given for the group's
  first motor and holds for the group (refused for another motor of it,
  with the option to use instead).
  * Every calibration measures each motor with its own list (normal,
    `SPLIT=1`, `WARM=1`, `MERGE=1`, the speeds added between calibration
    speeds). `HARMONICS=` selects within each motor's list and is refused
    when that leaves a selected motor nothing. `SPLIT=1` takes the
    group's list as "all harmonics".
  * A harmonic outside a motor's list has no table on that motor. A
    calibration removes an old one (it is not kept like the tables of a
    harmonic left out with `HARMONICS=`), a profile loads without it
    (note in `STATUS` and the panel: `the profile's H4 table is not used
    (harmonics_stepper_y: 1, 2)`), and no command can set one. While the
    motor has not been calibrated since, a save keeps the table in the
    file, so taking the option out again brings it back; the first
    calibration of that motor drops it.
  * The profile (for a motor with a list of its own; a profile without
    lists is written as before) and the calibration report record the
    list per motor (`steppers.<motor>.harmonics`); the report's `harmonics` are all that
    were calibrated in the run. Profiles and reports from before load,
    refit and warm-start as before. `MERGE=1` compares the motor's list
    in the report with the one now; a report from before counts as
    having calibrated all of `harmonics` on every motor, so a motor whose
    list got shorter needs one full calibration before it can be merged
    into (the message says so instead of naming a `HARMONICS=` that
    cannot work).
  * Verification: "motor vibration" of a motor counts the harmonics of
    its own list, as do `PHASE_CORRECTION_TRIM` and the live view. Every
    harmonic of `harmonics` is still measured on every motor. For a
    motor with a shorter list the console, the PNG and the panel also
    give the change with the other harmonics counted (`disp_harm_all` in
    the report): an uncorrected harmonic is as large on as off, so a
    shorter list would otherwise look better only because it counts
    less. Compare two lists on that figure. The "correction makes H…
    worse" and "below the noise" checks look at the motor's own
    harmonics.
  * Panel: the Overview, the Settings tab, the calibration / verification
    / live dialogs and the *How it works* tab show the list per motor
    when one differs; calibration reports draw the motor's own
    harmonics, and *Measure these speeds* sends the harmonics that motor
    was calibrated with (no button when the motor's list changed since).
    Status object: `motor_harmonics`.
  * Lists per motor and `JOINT=1` do not mix (a harmonic solved over
    the motors together is not valid on some of them alone). While any
    `harmonics_<stepper>` is configured, every motor with tables from a
    `JOINT=1` calibration is a profile mismatch (correction off:
    `harmonics_<stepper> cannot be combined with tables from a JOINT=1
    calibration: remove the override, or recalibrate without JOINT`),
    `JOINT=1` is refused, and nothing measures for or changes those
    tables (a calibration of these motors, `REFIT`, `TRIM` also with
    `GAIN=`, a `VERIFY ARMS=file:` arm). A save writes their entries as loaded, so
    without the lists the profile is the one from before.
  * A table kept in the file for a harmonic outside a motor's list keeps
    the calibration it came from. It is dropped by the save after the
    motor got another calibration, another model
    (`PHASE_CORRECTION_REFIT`) or a `PHASE_CORRECTION_CLEAR`, also when
    the points in use are the same. Without any `harmonics_<stepper>`
    in the config nothing changes: a harmonic left out of `harmonics`
    is kept by the rule of 0.15.2.
  * **Going back to 0.15.2:** take the `harmonics_<stepper>` lines out
    of `printer.cfg` first (0.15.2 refuses to start with them). It loads
    the profile and ignores the list per motor: a table that was kept in
    the file for a harmonic outside a motor's list (see above) is active
    again, a harmonic that was calibrated away stays empty. It also
    reads only the report's `harmonics`, which are all that any motor
    was calibrated with: `REFIT` of such a report can clear a table the
    motor never had measured, and `MERGE=1` takes the whole list as that
    motor's. After calibrating with different lists, recalibrate on
    0.15.2 before using `MERGE=1` or `REFIT` there.
* **A calibration no longer runs strokes that can measure nothing.**
  A speed where every harmonic of a motor is above the accelerometer's
  band (with `HARMONICS=4` or an H4-only list: the fast speeds) was run
  in full, 10 strokes (18 and a solo move of one motor with `SPLIT=1`),
  for no row in the report. Such a speed now gets no strokes for that
  motor, with a line in the console. It stays a speed of the plan, so
  the tables are exactly the ones as before (where they taper to zero
  depends on the plan's speeds), also for a speed that `GAPS=1` adds
  between calibration speeds. A motor without any measurable speed
  is refused before anything moves (before: strokes, then "no usable
  point"), and so is a `JOINT=1` run in which nothing can be measured.
* **`PHASE_CORRECTION_REFIT` no longer keeps a table at the wrong
  angle.** Refitting a report that lacks a harmonic (made with
  `HARMONICS=`) keeps the motor's table for it. For the second motor of
  an AWD pair that table is turned by the angle between the motors, and
  the refit then recorded the report's angle for it: it is refused now
  when the two differ (`... were made at another angle between the
  motors of the group`), as it already was for another driver setup.
* **Motors of one `JOINT=1` calibration are corrected together or not
  at all.** When one of them had a profile mismatch (changed driver
  setup) or lost its electrical angle, only that motor (and its AWD
  group) was switched off; the others kept running their part of the
  jointly solved correction alone. Now all motors with tables of that
  joint calibration go off with it, as the motors of a group already
  did; `STATUS` names the motor that holds them back. Joint tables
  without a recorded session count as one calibration.
* **`VERIFY STEPPER=<motor> ARMS=file:<profile>` with tables of a
  `JOINT=1` calibration is refused** when another motor of that
  calibration is not verified along: the arm installed the one motor's
  tables from the file next to the other motor's current ones. Verify
  them together (no `STEPPER=`).
* **`SPLIT=1` for a pair whose motors turn in opposite senses.** Until
  now `PHASE_CORRECTION_CALIBRATE SPLIT=1` was refused when the second
  motor of a group has the other direction sense (one `dir_pin`
  inverted: the two Y motors of a hybrid IDEX, Phoenix MINI `stepper y0`
  + `stepper y1`). There the second motor's electrical angle runs
  backwards along the travel, and normal motion keeps the sum of the two
  angles, not their difference. The split model now covers that: in the
  first motor's lock-in the second motor's own error and the effect of
  its correction appear conjugated and turn with −h × that sum,
  `z = a0 + G0 c0 + conj(a1 + G1 c1) e^(−i h K)`, the same for H1, H2
  and H4 (no sign that depends on the harmonic). Each motor gets a table
  in its own angle that cancels its own error (`c = −a / G`), independent
  of the angle between the motors, and the runtime applies it per motor
  as before. The two angles of a point differ by the same solo move of
  the second motor (size and limit unchanged); its probes run with the
  first motor's sequence, which the conjugation turns into the opposite
  one. The second motor's microstep counter is checked against its
  steps after every solo move as before; now both drivers' counters
  are, each against its own motor's steps since the start of the
  calibration (what keeps the difference of the two angles, for such a
  pair their sum, where it was), before and after every solo move and
  once more at the end, for every pair. The profile's group entry of a split member keeps `rel`
  (−1 for such a pair; it was always written as 1). Checked in a
  simulation that adds up each motor's ripple in its own angle sample
  by sample: the tables found at one angle leave under 2 % at others,
  and the previous model on the same pair is rejected. Measured on the
  Phoenix MINI's Y pair (opposite senses, 9.–10. 12. 2026): the
  calibration ran with every counter check passing, motor vibration
  −84 / −86 % (10–133.5 mm/s), and −82…−85 % after each of three
  `M84` + `G28` cycles. The angle between the motors stayed the same in
  those cycles; a run after a real angle change is still to come.
* **`SPLIT=1`: a solo move the drivers do not confirm is not undone
  by guesswork.** When the second motor's driver did not follow the
  move out (its microstep counter showed the whole shift), the clean-up
  moved the motor "back" by the host's step count: 85 microsteps away
  from where it really was, with `0.000 mm off` on the console, and on
  an IDEX the carriages were then moved home. Now a move that the
  counters do not confirm (also: a counter or a motor's electrical
  angle cannot be read) ends the calibration with the motor left where
  it is, the carriages of an IDEX not moved, the marker for the next
  start kept, and an error that names the motor and the last place the
  drivers confirmed. A move is unconfirmed from the moment it is sent
  (so also when the move or the wait after it fails), the carriages of
  an IDEX stay whenever the motor is not confirmed back at its place,
  and a motor's angle reference is checked again after its counter was
  read. Before a solo move the motor's counter must be where the last
  move left it (a driver reset while the motor was out: no move
  "back"), and a way back that does not arrive at the start ends the
  calibration instead of going on with the motor out. A motor of the
  pair that loses steps in a stroke of both (either one, also in the
  last stroke) is found by its counter and named; nothing is installed
  then. With whole to
  quarter steps the counters cannot check a move (the whole shift, or a
  full step of the motor that should stand still, is within the
  tolerance): `SPLIT=1` needs `microsteps: 8` or more on both motors
  and is refused otherwise.
* **Tables from `JOINT=1` are written and cleared as a whole unit
  only** (this changes 0.15.2). A joint calibration solves each harmonic
  over the motors together; one motor's tables, or some harmonics,
  replaced alone left the other parts running without theirs.
  * The motors with tables of one joint calibration (by its session;
    joint tables without a recorded session count as one) get new tables
    only from a `JOINT=1` run of all of them that includes every
    harmonic they have. Refused before anything moves: a calibration
    without `JOINT=1` (also of all motors, `SPLIT=1`, `MERGE=1`,
    `WARM=1`, `HARMONICS=`), a `JOINT=1` run of fewer motors or
    harmonics, `PHASE_CORRECTION_REFIT`, and `PHASE_CORRECTION_TRIM
    GAIN=` for fewer than all of them. The message names the partners
    (`stepper_x has tables from a JOINT=1 calibration with stepper_y:
    recalibrate them together with JOINT=1, or PHASE_CORRECTION_CLEAR
    first`).
  * `PHASE_CORRECTION_CLEAR STEPPER=<one of them>` clears all of them
    and says which. To calibrate a motor of a joint calibration on its
    own, or all of them without `JOINT=1`, clear first.
  * A `JOINT=1` run in which nothing is accepted for a motor that has
    joint tables keeps the previous calibration for all motors.
  * A save never puts a table kept for such a motor (a harmonic left
    out of `harmonics`) under another calibration's name; 0.15.2 did
    when the points in use came out the same.
* A profile with a table direction set to `null` (`"neg": null`, not
  written by the plugin) is refused at load like other damage; before it
  loaded and could fail later. A profile save cannot end in an internal
  error: whatever fails while the file is put together or written (the
  JSON writer included) is reported as `profile NOT SAVED`, and the
  file stays as it was.
* **Fixed: errors after the last stroke.** `PHASE_CORRECTION_VERIFY
  MOVES=1` (also on an IDEX in copy mode) ended with an internal error
  (`KeyError: 'move X'`) instead of its report; the calibration speeds
  of a move are now those of every motor turning in it.
  `PHASE_CORRECTION_LIVE` did the same when the harmonics read 0.00 µm
  without the correction (no percentage to print).

## 0.15.3 (2026-12-11)

* **Web panel, security:** a verification report from someone else could
  run a script in the panel (the link table was written into the page
  unescaped). Update before opening reports you did not make yourself.
  The only change in this version; no recalibration.

## 0.15.2 (2026-12-09)

* **The interval check also flags a smaller change of the correction
  where much is at stake.** Between two calibration speeds the correction
  is interpolated; until now an interval was flagged ("the correction
  changes fast between ...") by the turn and the size ratio alone (H2:
  more than 45° or ×2.5). Issue #39 (HevORT, 0.9° motors): X H2 at 50 mm/s,
  a frame resonance, was accepted with 0.0253 rad (8.67 → 0.24 µm), at
  60 mm/s the correction is 0.0137 rad, 41° away (×1.84): not flagged, no
  speed in between measured, and the verification at 54 mm/s went 1.38 →
  3.54 µm. Now an interval is a step too when the interpolated value half
  way is expected to be more than 2 µm off: half the change of the
  correction times the vibration per rad of correction (the larger of the
  two speeds), `err_um` in the report's `interval_checks`. For #39 that
  is 3.0 / 3.2 µm (both directions). Over 30 calibrations (2513
  intervals, 149 flagged before) it flags 10 more, in 5 calibrations, all
  with 6–15 µm at stake (H2 6, H1 2, H4 2; a threshold of 1.5 µm would
  flag 21 more, 1 µm 44, 3 µm 5). Any harmonic; not below 0.2 µm at stake
  or for a change within the noise of the two points, as before. A flagged
  interval gets its speed in between measured in the same run (`GAPS=1`,
  at most 3 per motor) or suggested like the others. Which three: the
  intervals with the largest expected error now go first, before it was
  the largest vibration at stake (a small change next to a large
  vibration would take the place of a large change; of 56 motors in those
  calibrations, 6 get another set of three). Joint calibrations
  (`JOINT=1`) are checked the same way.
* **H4 corrections up to 0.06 rad are accepted (0.045 before)**, as for H1
  and H2. A larger one is rejected as `correction too large` before it is
  ever run. 0.9° motors and some AWD machines need more than 0.045 rad at
  their largest H4: in #39 Y at 10 mm/s the fit was 0.0473 / 0.0456 rad
  for 8.5 µm (both directions), next to accepted points of 0.035–0.045
  (60 mm/s: 0.0450, 0.16 → 0.01 µm), so the point was dropped and the
  verification at 10 mm/s left 6.44 of 6.58 µm. In 30 calibrations 42 H4
  points were rejected above 0.045 rad; 31 of them are within 0.06: 16
  with 2.6–8.6 µm at stake (among them 5 speeds where both directions were
  rejected with the same size, 0.046–0.060 rad, and 4 points next to an
  accepted neighbour in phase within 12° and 0.031–0.042 rad), 7 with
  0.3–1.6 µm and 8 below 0.2 µm. Five of the 31 do not fit their
  neighbours (2–4 times their size or about 90° away; two at 4.6 and
  8.3 µm, the others below 0.6 µm). The 11 above stay rejected (0.0601–0.30 rad). A point the
  cap lets through is measured with its correction like every other, and
  dropped when that does not help (`no improvement`, `little
  improvement`); the limits on a whole table (the sum of all harmonics)
  are unchanged. A report with an accepted H4 row of 0.045–0.06 rad cannot
  be merged (`MERGE=1`) by an older version, and `MERGE=1` still holds
  a report written before 0.15.2 to 0.045 rad for H4 (such a row there
  would be damaged).

## 0.15.1 (2026-12-09)

* **A calibration point that leaves most of a large vibration is not
  kept** (`little improvement`: more than 3 µm and more than half of the
  vibration left with the correction). The table interpolates there from
  the neighbouring speeds, and the point is measured once more like one
  with no improvement. Seen at a frame resonance: with H2 at about 75 Hz
  (30 mm/s on a 0.8 mm period) the probes fitted a correction the motor
  does not have, the point was kept at 12.4 → 9.4 µm, and the
  verification next to it left 2.1 of 7.9 µm, while the other motor, whose
  point there failed and was interpolated, verified 9.1 → 0.14 µm. Which
  motor it hit changed from one calibration to the next. No accepted point
  of 28 other calibrations is affected. A weak low-speed H1 whose longer
  probe fitted a correction that then failed (no or little improvement)
  now keeps that reason: the table ramps in from zero there instead of
  holding a faster speed's correction across it.
* **Panel:** a verification sweep (`SWEEP=`, one repeat) no longer hides an
  earlier full verification of the same tables, however many sweeps
  follow it: the overview stopped asking to verify again after a sweep. The sweep's tile is labelled
  *sweep*.

## 0.15.0 (2026-12-09)

* **Tables hold 32 speed points (16 before), so `SPEEDS=` takes up to 31
  speeds (15 before).** Room for speeds added to a calibration later (the
  two entries below). The default speed lists are unchanged. Saved
  profiles load as they are; a profile with more than 16 points is
  refused by an older plugin version (a downgrade needs a recalibration
  or the previous profile). The C helper is rebuilt by itself at the next
  Klipper start (about 2 s, as after any update of it), and its table
  lookup is now a binary search, so longer tables cost no step-generation
  time. The panel takes the new limit from the plugin's status.
* **A calibration measures the flagged gaps itself.** Where the interval
  check finds that "the correction changes fast between 75–90 mm/s (H1−:
  45°)", the suggested speed in between is now measured in the same
  run, right after the planned speeds, and the tables are built with it:
  at most 3 more speeds per motor (the intervals with the most at stake
  first; a speed the limits refuse takes none of the three), one round,
  only what fits the 31 speeds, about 30 s each. The console says what is
  added, the report lists the speeds (`gap_points`, `"gap": true` on the
  rows). On by default, `GAPS=0` switches it off; also with `MERGE=1`,
  not in a run with `SPLIT=1` / `JOINT=1`.
* **Suggested speeds lie inside their interval and replace nothing.** A
  suggestion is a whole mm/s (0.1 mm/s in a narrow interval) at least 5 %
  away from both ends of its interval and from every planned speed.
  Before, 2.6–2.8 mm/s suggested 3, and 100–108 mm/s suggested 104,
  which `MERGE=1` would have measured in place of both. Two speeds less
  than about 10 % apart get no suggestion (the note says so). The report
  stores the speeds (`interval_checks.suggested`, no more than the table
  has places for); the console note, `SPEEDS=suggested` and the panel use
  that one list, and check it again before they follow it. The panel no
  longer computes midpoints of its own for older reports.
* **`SPEEDS=suggested MERGE=1`** measures the speeds the previous
  calibration's note asked for ("add 83 to SPEEDS="), per motor. Motors
  whose report suggests nothing are left out; with no suggestion at all,
  or when the report of one of the selected motors is missing or damaged
  (each is checked in full first), the command is refused before
  anything moves. Panel: a *Measure these
  speeds* button next to that note in the calibration report, while the
  motor's tables come from that report (new status field `sources`). It
  sends `GAPS=0` and the report's `HARMONICS=` / `AXES=`, so the run is
  exactly the speeds the confirmation shows, and `SOURCE=<session>` (new,
  with `MERGE=1`): the plugin refuses the command before anything moves
  if the tables no longer come from that calibration when it runs.
* **A calibration that fails late keeps the previous one.** The previous
  tables and on/off state now come back also when the stop, a Klipper
  shutdown or an error arrives after the last point: before the next
  motor of the run moves, on the way back (on an IDEX the carriages are
  moved back there) and in the waits before the profile is saved. One
  rollback covers all of it, and a wait that fails does not keep it from
  putting the tables back. Before, a stop during the last stroke of a
  motor let the next motor's carriages move first, a stop after the last
  point could still save the new calibration, and an error on the way
  back left the new tables active after a command that reported a
  failure.
* **The calibration report is written before the profile is saved**
  (`JOINT=1` as before: profile first, then its `joint-*.json`). When
  the report cannot be written (disk full, read-only results directory):
  `MERGE=1` fails and the previous tables come back; a calibration
  without `MERGE=1` keeps and saves its tables as before, now without
  naming the missing report as their source and with a WARNING that
  `WARM=1`, `MERGE=1` and `REFIT` cannot work from them (the profile used
  to name a report that did not exist).
* **A run that kept the previous calibration (no usable point) can no
  longer be refitted.** Its report says `"kept": true` with
  `effective_source`, has no `tables_id` for that motor, and holds what
  was measured under `rejected_report` / `rejected_speeds` /
  `rejected_tables` with `report`, `speeds` and `tables` empty, so `REFIT`
  of this and of older plugin versions refuses it ("no accepted point")
  instead of installing the discarded attempt. Panel and PNG say *Not
  installed* and show what the run measured.
* **Profiles from a `JOINT=1` calibration keep that mark across a
  restart** (`"joint": true` per stepper); it was only in memory.
* **`SPEEDS=`: two speeds closer than 0.01 mm/s are refused** (a table
  stores 0.01 mm/s; both were measured and the table then failed with
  "speeds must ascend"). Only for the calibration: `VERIFY`, `TRIM` and
  `CALIBRATE_LUT` take such speeds as before. `WARM=1` no longer starts
  from rows that were measured with another (or an unrecorded)
  accelerometer or with a driver setup or group angle outside the
  tolerances of the live one (checked per row's own session, also for the
  "weak probe response" rows it would skip without probing; a row that
  started from an earlier calibration keeps that session as `"probed"`,
  and the report keeps its setup in `"sources"`; `WARM=1` rows of older
  reports have no recorded origin and are probed again, and `MERGE=1`
  refuses to carry such rows, naming the speeds to measure again;
  `MERGE=1` also refuses to carry a point skipped for want of signal
  across a change of the accelerometer); a
  report that is not the
  one of the session the tables name, or has a damaged row, means a full
  calibration. A point with a noise of nearly zero in a
  report no longer overflows its weight.
* **Panel, profile view:** tables longer than 16 points are no longer cut
  (it drew the correction and the fade-out from the first 16).
* **Panel:** a report of a run that installed nothing no longer counts as
  "the tables in use" for a motor without tables; the report view follows
  a change of the tables' source (status `sources`). A merged report's
  in-run numbers and chart, and the PNG's "expected reduction", are of
  the points measured in that run.
* **`PHASE_CORRECTION_CALIBRATE SPEEDS=<list> MERGE=1`: re-measure or add
  some speeds without a full calibration.** Only the given speeds are
  measured; the other points come from the report of the calibration the
  current tables were built from, and the tables are rebuilt from all of
  them by the rules of a full calibration. For the speed the interval
  check asks for ("the correction changes fast between 75–90 mm/s ...
  add 83 to SPEEDS=") or a few speeds that verified badly. A previous
  speed within 5 % of a new one is replaced by it; more than 31 speeds in
  total are refused before anything moves (the message lists the
  calibrated speeds). The console says beforehand what is kept, replaced
  and added. The report is a normal calibration report (`REFIT`, `WARM=1`
  and the next `MERGE=1` work from it) with a `merged` entry per motor and
  `carried` on every row (and `sources`: accelerometer, driver setups and
  group frames per session that measured some of the rows).
  Refused when the previous report is missing or damaged (also: an
  accepted correction above the cap of its harmonic, which the `static`
  model could average into the table), the driver
  setup of any motor of the group differs from the one recorded for the
  points that are carried over (each session by itself, also after `SAVE
  ADOPT=1`), the motor group, the angle
  between its motors or the electrical period changed, with
  `JOINT=1` / `SPLIT=1` (now or in the previous calibration) and with
  other `HARMONICS=`, `AXES=` or `MODEL=` than the previous calibration.
  The carried-over points were measured at another time: verify
  afterwards. Downgrade: a plugin version from before this one reads a
  merged report as one run (one accelerometer, one driver setup); do not
  use its `WARM=1` on tables from a merged report, calibrate in full. The Calibrate dialog of the panel has no option for it (its
  speed choice is a range, not single speeds). See
  [docs/calibration.md](docs/calibration.md#merge1-re-measure-or-add-some-speeds).
* **Panel:** the running card shows "23:45 remaining" on one line, with
  the elapsed time below (it wrapped "remaining" to the next line). The
  automatic verification speeds are described correctly (12.5–350 Hz,
  10 points; it said 25–350 Hz, 8 points).

## 0.14.4 (2026-12-08)

* **A calibration of fast speeds only no longer corrects the slow ones.**
  A tester calibrated 150–300 mm/s only, on a printer calibrated at
  10–140 mm/s earlier that day. The calibration replaced the whole profile, and
  H1/H2 held their 150 mm/s values down to the slowest speeds. Y H1 there
  was 22–24 mrad, about opposite in phase to what the first calibration
  measured at 40 / 110 mm/s, and the verification at 5–140 mm/s went from
  −20 % to +11 % (H1 at 31.8 mm/s 3.1 → 11.9 µm). Now a plan that starts
  above about 100 Hz electrical (40 mm/s at 0.9°, 80 mm/s at 1.8°) holds
  no table: each one ramps in from zero below its lowest speed. The calibration warns
  before it starts that the slow speeds stay uncorrected and that the
  profile is replaced (with how far down the current one reaches). A plan
  that starts low keeps the hold even when H1 is accepted only far up.
  Across 5 community verifications, that hold helped about as often as it
  hurt. `REFIT` applies the same rule.
* **Verification: speeds outside the calibration are named.** When at
  least a third of the verified speeds are far outside the calibrated ones
  (below half the lowest, above the fade-out end), the console says so,
  and a worse result at only such speeds is put down to that instead of
  "the motor's error changed since the calibration".
* **"Motor vibration change"** instead of "motor vibration removed" on the
  verification chart and in the panel: the number is signed, and +11 %
  read as "11 % removed".
* **SPLIT=1 re-measures rejected points** ([#35](https://github.com/tetsu97/klipper-phase-correction/issues/35)):
  a point the fit rejects (`inconsistent probes`, `model does not fit`)
  with at least 0.5 µm of vibration is identified once more, like the group
  calibration has done for a long time. In #35 two calibrations of the same
  gantry differed at H2 −50 mm/s only by such a point: one accepted it, the
  other did not, and its table faded out from 34.5 instead of 57.5 mm/s
  (verification −40 mm/s: −68 % vs 0 %).
* **README restructured** (about a third shorter): the print photo and the
  definition of "motor vibration" lead the results, Quick start is four
  numbered steps, the commands table shows the everyday commands. The
  update steps moved to [installation](docs/installation.md#updates), what
  to attach to a report to
  [troubleshooting](docs/troubleshooting.md#reporting-a-problem), the
  homing / print-safety details to
  [how it works](docs/how_it_works.md#safety-properties).

## 0.14.3 (2026-12-08)

* **Fix: a verification followed by `PHASE_CORRECTION_SAVE` dropped the
  harmonics the config leaves out** (e.g. H8 of a profile made before 0.13
  under `harmonics: 1, 2, 4`) from the profile on disk, and the status
  lost `tables_id_profile`. A verification swaps the tables and puts them
  back; the left-out tables now stay as long as the motor's tables are the
  ones loaded. A `LOAD FILE=` of one motor no longer takes the other
  motors' left-out tables away at the next save.
* **Broken profile files:** a profile that is valid JSON but no object, an
  entry that is `null` / `[]`, or a number too large for a float now gives
  a clear error instead of an internal error (Klipper shutdown) at `SAVE`
  or an empty motor at `LOAD`. With a profile that failed to load at
  startup, the driver watch now runs as well once a repaired profile is
  loaded, and a successful `SAVE` clears the old load error.
* **Driver checks at startup:** the first check waits until no G-code
  command runs (a startup macro may set a homing current for a while), and
  a homing before that check no longer samples the drivers (#38 follow-up).
* **`install.sh --version`** refuses to move a checkout with commits that
  are on no remote branch or tag (the reset would have lost them).
* **Docs, from the audit of 0.14.1:** a driver change switches off the
  motor's whole group and the correction comes back when the setting is
  restored (not only after a recalibration); the correction fades in by
  electrical frequency (zero below 0.5 mm/s at a 0.8 mm period, not
  2 mm/s); `ALLOW_PRINT=1` and host-streamed prints in the print checks;
  `STEPPER=` takes the whole group; the measuring acceleration is capped
  so the toolhead stays within `max_accel` (5000 mm/s² only for travel);
  the fallback accelerometer is the alphabetically first one; SPLIT=1's
  real acceptance rule; what the report panel removes from the files
  (images are sent as they are) and what stays in the private issue's
  history; `audio_ab.py run` talks to the printer; the nightly's ON check
  (RMS within 10 %); TMC2660's `TBL`; geared step distance. The reversal
  simulator and the panel's direction-blend label use the current 3 Hz
  defaults; `ANGULAR_STEP` help lists 22.5 and 15.
* **Report relay:** the daily clean-up of private details after 90 days
  continues where it stopped (it read only the first 1000 issues and gave
  up at a pull request); a delete during a publish undoes the publication;
  a report that could not be stored completely is removed. The panel
  refuses to send more files than the relay takes (63) and remembers the
  delete links of the last 1000 reports instead of 200.

## 0.14.2 (2026-12-08)

* **Fix: `PHASE_CORRECTION_TRIM` in `PRINT_START` stopped the print.**
  A print from the SD card is already "printing" in `PRINT_START`, and the
  measured TRIM was refused there like a calibration. It now runs with
  `PHASE_CORRECTION_TRIM ALLOW_PRINT=1` (after the heat soak and homing);
  without it the refusal is the same as before. `REPEATS=1` works now (the
  verification's own minimum of 2 refused it).
  Tested on black2 as a print from the SD card: `G28`, then
  `PHASE_CORRECTION_TRIM ALLOW_PRINT=1` measured and the print completed;
  without `ALLOW_PRINT=1` the print stopped with the refusal.
* **TRIM gains are checked harder.** `GAIN=` refuses a value that is not
  a number in 0.7–1.3 (`nan` slipped through Klipper's range check) and a
  motor without tables (a gain on empty tables scaled the next
  calibration's probes); a group changes together or not at all (before,
  a later motor past its limits left the first one changed). Tables put in
  while a gain applies to them (a verification arm) must stay within the
  limits with the gain. `LOAD` ends a gain. Reports record the gain in
  effect per motor (`meta.steppers.<motor>.trim`).
* **Fix: "tables from before 0.12" for tables of 0.14.1.** A table that
  starts from zero at a lower speed whose correction failed (the #35 rule)
  was taken for an old table and the console suggested REFIT, which did
  not change it. The check now reads the calibration report and leaves
  those out. SPLIT=1's "model does not fit (other sense fits better)" now
  counts as a failed speed as well.
* **Fix: Wobblescope could stall Klipper for 10 s** when a print started
  during the comparison: the message at the end waited for the reactor
  from inside the reactor.
* **Verification: `SWEEP=` with `inf` gave an internal error** (and a
  Klipper shutdown); non-finite values are refused now. A measurement
  refused during a print no longer resets the link guard's raised
  compression.
* **Web panel:** `trim-*.json` reports show in the history, and a run
  whose report has no chart (TRIM, JOINT) links its file instead of saying
  "report not written".

* **Docs: the first print comparison** (a faceted part with and without
  the correction, a tester's Voron 2.4 350) in
  [results](docs/results.md#print-comparison-voron-24-350-8-dec-2026).
* **Report PNGs: speed labels no longer run together.** With more than
  about ten speeds the labels at the high end of a log speed axis (and
  under the change bars) overlapped into one string (133150193225...).
  The change bars get upright labels when they fit only that way; the log
  axes and the waterfall show every label that keeps its distance, the
  highest speed always.

## 0.14.1 (2026-12-08)

* **Fix: a held H4 (or H1/H2) is no longer carried across speeds where
  its correction failed**
  ([#35](https://github.com/tetsu97/klipper-phase-correction/issues/35)).
  Below the first accepted speed H1, H2 and (on the stock wave) H4 hold
  their lowest value, meant for speeds the probes cannot measure. On a
  dual-Y SPLIT=1 calibration (TMC2240) H4 was measured at 20–50 mm/s but
  rejected (no improvement, inconsistent probes) and accepted only at
  60 / 80 mm/s; held down from there, every one of six verifications had
  H4 at 30 mm/s 0.69 → 1.55 µm (−) and 0.75 → 1.80 µm (+). The table now
  ramps in from zero at the highest such failed speed; speeds skipped as
  weak or below noise are held across as before. Applies to new
  calibrations, SPLIT=1 and REFIT. Of 193 tables in 13 calibration
  reports 6 change, all H4.

* **Fix: a homing macro with a lower homing current could leave the
  correction off for the next print**
  ([#38](https://github.com/tetsu97/klipper-phase-correction/issues/38)).
  A `homing_override` that homes at a lower current and sets the run
  current back at its end (Two Trees SK1: X/Y at 60 %, also during
  `G28 Z`) switched the motors off ("correction off ... run_current").
  The cause was the check after every homing (added for an AWD pair's
  angle offset, and run also during a print): inside such a macro each
  `G28` ends with X/Y still at the homing current, so it switched the
  motors off; when that `G28` was in `PRINT_START` the whole print ran
  uncorrected, since the driver watch does not run during a print.
  Reproduced on black2 (X/Y at 60 % during `G28 Z` in one command: off,
  the next moves uncorrected). The check after homing now weighs only the
  motor groups' angle; the driver setup is judged by the watch, which now
  also skips while a G-code command runs (the G-code mutex, as
  idle_timeout checks it), so only settings that stay after a command
  count. Same test after the fix: the correction stays on; a lasting
  `SET_TMC_CURRENT` from the console still switches it off and back.

* **New (experimental): `PHASE_CORRECTION_TRIM`, the correction scaled to
  the motor's error now.** A heated-chamber series (TMC2240, motors up to
  87 °C) showed that heat does not move the motor's error, it shrinks it:
  about −0.13 %/°C, so a cold calibration overshoots when hot (−93 % →
  −89 / −87 %). `TRIM` measures off/on at a few speeds (2–4 min, e.g.
  in `PRINT_START` after the heat soak) and fits one gain per motor; on
  that series x0.98 / x0.96 / x0.92, the hot residual back at the cold one.
  The fitted gain is checked back to back against the current one and
  kept only when no speed gets worse: on black2 warm one gain did not fit
  (x1.14 at 21 mm/s, x1.04 at 44 mm/s) and the verification went from
  −85 to −83 %, so a gain is refused when the error changed in shape.
  black2 with the correction detuned to x0.85 (verification −78 / −80 %):
  `TRIM` fitted and kept x1.04 / x1.02 and the verification was back at
  −87 / −90 % (−87 / −89 % before detuning).
  `GAIN=` sets it by hand or from a temperature macro, `RESET=1` ends it;
  a restart or a new calibration ends it too, the profile is not changed.

## 0.14.0 (2026-12-07)

* **Joint calibration keeps fewer marginal points.** A speed point is
  kept only when it improves the moves by at least 30 % (was: any
  improvement), and points that improved by less than 60 % are measured
  at the end against the table without them; the interpolation between
  the other speeds wins when it does as well. On a 6-motor IDEX machine
  `ITERATIONS=2` had kept two H2 points at resonances (64 and 100 mm/s,
  −22 % / −34 % in the check) that made the verification worse there
  (−78 → −44 %, −82 → −15 %) than a profile without them.
* **New: `PHASE_CORRECTION_CALIBRATE SPLIT=1`, a table per motor of a
  group (experimental).** Two motors that always turn together (two Y
  motors of a gantry, an AWD pair) shared one table, which cancels the
  pair only at the angle between the motors it was calibrated at. With an
  endstop per motor that angle changes at every homing, and on a gantry
  with two unlike Y motors the correction went from −65 % right after the
  calibration to between +8 % and −28 % (#35). `SPLIT=1` measures each
  point at two angles (the second motor is moved alone by about a third of
  an electrical period and back) and gives each motor the table that
  cancels its own error, which holds at any angle. Groups of two with the
  same direction sense; tested on a simulated pair so far.
* **Note when the angle of a shared-table group changed.** A group
  calibrated with one table for both motors now gets a note (the
  correction stays on) when the angle between its motors changed since the
  calibration, pointing to `SPLIT=1`. `PHASE_CORRECTION_SAVE ADOPT=1`
  records the new angle.
* Docs: the "own" frame is independent of the angle only for motors with
  the same error (hardware.md).
* **Microstep table (MSLUT) model fixed and its writes guarded.** The
  table decoder was one entry off from the hardware: the driver's entry k
  is reached by bit k (not k+1), so Klipper's default table peaks at 247 =
  `START_SIN90`, not 248. Now checked against the datasheet table (all 256
  entries) and against coil current reads (MSCURACT) on a TMC5160 with a
  custom table. The H4 tables `CALIBRATE_LUT` wrote so far were right to
  within ~0.1 % and stay valid; H8 tables near ±50 mrad (`lut:h8=` arms,
  `tools/mslut.py`) had a `START_SIN90` that did not match the table and
  are now consistent. Also: no table over the ±50 mrad limit (a
  `CALIBRATE_LUT` probe next to an installed +50 mrad table asked for 56),
  probes that round to the same table are refused, `CALIBRATE_LUT` and
  `lut:` arms are refused with `OFFSET_SIN90` set, and after every table
  write the motor moves over a whole electrical period (the driver reloads
  the table at MSCNT 0) before it is measured. `CALIBRATE_LUT` now warns
  that a table changes sensorless homing (StallGuard). Found by a review of
  the TMC datasheets.
* **Notes on driver settings the data sheets warn against**, at startup,
  in `PHASE_CORRECTION_STATUS` and with the calibration / verification
  result: `TOFF=1` with `TBL` below 2 (klipper_tmc_autotune computes 1/1 on
  TMC2209; three community calibrations had it) and, on TMC2208/2209/2225/
  2226, `multistep_filt` together with `dedge` (Klipper's default on MCUs
  that step on both edges). Nothing is switched off.
* **Coil current and chopper mode while measuring, per driver.** The
  CoolStep check did nothing on the TMC2660 (it looked for `CS_ACTUAL`; the
  2660 reports `SE`), and the plugin read `DRV_STATUS` every 25 ms also
  where the current cannot change (TMC2208/2225, TMC2209/2226 in
  spreadCycle), loading the UART during the measurement. Now the current is
  read fast only where CoolStep can act, otherwise only the driver's
  stealthChop bit about 4 times per second; a note says when a driver
  reported stealthChop inside a measured cruise (e.g. a SPREAD pin wired
  high), and verification rows keep the count. The "CoolStep is on" note
  no longer appears for TMC2209 in spreadCycle.
* **Profile check (fingerprint) extended:** `multistep_filt`,
  the TMC2130/2660 chopper fields `rndtf`, `hdec`, `sync`, `vsense` (not on
  the 2660, where the idle current switches it), and, only while
  stealthChop can run, the TMC2240's `sg4_angle_offset` (only with a
  threshold, where the driver can switch into spreadCycle) and the TMC5262's
  regulator gains. The 5262 gains are ignored in spreadCycle, also in
  older profiles: Klipper PR #7408 would set them there, where they do
  nothing, and that would have switched every 5262 calibration off.
* Reports keep the driver die temperature at the start and the end
  (`driver_temp_c`, TMC2240), context for drift between sessions.
* A note when the driver's stealthChop threshold (from its registers, so
  also autotune's) puts a mode switch inside the printing speeds; the
  "stealthChop while measuring" note is skipped for motors set to
  stealthChop at every speed. The TOFF/TBL note names
  `[autotune_tmc ...]` when autotune is loaded.
* The CoolStep current check counts CoolStep as active only with a
  `coolstep_threshold` (TCOOLTHRS > 0); without it the fast current
  polling stays off. A mode read of `DRV_STATUS` keeps its `CS_ACTUAL`
  too. The TOFF=1 note also covers the TMC2660 (`TBL` 0 is below its 24
  clocks).
* `PHASE_CORRECTION_CALIBRATE_LUT` measures the installed table as the
  centre again when it is a consistent table without H8 (the result's
  "now" is what the printer has; otherwise the console says the centre was
  re-encoded); three probes that round to two different tables are
  refused. Its sensorless-homing warning looks for the motor's own driver
  pin in any section (also `[carriage ...]` of generic_cartesian, no longer
  a probe's `z_virtual_endstop` or an AWD partner) and names the
  StallGuard option of that driver (`driver_SG4_THRS` on the TMC2240).
* After `CALIBRATE_LUT` and `lut:` verification arms the motor passes
  MSCNT 0 once more with the restored table before the printer is handed
  back; the moves over MSCNT 0 stop briefly at each end (a shaped short
  reversing move fell short of one electrical period).
* Driver tables (`lut:` arms, `CALIBRATE_LUT`): H4+H8 combinations that
  the table cannot carry within 4 mrad are refused; the fit had returned
  tables up to ~70 mrad off for about one random pair in fifty.
* Docs: supported-drivers table and driver notes updated from a review of
  the TMC data sheets (TMC2209 and TMC2240 tested by users; 2208/2224/2225
  details, 2660 interpolation only at 16 microsteps, 2160 reported as
  5160, 5262 support in Klipper/Kalico since Oct 2026, MicroPlyer
  wording); troubleshooting for "MSCNT does not match the tracked phase"
  (swapped `cs_pin` / `uart_pin` within an AWD pair turning the same way,
  motor power after Klipper start).
* **Web panel behind HTTPS** (a reverse proxy with a domain, e.g.
  Caddy): the panel did not load there, Mainsail's PWA service worker
  answered `/phase-correction/` with Mainsail. The panel is now at
  `/server/phase-correction/`, which the service worker leaves alone (nginx
  serves it; Moonraker never sees it). Run `install-panel.sh` once more
  after updating: it adds the new location and moves the sidebar item; the
  old address keeps working over plain http.
* Dark report PNGs: `plot_theme: dark` in `[phase_correction]` or in the
  web panel (Settings, Advanced; saving redraws the recent PNGs), or
  `PHASE_CORRECTION_PLOT THEME=dark` to redraw the recent reports. A long
  arm name no longer runs into the next panel's title.
* The reports directory is created at the first start, and the web panel
  shows "No reports yet" instead of an error before the first
  measurement ("Directory does not exist").
* Reports (calibration, joint, verification) keep the angle between the
  motors of every group at the start and the end (`group_offsets`), so a
  change between sessions (a homing, a motor sync, a power cycle) shows.
* **Custom wave table (MSLUT): H4 below the lowest calibration speed.**
  When H4 was measured down to the lowest calibration speed, it was held
  at that value further down. With a custom MSLUT H4 shrinks with speed,
  so on black2 that overcorrected H4 at 8-14.5 mm/s (worse than no
  correction at 8-10 mm/s). It now ramps toward zero below the lowest
  speed (half the value at half the speed). Offline on a calibration
  measured down to 10 mm/s, the tables from the points from 20 mm/s up
  predict the measured H4 at 10 / 14.5 mm/s with an error of 0.0030 rad
  RSS (held: 0.0056, no correction: 0.0070). On the printer, the same
  calibration refitted with the ramp (only H4 differs) took H4 at 8-17
  mm/s from 0.30-0.93 to 0.14-0.38 um on X and from 0.14-0.66 to
  0.06-0.48 um on Y. The stock wave and drivers
  without an MSLUT keep holding H4 (flat in speed on the community
  calibrations). Calibrating with `SPEEDS=10,14.5,...` measures those
  speeds directly: on black2 H4 at 8-14.5 mm/s went from 0.36-0.89 to
  0.04-0.21 um.

## 0.13.1 (2026-12-07)

* **Fix: `Timer too close` on CAN at 130-260 mm/s (link guard).** The fine
  step compression of corrected motors makes the host send 20-40x the stock
  step data with H4 in the profile; on a CoreXY that is 35-45 KB/s per
  MCU, more than a 1 Mbit/s CAN bus carries through an MCP2515 HAT
  (~33 KB/s). Bed mesh travel and infill in that band shut the printer
  down. A new link guard watches each link with corrected motors (host send
  backlog, and on CAN and UART the data rate against `link_budget`,
  default 85 % of what the link carries: 28 KB/s on a 1 Mbit/s bus) and
  coarsens their compression, up to the stock 25 us, only
  while the link cannot keep up; it comes back down when the load drops.
  Replayed on a CoreXY profile with H1/H2/H4 at 150 mm/s: 36 -> 24 KB/s at
  5.3 us, ~85 % of the shift kept. On the printer that reported it
  (Octopus H723 on an MCP2515 HAT): bed mesh and a 96 min print with no
  shutdown, the correction at 3 us or finer for 85 % of the print. New
  options `link_guard` and `link_budget`; `PHASE_CORRECTION_STATUS`, the
  status object (`link`) and the panel's overview show the guard.
  Contributed in #28; before the merge: one guard per link (a CAN bus with
  all its MCUs, the USB-CAN bridge MCU itself as USB, UART with a budget
  from its baud rate), measurements run at `compression_error` (a raise
  forced by a severe backlog is reported), a lasting or growing backlog
  instead of a single reading, an overload inside a settle window no
  longer lets it step down, restart after idle gaps, motor groups across
  links get the coarsest tolerance, a failure on one link resets only its
  motors, no guard in batch mode unless `link_budget` is a number.
* **Full correction from 2.4 mm/s instead of 10 mm/s.** The fade-in at
  low speed now runs from 0.625 to 3 Hz electrical (0.5 to 2.4 mm/s at a
  0.8 mm period, was 2.5 to 12.5 Hz), and the direction tables blend
  within 3 Hz (was 12.5 Hz). On black2, measured with both accelerometers,
  the correction removed 60-80 % of H2 and H8 at 5-6 mm/s instead of
  20-40 %, with no change from 10 mm/s up; a simulation of slow moves and
  reversals in Klipper and Kalico found no step timing problems.
  `speed_min`, `speed_full` and `blend_band` still override it.
* **Fix: the verification classified every MCU as UART (#30).** Its
  link lookup called `configfile.get_status()` without the eventtime it
  needs; the error was swallowed and every link came out as UART at
  250000 baud, so USB and CAN boards got a link warning from about
  20 mm/s. It now reads the settings like the link guard does, and an MCU
  whose settings cannot be read is reported as unknown, without a warning.
  Reports written by fa365d7 and 71eb76a carry the wrong link type.
* **Verification: the host→MCU link.** `PHASE_CORRECTION_VERIFY` turns
  the bytes it already measured per stroke into what the correction adds
  per speed for each MCU (`link to MCU ...`, all corrected motors on it
  turning) and warns when that passes 60 % of what the link carries (CAN
  33 KB/s per Mbit/s, USB and the USB-CAN bridge MCU itself 500, UART
  baud / 10 x 90 %): on
  a CAN link, an SPI CAN HAT in
  particular, the corrected step data at 100-300 mm/s can exceed it and
  stop the printer with `Timer too close` (#26). The panel shows the
  warning; docs/hardware.md has a link budget section with simulated data
  rates against speed and `compression_error`.
* **Verification: disturbed strokes are left out.** A stroke where one
  harmonic is more than 4× the median of the other repeats of its speed,
  direction and arm (and 4× its noise), while every other harmonic stays
  normal, is a bump or a sway of the frame during that stroke, not the
  motor. It is marked in the report (`disturbed`) and left out of the
  comparison together with its pairs (unless more than a third of a
  speed's strokes are hit), the same test for every arm; more of them
  with the correction than without is a warning. On black2, Y at 5 mm/s
  (10 repeats): 4 of 40 strokes had H1 at 18-25 µm against about 2 µm,
  two without and two with the correction; left out, the change went
  from -32 % (95 % CI -55 … +3 %) to -39 % (-52 … -23 %).
* **Verification speeds evenly spaced on a log axis** (#27): 12.5 to 350
  Hz electrical with a constant ratio of about 1.45 (10, 14.5, 21, 30.4,
  44, 63.7, 92.2, 133.5, 193.4, 280 mm/s at 0.8 mm; were 10, 14, 20, 30,
  40, 64, 100, 140, 200, 280). The "On vs off by frequency" map in the
  panel and the PNG draws each measured speed as a band of equal height
  with a gap to the next, so nothing between two measured speeds looks
  measured. Calibration speeds are unchanged.
* **Report from the panel.** *Past tests* has a tick per test and a
  *Report* button (also *Report a problem* without tests, and *send this
  result* in the verification view): one ZIP built in the browser with
  the picked tests' JSON and PNG files (paths, URLs, IP and MAC addresses,
  serial ports and the printer's name removed from the text files),
  optionally the plugin's state, the profile, the settings and
  `klippy.log` (the last three starts, its `printer.cfg` copies cut down
  to the motor, driver, MCU and accelerometer sections, without macros
  and serial numbers), and a comment, with a manifest of sizes and
  SHA-256 hashes.
  The report says what it is (test result, problem, question), the
  printer model and a title, plus the firmware, kinematics and drivers
  the panel finds.
  Every file can be inspected before saving; text that looks like a
  password, token, webhook or e-mail address is flagged. Raw data is
  never included. `relay/` holds an optional Cloudflare Worker (free
  plan, no domain) that receives reports without a GitHub account, keeps
  them private for the developer or publishes them on GitHub after a
  review, at the sender's choice. It runs at
  `pc-reports.phasecorrection.workers.dev`. A report the service cannot
  pass on is refused (the panel says so) instead of kept unseen; after
  90 days the ZIP expires and the private issue is blanked; a delete by
  the sender empties both issues.
* **Shared reports hold no paths or host names.** Shake&Tune manifests
  name the recordings by file name (they had the full path with the home
  directory), Wobblescope manifests no longer keep the server URL, and the
  comparison plots no longer print the printer's host name. The test report
  form, README and panel now say that issues and attachments are public and
  warn that `klippy.log` contains the whole `printer.cfg`. Past tests lists
  joint calibration reports.
* **H4 holds its lowest value below the first accepted speed** on the
  stock microstep wave (and drivers without a wave table, e.g. TMC2209),
  like H1 and H2, instead of ramping in from zero. On 8 community
  calibrations (TMC2209, 2240, 5160) holding the next point predicts the
  lowest accepted H4 to 19 % (the ramp misses it entirely), and a sweep
  below the lowest calibration speed confirmed the held value (H4 4.0 ->
  0.24 um at 16 mm/s). With a custom wave table H4 changes with speed and
  still ramps. New calibrations and `REFIT` use it.
* **Verification checks the speeds below the calibration.** The default
  speeds now start at 12.5 Hz electrical (10 and 14 mm/s at a 0.8 mm
  period), where the correction uses values held from the lowest
  calibration speed and nothing was measured until now. Each reading
  also keeps the accelerometer's noise at that harmonic (`noise_h`); a
  harmonic below twice the noise is listed in the console and in the
  report (`unreadable`) instead of passing as an improvement or a
  worsening.
* **Note on profiles from before 0.12 with H1/H2 starting at zero.** Such
  tables leave the largest motor error uncorrected below 30-40 mm/s (0.12.0 and later
  holds the lowest value instead). The note says which harmonics and from
  which speed, with the `PHASE_CORRECTION_REFIT REPORT=... MODEL=table`
  command for the original calibration report, or "recalibrate".
* **Panel: fine sweep from the Verify dialog.** A *Fine sweep* switch runs
  `PHASE_CORRECTION_VERIFY SWEEP=1` (or `SWEEP=FROM:TO:STEP` with a motor
  speed range and step) with the speed count and estimated time; until now
  the sweep was a console command only.
* **Fix: the Shake&Tune vibration test used the `[resonance_tester]`
  accelerometer** instead of the one chosen for phase correction (panel
  *Settings* or `accel_chip`) (#25). `PHASE_CORRECTION_SHAKETUNE` now passes
  that chip to `CREATE_VIBRATIONS_PROFILE` as `ACCEL_CHIP`, or the one given
  with `CHIP=` (as for Wobblescope). When the motors are measured with
  different chips (a bed slinger), Shake&Tune still picks one per angle and
  the console says so. The manifest records the chip of every run.

## 0.13.0 (2026-12-06)

* `PHASE_CORRECTION_CALIBRATE JOINT=1` now reports, like the standard
  calibration, the speed intervals where the stored correction changes
  faster than the interpolation between two calibration speeds can be
  trusted ("the correction changes fast between …", with speeds to add
  to `SPEEDS=`), and keeps them in `joint-<date>.json` as
  `interval_checks` (#7). Motors that turn together with the same sense in
  every move (AWD partners) are checked by the sum of their corrections,
  which is what a move feels; the split between them is weakly determined
  and may jump. On the four-motor hybrid of #7 the Y pair's H2 sum turns
  100-124° between 78, 97.5 and 117 mm/s, where the verification at 88
  and 128 mm/s got worse; the X motors get no note.
* With more than four such intervals the console note (also of the
  standard calibration) now names those with the most vibration at stake
  instead of the lowest speeds.
* **Panel: a profile made with H8 stays verified under the new default**
  `harmonics: 1, 2, 4`. Leaving H8 out changes the identity of the tables
  in use (`tables_id`), so the panel took every older verification as
  measuring other tables. The status now also carries
  `tables_id_profile`, the identity over all the harmonics the profile was
  made with, and the panel accepts either.
* **A save keeps the tables of harmonics the config leaves out.** Under the
  new default the first `CALIBRATE STEPPER=…` or `SAVE` wrote the profile
  without H8 for every motor; setting `harmonics: 1, 2, 4, 8` back then
  needed a new calibration. Motors whose tables did not change keep them.

Fixes from the pre-release audit:

* **AWD pairs: the angle offset is checked at the end of every homing**,
  still muted. After a power cycle the drivers' angles are known only
  once the motors run, and the check ran again only at a standstill
  outside a print, so a first print straight after a power cycle could
  run a pair whose offset had moved beyond the limit.
* **A motor group is corrected as a whole also when one member loses its
  angle reference** (a driver reset, a reversed driver): the partner no
  longer runs alone with its share (with joint tables the split between
  partners is weakly determined, a lone share could add error).
* **AWD offset check:** a harmonic or speed only one partner corrects now
  counts (it was skipped, so a change could be weighed too small).
* **Profiles: a table that changes too fast with speed is refused**
  (more than 0.1 rad per mm/s summed over the harmonics; real
  calibrations stay below 0.025). While the toolhead accelerates such a
  table moves the shift faster than the motor, as a hand-made table with
  two speeds 0.01 mm/s apart could.
* **Startup:** a `PHASE_CORRECTION_DISABLE` / `ENABLE` given while the
  plugin read the drivers at startup could be overridden by the saved
  profile's enable.
* **First calibration guide:** its *Home* button refuses while a print or
  a measurement runs (a pop-up opened before a print could still be
  confirmed).
* **Wobblescope comparison:** a valid `MIN_SPEED` / `MAX_SPEED` /
  `SPEED_INCREMENT` combination could stop Klipper with an internal error
  in the time estimate (counted from 2 mm/s instead of `MIN_SPEED`); a
  print started during the comparison is no longer paused to switch the
  correction back at the end. Without Python's `zstandard` the `zstd`
  fallback reads at most the size limit instead of unpacking a whole
  download into memory.
* Panel: report harmonics are read as numbers like the speeds.
* Offline platform test: every run must decode steps (an empty corrected
  stream could hide behind the other runs of `home` / `res`).

## 0.13.0-beta.8 (2026-12-06)

* **Default `harmonics` is now 1, 2, 4** (was 1, 2, 4, 8). On both test
  printers H8 removed 0-1 % of the motor vibration, but it makes the
  corrected step stream about a quarter denser: in a simulated CoreXY job
  the peak step commands per second dropped by 24-25 % without it. Dense
  step commands are what a VZbot with four corrected motors, a Pi 4 and
  `high_precision_step_compress` ran into (`Timer too close`). A profile
  with H8 tables still loads (H8 ignored, noted in `klippy.log`); a config
  that lists `harmonics:` explicitly is unchanged. Add 8 back when your
  verification shows it.
* docs/hardware.md: what the correction costs the MCU and the host (step
  commands, the MCU's 1024-command queue, USB rather than CAN for corrected
  motors, `compression_error` with `high_precision_step_compress`).
* Less host CPU: the sine lookup no longer calls libm's `floor` (a call on
  x86-64 and 32-bit ARM). The step stream is bit-identical.
* Tests: `tests/steps.py` decodes Kalico's `queue_step_hp`;
  `run_platform.sh HP=1` runs the platform test with
  `high_precision_step_compress`.
* A driver whose microstep counter runs against the steps is now named
  as such (#4). The `[tmc]` section then reads another driver than its
  `[stepper]` drives, most often `cs_pin` / `uart_pin` swapped between
  the two motors of an AWD pair: the printer runs fine, but each section
  reads its partner, and the correction stayed off with only "MSCNT
  mismatch" (and Kalico logged "phase change" at every homing). The
  plugin compares two standstill reads after homing; such a motor gets
  no angle reference, and the console, `PHASE_CORRECTION_STATUS`, the
  readiness check and the measurement errors say what to check. New
  status field `reversed`; docs/troubleshooting.md has the fix.
* KlipperScreen: the menu did not load - a comment in
  `klipperscreen/phase_correction.conf` had text after a bracket, and
  KlipperScreen rejects the whole file for that ("Invalid config file").
  The menu file updates with the plugin; restart KlipperScreen once.
* KlipperScreen shows only the last text line of a pop-up (and no title):
  the result pop-up now puts the results of all motors (or the error)
  last, in one line, and each guide step is one paragraph. Before,
  KlipperScreen showed only the report name, and of each guide step only
  its last sentence.
* Panel: current screenshots in the README and docs/web_panel.md (How it
  works, the guide); the step timing chart's axis says "microstep (of N in
  the cycle)" instead of a position that wrapped at the cycle.

## 0.13.0-beta.7 (2026-12-06)

* **Motor pairs: a small change of the angle between the two motors keeps
  the correction on** (#7). Pairs whose tables depend on that angle
  (opposite `dir_pin` senses, `JOINT=1`) were switched off at any change
  above 4/1024 of a cycle, which a power cycle causes on printers without
  motors_sync: every start needed `ENABLE FORCE=1`. The change is now
  weighed against the tables (the part of the pair's correction it moves):
  up to 20 % a note, above it the pair is off as before. On #7 the 2
  microstep change moved 14 % and cost 1 point of the verified -77 %.
* `PHASE_CORRECTION_SAVE ADOPT=1` also records the current angle between
  the motors of such a pair; before, it could not clear that mismatch.
* Fixed: a verification refused for the other motor of a group printed an
  empty reason (`stepper_y: profile does not match the driver setup ()`);
  the startup message now names every motor of the group that is off.
* Docs: the oldest firmware that works, checked in the sources - Klipper
  `master` from `v0.13.0-283` (24 Sep 2025), Kalico from `v2026.10.00-2`
  (release v2026.11.00); Klipper v0.14.0+ / Kalico v2026.12.00+
  recommended for a step queue fix (docs/hardware.md#firmware).
* **Panel: first calibration guide and readiness list.** Until the printer
  has a profile the Overview offers a five-step guide (motor error, step
  timing, what the calibration will do on this printer, readiness, how to
  read the result). The chart steps draw the *How it works* views from an
  example shipped with the panel - a real profile of the test printer and
  the verification that measured exactly its tables (`web/demo/`) -
  labelled as an example everywhere. The guide moves nothing; its last
  step opens the usual Calibrate dialog. *Before calibrating* on the
  Overview lists numpy, the accelerometer per motor, homing, motors,
  kinematics and more, live, plus what only you can check.
* **`PHASE_CORRECTION_GUIDE`**: the guide as a pop-up (Klipper's
  `action:prompt`) for Mainsail, Fluidd and KlipperScreen, text only, with
  the run time and motors of this printer and a live readiness check. Its
  *Home all axes…* and *Calibrate…* buttons ask once more before anything
  moves. Without a profile, Klipper's start prints a one-line hint to it.
  KlipperScreen menu: new item *First calibration guide*.
* Mainsail dashboard panel (experimental build, re-run
  `web/install-mainsail-panel.sh`): before the first calibration it offers
  the guide - the page with animations or the pop-up.
* Panel: Calibrate, Verify, Live and the vibration test are greyed out when
  numpy is missing or no accelerometer is configured, as the next-step
  card already said (the buttons were active and the run failed at once).
* **Panel: new tab *How it works*** (#20): the README picture, live for
  your printer. Per motor, direction and speed it draws the estimated
  motor error against the diagonal, the exact correction over one
  electrical cycle (µm and microsteps, harmonics behind the sum), the
  stock and the corrected microstep staircase with their STEP pulses and
  time shifts, the applied amplitude per harmonic over speed (ramp-in and
  fade-out marked) and the measured off/on harmonics of the newest
  verification. Read-only, computed in the page from the saved profile
  with a JavaScript port of `ps_shift`; `tests/test_web_shift.py` checks
  the port against the C helper (bit-identical where the compiler keeps
  the operations as written). See [web_panel.md](docs/web_panel.md#how-it-works-tab).
* **Result pop-up** after a calibration or verification (Klipper's
  `action:prompt`, shown by Mainsail, Fluidd and KlipperScreen): the change
  per motor, warnings, the report name and a *Verify* / *Disable
  correction* button. `end_prompt: False` turns it off;
  `PHASE_CORRECTION_PROMPT` is the command behind its buttons.
* **KlipperScreen menu** (More → Phase correction):
  `klipperscreen/phase_correction.conf`, one include line in
  `KlipperScreen.conf` - home, verify, calibrate, stop, console, status,
  correction on/off. See docs/klipperscreen.md.
* `tools/audio_ab.py` (experimental): acoustic ON/OFF test with a
  measurement microphone - dB(A) change per speed with a 95 % interval,
  the change at each motor harmonic and the spectra.

## 0.13.0-beta.6 (2026-12-06)

* **Fix: Klipper shut down with `stepcompress … Invalid sequence`** (#9) at
  high microstep counts (seen at 256), during `TEST_RESONANCES` and in
  prints with an input shaper. The motor speed behind the correction was
  sampled forwards at the start of a move and backwards elsewhere, and a
  cruise piece of a few femtoseconds (Klipper makes them at junctions) lost
  its correction: the corrected position jumped by microsteps at move
  junctions and two steps landed on one clock tick. The speed is now
  always taken from the same 20 µs window back along the queued motion,
  across move boundaries, so both sides of a junction agree; the wrapper
  keeps 20 µs more motion history for it. With an input shaper active the
  old window could also read before the start of the move queue. At 32/64
  microsteps the same jumps gave occasional zero-interval step pairs
  without a shutdown. Steady-cruise corrections are unchanged: existing
  profiles stay valid. Diagnosis, replay and patch by a tester (thanks!);
  new native tests for queued moves, and the cross-firmware test now runs
  resonance-test motion and 256 microsteps.
* **Install: restart the Klipper service** (#13). A plain `RESTART` or
  Mainsail's "Save & Restart" may not load the newly linked plugin
  (`Section 'phase_correction' is not a valid config section`); README,
  installation guide and installer now say so.
* **Web panel:**
  * *Home all axes* button on the Overview when the axes are not homed
    (asks first, sends `G28`), so calibration and verification start
    without leaving the panel;
  * the verification report has a *How to read this report* box: what the
    µm are (peak displacement of the motor harmonics, not the applied
    correction), motor vs all vibration, why ON/OFF run in random order,
    and the input shaper;
  * change bars whose 95 % interval includes zero are faded, in the panel
    and the PNG (#18).
  * the "On vs off by frequency" waterfall has its speed rows on a log
    axis, in the panel and the PNG, so each motor harmonic is a straight
    guide line (#19).
* **Shake&Tune / Wobblescope comparison:** the console says when the
  measurement is over and the printer is free, and again when the
  background comparison is ready or failed (#16).
* Message for a stepper that moves with a listed one but is not in
  `steppers:` reworded (#12): only the listed one gets corrected pulses;
  fine for a driver socket without a motor, on an AWD belt list both.
* README: what it does and the measured range first, all community test
  reports in one table, the "How it works" steps as text with a full-size
  picture (#17), the panel as the quick start, a link to Shake&Tune.

## 0.13.0-beta.5 (2026-12-05)

* **Kalico bleeding-edge: the electrical angle of the accelerometer
  samples.** Its step history (`get_past_mcu_position`) reports the
  nearest step, not the last one emitted (mainline Klipper and Kalico
  main), so the measured angle ran up to one microstep ahead (45° at H8
  with 16 microsteps). The plugin detects that tree and reads half a step
  interval earlier; the report's `meta.step_history` says which
  convention was used. A nightly check builds each firmware tree's step
  history and compares it with the plugin's assumption. (The calibration
  itself is a ratio of two readings in the same frame and was not biased;
  LUT calibration and raw-data comparisons across firmwares were.)
* **Homing: the correction stays muted for the whole rail homing**, also
  for the retract between the homing moves (an ordinary move, on Kalico at
  the homing current); any error ends it.
* **Accelerometer choice and data:**
  * when the chip is picked automatically and several were possible
    (Kalico's `[resonance_tester] accel_chips`, or several accelerometers
    in the config), the console and the panel say that the config order
    decided and which others were possible;
  * a stroke during which a non-critical accelerometer MCU (Kalico) drops
    out or reconnects is refused;
  * a console note when the accelerometer lost samples during a stroke.
* **Driver fingerprint: the current scaling** (`irun`, `globalscaler`,
  `current_range`; the TMC5262 regulator `cur_p/cur_i/angle_p/angle_i`)
  is recorded with a calibration: the same `run_current` can come from
  other register values (Kalico's `driver_CS`, the current range).
  Profiles of earlier versions, which did not record them, stay valid.
* **Calibration strokes within the kinematics' own limits:** the speed
  and acceleration of a stroke are read from the kinematics for its
  direction (a trial move through `check_move`, as the toolhead does).
  On Kalico's `limited_corexy` / `limited_cartesian`, `max_velocity` is a
  motor speed (a CoreXY diagonal gets 1/√2 of it) and the per-axis
  accelerations apply; strokes planned past that never reached their
  speed and failed with "cruise too short". The console names the limit.

## 0.13.0-beta.4 (2026-12-05)

* **Calibration: a note where the correction changes too fast between
  two speeds** (e.g. "64-80 mm/s (H1+: 78 deg) ... add 72 to SPEEDS="):
  between calibration speeds the correction is interpolated, and a phase
  turn of more than 45-75° (by harmonic) or a large size change makes the
  value in between a guess. Console, report (`interval_checks`) and panel.
  Tested on 36 single-motor calibrations (1.3 % of intervals flagged) and
  the Phoenix MINI Y pair (finds 64-80 mm/s).
* Shake&Tune / Wobblescope comparison: the totals cover only the speeds
  every run has (a speed missing in one ON run counted as zero vibration
  and looked like an improvement), and the configured `harmonics` are
  passed on (it always used 1,2,4,8); a note when the XY motors have
  different electrical periods.
* `PHASE_CORRECTION_LIVE SWITCH=1` (or any odd `SWITCH`): OFF ran always
  in one direction and ON in the other, so a direction difference looked
  like the correction's effect. The order is now off,on,on,off.
* The firmware-layout (ABI) check runs before the plugin first reads or
  writes the firmware's step generation struct, not after (a read-only
  peek compared with the firmware's accessors; checked on Klipper and
  Kalico).
* IDEX on Kalico (and older Klipper): its `[dual_carriage]` module
  (carriages by index, one `safe_distance`) is supported; before, every
  calibration stopped with "dual_carriage module is not supported".
  Untested on a Kalico IDEX so far.
* Motor names with a space (`stepper a0` of `generic_cartesian`): the panel
  quotes them in `PHASE_CORRECTION_LIVE` and the per-run accelerometer
  choice, the per-motor accelerometer setting accepts them and writes
  `accel_chip_stepper_a0` for printer.cfg.
* **Lock-in above 45 Hz without the sensor offset** (audit #19): the
  cruise is detrended for every harmonic and for the noise estimate. On
  the Z axis gravity leaked in over the non-integer number of periods:
  on raw strokes of the test printer the old value was off by 2/3 of
  the Z harmonic (median) and scattered 8x more between the two halves of
  a cruise at 45-100 Hz. This affected the three-axis reading of
  `JOINT=1` (four-motor hybrid, IDEX COPY) and `AXES=3d/auto`; along the
  motor's direction (the default calibration) the change is about 0.1 of
  the noise.

## 0.13.0-beta.3 (2026-12-05)

* `JOINT=1` / `VERIFY MOVES=1` (0.13.0-beta.2): non-linear kinematics are
  refused again with their own error; only a motor that cannot turn alone
  is measured in joint moves.
* Tests: the four-motor hybrid (also `inverted: true`) through the real
  setup, move plan and move verification.
* `JOINT=1 POSITIONS=2`: the second position is shifted so the motors'
  relative phase changes a lot at every harmonic (0.13 mm, 120° at H1, H2,
  H4 and H8 on a 0.8 mm period). It was 0.025 mm, only 22.5° at H1, which
  left the two X motors of a four-motor hybrid poorly separated at H1
  (two independent analyses; simulated worst case about 5x better).
* `JOINT=1` on machines where motors only turn together uses
  `POSITIONS=2` unless `POSITIONS=` is given (with one position the two X
  motors of a four-motor hybrid are only partly separable).
* `CARRIAGES=COPY`: the first carriage of the config is always PRIMARY
  (also when T1 was active; older Klipper refuses COPY for carriage 0), and
  the console says that the other carriage's motors are seen only through
  the frame.
* A stop request (`PHASE_CORRECTION_STOP`, panel Stop) that arrived during
  the last point of a calibration still installed and saved the result;
  it now keeps the previous calibration, as the console says (also JOINT=1,
  CALIBRATE_LUT; VERIFY writes no report).
* Very slow speeds (`SPEEDS=`, sweeps): a cruise is capped at 10 s so it
  stays inside Klipper's step history, from which the electrical angle is
  rebuilt; a speed too slow for 15 electrical periods in 10 s (about
  1.2 mm/s on a 1.8° motor) is skipped with a note.
* `PHASE_CORRECTION_RESTORE` swaps the profile files atomically: a failed
  write (disk full, permissions) undoes the first step and leaves files and
  tables as they were (before, a failure in the middle could leave the
  current profile only in memory).
* A calibration whose profile cannot be written (disk full) no longer
  stops before its report: the console and the panel say "NOT SAVED", the
  new tables work until Klipper restarts, `PHASE_CORRECTION_SAVE` retries.
* A **paused print streamed by the host** (OctoPrint, no virtual SD card)
  counts as printing: calibrations, verifications and switching the
  correction are refused while `[pause_resume]` is paused (before, only
  `print_stats` was checked, which such prints leave at standby).
* IDEX: when restoring a driver's microstep table (`ARMS=lut:`) or the
  tables fails at the end of a measurement, the plugin switches itself off
  and the carriages are no longer driven back; only their modes are
  restored, and the console says so.
* Panel: the profile counts as **verified** only after a repeated OFF/ON
  verification (not `ARMS=off,zero` or another comparison, not a sweep);
  other comparisons are labelled with their arms. A `VERIFY MOVES=1`
  covers the motors turning in its moves.
* Wobblescope: `URL=` accepts only `http(s)://host...` (urllib would
  also open `file:` / `ftp:` URLs); API replies, session downloads and
  unpacked sample files have size limits (4 MB, 2 GB, 256 MB).
* Panel, History: naming a test reads `labels.json` fresh and changes only
  that name, so two open tabs (or a failed load) no longer wipe each
  other's names.
* `install.sh`: when Moonraker does not answer (or the print state cannot be
  read) it stops instead of assuming an idle printer; `--force` installs
  anyway. The `moonraker.conf` entry is written to a copy and moved over.
  `web/install-panel.sh -u` removes the nginx block only when both markers
  are there.
* Wobblescope requests from a command or the panel's Vibration test dialog
  run in a thread; Klipper keeps serving the printer while Wobblescope
  answers (before, up to 3 s per request blocked Klipper). SHAKETUNE /
  WOBBLESCOPE refuse more than 300 speeds (`MAX_SPEED` / `SPEED_INCREMENT`).
* Wobblescope comparison in the background: the correction is switched
  between runs under the G-code lock (no other command in between) and
  not at all once a print runs (the comparison stops). A switch Klipper
  did not get to in time is cancelled, so it can no longer happen after
  the comparison restored the correction state.

## 0.13.0-beta.2 (2026-12-05)

* **Four-motor hybrid CoreXY** (issue #7, e.g. RatRig V-Core 4 hybrid: two
  mirrored X motors and a Y pair, no motor turns alone): `JOINT=1` no
  longer needs a motor that turns alone; it calibrates from X and Y moves
  (`POSITIONS=2` adds a second position that separates the X motors).
  New `PHASE_CORRECTION_VERIFY MOVES=1` verifies the X and Y moves instead
  of single motors. The standard calibration's error "cannot move on its
  own" now points to both. Experimental: checked on a simulated machine
  and, for one speed, on a Phoenix MINI in COPY mode (below): H1 −81 %,
  H2 −70 %, H4 −75 % in the calibration's own check. List all four XY
  motors in `[phase_correction] steppers`.
* IDEX: `CARRIAGES=COPY` for `JOINT=1` and `VERIFY MOVES=1` (both
  carriages in COPY mode; a hybrid CoreXY IDEX then has the motor layout
  of the four-motor hybrid). `JOINT=1` no longer refuses `[dual_carriage]`
  outright.
* Panel: speed labels on the x axis no longer run into each other on
  charts with many speeds (sweeps); rounder speeds are labelled first.
  Suggested by a tester.

## 0.13.0-beta.1 (2026-12-05)

Fixes from a code audit of 0.12.2 (two independent reviews):

* **AWD pairs with opposite motor direction** (a group member corrected in
  the leader's frame): between two calibration speeds whose phases lie on
  both sides of ±180° the member could get the wrong, up to the opposite,
  correction. The phase was wrapped per table point and the step
  generation interpolates it linearly; it now stays continuous. Exact at
  the calibration speeds, so VERIFY at those speeds did not show it. No
  recalibration needed: loading the profile makes the stored phases
  continuous again (only such members change; their `tables_id` changes).
  Measured on a Phoenix MINI (Y pair, opposite direction): at 110 mm/s,
  between two calibration speeds, H2 went from +88 % (worse with the
  correction) to −82 %.
* **Very short moves** (under 40 µs, e.g. junction pieces): the end of a
  move under 20 µs got no correction, a short step burst out and back when
  the shift exceeded half a microstep. They now use the move's mean speed.
* **A malformed request to `/printer/phase_correction/settings` could shut
  Klipper down** (also during a print): every API handler now answers an
  unexpected error as a request error. Settings reject NaN / infinity and
  non-text keys.
* **Web panel**: a report could put markup into the panel (axes check
  count); now escaped.
* **`REFIT OUT=`** writes only a plain file name in the results directory
  and never the profile, its backup, `settings.json`, panel files or a
  report (it accepted any path). Report and profile files over 64 MB are
  not read.
* **Switching at a standstill**: `SAVE ADOPT=1` is refused while printing
  and switches at a standstill; the startup auto-enable checks again for a
  standstill (and no print, also a paused one) after reading the drivers.
* **Driver changes after startup** (`SET_TMC_CURRENT`, `SET_TMC_FIELD`)
  are now noticed: checked every 5 s while the printer stands still, never
  during a print. A changed motor's correction goes off with a message
  (and on again when the setup matches again); the status shows the
  mismatch instead of "profile OK".
* A calibration in which no motor got usable tables no longer switches the
  correction on (it stays off after a `DISABLE`).
* `VERIFY ARMS=file:Name.json` keeps the case of the file name.
* PNG drawing: a repeated `PLOT` / *Draw PNG* starts no second process for
  a report already being drawn (they shared one temporary file), at most
  two run at once, at a lower CPU priority.
* `tools/direction_test.py` and `tools/vfa_test.py` need `--max-accel`
  (your `max_accel`): no test acceleration above it, and the files end
  with your limits (they left 5000 mm/s² set, possibly above the
  printer's).
* Settings and profile files are flushed to disk before they replace the
  old ones.
* Tests: `phase_sk.c` built stand-alone (short moves, continuity), group
  table interpolation, hostile settings values, API error handling, output
  paths.

* Documentation brought up to date (audit against the code): homing and
  probing moves are not corrected (since 0.12.0; three pages still
  described a trigger offset); calibration ~12 min and verification ~7 min
  for two motors; mainline Klipper and hybrid CoreXY IDEX are tested on a
  printer, TMC2209/2240 by testers; status fields `plots`, `groups`,
  `group_notes`, `checks.accel`; Wobblescope tested once; broken anchors;
  the update advice for an old firmware (restart the Klipper service, not
  `RESTART`).
* `PHASE_CORRECTION_STATUS` prints the plugin version in its first line.
* The error with `[dual_carriage]` names the real parameter (`JOINT=1`, not
  `MODEL=joint`); the debug command `PHASE_CORRECTION_REF` is refused while
  printing like the other debug commands.
* `install.sh --check` no longer reports the new default `channel: stable`
  as a problem; it shows the channel and notes when the checkout is past
  the newest release.
* **Update channels.** `install.sh` now registers the plugin with
  `channel: stable`: Moonraker offers tagged releases only, not every
  commit on main. `install.sh --channel stable|beta|dev` switches (also an
  entry it added earlier). Installations of 0.12.2 and older stay on `dev`
  until `install.sh --channel stable`. Pre-releases are tagged
  `vX.Y.Z-beta.N` (channel `beta`). See docs/releasing.md.
* Release tooling: `tools/release.sh` (checks, version bump, CHANGELOG
  heading, tests, tag, GitHub release) and GitHub Actions: tests on every
  push (Python 3.9/3.11/3.13, panel and shell syntax) and a nightly check
  against the newest Klipper and Kalico (`tests/nightly.sh`).
* README: FAQ on reporting a problem and sharing logs (GitHub issue or the
  klipper-phase-correction thread in #voc_works on the Voron Discord, which files
  to attach and where they are), updating, where results are, missing PNG,
  turning it off.

## 0.12.2 (2026-12-05)

* **PNG graphs: why there is none, and Draw PNG.** Without matplotlib in
  Klipper's Python the reports have no PNG, and the panel's PNG link led to
  a Moonraker 404 page. Now:
  * the report tabs show the PNG link only when the PNG exists; otherwise
    *matplotlib missing* / *PNG failed* / *no PNG* and a **Draw PNG**
    link. Without matplotlib it opens a short explanation with the exact
    `pip install` command for this printer; after a failed drawing it shows
    the reason (the last line of `report.log`, linked);
  * new `PHASE_CORRECTION_PLOT [REPORT=...]`: draws the PNG in the
    background now (default: the newest reports without one), so after
    installing matplotlib no Klipper restart is needed;
  * `PHASE_CORRECTION_STATUS` says when the PNG graphs are off and why;
    the status has `plots` (matplotlib, drawing, last error) for the panel;
  * `report.py` reports a broken matplotlib install (not only a missing
    one) and ends `report.log` with a one-line reason;
  * `install.sh` checks for matplotlib and asks whether to install it when
    run in a terminal; `--matplotlib` / `--no-matplotlib` decide without
    asking. It stays optional.
* README: an **Updating** section, step by step (Mainsail / Fluidd update
  manager, by hand, pinned releases).
* Tools for direction changes (issue #5): `tools/direction_test.py`
  (G-code: reversals at several accelerations or circles of short
  segments, correction OFF ON ON OFF, accelerometer per block),
  `tools/direction_eval.py` (ON vs OFF around the reversals) and
  `tools/reversal_sim.py` (model of the fade / direction switch).

## 0.12.1 (2026-12-05)

* **Vibration test button** in the web panel (next to Verify): the OFF/ON
  comparison with Shake&Tune or Wobblescope. The dialog shows which tool
  works on this printer and why not, the run time, pairs, warm-up and
  (Wobblescope) the directions. New `PHASE_CORRECTION_VIBRATION_TEST
  [TOOL=]` and setting `vibration_test: auto | shaketune | wobblescope`
  (auto: Wobblescope when its daemon answers, else Shake&Tune). Suggested
  by a tester.
* `PHASE_CORRECTION_WOBBLESCOPE` tested on black2 with Wobblescope 0.4.4
  (one OFF/ON pair, 2-100 mm/s): runs, switching, download, pins and
  comparison work; motor harmonics -97 %, whole-step energy -91 %,
  control -11 %.
* `ESTIMATE=1` of WOBBLESCOPE no longer needs the printer homed.
* Comparison PNG: the summary line fits the figure (it was cut off with
  confidence intervals or a single pair).

## 0.12.0 (2026-12-05)

* **Panel, Past tests**: a thumbnail of each run's report image, a larger
  preview on hover, and a viewer that opens the image full size and
  browses all listed images with ← → (or a swipe); a Gallery view of
  cards beside the list. The panel header and the browser tab show the
  project logo.
* "no usable calibration speed" now says why (the reason for the lowest
  speed, e.g. the motor travel left around the centre) and what to change;
  troubleshooting entry added.
* **Experimental** `PHASE_CORRECTION_WOBBLESCOPE`: the OFF/ON comparison with
  Wobblescope's vibrations test, driven through Wobblescope's API: a
  warm-up and mirrored OFF/ON pairs, the correction switched between the
  tests, the sessions downloaded, pinned in Wobblescope and compared
  (`wobblescope-<date>-compare.*`, in Past tests). It runs in the
  background because Wobblescope moves the printer through the G-code
  queue; `PHASE_CORRECTION_STOP` (new, also for the other measurements)
  or the panel ends it after the running test. Tested against a fake
  Wobblescope daemon, not yet on a printer.
* **Shake&Tune comparison reads Wobblescope sessions** (folder or
  download `.zip`): the same OFF/ON summary on one scale, settings taken
  from the sessions, and with Wobblescope's angular resolution the
  directions where both motors move together (pure X / Y on CoreXY) as a
  separate block. docs/shaketune.md.
* **Panel: Past tests tab**: every calibration, verification and
  Shake&Tune run in the results folder with its JSON, PNG and other files
  to download, and a name of your own for each run (kept in
  `labels.json`; the report files keep their names). The report pickers
  show the names.
* **Homing no longer shifts a motor pair against itself.** The MCU stops
  the steppers at the endstop trigger with each one's correction shift in
  its step count, and Klipper then gives all of them the same position:
  with two motors of a pair at different electrical angles (motors_sync)
  the difference of their shifts stayed between the motors after every
  `G28` (Phoenix: 8-20 MSCNT counts per homing). The correction is now
  muted (attached, shift 0) during homing and probing moves, switched only
  at a standstill. Also: detaching the correction no longer writes a
  stale position back into the stepper kinematics (an earlier attempt
  that detached during homing crashed with `stepcompress ... Invalid
  sequence`); new batch test `home` (`G28` and `M84` + `G28`) catches
  both. Debug commands `PHASE_CORRECTION_TABLE`/`REF` accept short
  stepper names.
* SHAKETUNE checks the free disk space before every run (300 MB + 60 MB
  per remaining run) and writes its manifest atomically: on black2 a full
  SD card shut Klipper down in the third run and left an empty manifest.
* **VERIFY warns when the correction makes a harmonic worse**: a
  harmonic clearly larger with the correction than without (above 1.3x,
  by more than 0.2 um and two standard errors) means the motor's error
  changed since the calibration. Found on Phoenix: pair a (two motors
  on one belt) alternated between two states with every motor enable
  (rotors not aligned with their drivers, the pair preloads one way or
  the other); docs/troubleshooting.md has the check and the AWD
  alignment. The verify rows now
  keep the complex lock-in per harmonic (`z_h`) to tell a changed motor
  error from a changed mechanical response.
* **VERIFY fine sweep** (`SWEEP=1` or `SWEEP=FROM:TO:STEP`): up to 200
  speeds, one repeat, each harmonic plotted over speed with the
  calibration speeds marked, and the largest residuals listed with the
  calibration speeds around them: finds a residual between the grid
  speeds (black2: H2 on a 580 Hz motor resonance at 229 mm/s, between
  220 and 280).
* **`PHASE_CORRECTION_SHAKETUNE`**: an independent OFF/ON comparison with
  Shake&Tune's vibrations profile. A warm-up, then OFF/ON pairs in mirrored
  order, a manifest of every run (state, raw recording + SHA-256,
  temperatures) and a comparison on one scale: Shake&Tune's energy, the
  motor harmonics, the other motor orders and a control band far from every
  motor order. black2, measured twice: Shake&Tune energy −81 % (95 % CI
  −83 … −79 %; −57 % as amplitude), harmonics −88 %, control −4 %,
  same-state runs within 2 %. See
  docs/shaketune.md.
* **IDEX: both carriages and the Y motors.** With `[dual_carriage]` each
  motor group is measured in a carriage mode in which it turns alone
  (hybrid CoreXY IDEX: `a` with x PRIMARY, `b` with u PRIMARY, the Y motors
  in MIRROR), the other carriage parked at its outer end, and the saved
  carriage state restored at the end. Calibrate, verify, live view, LUT
  and the direct test; not `JOINT=1`. See docs/hardware.md, IDEX.
* `accel_chip_<stepper>`, `ACCEL_CHIP_<STEPPER>=` and `STEPPER=` accept
  `_` for the space of generic_cartesian names (`accel_chip_stepper_b0`,
  `STEPPER=stepper_b0`; `STEPPER=b0` works too).
* **Fix: correction off after a restart on printers whose startup
  `[delayed_gcode]` sets driver fields** (`SET_TMC_FIELD` a few seconds after
  start): the profile check at startup now looks again for up to 20 s
  before it reports a mismatch.
* **Fix: a motor of another rail with the same kinematic row was measured
  together with the target** (hybrid IDEX: the Y motors and the second
  carriage's motors while it waits). Only motors of the group or rail now
  count as turning together.
* **Fix: printer shutdown "json encoding error: Encoding objects of type
  numpy.float64 is unsupported"** on Klipper with msgspec installed
  (mainline Klipper encodes webhooks with msgspec when available; Kalico
  uses json and was not affected). The status and the API replies no
  longer carry numpy values.
* **Low-speed H1**: H1 skipped as `weak probe response` at low speed (on
  every printer so far at 20–30 mm/s, where its 3–5 µm error is the
  largest) is measured once more with a 25 mrad probe on a ~3 s cruise,
  also under `WARM=1`. Harmonics below 45 Hz are read with a detrended
  Hann window (H1 at 20 mm/s scattered 3.5x less in a replay of raw
  strokes); this applies to VERIFY and LIVE too, so H1 at 20–36 mm/s reads
  somewhat lower than in older verify reports. Below the lowest accepted speed the tables of H1 and H2 hold
  their lowest value instead of ramping in from zero (`REFIT` of an
  existing report applies this too); H4/H8 still ramp. The H4 cap is
  0.045 rad (was 0.03; a tester's H4 points of 31–42 mrad were rejected
  next to accepted 26–30 mrad ones).
* **Faster calibration and verification**: the standstill around a stroke
  is shorter (0.1 + 0.1 + 0.05 s instead of 3 x 0.2 s; the lock-in only
  uses the cruise and the ringing of a stop decays within ~0.15 s), and the
  + and - points of a speed are measured in turn, so each stroke starts
  where the previous one ended instead of travelling back. Verify keeps its
  random order of speeds and arms.
* **Experimental** `WARM=1`: a recalibration starts from the previous
  calibration's response instead of probing every point again (about a
  quarter fewer runs on black2); harmonics that do not converge from it are
  probed. See docs/calibration.md.
* **Experimental** `AXES=auto`: per point and harmonic the better of the
  1-axis and 3-axis read-out, judged by the noise per axis.
* Calibration reports carry `runs`: every cruise with its corrections,
  3-axis lock-in, noise and timing, for offline analysis.
* **Experimental** (untested on hardware): `PHASE_CORRECTION_CALIBRATE
  AXES=3d` reads all three accelerometer axes along the measured response
  direction (independent of `axes_map`), and `JOINT=1` calibrates all
  motors together from diagonal and X/Y moves with a widely-linear 3-axis
  model, including AWD partners. Approach after MRX8024's stepper ripple
  compensation for Klipper. See docs/calibration.md.
* **AWD motor groups**: motors that always turn together (stepper_x +
  stepper_x1, stepper_y + stepper_y1) are calibrated and verified as one
  unit, with every probe on all of them at once, and each gets the group's
  table. Before, each motor learnt to cancel the error of both and the pair
  was overcorrected. New option `groups: auto | none | <list>`; STATUS,
  reports and the panel's time estimate count a group once. Profiles keep
  format 2 (a `group` entry per motor); a profile calibrated one motor at a
  time on grouped motors is flagged and not applied until you recalibrate.
  Tested offline (simulated two-motor plant, frame transforms, refit) and
  on hardware: Phoenix MINI (hybrid CoreXY IDEX, every belt driven by two
  motors: a0+a1, b0+b1 and y0+y1 with opposite `dir_pin` senses), VERIFY
  −85 to −95 % at 20–100 mm/s after the homing fix below.

## 0.11.3 (2026-12-05)

* **Fix**: `RAW=1` / `keep_raw` could shut the printer down with "Timer
  too close" at the end of a full calibration: compressing the raw data
  (~50 MB, ~8 s on a Pi CM4) blocked klippy long enough to lose the MCU
  clock sync on a 520 MHz MCU. The raw file is now written in a background
  thread.
* Web panel: when the axes are not homed, the overview now says so even
  with a calibrated and verified profile (Calibrate, Verify and Live were
  greyed out with the reason only in their tooltips).
* README quick start: finish the driver setup before calibrating and turn
  CoolStep off (`semin: 0` with `[autotune_tmc]`).

## 0.11.2 (2026-12-04)

* **Fix: MCU shutdown "Invalid command"** on Kalico `bleeding-edge-v2` with
  `high_precision_step_compress: True`: when the plugin changed the step
  compression tolerance (correction attached, calibration, verification),
  it set up the plain `queue_step` command although the stepper sends
  `queue_step_hp`. It now uses the stepper's own step command. Checked in
  batch mode against bleeding-edge-v2 with high precision stepping: same
  step counts and travel with the correction on as with zero tables.

## 0.11.1 (2026-12-04)

* **Fluidd**: with Mainsail and Fluidd side by side, the web panel is now
  installed on both nginx sites (before, only Mainsail's, so Fluidd's
  `/phase-correction/` showed Fluidd itself). The panel follows Fluidd's
  light / dark mode and colour when Fluidd serves it.
* Clearer error on a too old Klipper / Kalico: it names the running
  version and what to update (Kalico `bleeding-edge-v2` works since its
  October 2026 sync; tested against its current head).
* Calibrate dialog: *Verify afterwards* is always ticked; it was off when
  the current profile was already verified, but a new calibration needs a
  new verification.
* Web panel inside another page (iframe): no own *Printer* button and a
  transparent background, so it fits into the host page; links back to the
  printer leave the frame (or call `window.phaseCorrectionNavigate` when
  the host page sets it). The panel follows Mainsail's (or Fluidd's)
  light / dark mode and primary colour unless a theme was chosen with
  `?theme=`.

## 0.11.0 (2026-12-04)

* **Settings tab** in the web panel: calibration / verification speed
  points (add, remove, generate, automatic), toolhead speed limit,
  acceleration, travel speed, margin, centre, Z height, model,
  accelerometer, raw data and live view defaults, saved on the printer
  (`settings.json`, no restart) with the source of each value shown. Also
  `PHASE_CORRECTION_SETTINGS` and the API endpoint
  `phase_correction/settings`; new options `live_speed`, `live_strokes`.
* **Accelerometer per motor**: `accel_chip_<stepper>` in printer.cfg
  (e.g. `accel_chip_stepper_y: adxl345 bed` on a bed slinger),
  `ACCEL_CHIP_<STEPPER>=` per run, both before `accel_chip` / `ACCEL_CHIP=`
  and `[resonance_tester]`. The web panel shows which chip each motor
  uses and why (status `checks.accel`), Settings has an *Accelerometer*
  card (all motors / per motor) and the Calibrate / Verify / Live dialogs
  can pick another one for a run. A CoreXY motor with separate X / Y chips
  in `[resonance_tester]` now takes the X one.
* **The web panel is part of the default install**: `install.sh` installs
  it (a note, not an error, without nginx); `--no-panel` skips it,
  `install.sh -u` removes it too.
* **Stop a calibration or verification** before its next point:
  `POST /printer/phase_correction/stop` and *Stop after this point* in the
  panel's run card (a calibration keeps the previous tables, a
  verification writes no report and restores the correction state);
  `live_stop` stays as an alias.
* **Previous profile**: a calibration or `SAVE` that changes the tables
  keeps the replaced profile as `profile.prev.json`;
  `PHASE_CORRECTION_RESTORE` swaps it back (and again forth). Panel:
  *Restore…* in the Profile card.
* Status: `last_run` (outcome of the last measurement: finished / stopped
  / failed, report, warnings), `tables_id` (identity of the tables in use;
  reports carry it too, so a verification is matched to the tables it
  measured), `previous`, `checks` (numpy, accelerometer).
* Web panel after a review of its use:
  * **Next step** card on the Overview (home / calibrate / verify, with the
    time) and the reason a button is disabled; the next step's button is
    the highlighted one. *Verify afterwards* in the Calibrate dialog.
  * Honest results: a verification older than the profile is no longer
    shown as the result; dates, 95 % interval, *no clear change*; green
    only for a verified reduction. Status pill shows attached motors.
  * Calibration tab starts with one before/after graph; heat maps and
    tables folded. Skipped points count as unchanged in every graph.
  * Report axes check warning; GitHub test report link; Docs links.
  * Settings: only non-default sources labelled, rarely used options under
    *Advanced*, focus and the *saved* message kept, edits from another
    client no longer mark untouched fields as edited.
  * Emergency stop in the run card; dialogs say a run cannot be cancelled;
    command errors stay on the page instead of an alert.
  * Keyboard and touch: chips and focus outlines, values by tap, larger
    targets, labels; better contrast; narrow phone layouts.
  * Fixes: the panel stayed disconnected after a connection loss while the
    Settings tab was open; the Calibrate / Verify dialogs reused a speed
    limit remembered in the browser over the printer's (Settings /
    printer.cfg); the Live dialog ignored `live_speed` / `live_strokes`;
    Enable/Disable was clickable during a print; *Automatic* speeds
    previewed the configured list; the dialog accepted speeds that no
    motor can reach under the limit; "No calibration yet" with a profile
    but no readable reports.

## 0.10.0 (2026-12-04)

New tools for checking a setup; the correction itself is unchanged.
Profiles (version 2) and reports (`schema` 3) stay compatible; reports get
new optional fields (`accel_rates`, `axes_check`, `raw`).

* **`PHASE_CORRECTION_LIVE`**: one motor at one speed, strokes back and
  forth with the correction off and on in turns; the motor harmonics per
  state after every stroke in the console, the status (`live`) and the web
  panel (new **Live** button with bars and a Stop button). Stop request:
  `POST /printer/phase_correction/live_stop`.
* **Axes check**: the strokes without correction (calibration baseline,
  verification `off`, live `off`) are split into the motor's direction,
  across it and Z; a console warning points to a probably wrong
  `axes_map`. Reports carry it as `axes_check`.
* **Accelerometer check before any motion**: every measurement reads each
  accelerometer for 0.4 s at standstill, stops with a clear error when no
  data comes, and uses the measured sample rate for the measurable band
  from the first point. Reports carry `accel_rates`.
* **Raw data**: `RAW=1` on every measurement (or `keep_raw: True`) writes
  every stroke's accelerometer data as `raw-<type>-<session>.npz`;
  `tools/raw_lockin.py` analyses it again offline.
* `install.sh --version <tag>` installs a release and pins Moonraker's
  update entry to it (`pinned_commit`); `--version main` goes back.
  `install.sh` refuses to run while printing or measuring (`--force`).
* New README: banner, result graph, "how it works" infographic,
  compatibility table, test checklist and FAQ. The measurement details,
  repeatability, test coverage and the second tested printer (Voron 2.4
  350, community test) are in the new [docs/results.md](docs/results.md);
  the full comparison with phase stepping and the remaining safety notes
  in [docs/how_it_works.md](docs/how_it_works.md).
  `tools/readme_figures.py` regenerates the README figures.

## 0.9.0 (2026-12-04)

First public release (test release). Earlier versions were private; their
git history is not published.

* **Formats frozen for the public release:** profile version 2 and report
  format (`schema`) 3. Profiles from 0.8.0 stay valid. Reports from
  pre-release versions are not shown by the panels, the PNG renderer,
  `REFIT` or `tools/diag_eval.py`; run `PHASE_CORRECTION_VERIFY` (or
  `CALIBRATE`) again. Profiles of version 1 and the state file of the
  firmware-fork prototype are refused (recalibrate).
* Verify reports store each result once: `by_arm` (every arm against the
  reference) and `spectra.<stepper>.arms` (every arm); `summary`,
  `spectra.off/on` and the per-row `on` flag are gone.
* The Mainsail build is a release asset, no longer in the repository;
  `install-mainsail-panel.sh` downloads it and checks its checksum
  (`ZIP=` for a local file).
* Install docs: private-repository and klipper-phase-stepping migration
  sections removed. GitHub issue template for test reports.

* `PHASE_CORRECTION_DISABLE` with nothing to switch (already off) no
  longer flushes the step generation; a disabled plugin now leaves the
  step stream exactly as without it, also on mainline Klipper.
* Offline platform test compares against a real stock run (no plugin
  section) bit for bit, and the correction against a zero-magnitude run.
* Mainsail build source: one patch instead of six.
* Mainsail panel: eight harmonic colours (was four) and speed presets
  capped at the plugin's maximum number of points.
* Verification confidence intervals use three-decimal t quantiles (they
  move by at most 0.04 percentage points); `tools/diag_eval.py` uses the
  same interval as the plugin (it fell back to t = 2.0 above 10 repeats).
* Internal: one table store changes all tables and their provenance
  (validated first, pushed to the C helper once per change); calibration
  and verification run in prepare / measure / finish steps; shared probe
  fit and paired interval; `PSStepper` is `CorrectedStepper`. Step
  streams, profiles, reports and status keys are unchanged.
* `tools/static_fit.py` (was `tests/test_models.py REPORT.json`).
* Calibration and verification read the driver's `CS_ACTUAL` during each
  measured cruise (verification rows: `cs_actual` = lowest, median) and
  print a note if CoolStep lowered the current below `IRUN`.
* Fingerprint: `vhighfs`, and `thigh` when full-step or constant-off-time
  switching above it is on. Existing profiles stay valid.
* Docs: `[autotune_tmc]` users should set `semin: 0` on corrected motors
  (`driver_SEMIN` is overwritten by autotune); `stealthchop_threshold: 0`
  is stealthChop at standstill, leave it unset for spreadCycle.

## 0.8.0 (2026-12-04)

Fixes and clean-up after a full code review. Profiles stay valid.

* **Measurement:** the displacement spectra (and so "all vibration ≥20 Hz")
  were computed from the cruise samples with the gaps squeezed out, which
  smeared the spectrum; now the whole cruise span. The band RMS is
  corrected for the Hann window's noise bandwidth: absolute "all
  vibration" values are √1.5 lower than before, on/off ratios are
  unchanged by that. Reports from 0.7.x keep their numbers; the README
  results are measured with 0.8.0.
* Verification pairs each arm with the reference only where both have a
  valid run (same repeat, speed and direction); speeds without any valid
  pair have no change (n/a) instead of a 0 % bar.
* Profiles: reports are refused as profiles (a calibration report was
  accepted by `LOAD`), unknown table keys and non-scalar fingerprint values
  are errors. `REFIT` checks its input and refuses to keep harmonics
  calibrated on another driver setup.
* A failed microstep-table write is rewritten completely by the restore.
  After a failed calibration, verification or MSLUT run every clean-up step
  runs (tables, MSLUT, correction state) even if one of them fails.
* Fingerprint: `toff` is read from the driver's configured value when
  Klipper keeps the driver disabled through `toff=0` (no enable pin).
* `CALIBRATE_LUT`: the "best" offset uses the offset really written,
  speeds the plan cannot measure are left out of the progress.
* Panels: Start only with a valid speed choice (an empty choice measured
  the default speeds); the toolhead speed per motor comes from the plugin
  per motor (hybrid CoreXY); confirmation texts no longer promise ±75 mm;
  graphs name the compared arms; MSLUT runs are shown; status updates
  replace whole fields (a fixed profile mismatch stayed shown); profile
  errors and FORCE are shown; report numbers are coerced before display.
* Status: `version`, `speeds.sec_per_speed`, `speeds.defaults[motor].un`,
  `progress.arm`.
* `PHASE_CORRECTION_DIRECT_TEST` is a debug command now (`debug: True`);
  it checks that the coil mapping is unambiguous before direct mode.
* PNG rendering errors (also a missing matplotlib) go to `report.log` in
  the results directory; PNGs are only rendered for calibration and
  verification reports. Old compiled helpers are deleted after the new one
  loads.
* C helper: compiled-in limits are checked against Python at start, table
  setters report out-of-range input, unused entry points removed.
* `install.sh --check` exits 1 when it finds a problem; `install.sh -u`
  removes only a complete marked entry from `moonraker.conf`.

* `install.sh --check` explains why Moonraker does not offer updates
  (missing entry, origin mismatch, private repo over HTTPS, local changes)
  and lets it look once; troubleshooting entry "Updates". The update entry
  now states `channel: dev` and a description (`info_tags`), like other
  Klipper plugins.
* Speed choice in the panels: the Calibrate/Verify dialogs offer presets
  (quick 6 / standard / fine 15 points), the motor speed range, the toolhead
  speed limit and points to leave out, with an estimated duration; sent as
  `SPEEDS=` / `MAX_SPEED=`. The Mainsail panel offers presets and the limit.
  New status field `speeds` with the configured and default speeds.
  Documented in calibration.md "Choosing the speeds".
* `install.sh` registers the plugin with Moonraker's update manager (marked
  entry, backup, Moonraker restarted over its API; `--no-moonraker` skips
  it), `--panel` also installs the web panel, `-u` removes the entry it
  added. Install is one command.

## 0.7.2 (2026-12-03)

* New headline numbers. "Motor vibration removed" compares the vibration
  averaged over the speed range (log speed axis, the shaded area between
  off and on), with a confidence interval, instead of the geometric mean of
  per-speed changes; the per-speed range and the weakest speed are always
  shown next to it. VERIFY reports gain `total`, `worst` and `best` per
  metric; older reports are shown the same way (computed from the cells).
* Calibration summary: "expected reduction" counts skipped points as
  unchanged and is marked as an in-run estimate. The old number (RSS over
  accepted points only) looked better than the verified result.
* Web panel, Mainsail panel and PNG: no "best speed"; graphs label the
  weakest speed, the spectrum opens at the speed with the largest
  vibration, the PNG off/on graph uses a log speed axis like the panel.
* VERIFY measures 30 mm/s by default too (8 speeds, about 4–5 min per
  motor).

## 0.7.1 (2026-12-03)

* `PHASE_CORRECTION_LOAD` refuses files that are not a profile (reports,
  other JSON) and files without any configured motor; motors missing from
  `FILE=` keep their tables; a relative `FILE=` is looked up in the results
  directory.
* Old firmware gets "unsupported firmware" instead of a Python error.
* `DIRECT_TEST`: direct mode is switched off on errors during entry too.
* VERIFY reports the real broadband limits (`band_hz`) and the harmonics
  above the accelerometer band (`out_of_band`); labels say "≥20 Hz".
* Web panel and Mainsail dashboard panel: measurement buttons need all
  axes homed; current durations in the confirmation dialogs.
* Mainsail build: its source is now in `web/mainsail/source/` (patches
  against Mainsail v2.19.0, GPLv3).
* Web panel: `?verify=` / `?calibration=` open a report; the console
  filter knows the new name.
* Documentation reviewed against code and data: current results, safety and
  persistence notes, status reference, update/migration/uninstall.

## 0.7.0 (2026-12-03)

* `PHASE_CORRECTION_CALIBRATE_LUT`: static H4 offset for the driver's
  microstep table (TMC5160/2160/5262/2130/2240); prints `driver_*` lines.
* `VERIFY ARMS=lut:h4=E[+h8=F]`: try a microstep table at run time.
* Calibration refine is iterative (up to 3 measured steps).
* Fingerprint includes the microstep table and CoolStep `semin`.
* VERIFY records host→MCU bytes per run (`tx_bytes`).
* `PHASE_CORRECTION_DIRECT_TEST` (experimental, TMC5160).
* Tools: `mslut.py`, `diag_eval.py`, generic `vfa_test.py`.
* Measured: microsteps 16/32/64 with interpolation make no difference.
* Profiles from 0.6.0 stay valid unless the driver setup changes.

## 0.6.0 (2026-12-03)

* **Renamed** from klipper-phase-stepping: section `[phase_correction]`,
  commands `PHASE_CORRECTION_*`, results directory `phase_correction/`
  (see [installation](docs/installation.md)).
* Calibration v2: measured refine, models (`table`/`static`) and `REFIT`,
  verification with 2–5 arms, nightly check against Klipper and Kalico,
  provisional Mainsail build with a dashboard panel.

## 0.3.x and older (2026-11-30 to 2026-12-03)

* First releases as klipper-phase-stepping: plugin for stock Kalico (0.1),
  mainline Klipper support (0.2), web panel, profile validation, re-measured
  points (0.3).
