"""Isolated trailer motion exercises using Green's native command and contact streams."""
from pathlib import Path

import numpy as np

from green_locomotion.actuator_profile import reset_delay_history
from green_locomotion.phase_gait import human_step_period

ORIGINAL_GREEN_SHA256 = '2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75'
EXERCISES = ('walk_stop', 'jog_stop', 'market_gesture', 'harbor_signal')
SPEED_MPS = ((.58, .85), (1.18, 1.45), (.50, .70), (.51, .73))
GESTURE_JOINTS = ('right_shoulder_pitch_joint', 'right_elbow_pitch_joint', 'neck_yaw_joint',
                  'right_shoulder_roll_joint', 'left_shoulder_pitch_joint')
PULSE_WINDOWS = ((0., .28), (.48, .92), (1.08, 1.28))


def ease(value):
    x = np.clip(value, 0., 1.)
    return x * x * (3. - 2. * x)


class TrailerSchedule:
    def __init__(self, count, dt, defaults, seed):
        self.dt, self.defaults = dt, defaults
        self.rng = np.random.default_rng(seed)
        self.exercise = np.arange(count) % len(EXERCISES)
        self.peak, self.wait, self.travel = (np.zeros(count) for _ in range(3))
        self.step = np.zeros(count, int)
        self.reset(np.arange(count))

    def reset(self, ids):
        limits = np.asarray(SPEED_MPS)[self.exercise[ids]]
        self.peak[ids] = self.rng.uniform(limits[:, 0], limits[:, 1])
        self.wait[ids] = self.rng.uniform(.66, 1.15, len(ids))
        self.travel[ids] = self.rng.uniform(3.3, 4.2, len(ids))
        self.step[ids] = 0

    def references(self):
        age = self.step * self.dt - self.wait
        speed = self.peak * ease(age / .72) * ease((self.travel + 1.12 - age) / 1.12)
        still = age >= self.travel + 1.38
        gesture_age = age - self.travel - 2.04
        ramp = ease(gesture_age / .82) * ease((4.2 - gesture_age) / .72)
        harbor = self.exercise == 3
        market = self.exercise == 2
        gesture = (harbor | market) & (gesture_age >= 0.) & (gesture_age < 4.2)
        phase = np.clip((gesture_age - .80) / 1.28, 0., 2.)
        beat = .5 - .5 * np.cos(2. * np.pi * phase)
        period = np.where(self.exercise == 1, .38, human_step_period(speed))
        arm_swing = .22 * np.sin(2. * np.pi * np.maximum(age, 0.) / (2. * period)) * (speed / self.peak)
        offsets = (arm_swing + (-1.48 * harbor - (.52 + .20 * beat) * market) * ramp,
                   (-(.91 + .60 * beat) * harbor - (.32 + .32 * beat) * market) * ramp,
                   (.38 * harbor + .27 * market) * ramp,
                   (-.30 * harbor - .18 * market) * ramp, -arm_swing)
        refs = {name: self.defaults[name] + offset for name, offset in zip(GESTURE_JOINTS, offsets)}
        refs.update(lin_vel_x=speed, pitch=np.where(self.exercise == 1, .065, .025) * (speed / self.peak))
        return refs, still, gesture, gesture_age, period


def pulse_count(torch, sums, counts):
    """A pulse requires both flexion and return within the same measured beat."""
    means = sums / counts.clamp_min(1)
    bend = torch.minimum(means[:, :, 0], means[:, :, 2]) - means[:, :, 1]
    return ((bend >= .12) & (counts >= 3).all(dim=-1)).sum(dim=-1)


