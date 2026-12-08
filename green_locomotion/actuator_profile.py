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


def clip_bus_power(effort, velocity, limit, xp):
    """Share the drive power budget across joints doing positive work."""
    power = effort * velocity
    demand = xp.clip(power, 0., None).sum(axis=-1, keepdims=True)
    scale = limit / xp.clip(demand, limit, None)
    return xp.where(power > 0., effort * scale, effort)


def enable_profile(wbc_task, name, dt=.001, delay_range_s=None, *, limit_bus_power=False):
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
    random_delay = None if delay_range_s is None else tuple(round(value / dt) for value in delay_range_s)
    fraction = profile['full_torque_speed_fraction']
    bus_limit = .9999 * profile['bus_power_limit_w']

    def compute(self, control_action, joint_pos, joint_vel):
        if not hasattr(self, 'delayed_targets'):
            self.delayed_targets = deque(maxlen=delay + 1)
            if random_delay:
                self.delay_bounds = random_delay
                self.delay_history = joint_pos.new_zeros((random_delay[1] + 1, *joint_pos.shape))
                self.delay_history[:] = control_action.joint_positions
                self.delay_head = 0
                self.delay_index = torch.randint(random_delay[0], random_delay[1] + 1, (joint_pos.shape[0],), device=joint_pos.device)
            self.envelope_hits = torch.zeros(joint_pos.shape[1], device=joint_pos.device)
            self.envelope_samples = 0
        target = control_action.joint_positions.clone()
        if random_delay:
            size = self.delay_history.shape[0]
            self.delay_head = (self.delay_head + 1) % size
            self.delay_history[self.delay_head] = target
            index = (self.delay_head - self.delay_index) % size
            control_action.joint_positions = self.delay_history[index, torch.arange(joint_pos.shape[0], device=joint_pos.device)]
        else:
            self.delayed_targets.append(target)
            control_action.joint_positions = self.delayed_targets[0].clone()
        action = original_compute(self, control_action, joint_pos, joint_vel)
        action.joint_positions = target
        effort = self.applied_effort
        clipped = clip_torque_speed(effort, joint_vel, self.actuator_effort_limit,
                                    self.actuator_velocity_limit, fraction, torch)
        self.envelope_hits += (clipped != effort).float()[0]
        self.envelope_samples += 1
        if limit_bus_power:
            clipped = clip_bus_power(clipped, joint_vel, bus_limit, torch)
        self.applied_effort = clipped
        action.joint_efforts = clipped
        return action

    dynamics.GreenFrictionPD.compute = compute
    return profile


def resample_delay(drive, ids):
    import torch
    if hasattr(drive, 'delay_index') and len(ids):
        low, high = drive.delay_bounds
        drive.delay_index[ids] = torch.randint(low, high + 1, (len(ids),), device=drive.delay_index.device)


def reset_delay_history(drive, ids, defaults):
    """Replace only reset rows in actuator buffers with their reset targets."""
    if hasattr(drive, 'delay_history'):
        drive.delay_history[:, ids] = defaults[ids]
    for delayed in getattr(drive, 'delayed_targets', ()):
        delayed[ids] = defaults[ids]


def attach_sensor_noise(policy, profile, seed):
    rng = np.random.default_rng(seed)
    noise = profile['sensor_noise']
    clean_step = policy.controller.step

    def noisy_step(measurements):
        return clean_step({key: (np.asarray(value) + rng.normal(0., noise[key], np.shape(value)) if key in noise else value)
                           for key, value in measurements.items()})

    policy.controller.step = noisy_step
