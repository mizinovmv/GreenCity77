"""Identify the supported robot's frequency response and fit a weight-shift reference."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .human_motion import anatomy, joint_ids
from .train_human_motion import DT, markers


PERIOD = 300
BINS = np.array([1, 2, 3, 4, 5, 6, 8, 10])
# Metres for pelvic height and radians for roll, pitch, knees and hips.
SCALES = np.array([0.017, 0.055, 0.045, 0.12, 0.12, 0.10, 0.10])


def excitation():
    phases = np.random.default_rng(6153).uniform(-np.pi, np.pi, len(BINS))
    t = np.arange(PERIOD) / PERIOD
    curve = np.sin(2 * np.pi * t[:, None] * BINS + phases).sum(axis=1)
    return curve / np.abs(curve).max()


def export(actor, output, support, history, probe=False):
    if actor.resolve() == output.resolve():
        raise ValueError('Supply a separate path for the fitted checkpoint')
    if support.shape != (PERIOD, len(SCALES)) or not np.isfinite(support).all():
        raise ValueError('Invalid support command table')
    with ZipFile(actor) as src:
        names = src.namelist()
        (motion,) = [n for n in names if n.endswith('/extra/motions.npz')]
        (standing,) = [n for n in names if n.endswith('/extra/standing.json')]
        with np.load(BytesIO(src.read(motion))) as data:
            if 'standing_sequence' not in data:
                raise ValueError('The base checkpoint requires a fitted standing controller')
            lib = dict(data)
        lib['standing_support'] = support.astype('f')
        lib.pop('standing_probe', None)
        if probe:
            lib['standing_probe'] = True
        buf = BytesIO()
        np.savez(buf, **lib)
        records = json.loads(src.read(standing))
        records['support_fit'] = history
        replacements = {motion: buf.getvalue(), standing: json.dumps(records).encode()}
        # Keep all native motor weights and the other training metadata intact.
        with ZipFile(output, 'w') as dst:
            for item in src.infolist():
                dst.writestr(
                    item,
                    replacements[item.filename] if item.filename in replacements else src.read(item),
                )


def probe(args):
    curve = np.zeros((PERIOD, len(SCALES)))
    curve[:, args.channel] = excitation() * SCALES[args.channel]
    export(args.actor, args.output, curve, dict(probe_channel=args.channel), probe=True)


def observed(take):
    fleet = json.loads((take / 'fleet-result.json').read_text())
    if fleet['successful'] != len(fleet['missions']):
        raise ValueError(f'Incomplete mission in {take}')
    with np.load(take / 'physics-observations.npz') as src:
        dt = float(src['frame_period_s'])
        if not np.isclose(dt, DT):
            raise ValueError('Expected 50 Hz physical observations')
        poses = src['body_poses']
        if len(poses) < PERIOD:
            raise ValueError('The recording must include a complete excitation period')
        idx = joint_ids(src['body_names'].tolist())
        p = gaussian_filter1d(poses[-PERIOD:, :, idx, :3], 1, axis=0)
        start = float(src['first_sample_s']) + (len(poses) - PERIOD) * dt
        routes = src['route_names'].tolist()
    # Late arrivals are still recovering from the run during identification.
    settled = [
        m['route']
        for m in fleet['missions']
        if m['reached_at_s'][-1] + 6 <= start and 'running' not in m
    ]
    if not settled:
        raise ValueError('No residents have settled before the identifying window')
    return anatomy(p[:, [routes.index(name) for name in settled]])[0], start, settled, fleet['seed']


def response(baseline, probes):
    base, start, routes, seed = observed(baseline)
    drive = np.fft.rfft(excitation())[BINS] * np.exp(2j * np.pi * BINS * start / (PERIOD * DT))
    responses = []
    for take in probes:
        q, t, names, probe_seed = observed(take)
        if names != routes or probe_seed != seed or not np.isclose(t, start):
            raise ValueError('Use the same settled residents and timing in every identifying trial')
        frequency = np.fft.rfft(q - base, axis=0)[BINS]
        median = np.median(frequency.real, axis=1) + 1j * np.median(frequency.imag, axis=1)
        responses.append(median / drive[:, None])
    return np.stack(responses, axis=-1)


def reference(path):
    p = markers(path)
    q = anatomy(p)[0]
    speed = np.linalg.norm(np.gradient(p[:, 2], DT, axis=0), axis=2).max(axis=1)
    size = PERIOD // 2 + 1
    windows = []
    for start in range(0, len(p) - size + 1, 10):
        w = slice(start, start + size)
        if np.percentile(speed[w], 90) < 0.15:
            windows.append((np.abs(np.diff(q[w, 6:10], axis=0)).mean(), start))
    if not windows:
        raise ValueError(f'No supported weight transfer in {path}')
    start = sorted(windows)[len(windows) // 2][1]
    sample = q[start : start + size]
    return np.concatenate([sample, sample[-2:0:-1]]) - sample.mean(0), start


def command_curve(transfer, desired, amplitude):
    # Fit the two thighs and knees while penalizing upper-body side effects.
    target = np.fft.rfft(desired, axis=0)[BINS]
    target[:, :6] = 0
    target[:, 10:] = 0
    weights = np.array([0.6] * 6 + [1.3] * 4 + [1.0] * 2)
    actuator = np.zeros((PERIOD // 2 + 1, len(SCALES)), complex)
    for i, harmonic in enumerate(BINS):
        matrix = transfer[i] * weights[:, None]
        penalty = 0.012**2 * np.eye(len(SCALES))
        actuator[harmonic] = np.linalg.solve(
            matrix.conj().T @ matrix + penalty, matrix.conj().T @ (target[i] * weights)
        )
    raw = np.fft.irfft(actuator, n=PERIOD, axis=0)
    return raw * (amplitude / max(1.0, np.abs(raw).max())) * SCALES


def fit(args):
    transfer = response(args.baseline, args.probes)
    desired, start = reference(args.capture)
    curve = command_curve(transfer, desired, args.amplitude)
    history = dict(
        capture=args.capture.stem,
        capture_sha256=sha256(args.capture.read_bytes()).hexdigest(),
        start_frame=start,
        baseline=str(args.baseline),
        probes=list(map(str, args.probes)),
        amplitude=args.amplitude,
        probe_bins=BINS.tolist(),
    )
    export(args.actor, args.output, curve, history)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode in ('probe', 'fit'):
        sub = modes.add_parser(mode)
        sub.add_argument('--actor', type=Path, required=True)
        sub.add_argument('--output', type=Path, required=True)
        if mode == 'probe':
            sub.add_argument('--channel', type=int, choices=range(len(SCALES)), required=True)
        else:
            sub.add_argument('--baseline', type=Path, required=True)
            sub.add_argument('--probes', nargs=len(SCALES), type=Path, required=True)
            sub.add_argument('--capture', type=Path, required=True)
            sub.add_argument('--amplitude', type=float, default=1.0)
    args = parser.parse_args()
    (fit if args.mode == 'fit' else probe)(args)
