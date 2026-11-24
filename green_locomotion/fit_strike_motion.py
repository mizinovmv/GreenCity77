"""Learn a phase-conditioned strike correction from physical trajectories and human kicks."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
import torch
from torch import nn
from .refine_shared_motor import differential_kinematics, NAMES
from .human_motion import anatomy, joint_ids
from .train_human_motion import DT, mirror, TRAIN


class StrikeMotor(nn.Module):
    def __init__(self, actor, curves, gain, support_gain=0.0):
        super().__init__()
        self.actor = actor
        self.register_buffer('curves', curves)
        self.gain = gain
        self.support_gain = support_gain

    def forward(self, x, command, feedback):
        action = self.actor(x, command, feedback[:, :50])
        t = feedback[:, 50].clamp(0, 1) * (self.curves.size(1) - 1)
        side = feedback[:, 51].long()
        lo = t.long()
        mix = (t - lo).unsqueeze(1)
        delta = (1.0 - mix) * self.curves[side, lo] + mix * self.curves[
            side, (lo + 1).clamp_max(self.curves.size(1) - 1)
        ]
        if self.support_gain > 0.0:
            support = (feedback[:, 48:50] / 0.065).clamp(0.0, 1.0)
            for joint in (0, 3):
                delta[:, joint:12:6] *= 1.0 - self.support_gain * support
            late = ((feedback[:, 50] - 0.47) / 0.23).clamp(0.0, 1.0)
            delta[:, 12] *= 1.0 - self.support_gain * late
        return action + self.gain * feedback[:, 26:27] * delta


def fit(a):
    import yaml

    references = []
    for name in TRAIN['kick'].split():
        with np.load(a.references / f'train-kick-{name}.npz') as ref:
            references.append(ref['q'])
    target = np.median(references, axis=0)
    n = len(target)
    # A short lead compensates for the finite response time of the native drives.
    samples = np.arange(n)
    goal = target[np.clip(samples + a.lead, 0, n - 1)]
    corrections = []
    for take in a.recordings:
        report = json.loads((take / 'fleet-result.json').read_text())
        with np.load(take / 'physics-observations.npz') as obs:
            i = next(i for i, r in enumerate(report['missions']) if 'ball' in r)
            ball = report['missions'][i]['ball']
            side = ball.get('striking_foot')
            if side not in ('left', 'right'):
                raise ValueError('Training requires a measured striking foot')
            t = float(obs['first_sample_s']) + np.arange(len(obs['body_poses'])) * float(
                obs['frame_period_s']
            )
            first = np.argmin(np.abs(t - (ball['first_contact_s'] - 0.60)))
            poses = obs['body_poses'][first : first + n, i]
            names = obs['body_names'].tolist()
        q, stride, _ = anatomy(poses[:, joint_ids(names), :3])
        jac = differential_kinematics(poses, names, a.urdf)
        target_side = mirror(goal, stride)[0] if side == 'right' else goal
        error = np.angle(np.exp(1j * (target_side - q)))
        diff = np.gradient(gaussian_filter1d(error, 2.0, axis=0), axis=0) / DT
        # Solve a damped inverse for each frame. The support leg carries a higher
        # penalty during the strike, while the swing leg can follow the human arc.
        penalty = np.array([0.23] + [0.28, 0.35, 0.52, 0.25] * 2 + [0.35, 0.45] * 2)
        adjusted = []
        for k in range(n):
            cost = penalty.copy()
            support = slice(9, 11) if side == 'right' else slice(11, 13)
            cost[support] *= 2.4
            j = jac[k]
            adjusted.append(
                np.linalg.solve(j.T @ j + np.diag(cost**2), j.T @ (error[k] + 0.035 * diff[k]))
            )
        delta = np.asarray(adjusted)
        if side == 'right':
            delta = reflect(delta)
        corrections.append(delta)
    delta = gaussian_filter1d(np.median(corrections, axis=0), 2.0, axis=0)
    limits = np.array([0.58] + [0.52, 0.35, 0.30, 0.60] * 2 + [0.45, 0.60] * 2)
    delta = np.clip(delta, -limits, limits)
    ramp = np.minimum(1.0, np.minimum(samples / 5.0, (n - 1 - samples) / 5.0))
    delta *= ramp[:, None]
    cfg = yaml.safe_load(a.config.read_text())
    projection = np.zeros((len(NAMES), 25))
    for i, name in enumerate(NAMES):
        motor = name.replace('knee_pitch', 'knee_crank')
        projection[i, cfg['joint_order'].index(motor)] = 1.0 / cfg['control']['action_scale'][motor]
    curves = torch.tensor(np.stack((delta, reflect(delta))) @ projection, dtype=torch.float32)
    extra = {
        n: b''
        for n in (
            'training.json',
            'feedback.json',
            'ppo.json',
            'population.json',
            'motions.npz',
            'calibration.json',
            'kick-fit.json',
            'run-fit.json',
        )
    }
    actor = torch.jit.load(str(a.actor), map_location='cpu', _extra_files=extra)
    layout = json.loads(extra['feedback.json'])
    if layout.get('event_feedback') or layout.get('standing_feedback'):
        raise ValueError('Fit the strike correction before the stationary correction')
    extra['feedback.json'] = json.dumps(dict(layout, event_feedback=True))
    extra['strike.json'] = json.dumps(
        dict(train=[p.name for p in a.recordings], gain=a.gain, lead=a.lead, support_gain=a.support_gain)
    )
    torch.jit.save(
        torch.jit.script(StrikeMotor(actor, curves, a.gain, a.support_gain).eval()),
        str(a.output),
        _extra_files=extra,
    )


def reflect(actions):
    perm = [0, 5, 6, 7, 8, 1, 2, 3, 4, 11, 12, 9, 10]
    parity = np.array([-1, 1, -1, -1, 1, 1, -1, -1, 1, 1, 1, 1, 1])
    return actions[:, perm] * parity


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('actor', 'references', 'urdf', 'config', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--recordings', nargs='+', type=Path, required=True)
    p.add_argument('--support-gain', type=float, default=0.0)
    p.add_argument('--gain', type=float, default=0.65)
    p.add_argument('--lead', type=int, default=3)
    fit(p.parse_args())
