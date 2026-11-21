"""Named simulation actuator profiles. Their assumptions are not hardware measurements."""
from collections import deque
import json
import math
from pathlib import Path

import numpy as np

from .sim_profile import delay_steps

PROFILE_PATH = Path(__file__).resolve().parents[1] / 'configs' / 'green_actuator_profiles.json'


def load_profile(name, path=PROFILE_PATH):
    profiles = json.loads(Path(path).read_text())
    if name not in profiles:
        raise ValueError(f'Unknown actuator profile: {name}')
    return profiles[name]


def rpm_limits(row):
    """Read configured speed numbers as rpm and convert them to rad/s."""
    row = dict(row)
    for key in ('actuator_velocity_limit', 'joint_velocity_limit'):
        row[key] = row[key] * 2 * math.pi / 60
    return row


def clip_torque_speed(effort, velocity, peak, no_load, full_torque_fraction, xp):
    """Limit motoring torque above the full-torque speed; braking keeps the peak limit."""
    knee = full_torque_fraction * no_load
    available = peak * xp.clip((no_load - xp.abs(velocity)) / (no_load - knee), 0., 1.)
    limit = xp.where(effort * velocity > 0, available, peak)
    return xp.minimum(xp.maximum(effort, -limit), limit)


def enable_profile(wbc_task, name, dt=.001):
    """Install a profile before the environment is built."""
    import torch
    import green_locomotion.wbc_dynamics as dynamics
    profile = load_profile(name)
    if profile['speed_limit_unit'] != 'rpm':
        raise ValueError('Unsupported speed limit unit')
    original_parameters = wbc_task.parameters
    wbc_task.parameters = lambda joint, config: rpm_limits(original_parameters(joint, config))
    original_compute = dynamics.GreenFrictionPD.compute
    delay = delay_steps(profile['action_delay_steps'], dt)
    fraction = profile['full_torque_speed_fraction']

    def compute(self, control_action, joint_pos, joint_vel):
        if not hasattr(self, 'delayed_targets'):
            self.delayed_targets = deque(maxlen=delay + 1)
            self.envelope_hits = torch.zeros(joint_pos.shape[1], device=joint_pos.device)
            self.envelope_samples = 0
        target = control_action.joint_positions.clone()
        self.delayed_targets.append(target)
        control_action.joint_positions = self.delayed_targets[0].clone()
        action = original_compute(self, control_action, joint_pos, joint_vel)
        action.joint_positions = target
        effort = self.applied_effort
        clipped = clip_torque_speed(effort, joint_vel, self.actuator_effort_limit,
                                    self.actuator_velocity_limit, fraction, torch)
        self.envelope_hits += (clipped != effort).float()[0]
        self.envelope_samples += 1
        self.applied_effort = clipped
        action.joint_efforts = clipped
        return action

    dynamics.GreenFrictionPD.compute = compute
    return profile


def attach_sensor_noise(policy, profile, seed):
    rng = np.random.default_rng(seed)
    noise = profile['sensor_noise']
    clean_step = policy.controller.step

    def noisy_step(measurements):
        return clean_step({key: (np.asarray(value) + rng.normal(0., noise[key], np.shape(value)) if key in noise else value)
                           for key, value in measurements.items()})

    policy.controller.step = noisy_step