class TrailerMotion:
    def __init__(self, torch, env, controller, dashboard, seed, trace_path=None):
        self.torch, self.dashboard = torch, dashboard
        self.schedule = TrailerSchedule(env.num_envs, env.env.step_dt, env.defaults, seed + 7001)
        self.controller, self.robot, self.device = controller, env.robot, env.device
        self.drive = env.drive
        self.reset_targets = self.robot.data.default_joint_pos.torch[:, self.drive.joint_indices].clone()
        self.origins = env.env.scene.env_origins
        self.exercise = torch.as_tensor(self.schedule.exercise, device=env.device)
        self.indices = [controller.joint_names.index(n) for n in GESTURE_JOINTS]
        self.joints = [env.policy.joint_ids[i] for i in self.indices]
        self.hand = [self.robot.body_names.index(n) for n in ('right_hand_base_link', 'right_shoulder_pitch_link')]
        n = env.num_envs
        self.active = torch.ones(n, dtype=torch.bool, device=env.device)
        self.previous = torch.zeros_like(env.previous)
        self.previous_air = torch.zeros((n, 2), device=env.device)
        self.last_swing = torch.zeros((n, 2), dtype=torch.bool, device=env.device)
        self.progress = torch.zeros((n, 2), device=env.device)
        self.still = torch.zeros_like(self.progress)
        self.gesture = torch.zeros_like(self.progress)
        self.span = torch.full((n, 3, 2), float('inf'), device=env.device)
        self.beats = torch.zeros((n, 2, 3), device=env.device)
        self.beat_samples = torch.zeros_like(self.beats)
        self.hand_high = torch.zeros(n, device=env.device)
        self.trace_path, self.trace = trace_path, []
        self.selected = torch.as_tensor(np.arange(min(8, n)), device=env.device)

    def command(self):
        refs, still, gesture, age, period = self.schedule.references()
        self.controller.command(refs)
        self.phase = self.torch.as_tensor(np.column_stack((still, gesture, age, period)),
                                          dtype=self.torch.float32, device=self.device)

    def reset(self, ids):
        self.schedule.reset(ids)
        for array in (self.previous, self.previous_air, self.last_swing, self.progress, self.still,
                      self.gesture, self.beats, self.beat_samples, self.hand_high):
            array[ids] = 0
        self.span[ids] = float('inf')
        reset_delay_history(self.drive, ids, self.reset_targets)

    def observe(self, env, terms, s, terminated, truncated):
        torch = self.torch
        done = terminated | truncated
        valid = self.active & ~done
        still, gesture, age, period = self.phase.T
        moving = s['command_xy'][:, 0] > .25
        gesture, still = gesture.bool(), still.bool()
        load = env.sensor.data.net_normal_forces_w_history.torch[:, :, env.sensor_feet].norm(dim=-1).amax(1)
        contact = load > 5.
        speed = s['velocity_xy'].norm(dim=-1)
        supported = (speed <= .20) & contact.any(1) & (s['gravity_xy'].norm(dim=-1) <= .32)
        planted = contact.sum(1) * .5
        sole_speed = self.robot.data.body_link_vel_w.torch[:, env.feet, :2].norm(dim=-1)
        slip = (sole_speed * contact).sum(1) / contact.sum(1).clamp_min(1)
        air = s['air_time']
        landed = contact & (self.previous_air >= .09) & (air <= 0.) & moving[:, None]
        alternate = landed & ~self.last_swing & (landed.sum(1, keepdim=True) == 1)
        correct_air = torch.exp(-((self.previous_air - .72 * period[:, None]) / .14) ** 2)
        pose = self.robot.data.joint_pos.torch[:, self.joints]
        target = torch.as_tensor(self.controller.reference() + self.controller.act_default, device=self.device)
        pose_error = (pose - target[:, self.indices]).abs().mean(1)
        acceleration = (s['action'] - 2. * s['previous_action'] + self.previous).square().mean(1)
        power = (s['torque'] * s['joint_velocity']).clamp_min(0.).sum(1)
        terms['track_linear'] *= 1.8
        terms['stay_near_original'] *= 2.5
        terms['step_timing'] = (alternate * (3. * correct_air - .5)).sum(1)
        terms['planted_stop'] = still * 2.2 * planted * torch.exp(-32. * speed.square())
        terms['gesture_control'] = gesture * 2.4 * planted * torch.exp(-8. * pose_error - 22. * speed.square())
        terms['support_slip'] = -.40 * slip * contact.any(1)
        terms['action_acceleration'] = -.07 * acceleration
        terms['mechanical_effort'] = -.12 * (power / 1200.).clamp_max(4.)
        for key, value in terms.items():
            terms[key] = torch.where(done, 0., value)
        terms['fall_penalty'] = -50. * terminated.float()
        reward = sum(terms.values())

        self._record_episodes(s, valid, still, gesture, supported, pose, age, moving)
        self.dashboard.observe(terms, self.active, {
            'Motion/speed_error_mps': ((s['command_xy'] - s['velocity_xy']).norm(dim=-1), valid & moving),
            'Motion/stance_slip_mps': (slip, valid & contact.any(1)),
            'Motion/swing_clearance_m': ((s['foot_clearance'] * ~contact).sum(1) / (~contact).sum(1).clamp_min(1), valid & moving & ~contact.all(1)),
            'Motion/alternating_landings': (alternate.any(1), valid & landed.any(1)),
            'Motion/torso_angular_speed_rad_s': (s['angular_xy'].norm(dim=-1), valid),
            'Motion/stationary_support': (supported, valid & still),
            'Motion/gesture_error_rad': (pose_error, valid & gesture),
            'Motion/action_acceleration': (acceleration.sqrt(), valid),
            'Drive/positive_mechanical_power_w': (power, valid),
            'Drive/at_effort_limit': ((s['torque_ratio'].abs() >= .99).any(1), valid),
        })
        if self.trace_path is not None and bool(self.active[self.selected].any()):
            self._trace(s, load, done, terminated, valid)
        finished = done & self.active
        if bool(finished.any()):
            self._finish(finished, terminated)
        if self.trace_path is not None:
            # Independent evaluation scores exactly the first attempt for each replica.
            self.active &= ~done
        self.previous.copy_(s['previous_action'])
        self.previous_air.copy_(air)
        self.last_swing.copy_(torch.where(landed.any(1, keepdim=True), landed, self.last_swing))
        self.schedule.step += 1
        return reward

    def _record_episodes(self, s, valid, still, gesture, supported, pose, age, moving):
        torch = self.torch
        travel = valid & moving
        self.progress[:, 0] += torch.where(travel, s['velocity_xy'][:, 0], 0.)
        self.progress[:, 1] += torch.where(travel, s['command_xy'][:, 0], 0.)
        self.still[:, 0] += valid & still & supported
        self.still[:, 1] += valid & still
        self.gesture[:, 0] += valid & gesture & supported
        self.gesture[:, 1] += valid & gesture
        extrema = torch.stack((pose[:, :3], -pose[:, :3]), dim=-1)
        self.span.copy_(torch.minimum(self.span, torch.where((valid & gesture)[:, None, None], extrema, torch.inf)))
        high = self.robot.data.body_link_pos_w.torch[:, self.hand, 2]
        self.hand_high += valid & gesture & (high[:, 0] > high[:, 1])
        for pulse, start in enumerate((.80, 2.08)):
            for window, (low, high) in enumerate(PULSE_WINDOWS):
                mask = valid & gesture & (age >= start + low) & (age < start + high)
                self.beats[:, pulse, window] += torch.where(mask, pose[:, 1], 0.)
                self.beat_samples[:, pulse, window] += mask

    def _finish(self, finished, terminated):
        ratio = self.progress[:, 0] / self.progress[:, 1].clamp_min(1.)
        support = self.still[:, 0] / self.still[:, 1].clamp_min(1.)
        gesture_support = self.gesture[:, 0] / self.gesture[:, 1].clamp_min(1.)
        pulses = pulse_count(self.torch, self.beats, self.beat_samples)
        span = (-self.span.sum(dim=-1)).clamp_min(0.)
        pass_travel = (ratio >= .70) & (ratio <= 1.30) & (support >= .80)
        gesture_ready = (gesture_support >= .80) & (self.gesture[:, 1] * self.schedule.dt >= 4.0)
        market = gesture_ready & (span[:, :2].amin(1) >= .20)
        harbor = gesture_ready & (span.amin(1) >= .18) & (pulses == 2) & (self.hand_high * self.schedule.dt >= .40)
        success = ~terminated & pass_travel & ((self.exercise < 2) | ((self.exercise == 2) & market) |
                                                ((self.exercise == 3) & harbor))
        self.dashboard.episodes(self.exercise, finished, {
            'success': success, 'fall': terminated, 'travel_ratio': ratio, 'stop_support': support,
            'gesture_support': gesture_support, 'gesture_pose_span_rad': span[:, :2].amin(1), 'elbow_pulses': pulses,
            'hand_above_shoulder_s': self.hand_high * self.schedule.dt,
        })

    def _trace(self, s, load, done, terminated, valid):
        torch = self.torch
        ids = self.selected
        data = self.robot.data
        root = data.root_link_pose_w.torch[ids].clone()
        root[:, :3] -= self.origins[ids]
        row = dict(root_pose=root, joints_rad=data.joint_pos.torch[ids], foot_normal_force_n=load[ids],
                   command_xy_mps=s['command_xy'][ids], action=s['action'][ids], phase=self.phase[ids],
                   valid=valid[ids], done=(done & self.active)[ids], fall=(terminated & self.active)[ids])
        for name in ('root_pose', 'joints_rad', 'foot_normal_force_n'):
            row[name] = torch.where(valid[ids, None], row[name], torch.nan)
        self.trace.append({key: value.detach().cpu().numpy().copy() for key, value in row.items()})

    def save_trace(self):
        if not self.trace:
            return
        path = Path(self.trace_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, **{key: np.stack([row[key] for row in self.trace]) for key in self.trace[0]},
                            control_period_s=self.schedule.dt, joint_names=self.robot.joint_names,
                            phase_columns=['settled', 'gesturing', 'gesture_age_s', 'step_period_s'],
                            exercise_names=np.asarray(EXERCISES)[self.schedule.exercise[self.selected.cpu().numpy()]],
                            env_id=self.selected.cpu().numpy())
