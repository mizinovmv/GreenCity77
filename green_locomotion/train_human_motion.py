"""Fit and export a task-conditioned Green reference controller from CMU optical markers."""

import argparse
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
from .human_motion import MODES, anatomy, features

# Subjects and takes from the CMU Graphics Lab Motion Capture Database.
TRAIN = dict(
    walk='07_01 07_04 07_05 07_06 35_01 35_05',
    run='09_01 09_03 09_05 35_17 35_18',
    kick='10_01 10_02 10_03',
    signal='143_25 111_37',
    speak='18_08',
)
HOLDOUT = dict(
    walk='08_04 16_15',
    run='16_35 16_36 143_01',
    kick='11_01 10_06',
    signal='141_16 113_27',
    speak='19_09',
)
VERIFICATION = dict(
    walk='02_01 105_10 105_29',
    run='02_03',
    kick='10_05',
    signal='13_26',
    speak='19_08 19_10',
    rest='77_02 113_21',
)
# Later recordings reserved for the frozen shared motor. Other roles retain
# the cataloged verification takes where no matching new take is available.
RESERVED = dict(walk='38_01 139_28', run='139_10 141_01', signal='14_24 13_27')
DT = 0.02


def markers(path, actor=None):
    import ezc3d

    c = ezc3d.c3d(str(path))
    labels = c['parameters']['POINT']['LABELS']['value']
    prefix = actor or next(k.split(':')[0] for k in labels if k.endswith(':LFWT'))
    raw = c['data']['points']
    hz = c['parameters']['POINT']['RATE']['value'][0]
    times = np.arange(raw.shape[2]) / hz
    sample = np.arange(0.0, times[-1], DT)
    residual = c['data']['meta_points']['residuals'][0]

    def read(name):
        i = labels.index(prefix + ':' + name)
        a = raw[:3, i].T / 1000.0
        ok = np.isfinite(a).all(1) & (np.linalg.norm(a, axis=1) > 0.001) & (residual[i] >= 0)
        if ok.sum() < 0.6 * len(ok):
            raise ValueError(f'Insufficient marker coverage {path} {name}: {ok.mean()}')
        return np.column_stack([np.interp(sample, times[ok], col[ok]) for col in a.T])

    sides = []
    for side in ('L', 'R'):
        hip = (read(side + 'FWT') + read(side + 'BWT')) / 2
        hip[:, 2] -= 0.075
        sides.append(
            [
                hip,
                read(side + 'KNE'),
                read(side + 'ANK'),
                read(side + 'SHO'),
                read(side + 'ELB'),
                (read(side + 'WRA') + read(side + 'WRB')) / 2,
            ]
        )
    p = np.stack(sides, axis=2).transpose(1, 0, 2, 3)
    return gaussian_filter1d(p, 1.0, axis=0, mode='nearest')


def mirror(q, stride):
    q = q.copy()
    q[:, :10] = q[:, :10].reshape(-1, 5, 2)[:, :, ::-1].reshape(-1, 10)
    q[:, 11] *= -1
    return q, -stride


def sequence(p, mode):
    q, stride, leg = anatomy(p)
    hip = p[:, 0].mean(1)
    speed = np.linalg.norm(np.gradient(hip[:, :2], DT, axis=0), axis=1) / leg
    if mode == 'kick':
        foot_speed = np.linalg.norm(np.gradient(p[:, 2] - hip[:, None], DT, axis=0), axis=2)
        peak, side = np.unravel_index(foot_speed.argmax(), foot_speed.shape)
        start = np.clip(peak - 30, 0, max(0, len(p) - 58))
        idx = slice(start, start + 58)
        if side == 1:
            q, stride = mirror(q, stride)
    elif mode in ('signal', 'speak'):
        # Canonical right-hand gesture, selected by wrist elevation relative to the shoulder.
        elevation = p[:, 5, :, 2] - p[:, 3, :, 2]
        side = np.argmax(np.quantile(elevation, 0.9, axis=0))
        if side == 0:
            q, stride = mirror(q, stride)
        if mode == 'speak':
            length = min(140, len(p))
            energy = np.linalg.norm(np.gradient(p[:, 5, side] - hip, axis=0), axis=1)
            start = np.argmax(np.convolve(energy, np.ones(length), mode='valid'))
            idx = slice(start, start + length)
        else:
            idx = slice(None)
    else:
        idx = slice(2, -2)
    q, stride, speed = q[idx], stride[idx], speed[idx]
    return q, stride, speed


def examples(q, stride, speed, mode, velocity=False):
    n = len(q)
    if velocity:
        q = (
            np.zeros_like(q)
            if mode == 'rest'
            else gaussian_filter1d(np.unwrap(q, axis=0), 1.0, order=1, axis=0, mode='nearest') / DT
        )
    clock = np.linspace(0, 1, n) if mode in ('kick', 'signal', 'speak') else np.zeros(n)
    rate = np.gradient(stride, DT, axis=0)
    return features(stride, rate, speed, clock, np.full(n, MODES.index(mode))), q


