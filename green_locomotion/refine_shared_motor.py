"""Fit a single motor actor's output correction using human markers and the Green kinematic Jacobian."""

import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation

import torch
from torch import nn
from .human_motion import anatomy, joint_ids, LANDMARKS, SIDES
from .motion_clips import sample_clip

NAMES = ('torso_yaw_joint',) + tuple(
    side + '_' + part + '_joint'
    for side in SIDES
    for part in ('shoulder_pitch', 'shoulder_roll', 'shoulder_yaw', 'elbow_pitch')
)
NAMES += tuple(side + '_' + part + '_joint' for side in SIDES for part in ('hip_pitch', 'knee_pitch'))
LIMITS = [0.17] + [0.52, 0.38, 0.18, 0.80] * 2 + [0.27, 0.43] * 2


def differential_kinematics(poses, names, urdf, measure=None):
    """Differentiate anatomical marker angles about measured Green revolute axes."""
    tree = ET.parse(urdf)
    joints = {j.get('name'): j for j in tree.findall('joint')}
    parent = {j.find('child').get('link'): j.find('parent').get('link') for j in joints.values()}
    marks = [side + '_' + part for part in LANDMARKS for side in SIDES]

    def descends(link, root):
        while link != root and link in parent:
            link = parent[link]
        return link == root

    p = poses[:, joint_ids(names), :3]
    q = anatomy(p)[0] if measure is None else measure(p)
    result = []
    for name in NAMES:
        joint = joints[name]
        child = joint.find('child').get('link')
        frame = poses[:, names.index(child)]
        local = np.fromstring(joint.find('axis').get('xyz'), sep=' ')
        axis = Rotation.from_quat(frame[:, 3:]).apply(local)
        active = np.array([descends(mark, child) for mark in marks]).reshape(1, 6, 2, 1)
        shift = np.cross(axis[:, None, None, :], p - frame[:, None, None, :3]) * active
        shifted = p + shift * 0.001
        delta = (anatomy(shifted)[0] if measure is None else measure(shifted)) - q
        result.append(np.arctan2(np.sin(delta), np.cos(delta)) / 0.001)
    return np.stack(result, axis=-1).astype('f')


def recording(take, clips, urdf):
    report = json.loads((take / 'fleet-result.json').read_text())
    f = np.load(take / 'physics-observations.npz')
    names = f['body_names'].tolist()
    xyz = f['body_poses']
    dt = float(f['frame_period_s'])
    t = float(f['first_sample_s']) + np.arange(len(xyz)) * dt
    data = []
    for i, row in enumerate(report['missions']):
        p = xyz[:, i][:, joint_ids(names), :3]
        q, stride, leg = anatomy(p)
        hip = p[:, 0].mean(axis=1)
        velocity = np.linalg.norm(np.gradient(hip[:, :2], dt, axis=0), axis=1) / leg
        rate = np.zeros_like(stride)
        dq = np.zeros_like(q)
        for k in range(1, len(q)):
            a = 1 - np.exp(-dt / 0.055)
            rate[k] = rate[k - 1] + a * ((stride[k] - stride[k - 1]) / dt - rate[k - 1])
            delta = q[k] - q[k - 1]
            dq[k] = dq[k - 1] + a * (np.arctan2(np.sin(delta), np.cos(delta)) / dt - dq[k - 1])
        clock = np.zeros(len(q))
        flip = np.zeros(len(q), bool)
        mode = np.where(
            (t > row['depart_at_s']) & (velocity > 0.22), int(row['requested_gait'] == 'run'), 5
        )

        def event(which, start, duration, mirror=False):
            if start is None:
                return
            mask = (t >= start) & (t < start + duration)
            mode[mask] = which
            clock[mask] = (t[mask] - start) / duration
            flip[mask] = mirror

        if row.get('ball', {}).get('first_contact_s') is not None:
            event(
                2,
                row['ball']['first_contact_s'] - 0.6,
                1.15,
                row['ball'].get('striking_foot') == 'right',
            )
        for turn, b in enumerate((report.get('conversation') or {}).get('turns', ())):
            if b['route'] == row['route']:
                event(4, b['start_s'], b['duration_s'], turn == 1)
        s = row.get('harbor_signal', {})
        if s:
            event(3, s['start_s'], s['duration_s'])
        sign = np.where(flip, -1.0, 1.0)[:, None]
        goal = sample_clip(clips, stride * sign, rate * sign, mode, clock).reshape(-1, 2, 12)
        for j in range(0, 10, 2):
            goal[flip, :, j : j + 2] = goal[flip, :, j : j + 2][:, :, ::-1]
        goal[flip, :, 11] *= -1
        err = goal[:, 0] - q
        err = np.arctan2(np.sin(err), np.cos(err))
        difference = np.column_stack((err, 0.10 * (goal[:, 1] - dq))).clip(-2, 2)
        inputs = np.column_stack((difference, np.eye(6)[mode], q.clip(-3, 3)))
        jac = differential_kinematics(xyz[:, i], names, urdf)
        data.append((inputs, difference, jac, mode))
    return [np.concatenate(v) for v in zip(*data)]


