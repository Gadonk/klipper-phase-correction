"""Offline four-Z timing regression. Run with Klipper's Python:

    python tests/quad_z_batch.py /path/to/klipper

Only the temporary checkout sees the test G-code, module and synthetic
TMC references. Compare actual queue_step clocks around the independent
motor moves performed by Klipper's QGL helper, without simulating a probe.
"""
import cmath
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import steps


HERE = Path(__file__).resolve().parent
DICT = HERE / 'h723.dict'
MOTORS = ('stepper_z', 'stepper_z1', 'stepper_z2', 'stepper_z3')
PINS = ('PB8', 'PA0', 'PA2', 'PA4')
# At 1600 steps/mm, a deliberately non-periodic change in each corner.
OFFSETS = (244, 48, -56, -236)
PERIOD = 4 * 64
STROKE = 4 * 1600
GAP = steps.clock_freq(DICT) * 0.15
# A test-only extras module. Klipper performs the detach, move, set_position
# and reattach sequence itself, exactly as it does after probing four points.
FIXTURE = """
def load_config(config):
    printer = config.get_printer()
    if printer.get_start_args().get('debugoutput') is None:
        raise config.error('quad_z_fixture requires file output')
    qgl = printer.lookup_object('quad_gantry_level')
    def adjust(gcmd):
        # The real probe cycle drains queued moves on the way to each point.
        printer.lookup_object('toolhead').flush_step_generation()
        qgl.z_status.reset()
        qgl.z_helper.adjust_steppers(%r, 12.)
        qgl.z_status.check_retry_result('done')
    def level(gcmd):
        printer.lookup_object('toolhead').flush_step_generation()
        qgl.z_status.check_retry_result('done')
    gcode = printer.lookup_object('gcode')
    gcode.register_command('TEST_QUAD_ADJUST', adjust)
    gcode.register_command('TEST_LEVEL', level)
    return adjust
""" % [v / 1600. for v in OFFSETS]


def config(plugin):
    cfg = (HERE / 'batch.cfg').read_text()
    for motor, pin, direction in zip(MOTORS[1:], PINS[1:],
                                     ('!PA1', 'PA3', '!PA5')):
        cfg += f"""
[{motor}]
step_pin: {pin}
dir_pin: {direction}
microsteps: 64
rotation_distance: 8
"""
    for i, motor in enumerate(MOTORS):
        cfg += f"""
[tmc2209 {motor}]
uart_pin: PD{i+4}
run_current: 0.8
interpolate: False
driver_MULTISTEP_FILT: False
stealthchop_threshold: 0
"""
    cfg += """
[quad_gantry_level]
gantry_corners:
    -25,-25
    300,300
points:
    25,25
    25,250
    250,250
    250,25

[quad_z_fixture]
"""
    if plugin:
        cfg += """
[phase_correction]
steppers: stepper_x,stepper_y,stepper_z,stepper_z1,stepper_z2,stepper_z3
debug: True
auto_enable: False
"""
    return cfg


def gcode(mode):
    lines = ['SET_KINEMATIC_POSITION X=100 Y=100 Z=10', 'G91', 'G4 P100']
    for i, motor in enumerate(MOTORS):
        mag = 0 if mode == 'zero' else 0.003 + i * 0.0005
        lines += [f'PHASE_CORRECTION_REF STEPPER={motor} MSCNT={80+i*143}',
                  f'PHASE_CORRECTION_TABLE STEPPER={motor} DIR=BOTH H=1 '
                  f'SPEEDS=10 MAGS={mag} PHAS={0.5*i}',
                  f'PHASE_CORRECTION_TABLE STEPPER={motor} DIR=BOTH H=4 '
                  f'SPEEDS=10 MAGS={mag} PHAS={-0.3*i}']
    lines.append('PHASE_CORRECTION_DISABLE' if mode == 'off'
                 else 'PHASE_CORRECTION_ENABLE FORCE=1')
    if mode == 'stock':
        lines = ['M400' if s.startswith('PHASE_CORRECTION_') else s
                 for s in lines]
    stroke = ['G1 Z4 F600', 'G4 P300', 'G1 Z-4 F600', 'G4 P300']
    lines += stroke + ['TEST_LEVEL'] + stroke
    lines += ['TEST_QUAD_ADJUST', 'G4 P300'] + stroke
    return '\n'.join(lines + ['M400', 'G4 P3000', 'M400', ''])


