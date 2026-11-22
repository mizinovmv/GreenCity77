"""Bounded residual policy on top of the frozen Green WBC."""
from collections import deque

import numpy as np

from .reference_gait import needs_stepping_reference

RESIDUAL_SCALE_RAD = .12
HISTORY = 3
WBC_OBS, WBC_ACTIONS = 116, 25
ACTOR_OBS = WBC_OBS * HISTORY + WBC_ACTIONS + 3
MODES = ('forward', 'arc', 'stand')


def sample_commands(rng, count):
    """Sample commands served by the frozen tracker without the stepping reference."""
    modes = rng.integers(0, len(MODES), count)
    commands = np.zeros((count, 3), np.float32)
    sign = rng.choice((-1., 1.), count)
    forward, arc = modes == 0, modes == 1
    commands[forward, 0] = rng.uniform(.25, 1.2, int(forward.sum()))
    commands[arc, 0] = rng.uniform(.3, .7, int(arc.sum()))
    commands[arc, 2] = sign[arc] * rng.uniform(.2, .7, int(arc.sum()))
    return commands


def reward_terms(xp, command, velocity_xy, yaw_rate, gravity_xy, velocity_z, angular_xy,
                 residual, previous, torque_ratio, foot_slip):
    linear_error = xp.sum((command[..., :2] - velocity_xy) ** 2, axis=-1)
    return {'track_linear': 2. * xp.exp(-4. * linear_error),
            'track_yaw': 1.5 * xp.exp(-4. * (command[..., 2] - yaw_rate) ** 2),
            'alive': .25 + 0. * linear_error,
            'orientation': -2. * xp.sum(gravity_xy ** 2, axis=-1),
            'vertical_speed': -.5 * velocity_z ** 2,
            'body_rock': -.05 * xp.sum(angular_xy ** 2, axis=-1),
            'residual': -.02 * xp.sum(residual ** 2, axis=-1),
            'action_rate': -.02 * xp.sum((residual - previous) ** 2, axis=-1),
            'torque': -.02 * xp.sum(torque_ratio ** 2, axis=-1),
            'foot_slip': -.05 * foot_slip}


class ResidualObserver:
    """Build the same actor observation in training and in evaluation."""

    def __init__(self, count, device):
        import torch
        self.frames = deque([torch.zeros((count, WBC_OBS), device=device) for _ in range(HISTORY)], maxlen=HISTORY)
        self.previous = torch.zeros((count, WBC_ACTIONS), device=device)

    def update(self, wbc_obs, command):
        import torch
        self.frames.append(wbc_obs)
        return torch.cat((*self.frames, self.previous, command), dim=1)

    def reset(self, ids):
        for frame in self.frames:
            frame[ids] = 0.
        self.previous[ids] = 0.


def command_vector(policy, device):
    import torch
    controller = policy.controller
    indices = [controller.command_names.index(name) for name in ('lin_vel_x', 'lin_vel_y', 'ang_vel_z')]
    return torch.as_tensor(controller.commands[:, indices], device=device)


def apply_residual(policy, targets, residual):
    import torch
    limits = torch.as_tensor(policy.limits, device=targets.device, dtype=targets.dtype)
    result = targets.clone()
    result[:, policy.action_ids] += RESIDUAL_SCALE_RAD * residual.clamp(-1., 1.)
    return torch.minimum(torch.maximum(result, limits[..., 0]), limits[..., 1])


class RecoveryGate:
    """Enable the residual only after a balance disturbance, then fade it out."""

    def __init__(self, rate_threshold, tilt_threshold=float('inf'), hold_controls=40, rise=.25, fall=.05):
        self.rate_threshold, self.tilt_threshold, self.hold_controls = rate_threshold, tilt_threshold, hold_controls
        self.rise, self.fall, self.timer, self.weight = rise, fall, 0, 0.

    def update(self, angular_rate_xy, tilt_error):
        if angular_rate_xy >= self.rate_threshold or tilt_error >= self.tilt_threshold:
            self.timer = self.hold_controls
        if self.timer > 0:
            self.timer -= 1
            self.weight = min(1., self.weight + self.rise)
        else:
            self.weight = max(0., self.weight - self.fall)
        return self.weight


def commanded_gravity_xy(roll, pitch):
    return np.array([np.sin(pitch), -np.sin(roll) * np.cos(pitch)])


def attach_residual(env, policy, path, gate_rate=None):
    """Wrap policy.action with an exported residual for evaluation."""
    import torch
    model = torch.jit.load(path, map_location=env.device).eval()
    observer = ResidualObserver(env.num_envs, env.device)
    base_action = policy.action
    gate = None if gate_rate is None else RecoveryGate(gate_rate)
    names = policy.controller.command_names

    def action(active_env):
        targets = base_action(active_env)
        wbc_obs = torch.as_tensor(policy.controller.last_obs, device=env.device)
        command = command_vector(policy, env.device)
        residual = model(observer.update(wbc_obs.clone(), command)).clamp(-1., 1.)
        if needs_stepping_reference(*command[0].tolist()):
            residual = torch.zeros_like(residual)
        if gate is not None:
            data = env.scene['robot'].data
            commands = policy.controller.commands[0]
            target_gravity = commanded_gravity_xy(commands[names.index('roll')], commands[names.index('pitch')])
            gravity = data.projected_gravity_b.torch[0, :2].cpu().numpy()
            rate = float(data.root_ang_vel_b.torch[0, :2].norm())
            residual = residual * gate.update(rate, float(np.linalg.norm(gravity - target_gravity)))
        observer.previous = residual.detach().clone()
        return apply_residual(policy, targets, residual)

    policy.action = action