class RefinedMotor(nn.Module):
    def __init__(self, actor, correction, index, scales, strength):
        super().__init__()
        self.actor = actor
        self.correction = correction
        self.register_buffer('projection', torch.eye(25)[index] / scales[:, None])
        self.register_buffer('limits', torch.tensor(LIMITS))
        self.strength = float(strength)
        self.register_buffer('walk_gain', torch.tensor(1.0))
        self.register_buffer('walk_smoothing', torch.tensor(0.0))
        arm_mask = torch.zeros(25)
        arm_mask[13:23] = 1.0
        self.register_buffer('arm_mask', arm_mask)
        self.register_buffer('walk_posture', torch.zeros(2))
        self.register_buffer(
            'calibration', torch.tensor([0.90, 0.18, 0.2, 0.2, 0.06, 0.08, 0.2, 0.2, 0.15, 1.0])
        )
        self.register_buffer(
            'arm_parity', torch.tensor([[[1.0, 1.0, 1.0, 1.0], [1.0, -1.0, -1.0, 1.0]]])
        )
        balance = torch.zeros(4, 25)
        balance[0, 1] = balance[0, 7] = 1.0
        balance[1, 2] = balance[1, 8] = 1.0
        balance[2, 3], balance[2, 9] = 1.0, -1.0
        balance[3, 0], balance[3, 6] = 1.0, -1.0
        self.register_buffer('balance', balance)
        stance = torch.zeros(4, 25)
        stance[0, 3] = stance[1, 9] = 1.0 / 0.428
        stance[0, 0] = stance[1, 6] = -0.46 / 0.428
        stance[2, 4] = stance[3, 10] = 1.0 / 0.198
        self.register_buffer('stance', stance)
        self.register_buffer('kick_adjust', torch.tensor([1.0, 1.0]))

    def forward(self, x, command, feedback):
        radians = self.correction(feedback[:, :42]).tanh() * self.limits
        mode = feedback[:, 24:30]
        speed = feedback[:, 42]
        # The supporting leg carries the body. Put larger tracking corrections
        # into the swinging leg, including its backswing before ball contact.
        swing = torch.sigmoid(12.0 * feedback[:, 44:45])
        swing = torch.cat((swing, swing, 1.0 - swing, 1.0 - swing), 1)
        leg_gain = (0.24 + 0.65 * mode[:, 2] - 0.15 * mode[:, 1]).unsqueeze(1) * (0.22 + 0.78 * swing)
        if feedback.size(1) > 50:
            calibration = feedback[:, 50:]
        else:
            calibration = self.calibration.expand(len(speed), -1)
        cruise = ((speed - 0.9) / 1.25).clamp(0.0, 1.0) * mode[:, 1]
        run = command[:, 1]
        arm_gain = (1.0 - run) * (0.94 - 0.30 * mode[:, 3] - 0.40 * mode[:, 2]) + run * (
            0.08 + calibration[:, 0] * cruise
        )
        arm = radians[:, 1:9].reshape(-1, 2, 4)
        parity = self.arm_parity
        canonical = arm * parity
        symmetric = canonical.mean(1, keepdim=True)
        arm = (
            canonical
            + run[:, None, None] * (1.0 - calibration[:, 1, None, None]) * (symmetric - canonical)
        ) * parity
        keep_pulse = 1.0 - 0.85 * mode[:, 3]
        arm = arm.reshape(-1, 8) * arm_gain[:, None]
        arm = torch.cat((arm[:, :7], arm[:, 7:8] * keep_pulse[:, None]), 1)
        torso = radians[:, :1] * (1.0 - 0.88 * run[:, None])
        arm = arm * (1.0 + (self.kick_adjust[1] - 1.0) * mode[:, 2:3])
        leg = radians[:, 9:] * leg_gain * (1.0 + (self.kick_adjust[0] - 1.0) * mode[:, 2:3])
        stationary = mode[:, 3:6].sum(1)
        recovery = 1.0 - stationary * (0.22 + 0.60 * ((speed - 0.12) / 0.55).clamp(0.0, 1.0))
        walk = mode[:, 0] * (1.0 - run) * (1.0 - command[:, 0])
        walk_scale = 1.0 + (self.walk_gain - 1.0) * walk
        joint = torch.cat((torso, arm, leg), 1) * (recovery * walk_scale)[:, None]
        # Couple running posture to measured stride and lane corrections.
        lead = torch.tanh(3.0 * feedback[:, 43])
        lateral = feedback[:, 46]
        yaw = feedback[:, 47]
        spring = torch.tanh(2.0 * feedback[:, 45])
        correction = (
            torch.stack(
                (
                    lateral * calibration[:, 2],
                    yaw * calibration[:, 3],
                    -spring * calibration[:, 4],
                    lead * calibration[:, 5],
                ),
                1,
            )
            * cruise[:, None]
        )
        contact = feedback[:, 48:50]
        compress = torch.sin(torch.pi * ((contact - 0.012) / 0.19).clamp(0.0, 1.0)).square()
        push = torch.sin(torch.pi * ((contact - 0.13) / 0.17).clamp(0.0, 1.0)).square()
        load = calibration[:, 6:7] * compress - calibration[:, 7:8] * push
        ankle = calibration[:, 8:9] * push
        leg_spring = torch.stack((load[:, 0], load[:, 1], ankle[:, 0], ankle[:, 1]), 1) @ self.stance
        active = (1.0 - run) + run * calibration[:, 9]
        targets = (
            self.actor(x, command)
            + self.strength * active[:, None] * (joint @ self.projection)
            + correction @ self.balance
            + cruise[:, None] * leg_spring
        )
        # Keep the static carrying angle independent of stride amplitude.
        preload = walk * (speed / 0.68).clamp(0.0, 1.0)
        targets[:, 16] -= preload * self.walk_posture[0] / 0.352
        targets[:, 21] -= preload * self.walk_posture[0] / 0.352
        targets[:, 14] += preload * self.walk_posture[1] / 0.368
        targets[:, 19] -= preload * self.walk_posture[1] / 0.368
        # The last observed motor action provides one step of causal damping.
        return targets + self.walk_smoothing * walk[:, None] * self.arm_mask * (x[:, 91:116] - targets)