def run(work, mode):
    (work / 'test.cfg').write_text(config(mode != 'stock'))
    (work / 'test.gcode').write_text(gcode(mode))
    for _ in range(3):
        proc = subprocess.run(
            [sys.executable, 'klippy/klippy.py', 'test.cfg', '-i', 'test.gcode',
             '-o', 'test.serial', '-d', DICT], cwd=work, capture_output=True,
            text=True, timeout=150)
        log = proc.stdout + proc.stderr
        if proc.returncode or any(s in log for s in (
                'Invalid sequence', 'stepcompress o=', 'Internal error',
                'Unknown command', 'Transition to shutdown')):
            raise RuntimeError(mode + ': ' + log[-2000:])
        dump = subprocess.run(
            [sys.executable, 'klippy/parsedump.py', DICT, 'test.serial'],
            cwd=work, capture_output=True, text=True, check=True).stdout
        if dump.strip() and any(s in dump.splitlines()[-1] for s in (
                'queue_digital_out', 'spi_send', 'tmcuart_send')):
            return steps.steps(dump)
    raise RuntimeError(mode + ': truncated batch output')


def split(data):
    chunks = []
    for clk, direction in data:
        if not chunks or clk - chunks[-1][-1][0] > GAP:
            chunks.append([])
        chunks[-1].append((clk, direction))
    return chunks


def phase(a, b, h):
    # Extract one harmonic over whole electrical cycles at cruise.
    # Dropping both ramps also avoids counting any turn-around steps.
    w = h * 2j * math.pi / PERIOD
    d = [x[0] - y[0] for x, y in zip(a, b)][2*PERIOD:-2*PERIOD]
    return sum(t * cmath.exp(-w*i) for i, t in enumerate(d)) / len(d)


def check(runs):
    for i, pin in enumerate(PINS):
        shift = OFFSETS[i] - min(OFFSETS)
        assert runs['off'][pin] == runs['stock'][pin], pin
        chunks = {}
        for mode, streams in runs.items():
            seq = streams[pin]
            assert steps.min_intervals(seq)[0] > 0, (pin, mode)
            parts = split(seq)
            sizes = [STROKE] * 4 + ([shift] if shift else []) + [STROKE] * 2
            assert list(map(len, parts)) == sizes, (pin, mode, sizes)
            signs = [1, -1] * 2 + ([1] if shift else []) + [1, -1]
            for part, sign in zip(parts, signs):
                assert all(d == ((sign > 0) ^ (i % 2)) for _, d in part), pin
            chunks[mode] = parts
        on, zero = chunks['on'], chunks['zero']
        assert on[:2] == zero[:2], (pin, 'correction before levelling')
        if shift:
            assert on[4] == zero[4], (pin, 'correction during QGL')
        for j, sign in enumerate((1, -1)):
            # The same Z stroke must now start at this motor's new
            # electrical phase, with the opposite shift on the return.
            for h in (1, 4):
                before = phase(on[2 + j], zero[2 + j], h)
                after = phase(on[-2 + j], zero[-2 + j], h)
                assert abs(before) > 1 and abs(after) > 1, (pin, sign, h)
                expected = cmath.exp(sign * h * 2j * math.pi * shift / PERIOD)
                error = abs(after / before - expected)
                assert error < 0.05, (pin, sign, h, error)
        print(MOTORS[i], 'QGL steps:', shift, 'both directions OK')


def main():
    if len(sys.argv) != 2 or not __debug__:
        sys.exit('Run python tests/quad_z_batch.py /path/to/klipper without -O')
    with tempfile.TemporaryDirectory(prefix='quad-z-') as tmp:
        work = Path(tmp) / 'klipper'
        subprocess.run(['git', 'clone', '-q', '--local', '--no-hardlinks',
                        str(Path(sys.argv[1]).resolve()), work], check=True)
        extras = work / 'klippy' / 'extras'
        shutil.copytree(HERE.parent / 'phase_correction',
                        extras / 'phase_correction',
                        ignore=shutil.ignore_patterns('*.so', '__pycache__'))
        (extras / 'quad_z_fixture.py').write_text(FIXTURE)
        check({m: run(work, m) for m in ('stock', 'off', 'zero', 'on')})


if __name__ == '__main__':
    main()
