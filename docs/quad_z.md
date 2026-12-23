# Four-motor Z experiment

This fork extends v0.16.0. Upstream supports XY calibration only. This is
a supervised experiment for a gantry with four independent, pure Z drives
and Klipper's `[quad_gantry_level]`. The offline tests exercise the step
generator and synthetic sensor data. They cannot establish that a real
gantry is quieter, that it never loses steps or that the four contributions
can be distinguished with a given sensor.

## Scope

All four motors must have the same electrical period. They travel together
throughout calibration. A small change in the timing of one motor's steps
is the identification signal. No motor is moved alone by the calibration.
Normal QGL remains responsible for moving individual corners.

Use a separate test checkout, back up your config and profile, and follow
[installation](installation.md). Keep your existing XY settings. In the
test checkout extend the single existing section, for example:

```ini
[phase_correction]
steppers: stepper_x, stepper_y, stepper_z, stepper_z1, stepper_z2, stepper_z3
groups: auto
link_guard: True
```

A separate `results_dir` containing a copy of the XY profile is useful
during evaluation. Keep debug off. Do a **service restart** when changing
the Python module. There is no firmware change. Omitting all four Z names
leaves the normal XY plugin path in use. In this branch normal XY
measurement commands skip the Z group. Do not use the XY panel to
calibrate Z.

## What changes during QGL

Each motor uses its own phase in both directions. The original C wrapper
already recomputes its origin from the motor's MCU position mapping after
a coordinate reset. The fork checks the group together before each flush.
It requires all four references and the common toolhead queue, as well as
Klipper's [QGL applied flag](https://www.klipper3d.org/Status_Reference.html#quad_gantry_level).
If any motor is disconnected from the common queue during levelling,
the whole group's correction is suppressed. A failed QGL leaves it off.
A macro that skips QGL cannot establish a missing applied flag. If the
flag is still true from a successful QGL, skipping leaves that state alone.
Homing and probing retain the plugin's existing mute. A valid profile can
therefore correct ordinary Z travel **after** QGL, even as the four phase
origins move relative to one another.

Profiles require four matching driver fingerprints, independent tables
from one session, both directions, a common speed band, and the original
gain. A missing reference, failed link guard or invalid group disables Z.
A synthetic phase reference is allowed only in debug file-output tests.
Do not use FORCE or ADOPT to migrate a Z calibration. Recalibrate after
changing a motor, driver, sensor mount or its operating conditions.

## Supervised measurement

This prototype measures **one speed and one harmonic** in both directions.
No measurement heats the printer, moves XY, performs homing or starts QGL.
An operator must perform those actions separately if needed. Start with
a clear bed, an empty travel envelope, a secured toolhead accelerometer,
no active print and emergency stop available. Disable any active bed mesh.
Home normally, complete full QGL, then establish a safe known Z position
at least 10 mm above the bed. Allow the full positive stroke plus clearance.
Use the same starting height and XY stations for each stage. The command
starts at the current position. It returns to the starting height after
each complete pair. An interrupted measurement can leave the gantry up.
Inspect it before resuming. Never force a single corner to a new phase.

Each stroke includes a 250 ms pause at the end so Klipper can deliver
the last accelerometer batch. The travel check compares step history at
the first and last sample times. A short recording can therefore cause a
travel error even if the commanded move completed. Check the actual Z
position and the recording before repeating the measurement.

