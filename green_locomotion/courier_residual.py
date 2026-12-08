"""Bounded, causal correction of Green's native courier drive targets."""

import math

import numpy as np

from .phase_gait import SPRING_RUN_SPEED


# Simulation tuning bounds in physical joint radians.
JOINT_CORRECTIONS = {
    f'{side}_{joint}_joint': limit
    for side in ('left', 'right')
    for joint, limit in (('hip_pitch', .12), ('knee_pitch', .12), ('ankle_pitch', .10), ('ankle_roll', .06))
}
FOOT_NAMES = ('left_ankle_roll_link', 'right_ankle_roll_link')


class CourierResidual:
    def __init__(self, env, policy, rows=None):
        import torch

        self.env = env
        self.policy = policy
        self.rows = np.arange(env.num_envs) if rows is None else np.asarray(rows)
        if (self.rows.ndim != 1 or self.rows.dtype.kind not in 'iu'
                or np.any(self.rows < 0) or np.any(self.rows >= env.num_envs)
                or len(np.unique(self.rows)) != len(self.rows)):
            raise ValueError('Expected distinct environment indices for the courier')
        self.device_rows = torch.as_tensor(self.rows, device=env.device)
        self.joints = [policy.leaders.index(name) for name in JOINT_CORRECTIONS]
        self.num_actions = len(self.joints)
        self.previous = torch.zeros((len(self.rows), self.num_actions), device=env.device)
        self.limits = self.previous.new_tensor(list(JOINT_CORRECTIONS.values()))
        self.response = -math.expm1(-env.step_dt / .06)
        self.sensor = env.scene.sensors['contact_forces']
        self.feet, _ = self.sensor.find_bodies(FOOT_NAMES, preserve_order=True)

    def observe(self, phase, blend, forward):
        import torch

        rows = self.device_rows
        cycle = 2. * np.pi * phase
        references = np.column_stack((np.sin(cycle), np.cos(cycle), blend, forward / SPRING_RUN_SPEED))
        gait = self.previous.new_tensor(references[self.rows])
        history = self.previous.new_tensor(self.policy.controller.last_obs[self.rows])
        data = self.env.scene['robot'].data
        contact = self.sensor.data.current_contact_time.torch[rows][:, self.feet]
        air = self.sensor.data.current_air_time.torch[rows][:, self.feet]
        velocity = data.root_lin_vel_b.torch[rows].clamp(-4., 4.) * .5
        return torch.cat((history, gait, velocity, contact.clamp(0., .6), air.clamp(0., .6), self.previous), dim=1)

    def apply(self, targets, actions, blend, forward):
        """Modify the selected physical targets before NativeGreenWBC clamps them."""
        if actions.shape != self.previous.shape:
            raise ValueError('Expected one correction per selected courier drive')
        self.previous.lerp_(actions.detach().clamp(-1., 1.), self.response)
        weight = np.clip((forward[self.rows] - .25) / 1.05, 0., 1.)
        gate = weight**2 * (3. - 2. * weight) * blend[self.rows]**2
        active = self.previous * self.previous.new_tensor(gate[:, None])
        indices = np.ix_(self.rows, self.joints)
        requested = targets[indices]
        correction = (active * self.limits).cpu().numpy()
        np.add(requested, correction, out=requested, where=correction != 0.)
        targets[indices] = requested
        return active

    def reset(self, ids):
        import torch

        selected = np.isin(self.rows, ids)
        self.previous[torch.as_tensor(selected, device=self.previous.device)] = 0.
