"""Proprioceptive human-motion reference policy for Green's native actuator controller."""

from pathlib import Path

import numpy as np

LANDMARKS = (
    'hip_yaw_link',
    'knee_pitch_link',
    'ankle_roll_link',
    'shoulder_yaw_link',
    'elbow_pitch_link',
    'wrist_pitch_link',
)
SIDES = ('left', 'right')
MODES = ('walk', 'run', 'kick', 'signal', 'speak', 'rest')
CHANNELS = ('arm_pitch', 'arm_out', 'elbow', 'thigh_pitch', 'knee', 'trunk_pitch', 'trunk_twist')


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.0e-7)


def anatomy(p):
    """Angles in radians and dimensionless bilateral foot observations, in a pelvis frame."""
    hip, knee, ankle, shoulder, elbow, wrist = np.moveaxis(p, -3, 0)
    lateral = hip[..., 0, :] - hip[..., 1, :]
    left = unit(lateral * [1.0, 1.0, 0.0])
    forward = np.cross(left, [0.0, 0.0, 1.0])
    thigh, shin = unit(knee - hip), unit(ankle - knee)
    arm, forearm = unit(elbow - shoulder), unit(wrist - elbow)

    def pitch(v):
        return np.arctan2((v * forward[..., None, :]).sum(-1), -v[..., 2])

    def bend(u, v):
        return np.arccos(np.clip((u * v).sum(-1), -1.0, 1.0))

    spine = shoulder.mean(axis=-2) - hip.mean(axis=-2)
    across = shoulder[..., 0, :] - shoulder[..., 1, :]
    lean = np.arctan2((spine * forward).sum(-1), spine[..., 2])
    twist = np.arctan2(-(across * forward).sum(-1), (across * left).sum(-1))
    out = np.arcsin(np.clip((arm * left[..., None, :]).sum(-1), -1.0, 1.0)) * [1.0, -1.0]
    angles = np.concatenate(
        (
            pitch(arm),
            out,
            bend(arm, forearm),
            pitch(thigh),
            bend(thigh, shin),
            lean[..., None],
            twist[..., None],
        ),
        axis=-1,
    )
    leg = (np.linalg.norm(knee - hip, axis=-1) + np.linalg.norm(ankle - knee, axis=-1)).mean(axis=-1)
    feet = ankle[..., 0, :] - ankle[..., 1, :]
    stride = np.stack(((feet * forward).sum(-1), feet[..., 2]), axis=-1) / leg[..., None]
    return angles, stride, leg


def features(stride, rate, speed, clock, mode):
    phase = 2 * np.pi * clock
    return np.column_stack(
        (
            stride,
            0.1 * rate,
            speed,
            clock,
            np.sin(phase),
            np.cos(phase),
            np.sin(2 * phase),
            np.cos(2 * phase),
            np.eye(len(MODES))[mode],
        )
    )


def joint_ids(body_names):
    return [[body_names.index(f'{side}_{part}') for side in SIDES] for part in LANDMARKS]


def predict(w, x):
    state = np.clip((x - w['input_mean']) / w['input_std'], -5.0, 5.0)
    for layer in (0, 1):
        state = np.tanh(state @ w[f'w{layer}'] + w[f'b{layer}'])
    return (state @ w['w2'] + w['b2']) * w['output_std'] + w['output_mean']