Each measurement command starts a four-second warm-up with the motors
stationary. Overlapping Klipper accelerometer clients keep one sensor
clock across all strokes at that site. A rotating client holds at most
one pair of strokes and releases the stream on exit, including a failed
measurement. The experiment does not record during QGL. See Klipper's
[ADXL345 client](https://github.com/Klipper3d/klipper/blob/f80637c298f8cfe7bf4c3fe57b5dbf7d40266e19/klippy/extras/adxl345.py)
and [batch and clock handling](https://github.com/Klipper3d/klipper/blob/f80637c298f8cfe7bf4c3fe57b5dbf7d40266e19/klippy/extras/bulk_sensor.py).

For diagnosis, each completed stroke writes a `quad_z stroke` JSON record
to Klipper's log. Each tone contains three [real, imaginary] pairs in
mm/s², measured against the leader's electrical angle. The log includes
H2, H4 and H8 within bandwidth. They do not adjust the fitted harmonic.
When comparing strokes, use the same site, direction and motor alignment.
An angle measured against a descending motor phase changes sign relative
to one measured against increasing time.

1. `PHASE_CORRECTION_QUAD_Z ACTION=STATUS` reports state without moving.
2. At each of at least two distinct XY positions, run
   `PHASE_CORRECTION_QUAD_Z ACTION=TRAIN SPEED=20 H=4 SPAN=16 ACCEL_CHIP=adxl345 CONFIRM=1`.
   Each call makes **nine up/down pairs**. There is a baseline and two
   opposite probes per motor. Operator positions are in mm, speed in mm/s.
   Defaults are shown. Use 5–40 mm/s within the configured Z limit and
   8–40 mm stroke, leaving at least 1 mm to the upper limit. Use a configured
   harmonic within the sensor bandwidth. Later calls inherit the settings.
   Starting at the second site the command checks the training data in
   both directions. Wait for the training pass message before QGL.
   If a check fails, inspect the reported direction, motor and residual.
   Use RESET for a new session. A training pass cannot authorize VERIFY.
3. After another successful normal QGL, revisit each point and run
   `PHASE_CORRECTION_QUAD_Z ACTION=CHECK CONFIRM=1`. Each call makes **one
   uncorrected pair**. A measurable change in the relative phases is
   required. If the gantry has barely changed, wait for a future normal
   levelling cycle. Never induce a misalignment. RESET and retrain for a
   new session if necessary.
4. Only after all checks pass, revisit each point and run
   `PHASE_CORRECTION_QUAD_Z ACTION=VERIFY CONFIRM=1`. Each call makes **two
   pairs** with correction off, then with the candidate. Both directions at
   every site must improve by more than 10% and three noise estimates at
   the target harmonic. Total three-axis RMS may rise by at most 5%.
   Inspect the reported figures and listen for other tones or mechanical
   problems. Stop if anything sounds or moves incorrectly.
5. The previous tables are restored between commands. To install the
   verified band in memory only, use
   `PHASE_CORRECTION_QUAD_Z ACTION=APPLY CONFIRM=1`. This replaces the
   previous Z band. Global ENABLE/DISABLE still applies. The band tapers
   to zero at 80% and 120% of the measured speed. Only after independent
   real-world verification should you consider `PHASE_CORRECTION_SAVE`,
   which saves the whole profile including XY. No automatic save occurs.

The existing measurement stop request can interrupt between strokes.
`PHASE_CORRECTION_QUAD_Z ACTION=RESET` discards session data, leaving
installed tables alone. Restore the original checkout, config and profile
and restart the service to end the experiment.

## Identification and tests

For each direction, concatenate the three complex lock-in channels from
each station. A pair of opposite probes gives one column of the complex
response matrix. The fit in [quad_fit.py](../phase_correction/quad_fit.py)
rejects poor rank, noise, inconsistent probes and excessive amplitudes.
It assumes a small correction excites the same transfer path as a motor's
own ripple. A separate baseline with different relative motor angles checks
that prediction. Verification then measures the actual corrected motion.
A single accelerometer position gives only three channels for four unknowns.
Additional positions may still be insufficient on a stiff gantry.

Run [the project tests](../tests/README.md) with NumPy and then, using a
Klipper Python environment:

```sh
python -m unittest discover -s tests -p 'test_quad*.py'
python tests/quad_z_batch.py /path/to/klipper
```

The latter uses a temporary clone of Klipper and its
[batch mode](https://www.klipper3d.org/Debugging.html).
It decodes MCU step streams before, during and after the real QGL adjustment
helper with synthetic corner displacements and phase references. It checks
pulse direction, counts, timing and phase shifts for H1 and H4, and
compares disabled output with stock. It does not simulate physical probe
measurements, motor torque, CAN capacity or acoustic performance.
