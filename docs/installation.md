# Installation and updates

Nothing is flashed: the MCU firmware stays as it is. Below, "firmware" means
the Klipper/Kalico host software (klippy).

## Requirements

* **Kalico v2026.11.00+** or **Klipper v0.14.0+** (Klipper `master` works
  from `v0.13.0-283`). Both have the `motion_queuing`/`syncemitter` step
  generator the plugin attaches to. On older versions Klipper stops at start
  with "phase_correction: unsupported firmware". Recommended: Klipper
  v0.14.0+ or Kalico v2026.12.00+, which have a step queue fix (below
  them the plugin works too). See [hardware.md](hardware.md#firmware).
* Trinamic drivers with register access (SPI or UART) on the corrected
  motors, and an accelerometer configured in Klipper.
* `gcc` on the host. It is already there if Klipper builds its own C helper.
* `numpy` in the klippy virtualenv, needed for the measurements
  (calibration, verification, MSLUT calibration). It is the same requirement
  as Klipper's `SHAPER_CALIBRATE`. If it is missing:
  `~/klippy-env/bin/pip install numpy` (the virtualenv may have another
  path on your system; `install.sh` asks Moonraker for the real one).
* `matplotlib` is optional and draws the PNG graphs of calibration and
  verification reports (the web panel shows every result without it; the
  PNG is for sharing): `~/klippy-env/bin/pip install matplotlib`.
  `install.sh` asks when run in a terminal (`--matplotlib` /
  `--no-matplotlib` decide without asking). Reports measured without it get
  their PNG with the panel's *Draw PNG* or `PHASE_CORRECTION_PLOT`, no
  restart needed. On a 32-bit Raspberry Pi OS pip may have to compile it,
  which takes long or fails; the PNG then stays off.
* No other plugins are needed. Shake&Tune, TMC autotune and the rest are
  optional and independent.

## Install

```bash
cd ~ && git clone https://github.com/tetsu97/klipper-phase-correction.git && ./klipper-phase-correction/install.sh
```

This also installs the [web panel](web_panel.md) (an nginx location next
to Mainsail / Fluidd and a Mainsail sidebar item; it asks for the sudo
password). Without nginx it only prints a note; `--no-panel` skips it.
A new installation starts on the newest stable release; `install.sh
--channel beta` installs the newest beta instead, `--channel dev` the
newest commit ([channels](releasing.md)). Existing installations stay on
their version.

`install.sh` (run it as the normal user, not root) does this:

1. Checks `gcc` (required) and `numpy` (warns if missing and prints the
   `pip install` command for Klipper's virtualenv).
2. Links `phase_correction/` into `klippy/plugins/` on Kalico, or into
   `klippy/extras/` on Klipper. Like Shake&Tune, it is a single symlink; no
   tracked Klipper file changes. An existing file, directory or foreign
   link with that name is never replaced; the script stops and tells you.
3. Deletes any stale compiled helper. It does **not** restart Klipper.
4. Adds the `[update_manager phase_correction]` entry to `moonraker.conf`
   (found through Moonraker; `MOONRAKER_CONF=` overrides it), between
   marker comments and with a backup of the file, then restarts Moonraker
   over its API. The entry uses this checkout's path and git remote. If the
   section already exists, nothing changes. `--no-moonraker` skips this step.

The C helper (`phase_sk-<hash>.so`) is compiled in the plugin directory on
the first start, in about 2 s, so the user Klipper runs as needs write access
there. A new one is built automatically when `phase_sk.c` or the
firmware's headers change, for example after a firmware update or a
plugin update that changes the helper (the table size went from 16 to 32
speed points that way; saved profiles load unchanged).

Use `KLIPPER_PATH=/path/to/klipper ./install.sh` for a non-default location.

`install.sh` (also `-u` and `--version`) refuses to run while a print is
running or paused, or a phase correction measurement is running (asked
through Moonraker; if Moonraker cannot be reached or the print state cannot
be read, it stops too). `--force` skips this check.

### A specific release: `--version`

```bash
~/klipper-phase-correction/install.sh --version v0.16.1   # that release
~/klipper-phase-correction/install.sh --version main      # back to the newest
```

`--version <tag>` moves the checkout to that release (it stays on its
branch, which Moonraker needs; local changes are refused) and adds
`pinned_commit` to the update entry, so Moonraker's update manager stays
on that release instead of offering newer commits. `--version main`
removes the pin and moves to the newest commit. Restart Klipper afterwards
while the printer is idle. Releases older than this option (v0.9.0 and
before) have no `--version` in their `install.sh`; the installer prints
the command to return from them.

Then add the section to `printer.cfg`, at least:

```ini
[phase_correction]
steppers: stepper_x, stepper_y
```

and restart the **Klipper service** once, while nothing is printing
(Mainsail: Power menu → Service Control → Klipper → Restart, or
`sudo systemctl restart klipper`). A plain `RESTART` or Mainsail's
"Save & Restart" keeps the running Klipper process; it may not see the
newly linked plugin and stop with `Section 'phase_correction' is not a
valid config section`. After an update restart the service too, see
[Updates](#updates).
`PHASE_CORRECTION_STATUS` confirms that the section is loaded. See
[configuration.md](configuration.md) for all options, then follow
[calibration.md](calibration.md).

## Web panel

`install.sh` installs it. Separately (e.g. after `--no-panel`, or with
`NGINX_SITE=` for another nginx site):

```bash
~/klipper-phase-correction/web/install-panel.sh      # -u removes it
```

See [web_panel.md](web_panel.md), also for the provisional Mainsail build
with a dashboard panel.

## Updates

### With Moonraker

1. Wait until the printer is **idle** (not printing, no measurement running).
2. Open the update list: **Mainsail** → *Machine* → *Update Manager*;
   **Fluidd** → *Settings* → *Software Updates*.
3. Press the **refresh** button (circular arrow): Moonraker looks for new
   versions by itself only every few weeks.
4. At **phase_correction** press **Update**. Moonraker downloads it and
   restarts Klipper by itself.
5. Reload the web panel page (Ctrl+F5 / Cmd+Shift+R); its header shows the
   new version.
6. Read the [release notes](https://github.com/tetsu97/klipper-phase-correction/releases):
   they say when a recalibration is needed. Usually it is not; your profile
   stays.

**phase_correction is not in the list?** Run `~/klipper-phase-correction/install.sh`
once more; it adds the entry and keeps your profile, results and settings
(it may ask for `sudo` for the web panel and whether to install matplotlib).
If you installed a release with `--version`, Moonraker stays on it until
`--version main` (see above).

`install.sh` adds the entry for you. To add it by hand instead (or with
`--no-moonraker`), put this in `moonraker.conf` and restart Moonraker. The
same snippet is in `moonraker-update.conf`. Adapt `path` if your checkout is
elsewhere, and `managed_services` if your Klipper service has another name.

```ini
[update_manager phase_correction]
type: git_repo
path: ~/klipper-phase-correction
origin: https://github.com/tetsu97/klipper-phase-correction.git
primary_branch: main
channel: stable
managed_services: klipper
info_tags:
  desc=Phase correction (Klipper plugin)
```

`channel: stable` offers tagged releases only; `beta` also pre-releases
(`vX.Y.Z-beta.N`), `dev` every commit on `main`. `install.sh --channel
stable|beta|dev` sets it (also in an entry it added earlier: installations
of 0.12.2 and older have `dev`). Details: [releases and update
channels](releasing.md).

The plugin then appears in Mainsail's update list. Update while the printer
is idle: Moonraker restarts Klipper afterwards. Moonraker looks for new
versions by itself only every few weeks (`refresh_interval`); press the
refresh button in the update manager to look now. If no update shows up,
see [troubleshooting](troubleshooting.md#updates) (`install.sh --check`).

### By hand

```bash
cd ~/klipper-phase-correction && git pull
sudo systemctl restart klipper
```

Restart the Klipper **service**: the `RESTART` command does not reload the
plugin's Python code. `install.sh` does not need to be run again. The
calibration stays valid unless the changelog says otherwise.

## Uninstall

1. Remove the `[phase_correction]` section from `printer.cfg`.
2. If you put `driver_MSLUT*`, `driver_W*`, `driver_X*` or
   `driver_START_SIN*` lines from `PHASE_CORRECTION_CALIBRATE_LUT` into a
   `[tmc...]` section, remove them too: they are driver settings and keep
   acting without the plugin.
3. Remove the panels and the link, **before** deleting the checkout (the
   scripts live in it):

   ```bash
   ~/klipper-phase-correction/web/install-mainsail-panel.sh -u   # if installed: stock Mainsail back
   ~/klipper-phase-correction/install.sh -u   # link, the update entry it added and the web panel
   ```

   `install.sh -u` removes the `[update_manager phase_correction]` entry
   only if `install.sh` added it (marker comments); an entry you added by
   hand stays, and the script tells you so.
4. Restart Klipper (and Moonraker if you removed an entry by hand).
5. Optional: delete `~/klipper-phase-correction`, the nightly test cron line
   and `~/.cache/phase-correction-nightly` if you set them up, and the
   backups `*.bak-phase-correction-*` next to your nginx site file and
   `moonraker.conf`.

Reports and the profile in `phase_correction/` next to `printer.cfg` are kept;
delete them by hand if you no longer need them.
