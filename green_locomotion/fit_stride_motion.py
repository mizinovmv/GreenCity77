"""Fit stride-synchronous running corrections from human and simulated motion."""

import argparse
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn
import yaml

from .fit_strike_motion import reflect
from .human_motion import anatomy, joint_ids
from .refine_shared_motor import differential_kinematics, NAMES


class StrideMotor(nn.Module):
    def __init__(self, actor, curve, gain):
        super().__init__()
        self.actor = actor
        self.register_buffer('curve', curve)
        self.gain = gain

    def forward(self, x, command, feedback):
        raw = self.actor(x, command, feedback)
        phase = torch.atan2(-feedback[:, 45] * (10.0 / 9.0), feedback[:, 43])
        frame = torch.remainder(phase / (2.0 * torch.pi), 1.0) * self.curve.size(0)
        lo = frame.long() % self.curve.size(0)
        fraction = (frame - frame.floor())[:, None]
        delta = (1.0 - fraction) * self.curve[lo] + fraction * self.curve[(lo + 1) % self.curve.size(0)]
        # Larger leg excursions can act on the swing leg once its load has transferred.
        support = (feedback[:, 48:50] / 0.08).clamp(0.0, 1.0)
        for joint in (0, 3):
            delta[:, joint:12:6] *= 1.0 - 0.85 * support
        gate = feedback[:, 25] * ((feedback[:, 42] - 0.9) / 1.0).clamp(0.0, 1.0)
        return raw + self.gain * gate[:, None] * delta


def fit(a):
    extra = {
        k: b''
        for k in (
            'motions.npz',
            'training.json',
            'feedback.json',
            'population.json',
            'ppo.json',
            'calibration.json',
            'run-fit.json',
            'kick-fit.json',
            'standing.json',
            'strike.json',
        )
    }
    actor = torch.jit.load(str(a.actor), map_location='cpu', _extra_files=extra)
    with np.load(BytesIO(extra['motions.npz'])) as refs:
        target = refs['clips'][1, :, :12]
    count = len(target)
    centers = np.arange(count) * (2.0 * np.pi / count)
    curves = []
    for take in a.recordings:
        report = json.loads((take / 'fleet-result.json').read_text())
        idx, mission = next((i, r) for i, r in enumerate(report['missions']) if r.get('running'))
        start, stop = mission['running']['window_s']
        with np.load(take / 'physics-observations.npz') as record:
            dt = float(record['frame_period_s'])
            all_poses = record['body_poses'][:, idx]
            time = float(record['first_sample_s']) + np.arange(len(all_poses)) * dt
            poses = all_poses[(time >= start) & (time <= stop)]
            names = record['body_names'].tolist()
        angles, stride, _ = anatomy(poses[:, joint_ids(names), :3])
        speed = np.zeros(len(stride))
        alpha = 1.0 - np.exp(-dt / 0.055)
        for i in range(1, len(speed)):
            speed[i] = speed[i - 1] + alpha * ((stride[i, 0] - stride[i - 1, 0]) / dt - speed[i - 1])
        phase = np.arctan2(-speed / 9.0, stride[:, 0])
        weights = np.exp(12.0 * (np.cos(centers[:, None] - phase) - 1.0))
        weights /= weights.sum(1, keepdims=True)
        robot_curve = np.angle(weights @ np.exp(1j * angles))
        jacobians = differential_kinematics(poses, names, a.urdf)
        jac = np.einsum('bt,tmn->bmn', weights, jacobians)
        error = np.angle(np.exp(1j * (target - robot_curve)))
        # Keep lower-body corrections conservative around the existing balance policy.
        penalty = np.array([0.55] + [0.4, 0.45, 0.55, 0.16] * 2 + [0.95, 0.75] * 2)
        solve = [np.linalg.solve(j.T @ j + np.diag(penalty**2), j.T @ e) for j, e in zip(jac, error)]
        curves.append(np.asarray(solve))
    delta = np.median(curves, axis=0)
    delta = 0.5 * (delta + reflect(np.roll(delta, count // 2, axis=0)))
    limits = np.array([0.20] + [0.32, 0.20, 0.15, 0.65] * 2 + [0.16, 0.27] * 2)
    delta = np.clip(delta, -limits, limits)
    cfg = yaml.safe_load(a.config.read_text())
    projected = np.zeros((count, 25))
    for i, name in enumerate(NAMES):
        motor = name.replace('knee_pitch', 'knee_crank')
        projected[:, cfg['joint_order'].index(motor)] = (
            delta[:, i] / cfg['control']['action_scale'][motor]
        )
    extra['stride.json'] = json.dumps(dict(recordings=[r.name for r in a.recordings], gain=a.gain))
    model = StrideMotor(actor, torch.tensor(projected, dtype=torch.float32), a.gain)
    torch.jit.save(
        torch.jit.script(model.eval()), str(a.output), _extra_files={k: v for k, v in extra.items() if v}
    )


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('actor', 'config', 'urdf', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--recordings', nargs='+', type=Path, required=True)
    p.add_argument('--gain', type=float, default=0.55)
    fit(p.parse_args())
