"""Proprioceptive human-motion reference policy for Green's native actuator controller."""

import numpy as np

from .contact_stride import ease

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


def reference_gains(mode, default, gait_gains=None):
    """Select a joint-reference gain per resident at the active motion mode."""
    gains = np.full(len(MODES), default, dtype=float)
    if gait_gains is not None:
        gains[:2] = gait_gains
    return gains[mode, None]


def predict(w, x):
    state = np.clip((x - w['input_mean']) / w['input_std'], -5.0, 5.0)
    for layer in (0, 1):
        state = np.tanh(state @ w[f'w{layer}'] + w[f'b{layer}'])
    return (state @ w['w2'] + w['b2']) * w['output_std'] + w['output_mean']


class HumanMotionPolicy:
    def __init__(self, path, robot, dt, *, gait_gains=None, standing_reference_gain=1.,
                 football_recovery_gain=0., football_approach_brake=0.):
        with np.load(path, allow_pickle=False) as checkpoint:
            if int(checkpoint['version']) != 1:
                raise ValueError('Unsupported human-motion checkpoint')
            self.weights = dict(checkpoint)
        self.velocity_model = {
            k.removeprefix('velocity_'): v for k, v in self.weights.items() if k.startswith('velocity_')
        }
        self.last_angles = self.omega = None
        self.indices = joint_ids(robot.body_names)
        self.dt = dt
        self.gait_gains = gait_gains
        self.standing_reference_gain = np.broadcast_to(standing_reference_gain, (robot.num_instances,)).copy()
        self.previous = self.stride_rate = self.previous_hip = self.speed = None
        self.filtered = self.bias = None
        self.kick_start = np.full(robot.num_instances, np.nan)
        self.kick_right = np.zeros(robot.num_instances, dtype=bool)
        self.strike_lead = np.full(robot.num_instances, float(self.weights.get('strike_lead_m', 0.)))
        self.strike_brake = np.full(robot.num_instances, float(self.weights.get('strike_brake_m_s', 0.)))
        if not (0. <= football_recovery_gain <= 1.
                and np.isfinite(football_approach_brake) and football_approach_brake >= 0.):
            raise ValueError('Expected a football recovery gain in [0, 1] and a nonnegative approach brake')
        self.football_recovery_gain = football_recovery_gain
        self.football_approach_brake = football_approach_brake
        self.idle_age = np.zeros(robot.num_instances)
        self.idle_integral = np.zeros((robot.num_instances, 12))
        self.idle_error = np.zeros((robot.num_instances, 12))
        self.counts = np.zeros((robot.num_instances, len(MODES)), dtype=int)

    def reset(self, robot, ids):
        """Rebase measured motion and clear learned-reference history at an indexed reset."""
        if self.previous is not None:
            positions = robot.data.body_link_pos_w.torch[:, self.indices].cpu().numpy()[ids]
            angles, stride, _ = anatomy(positions)
            self.previous[ids] = stride
            self.previous_hip[ids] = positions[:, 0].mean(axis=1)[:, :2]
            self.stride_rate[ids] = 0.
            self.speed[ids] = 0.
            if self.last_angles is not None:
                self.last_angles[ids] = angles
                self.omega[ids] = 0.
        for history in (self.filtered, self.bias, self.idle_age, self.idle_integral, self.idle_error, self.counts):
            if history is not None:
                history[ids] = 0
        self.kick_start[ids] = np.nan
        self.kick_right[ids] = False

    def football_speed(self, index, command, root_x, ball, time, departure):
        if command <= .2:
            return command
        distance = ball.xyz[0] - root_x
        if ball.first_contact_s is None:
            if distance > 0.:
                command += float(self.weights['intercept']) * np.clip((time - departure) / .75, 0., 1.)
            fade = 1. if distance > -.10 else 0.
        else:
            age = time - ball.first_contact_s
            fade = float(np.clip(1. - age / .20, 0., 1.))
        brake = self.strike_brake[index]
        if brake != 0. and fade > 0.:
            near = float(np.clip((.87 - distance) / .53, 0., 1.))
            command = max(.24, command - brake * fade * near * near * (3. - 2. * near))
        if self.football_approach_brake and ball.first_contact_s is None:
            # Soften the final approach and release the extra brake as the leg chambers.
            approach = ease(min((1.28 - distance) / .28, (distance - .62) / .34))
            command -= min(max(command - .24, 0.), self.football_approach_brake * approach)
        return command + .20 * self._football_recovery_weight(index, ball, time)

    def _football_recovery_weight(self, index, ball, time):
        contact = ball.first_contact_s
        if not (self.football_recovery_gain and contact is not None and self.kick_start[index] <= contact):
            return 0.
        age = time - contact
        # Allow the kicking foot to separate before helping the next weight transfer.
        return self.football_recovery_gain * ease(min((age - .10) / .16, (.97 - age) / .31))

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
        self.kick_contact_feedback = np.zeros((len(mode), 2), dtype='f')
        self.kick_contact_feedback[:, 0] = -1.0
        if signal and signal.start is not None and 0 <= t - signal.start < signal.duration:
            mode[signal.index] = 3
            clock[signal.index] = signal.motion_phase(t)
        if dialogue and dialogue.start is not None:
            from green_city.green_city_77_dialogue import TURN_S

            turn = (t - dialogue.start) / TURN_S
            if 0 <= turn < 2:
                speaker = dialogue.pair[int(turn)]
                mode[speaker] = 4
                mirror[speaker] = int(turn) == 1
                clock[speaker] = turn % 1.0
        recovery = np.zeros(len(mode)) if self.football_recovery_gain else None
        for i, assignment in enumerate(orders):
            name = assignment.route.name
            if name not in balls:
                continue
            ball = balls[name]
            struck_with = getattr(ball, 'striking_foot', None)
            if ball.first_contact_s is not None and struck_with in ('left', 'right'):
                self.kick_contact_feedback[i] = t - ball.first_contact_s, struck_with == 'right'
            if recovery is not None:
                recovery[i] = self._football_recovery_weight(i, ball, t)
            velocity = self.speed[i] * leg[i]
            distance = ball.xyz[0] - hip[i, 0]
            intercept = 'intercept' in self.weights
            onset = (0.16 + 0.63 * velocity if intercept else 0.52) + self.strike_lead[i]
            if np.isnan(self.kick_start[i]) and 0 < distance < onset and self.speed[i] > 0.2:
                self.kick_start[i] = t
                self.kick_right[i] = bool(intercept and stride[i, 0] > 0.0)
            if 0 <= t - self.kick_start[i] < 1.15:
                mode[i] = 2
                elapsed = t - self.kick_start[i]
                if intercept and ball.first_contact_s is not None:
                    elapsed = 0.60 + t - ball.first_contact_s
                clock[i] = np.clip(elapsed / 1.15, 0.0, 1.0)
                mirror[i] = self.kick_right[i]
        if 'rest_period_s' in self.weights:
            idle = mode == 5
            departures = np.array([a.depart_at for a in orders])
            times = np.broadcast_to(t, mode.shape)
            clock[idle] = ((times[idle] - departures[idle]) / self.weights['rest_period_s']) % 1.0
        self.event_feedback = np.column_stack((clock, mirror)).astype('f')
        sign = np.where(mirror, -1.0, 1.0)[:, None]
        x = features(stride * sign, self.stride_rate * sign, self.speed, clock, mode)
        if 'clips' in self.weights:
            from .motion_clips import sample_clip

            sampled = sample_clip(
                self.weights['clips'], stride * sign, self.stride_rate * sign, mode, clock
            )
            if 'standing_sequence' in self.weights:
                quiet = (mode == 5) & (self.counts[:, :5].sum(1) > 0)
                self.idle_age = np.where(quiet, self.idle_age + self.dt, 0.0)
                blend = np.clip((self.idle_age - 4.0) / 1.4, 0.0, 1.0) * np.clip(
                    (0.48 - self.speed) / 0.34, 0.0, 1.0
                )
                blend *= self.standing_reference_gain
                curve = self.weights['standing_sequence']
                frame = (self.idle_age / self.dt) % len(curve)
                lower = frame.astype(int)
                rate = (frame - lower)[:, None]
                stand = (1.0 - rate) * curve[lower] + rate * curve[(lower + 1) % len(curve)]
                if 'standing_support' in self.weights:
                    support = self.weights['standing_support']
                    phase = (self.idle_age / self.dt) % len(support)
                    index = phase.astype(int)
                    mix = (phase - index)[..., None]
                    offsets = (1.0 - mix) * support[index] + mix * support[(index + 1) % len(support)]
                    names = (
                        'root_height',
                        'roll',
                        'pitch',
                        'left_knee_crank_joint',
                        'right_knee_crank_joint',
                        'left_hip_pitch_joint',
                        'right_hip_pitch_joint',
                    )
                    for channel, name in enumerate(names[: support.shape[1]]):
                        command[name] = command.get(name, 0.0) + blend * offsets[..., channel]
                if 'slow_standing' not in self.weights:
                    sampled = sampled + blend[:, None] * (stand - sampled)
            target = sampled[:, :12].copy()
        else:
            target = predict(self.weights, x)
        for start in range(0, 10, 2):
            target[mirror, start : start + 2] = target[mirror, start : start + 2][:, ::-1]
        target[mirror, 11] *= -1
        # Corrections act on measured anatomical errors through the existing
        # balance controller. Preserve the strong native lift during a signal.
        error = np.arctan2(np.sin(target - angles), np.cos(target - angles))
        if 'standing_sequence' in self.weights:
            self.idle_integral = np.where(
                blend[:, None] > 0.0,
                np.clip(
                    self.idle_integral * np.exp(-self.dt / 3.0) + self.dt * blend[:, None] * error,
                    -0.68,
                    0.68,
                ),
                0.0,
            )
            if 'slow_standing' in self.weights:
                posture_error = np.angle(np.exp(1j * (stand[:, :12] - angles)))
                anticipation = float(self.weights.get('standing_lead_s', 0.0))
                posture_error += anticipation * stand[:, 12:]
                alpha = 1.0 - np.exp(-self.dt / 0.55)
                self.idle_error += alpha * (posture_error - self.idle_error)
                self.idle_error[blend == 0.0] = 0.0
                self.idle_integral = np.where(
                    blend[:, None] > 0.0,
                    np.clip(
                        self.idle_integral * np.exp(-self.dt / 3.0)
                        + self.dt * blend[:, None] * (posture_error - error),
                        -0.68,
                        0.68,
                    ),
                    0.0,
                )
                settled = self.idle_error + 0.40 * self.idle_integral
            else:
                settled = self.idle_integral
            self.standing_feedback = np.column_stack((blend, settled)).astype('f')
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
        gain = reference_gains(mode, gain, self.gait_gains)
        values = gain * (0.65 * self.filtered + 0.35 * self.bias)
        values[:, 2:6] += gain * self.bias[:, 2:6] * [1.2, 1.2, 0.75, 0.75]
        wave = mode == 3
        values[wave, 1] *= 0.25
        values[wave, 5] *= 0.16
        values[wave, 3] += 0.22 * np.sin(np.pi * clock[wave]) ** 2
        values[mode == 5] *= 0.35
        # The faster courier has less time to transfer weight. Use the fast
        # feedback path alone to preserve alternating spring-loaded stances.
        fast = self.filtered[running] * gain[running] * (0.8 / 0.75)
        if 'settled_running_feedback' in self.weights:
            settled = self.standing_feedback[running, :1]
            fast = fast + settled * (values[running] - fast)
        values[running] = fast
        if self.velocity_model or 'clips' in self.weights:
            desired = (
                sampled[:, 12:].copy() if 'clips' in self.weights else predict(self.velocity_model, x)
            )
            for start in range(0, 10, 2):
                desired[mirror, start : start + 2] = desired[mirror, start : start + 2][:, ::-1]
            desired[mirror, 11] *= -1
            if self.last_angles is None:
                self.last_angles = angles.copy()
                self.omega = np.zeros_like(angles)
            change = angles - self.last_angles
            self.omega += response * (np.arctan2(np.sin(change), np.cos(change)) / self.dt - self.omega)
            self.last_angles = angles.copy()
            if 'clips' in self.weights:
                self.motor_feedback = np.column_stack(
                    (
                        np.clip(error, -2.0, 2.0),
                        np.clip(0.1 * (desired - self.omega), -2.0, 2.0),
                        np.eye(len(MODES))[mode],
                        np.clip(angles, -3.0, 3.0),
                        self.speed,
                        stride,
                        0.1 * self.stride_rate[:, 0],
                        command.get('lin_vel_y', np.zeros(len(mode))),
                        command['ang_vel_z'],
                    )
                ).astype('f')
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
        if recovery is not None and recovery.any():
            twist = angles[:, 11]
            excess = twist - np.clip(twist, -.17, .17)
            command['torso_yaw_joint'] -= recovery * np.clip(.50 * excess, -.27, .27)
        self.counts[np.arange(len(mode)), mode] += 1