class HumanMotionPolicy:
    def __init__(self, path, robot, dt):
        with np.load(Path(path), allow_pickle=False) as checkpoint:
            if int(checkpoint['version']) != 1:
                raise ValueError('Unsupported human-motion checkpoint')
            self.weights = dict(checkpoint)
        self.velocity_model = {
            k.removeprefix('velocity_'): v for k, v in self.weights.items() if k.startswith('velocity_')
        }
        self.last_angles = self.omega = None
        self.indices = joint_ids(robot.body_names)
        self.dt = dt
        self.previous = self.stride_rate = self.previous_hip = self.speed = None
        self.filtered = self.bias = None
        self.kick_start = None
        self.counts = np.zeros((robot.num_instances, len(MODES)), dtype=int)

    def apply(self, command, robot, orders, running, dialogue, signal, balls, t, gain):
        p = robot.data.body_link_pos_w.torch[:, self.indices].cpu().numpy()
        angles, stride, leg = anatomy(p)
        hip = p[:, 0].mean(axis=1)[:, :2]
        if self.previous is None:
            self.previous = stride.copy()
            self.stride_rate = np.zeros_like(stride)
            self.previous_hip = hip.copy()
            self.speed = np.zeros(len(hip))
        response = 1.0 - np.exp(-self.dt / 0.055)
        self.stride_rate += response * ((stride - self.previous) / self.dt - self.stride_rate)
        self.speed += response * (
            np.linalg.norm(hip - self.previous_hip, axis=1) / (self.dt * leg) - self.speed
        )
        self.previous, self.previous_hip = stride, hip
        mode = np.where(command['lin_vel_x'] > 0.2, np.where(running, 1, 0), 5)
        clock = np.zeros(len(mode))
        mirror = np.zeros(len(mode), dtype=bool)
        if signal and signal.start is not None and 0 <= t - signal.start < signal.duration:
            mode[signal.index] = 3
            clock[signal.index] = (t - signal.start) / signal.duration
        if dialogue and dialogue.start is not None:
            from green_city.green_city_77_dialogue import TURN_S

            turn = (t - dialogue.start) / TURN_S
            if 0 <= turn < 2:
                speaker = dialogue.pair[int(turn)]
                mode[speaker] = 4
                mirror[speaker] = int(turn) == 1
                clock[speaker] = turn % 1.0
        for i, assignment in enumerate(orders):
            name = assignment.route.name
            if name not in balls:
                continue
            ball = balls[name]
            # Trigger the kick relative to the observed ball in the football lane.
            if self.kick_start is None and 0 < ball.xyz[0] - hip[i, 0] < 0.52 and self.speed[i] > 0.2:
                self.kick_start = t
            if self.kick_start is not None and 0 <= t - self.kick_start < 1.15:
                mode[i] = 2
                clock[i] = min(1.0, (t - self.kick_start) / 1.15)
        sign = np.where(mirror, -1.0, 1.0)[:, None]
        x = features(stride * sign, self.stride_rate * sign, self.speed, clock, mode)
        target = predict(self.weights, x)
        for start in range(0, 10, 2):
            target[mirror, start : start + 2] = target[mirror, start : start + 2][:, ::-1]
        target[mirror, 11] *= -1
        # Corrections act on measured anatomical errors through the existing
        # balance controller. Preserve the strong native lift during a signal.
        error = np.arctan2(np.sin(target - angles), np.cos(target - angles))
        limits = np.array([0.75, 0.75, 0.40, 0.40, 0.90, 0.90, 0.28, 0.28, 0.40, 0.40, 0.14, 0.25])
        correction = np.clip(error, -limits, limits)
        if self.filtered is None:
            self.filtered = np.zeros_like(correction)
        self.filtered += (1 - np.exp(-self.dt / 0.10)) * (correction - self.filtered)
        # Track the slow portion of each reference through the heavy upper
        # limbs. A short feedback path preserves stride-synchronous arm swing.
        if self.bias is None:
            self.bias = np.zeros_like(correction)
        self.bias += (1 - np.exp(-self.dt / 0.48)) * (correction - self.bias)
        values = gain * (0.65 * self.filtered + 0.35 * self.bias)
        values[:, 2:6] += gain * self.bias[:, 2:6] * [1.2, 1.2, 0.75, 0.75]
        wave = mode == 3
        values[wave, 1] *= 0.25
        values[wave, 5] *= 0.16
        values[wave, 3] += 0.22 * np.sin(np.pi * clock[wave]) ** 2
        values[mode == 5] *= 0.35
        # The faster courier has less time to transfer weight. Use the fast
        # feedback path alone to preserve alternating spring-loaded stances.
        values[running] = self.filtered[running] * gain * (0.8 / 0.75)
        if self.velocity_model:
            desired = predict(self.velocity_model, x)
            for start in range(0, 10, 2):
                desired[mirror, start : start + 2] = desired[mirror, start : start + 2][:, ::-1]
            desired[mirror, 11] *= -1
            if self.last_angles is None:
                self.last_angles = angles.copy()
                self.omega = np.zeros_like(angles)
            change = angles - self.last_angles
            self.omega += response * (np.arctan2(np.sin(change), np.cos(change)) / self.dt - self.omega)
            self.last_angles = angles.copy()
            rate_error = (desired - self.omega) * [
                0.085,
                0.085,
                0.095,
                0.095,
                0.07,
                0.07,
                0.13,
                0.13,
                0.13,
                0.13,
                0.095,
                0.17,
            ]
            v_gain = np.where(mode == 5, 0.0, np.where(mode == 1, 0.45, 1.0))
            values += gain * v_gain[:, None] * np.clip(rate_error, -0.24, 0.24)
        channel_map = [
            ('shoulder_pitch_joint', 0, -0.95),
            ('shoulder_roll_joint', 2, 0.62),
            ('elbow_pitch_joint', 4, -1.10),
            ('hip_pitch_joint', 6, -0.16),
            ('knee_crank_joint', 8, 0.20),
        ]
        for part, start, strength in channel_map:
            for side, hand in enumerate(SIDES):
                name = f'{hand}_{part}'
                direction = -1 if side and start == 2 else 1
                command[name] = command.get(name, 0.0) + direction * strength * values[:, start + side]
        command['pitch'] = command.get('pitch', 0.0) + 0.24 * values[:, 10]
        command['torso_yaw_joint'] = command.get('torso_yaw_joint', 0.0) + 0.50 * values[:, 11]
        self.counts[np.arange(len(mode)), mode] += 1