def verification_references(data, out, split='verification'):
    # Generate separately after controller selection. The partner in 19_08
    # appeared in the training interaction but supplied no training markers.
    out.mkdir(parents=True, exist_ok=True)
    manifest = RESERVED if split == 'reserved' else VERIFICATION
    for mode, names in manifest.items():
        for name in names.split():
            path = data / (name + '.c3d')
            p = markers(path, 'rory' if mode == 'speak' else None)
            if mode == 'signal':
                # The traffic director signals several times. Center a native-
                # duration window on the strongest continuous elevated-arm passage.
                n = min(210, len(p))
                height = (p[:, 5, :, 2] - p[:, 3, :, 2]).max(axis=1)
                start = int(np.argmax(np.convolve(height, np.ones(n), mode='valid')))
                p = p[start : start + n]
            q, s, v = sequence(p, mode)
            np.savez_compressed(
                out / f'{split}-{mode}-{name}.npz',
                q=q,
                stride=s,
                speed=v,
                source_sha256=sha256(path.read_bytes()).hexdigest(),
            )


def train(data, out, velocity_for=None):
    import torch
    from torch import nn

    torch.manual_seed(2701)
    torch.set_num_threads(2)
    rng = np.random.default_rng(2701)
    out.mkdir(parents=True, exist_ok=True)
    groups = {mode: [] for mode in MODES}
    manifest = []
    for split, table in [('train', TRAIN), ('heldout', HOLDOUT)]:
        for mode, names in table.items():
            for name in names.split():
                path = data / (name + '.c3d')
                actor = ('Justin' if split == 'train' else 'rory') if mode == 'speak' else None
                p = markers(path, actor)
                q, s, v = sequence(p, mode)
                np.savez_compressed(out / f'{split}-{mode}-{name}.npz', q=q, stride=s, speed=v)
                manifest.append(
                    dict(
                        take=name,
                        mode=mode,
                        actor=actor,
                        split=split,
                        sha256=sha256(path.read_bytes()).hexdigest(),
                    )
                )
                if split == 'heldout':
                    continue
                groups[mode].append(examples(q, s, v, mode, velocity_for is not None))
                if mode in ('walk', 'run'):
                    qm, sm = mirror(q, s)
                    groups[mode].append(examples(qm, sm, v, mode, velocity_for is not None))
                if mode in ('kick', 'signal', 'speak'):
                    qall, sall, leg = anatomy(p)
                    low = np.linalg.norm(np.gradient(p[:, 5], DT, axis=0), axis=2).max(1) < 0.12
                    if low.sum() >= 5:
                        groups['rest'].append(
                            examples(
                                qall[low],
                                sall[low],
                                np.zeros(low.sum()),
                                'rest',
                                velocity=velocity_for is not None,
                            )
                        )
    # Equal sampling by role and recording keeps long conversational clips from dominating.
    x, y = [], []
    for mode, takes in groups.items():
        for xi, yi in takes:
            idx = rng.integers(0, len(xi), size=max(1, 6000 // len(takes)))
            x.extend(xi[idx])
            y.extend(yi[idx])
    x, y = np.asarray(x, dtype=np.float32), np.asarray(y, dtype=np.float32)
    xm, xs, ym, ys = x.mean(0), x.std(0).clip(0.04), y.mean(0), y.std(0).clip(0.07)
    tx, ty = torch.from_numpy(((x - xm) / xs).clip(-5, 5)), torch.from_numpy((y - ym) / ys)
    net = nn.Sequential(
        nn.Linear(x.shape[1], 64), nn.Tanh(), nn.Linear(64, 64), nn.Tanh(), nn.Linear(64, 12)
    )
    opt = torch.optim.AdamW(net.parameters(), lr=0.002)
    for step in range(2400):
        i = torch.randint(len(tx), (256,))
        loss = nn.functional.smooth_l1_loss(net(tx[i]), ty[i])
        opt.zero_grad()
        loss.backward()
        opt.step()
    w = dict(version=1, input_mean=xm, input_std=xs, output_mean=ym, output_std=ys)
    for i, l in enumerate(net[::2]):
        w[f'w{i}'], w[f'b{i}'] = l.weight.detach().numpy().T, l.bias.detach().numpy()
    if velocity_for is not None:
        with np.load(velocity_for, allow_pickle=False) as prior:
            w = dict(prior) | {'velocity_' + key: value for key, value in w.items()}
    np.savez(out / 'human-motion.npz', **w)
    (out / 'reference-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Trained {step+1} updates on {len(tx)} balanced samples, final batch loss {loss.item():.4f}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('data', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument(
        '--velocity-for', type=Path, help='Train angular rates alongside an existing pose policy'
    )
    ap.add_argument('--verification-only', action='store_true')
    ap.add_argument('--reserved-only', action='store_true')
    args = ap.parse_args()
    if args.reserved_only:
        verification_references(args.data, args.output, 'reserved')
    elif args.verification_only:
        verification_references(args.data, args.output)
    else:
        train(args.data, args.output, args.velocity_for)
