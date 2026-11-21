"""Kinematically coherent leg references for the ZEST-style Green tracker."""
import math
import xml.etree.ElementTree as ET

import numpy as np

LEAN_SHIFT_M = .2
LEAN_GAIN = 1.2
LEG_JOINTS = ('hip_pitch', 'hip_roll', 'hip_yaw', 'knee_pitch', 'ankle_pitch', 'ankle_roll')


def rotation(axis, angle):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    skew = np.array([[0., -axis[2], axis[1]], [axis[2], 0., -axis[0]], [-axis[1], axis[0], 0.]])
    return np.eye(3) + math.sin(angle) * skew + (1. - math.cos(angle)) * skew @ skew


def rpy_matrix(roll, pitch, yaw):
    return rotation((0, 0, 1), yaw) @ rotation((0, 1, 0), pitch) @ rotation((1, 0, 0), roll)


class LegChain:
    """Serial leg with damped least-squares IK for foot position and orientation."""

    def __init__(self, joints):
        self.names = [joint['name'] for joint in joints]
        self.origins = [np.asarray(joint['xyz'], float) for joint in joints]
        self.frames = [rpy_matrix(*joint['rpy']) for joint in joints]
        self.axes = [np.asarray(joint['axis'], float) for joint in joints]
        self.lower = np.array([joint['lower'] for joint in joints], float)
        self.upper = np.array([joint['upper'] for joint in joints], float)

    def fk(self, q):
        rotation_now, position = np.eye(3), np.zeros(3)
        axes, points = [], []
        for origin, frame, axis, angle in zip(self.origins, self.frames, self.axes, q):
            position = position + rotation_now @ origin
            rotation_now = rotation_now @ frame
            axes.append(rotation_now @ axis)
            points.append(position.copy())
            rotation_now = rotation_now @ rotation(axis, angle)
        return rotation_now, position, np.array(axes), np.array(points)

    def ik(self, q_start, target_rotation, target_position, iterations=12, damping=.02):
        q = np.clip(np.asarray(q_start, float), self.lower, self.upper)
        error = np.zeros(6)
        for _ in range(iterations):
            current, position, axes, points = self.fk(q)
            delta = target_rotation @ current.T
            angular = .5 * np.array([delta[2, 1] - delta[1, 2], delta[0, 2] - delta[2, 0], delta[1, 0] - delta[0, 1]])
            error = np.concatenate((target_position - position, angular))
            if np.linalg.norm(error) < 1e-4:
                break
            jacobian = np.vstack((np.cross(axes, position - points).T, axes.T))
            step = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + damping ** 2 * np.eye(6), error)
            q = np.clip(q + np.clip(step, -.25, .25), self.lower, self.upper)
        return q, float(np.linalg.norm(error[:3]))


def chain_from_urdf(path, side):
    joints = {joint.get('name'): joint for joint in ET.parse(path).getroot().findall('joint')}
    rows = []
    for suffix in LEG_JOINTS:
        name = f'{side}_{suffix}_joint'
        joint = joints[name]
        origin, limit = joint.find('origin'), joint.find('limit')
        rows.append({'name': name, 'xyz': [float(v) for v in origin.get('xyz').split()],
                     'rpy': [float(v) for v in origin.get('rpy', '0 0 0').split()],
                     'axis': [float(v) for v in joint.find('axis').get('xyz').split()],
                     'lower': float(limit.get('lower')), 'upper': float(limit.get('upper'))})
    return LegChain(rows)


def foot_cycle(phase):
    """Normalized foot travel and lift: first half swing, second half stance."""
    phase %= 1.
    if phase < .5:
        s = phase / .5
        return 3 * s * s - 2 * s ** 3 - .5, math.sin(math.pi * s)
    return .5 - (phase - .5) / .5, 0.


def needs_stepping_reference(vx, vy, yaw_rate):
    """The frozen tracker already handles forward walking and arcs without a stepping reference."""
    return abs(vy) > .05 or vx < -.05 or (abs(vx) <= .05 and abs(yaw_rate) > .05)


def height_drop(requested, full_gain, taper_m=.05):
    """Small pelvis moves need less compensation than deep squats."""
    return requested * (1. + (full_gain - 1.) * min(1., abs(requested) / taper_m))


def stride_command(vx, yaw_rate):
    """Compensate measured under-tracking of backward steps and slow turns in place."""
    backward = 1.15 * vx if vx < 0. else vx
    slow_turn = 1. + .35 * min(1., max(0., (1. - abs(yaw_rate)) / .5))
    return backward, yaw_rate * slow_turn


class ReferenceGait:
    def __init__(self, chains, default_joints, period=.8, clearance=.05, default_height=.9, inward_limit=.03,
                 height_gain=2.5):
        self.chains, self.period, self.clearance, self.default_height = chains, period, clearance, default_height
        self.inward_limit, self.blend, self.height_gain = inward_limit, 0., height_gain
        self.default = {side: np.array([default_joints[name] for name in chain.names], float) for side, chain in chains.items()}
        self.solution = {side: value.copy() for side, value in self.default.items()}
        self.nominal = {side: chain.fk(self.default[side])[:2] for side, chain in chains.items()}
        self.max_ik_error = 0.

    def step(self, time_s, vx=0., vy=0., yaw_rate=0., height=None, dt=.02, roll=0., pitch=0.):
        moving = needs_stepping_reference(vx, vy, yaw_rate)
        self.blend = min(1., self.blend + dt / .4) if moving else max(0., self.blend - dt / .4)
        stride_vx, stride_yaw = stride_command(vx, yaw_rate)
        drop = height_drop(self.default_height - (self.default_height if height is None else height), self.height_gain)
        output = {}
        for side, chain in self.chains.items():
            phase = time_s / self.period + (0. if side == 'left' else .5)
            travel, lift = foot_cycle(phase) if self.blend > 0. else (0., 0.)
            half = self.period / 2 * self.blend * travel
            nominal_rotation, nominal_position = self.nominal[side]
            turn = rotation((0, 0, 1), stride_yaw * half)
            position = nominal_position + np.array([stride_vx * half, vy * half, drop + self.clearance * self.blend * lift])
            outward = 1. if side == 'left' else -1.
            position[1] = nominal_position[1] + outward * max(outward * (position[1] - nominal_position[1]), -self.inward_limit)
            position[:2] = (turn @ position)[:2]
            lean_roll, lean_pitch = LEAN_GAIN * roll, LEAN_GAIN * pitch
            tilt = rpy_matrix(lean_roll, lean_pitch, 0.)
            position = tilt.T @ (position + np.array([LEAN_SHIFT_M * math.sin(lean_pitch), -LEAN_SHIFT_M * math.sin(lean_roll), 0.]))
            solved, error = chain.ik(self.solution[side], tilt.T @ turn @ nominal_rotation, position)
            self.solution[side], self.max_ik_error = solved, max(self.max_ik_error, error)
            output.update(zip(chain.names, solved.tolist()))
        return output
