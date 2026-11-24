"""Fit the stationary actuator response and export it within a shared motor."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
import torch
from torch import nn
from .refine_shared_motor import differential_kinematics, NAMES
from .train_human_motion import markers, sequence, DT


class StandingMotor(nn.Module):
    def __init__(self, actor, inverse, gain):
        super().__init__()
        self.actor = actor
        self.register_buffer('inverse', inverse)
        self.gain = gain

    def forward(self, x, command, feedback):
        raw = self.actor(x, command, feedback[:, :-13])
        requested = feedback[:, -12:]
        adjustment = (requested @ self.inverse).clamp(-1.7, 1.7)
        return raw + self.gain * feedback[:, -13:-12] * adjustment


def fit(a):
    import yaml

    refs = []
    captures = [*a.standing, a.weight_shift] if a.weight_shift else a.standing
    for path in captures:
        q, _, speed = sequence(markers(path), 'rest')
        size = min(150, len(q))
        start = np.convolve(speed, np.ones(size), mode='valid').argmin()
        refs.append(q[start : start + size])
    # Use native standing variation from the first take. Each performer contributes
    # one neutral pose irrespective of motion-capture duration.
    center = np.median(np.stack([q.mean(0) for q in refs]), axis=0)
    q = refs[0] - refs[0].mean(0) + center
    if a.weight_shift:
        center = np.mean(np.stack([q.mean(0) for q in refs]), axis=0)
        q = refs[0] - refs[0].mean(0) + center
        transfer = refs[-1] - refs[-1].mean(0)
        for k in range(6, 12):
            q[:, k] = center[k] + np.interp(
                np.linspace(0, len(transfer) - 1, len(q)), np.arange(len(transfer)), transfer[:, k]
            )
    loop = np.concatenate((q, q[-2:0:-1]))
    curve = np.column_stack(
        (loop, gaussian_filter1d(loop, 1.0, order=1, axis=0, mode='wrap') / DT)
    ).astype('f')
    jac = []
    for take in a.recordings:
        with np.load(take / 'physics-observations.npz') as src:
            bodies = src['body_poses'][-125::5]
            rows = bodies.reshape(-1, bodies.shape[-2], 7)
            jac.append(differential_kinematics(rows, src['body_names'].tolist(), a.urdf))
    matrix = np.median(np.concatenate(jac), axis=0)
    # Penalize leg corrections during double support and keep the torso upright.
    penalty = np.array([0.24] + [0.18, 0.18, 0.42, 0.16] * 2 + [0.90, 1.00] * 2)
    inverse = np.linalg.solve(matrix.T @ matrix + np.diag(penalty**2), matrix.T)
    cfg = yaml.safe_load(a.config.read_text())
    projection = np.zeros((len(NAMES), 25))
    for i, name in enumerate(NAMES):
        name = name.replace('knee_pitch', 'knee_crank')
        projection[i, cfg['joint_order'].index(name)] = (
            (0.72 if a.weight_shift else 0.25) if i >= 9 else 1.0
        ) / cfg['control']['action_scale'][name]
    extra = {
        n: b''
        for n in (
            'training.json',
            'feedback.json',
            'ppo.json',
            'population.json',
            'motions.npz',
            'calibration.json',
            'run-fit.json',
            'kick-fit.json',
            'strike.json',
            'identification.json',
            'stride.json',
        )
    }
    base = torch.jit.load(str(a.actor), map_location='cpu', _extra_files=extra)
    with np.load(BytesIO(extra['motions.npz'])) as old:
        library = dict(old)
    buf = BytesIO()
    if a.weight_shift:
        library['standing_lead_s'] = 0.22
    if a.sway_gain:
        library['standing_sway_gain'] = a.sway_gain
        library['standing_center'] = center
    np.savez(buf, **library, standing_sequence=curve, slow_standing=True)
    extra['motions.npz'] = buf.getvalue()
    extra['feedback.json'] = json.dumps(dict(json.loads(extra['feedback.json']), standing_feedback=True))
    extra['standing.json'] = json.dumps(
        dict(
            recordings=[p.name for p in a.recordings],
            references=[p.stem for p in captures],
            gain=a.gain,
            sway_gain=a.sway_gain,
        )
    )
    model = StandingMotor(base, torch.tensor(inverse.T @ projection, dtype=torch.float32), a.gain)
    torch.jit.save(torch.jit.script(model.eval()), str(a.output), _extra_files=extra)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('actor', 'urdf', 'config', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--recordings', nargs='+', type=Path, required=True)
    p.add_argument('--standing', nargs='+', type=Path, required=True)
    p.add_argument('--weight-shift', type=Path)
    p.add_argument('--sway-gain', type=float, default=0.0)
    p.add_argument('--gain', type=float, default=0.9)
    fit(p.parse_args())