def train(a):
    import yaml

    torch.manual_seed(9021)
    torch.set_num_threads(2)
    clips = np.load(a.clips)['clips']
    blocks = [recording(path, clips, a.urdf) for path in a.recordings]
    x, d, j, m = [torch.from_numpy(np.concatenate(v)).cuda() for v in zip(*blocks)]
    x = x.float()
    d = d.float()
    groups = [torch.where(m == i)[0] for i in range(6)]
    net = nn.Sequential(
        nn.Linear(x.shape[1], 96), nn.Tanh(), nn.Linear(96, 64), nn.Tanh(), nn.Linear(64, len(NAMES))
    ).cuda()
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.001)
    limits = torch.tensor(LIMITS, device='cuda')
    for step in range(1800):
        idx = torch.cat([g[torch.randint(len(g), (48,), device='cuda')] for g in groups if len(g)])
        delta = net(x[idx]).tanh() * limits
        achieved = (j[idx] @ delta.unsqueeze(2)).squeeze(2)
        target = (d[idx, :12] + 0.55 * d[idx, 12:]).clamp(-1.45, 1.45)
        loss = (
            torch.nn.functional.smooth_l1_loss(achieved, target, beta=0.18)
            + 0.035 * delta.square().mean()
        )
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    cfg = yaml.safe_load(a.config.read_text())
    motor_names = [n.replace('knee_pitch', 'knee_crank') for n in NAMES]
    indices = [cfg['joint_order'].index(n) for n in motor_names]
    scales = torch.tensor([cfg['control']['action_scale'][n] for n in motor_names])
    extras = {'motions.npz': b'', 'training.json': b''}
    actor = torch.jit.load(str(a.actor), map_location='cpu', _extra_files=extras)
    extras['motions.npz'] = a.clips.read_bytes()
    extras['feedback.json'] = json.dumps(
        dict(
            training_episodes=[p.name for p in a.recordings],
            steps=1800,
            loss=float(loss.detach()),
            strength=a.strength,
            feedback_dim=50,
            contact_feedback=True,
        )
    )
    model = RefinedMotor(actor, net.cpu(), indices, scales, a.strength).eval()
    torch.jit.save(torch.jit.script(model), str(a.output), _extra_files=extras)
    print(extras['feedback.json'], flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('actor', 'clips', 'urdf', 'config', 'output'):
        p.add_argument('--' + k, type=Path, required=True)
    p.add_argument('--recordings', nargs='+', type=Path, required=True)
    p.add_argument('--strength', type=float, default=0.6)
    train(p.parse_args())
