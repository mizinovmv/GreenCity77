"""Six residents on separate city errands and the harbour attendant's signal."""
from math import cos, pi, sin
from random import Random

import numpy as np

from green_locomotion.contact_stride import ease
from green_locomotion.phase_gait import SPRING_RUN_SPEED
from .green_city_77_routes import Assignment, QUAY_RUN, Route, district_routes

RESIDENTS = ('cross_0_2', 'market_0_0', 'market_0_1', 'football_1', 'quay_2_0', 'run_quay')
MARKET_SETTLING_S = .44
MARKET_SWING_DORSIFLEXION_RAD = .16
WALKING_TOE_CLEARANCE_RAD = {'market_checkin': .19}
COURIER_STANDING_REFERENCE_GAIN = 0.
HARBOR_LOWERING_S = 1.16
RUNNING_RESPONSE = dict(touchdown_response_s=.065, spring_compression_rad=.235)
TARGET_RESPONSE_S = {'shoulder': .055, 'elbow': .065, 'neck': .065, 'torso': .020,
                     'hip': .012, 'knee': .012, 'ankle': .012}


class WalkingToeClearance:
    """Lift a low, steeply pitched toe during an unloaded step on the city deck."""

    def __init__(self, assignments, dt):
        self.max_pitch = np.array([WALKING_TOE_CLEARANCE_RAD.get(a.route.duty, 0.) for a in assignments])
        self.pitch = np.zeros((len(assignments), 2))
        self.response = -np.expm1(-dt / .040)

    def advance(self, foot_pose, air_time, blend):
        x, y, z, w = np.moveaxis(foot_pose[..., 3:], -1, 0)
        forward_z = 2. * (x * z - y * w)
        lateral_z = 2. * (y * z + x * w)
        vertical_z = 1. - 2. * (x * x + y * y)
        # Green's ankle collision box extends 155 mm forward and 53 mm
        # sideways. Use the lower front corner above the flat deck at z=0.
        toe_height = foot_pose[..., 2] + .155 * forward_z - .053 * np.abs(lateral_z) - .0451 * vertical_z
        toe_down = -np.arcsin(np.clip(forward_z, -1., 1.))
        unloaded = ease((air_time - .04) / .04)
        steep = ease((toe_down - np.deg2rad(20.)) / np.deg2rad(12.))
        low = ease((.050 - toe_height) / .020)
        target = self.max_pitch[:, None] * unloaded * steep * low * blend[:, None]
        self.pitch += self.response * (target - self.pitch)
        # Equal offsets to the two cranks rotate the foot in pitch.
        return -.957 * np.repeat(self.pitch, 2, axis=1)


def joint_response_times(leader_names, assignments):
    """Return the simulated target response for the shared neighborhood motor."""
    legs = [i for i, name in enumerate(leader_names) if any(part in name for part in ('hip', 'knee', 'ankle'))]
    times = np.array([next((time for part, time in TARGET_RESPONSE_S.items() if part in name), 0.)
                      for name in leader_names], dtype=np.float32)
    response = np.tile(times, (len(assignments), 1))
    for i, assignment in enumerate(assignments):
        if assignment.route.duty == 'football':
            # The striker needs its calibrated approach, impact and recovery timing.
            response[i] = 0.
        elif assignment.route.duty == 'crosswalk':
            response[i, legs] = 0.
    return response


def assign_residents(seed, pair=None):
    if pair is not None:
        if pair not in (1, 2, 3):
            raise ValueError('Choose resident pair 1, 2 or 3')
        names = RESIDENTS[2 * (pair - 1):2 * pair]
        rng = Random(4 * seed + pair)
        lanes = (((-60., 5.95), (-32., 9.35)), ((-58.5, 7.65), (-34.5, 5.95)),
                 ((-61.2, 9.35), (-33., 7.65)))[pair - 1]
        assignments = []
        for name, (x, y) in zip(names, lanes):
            route = Route(name, 'waterfront_run', (x + rng.uniform(-.15, .15), y), 0., (6., 33.))
            assignments.append(Assignment(route, 2. + rng.uniform(0., .22), SPRING_RUN_SPEED, 0., True))
        return assignments
    rng = Random(seed)
    routes = {route.name: route for route in district_routes()}
    routes[QUAY_RUN.name] = QUAY_RUN
    assignments = []
    for name in RESIDENTS:
        route = routes[name]
        if route.duty == 'football':
            assignments.append(Assignment(route, route.opens_at, .49, 0.))
        else:
            running = name == QUAY_RUN.name
            assignments.append(Assignment(route, route.opens_at + rng.uniform(.1, .8),
                                          SPRING_RUN_SPEED if running else rng.uniform(.73, .81),
                                          rng.uniform(-.18, .04), running))
    return assignments


def peak_neighbors(xy):
    """Count residents within four metres of each resident, including themselves."""
    delta = xy[:, :, None, :] - xy[:, None, :, :]
    return (np.sum(delta * delta, axis=-1) <= 16.).sum(axis=-1).max(axis=0)


class HarborSignal:
    """A stationary attendant raises an arm and signals twice toward the water."""

    reference_duration = 4.20
    lowering_start = 3.48
    default_lowering_s = .72
    duration = reference_duration
    joints = ('right_shoulder_pitch_joint', 'right_elbow_pitch_joint', 'neck_yaw_joint', 'right_shoulder_roll_joint')
    wrist = 'right_wrist_roll_joint'
    passive_arm_joints = ('left_shoulder_pitch_joint', 'left_elbow_pitch_joint')
    passive_arm_blend = .12

    def __init__(self, index, controller, robot, dt, *, wrist_neutral, max_start_tilt_deg=None,
                 lowering_s=default_lowering_s):
        if not 0. < lowering_s <= 2. * self.default_lowering_s:
            raise ValueError('Lowering duration must give a monotone reference phase')
        self.index = index
        self.dt = dt
        self.lowering_s = lowering_s
        self.duration = self.lowering_start + lowering_s
        self.neutral = {name: controller.commands[:, controller.command_names.index(name)].copy()
                        for name in self.joints}
        self.wrist_neutral = wrist_neutral
        self.wrist_active = False
        self.envelope = 0.
        self.indices = [robot.joint_names.index(name) for name in (*self.joints[:3], self.wrist)]
        self.hand, self.shoulder = [robot.body_names.index(n) for n in ('right_hand_base_link', 'right_shoulder_pitch_link')]
        self.start = None
        self.ready_at = None
        self.planted_seconds = 0.
        self.tilt_limit = None if max_start_tilt_deg is None else -cos(np.deg2rad(max_start_tilt_deg))
        self.balance_ready = False
        self.samples = []

    def motion_phase(self, t):
        age = t - self.start
        if age <= self.lowering_start or self.lowering_s == self.default_lowering_s:
            return age / self.reference_duration
        original_lowering = self.reference_duration - self.lowering_start
        stretch = self.lowering_s / original_lowering - 1.
        u = (age - self.lowering_start) / self.lowering_s
        # Keep the learned phase rate continuous when the arm starts lowering.
        reference_age = self.lowering_start + original_lowering * (u + stretch * u * (1. - u))
        return reference_age / self.reference_duration

    def apply(self, command, duty, t):
        self.envelope = 0.
        if self.start is None and duty.complete:
            if self.tilt_limit is None:
                self.start = round(t + .90, 3)
            else:
                if self.ready_at is None:
                    self.ready_at = round(t + .90, 3)
                if self.balance_ready and t + 1e-8 >= self.ready_at and (
                    self.planted_seconds + 1e-8 >= .24 or t + 1e-8 >= self.ready_at + 1.4
                ):
                    self.start = round(t, 3)
        if self.start is None or t < self.start:
            return
        age = t - self.start
        if age >= self.duration:
            # Direct wrist targets persist until the controller receives a new one.
            if self.wrist_active:
                self.wrist_active = False
                return self.wrist_neutral
            return
        ramp = min(1., age / .82, (self.duration - age) / self.lowering_s)
        envelope = ramp * ramp * (3. - 2. * ramp)
        self.envelope = envelope
        phase = min(2., max(0., (age - .80) / 1.28))
        beat = .5 - .5 * cos(2 * pi * phase)
        for joint, offset in zip(self.joints, (-1.48, -.91 - .60 * beat, .38, -.30)):
            values = command.get(joint, self.neutral[joint]).copy()
            values[self.index] = self.neutral[joint][self.index] + offset * envelope
            command[joint] = values
        # Turn the palm during the elbow pulses while the shoulder supports it.
        self.wrist_active = True
        return self.wrist_neutral + .42 * envelope * beat * sin(2 * pi * phase)

    def observe(self, t, robot, speeds, force, *, current_load=None):
        if self.start is None and self.tilt_limit is not None:
            gravity_z = float(robot.data.projected_gravity_b.torch[self.index, 2].item())
            load = force[self.index] if current_load is None else current_load[self.index]
            still = speeds[self.index] <= .16
            self.balance_ready = still and max(load) > 5. and gravity_z <= self.tilt_limit
            if self.ready_at is not None:
                planted = still and min(load) > 5.
                self.planted_seconds = self.planted_seconds + self.dt if planted else 0.
        if self.start is not None and 0. <= t - self.start < self.duration:
            angles = robot.data.joint_pos.torch[self.index, self.indices].cpu().numpy()
            body_z = robot.data.body_link_pos_w.torch[self.index, [self.hand, self.shoulder], 2].cpu().numpy()
            self.samples.append((t - self.start, *angles, body_z[0] - body_z[1],
                                 speeds[self.index] <= .20 and max(force[self.index]) > 5.))

    def report(self):
        samples = np.asarray(self.samples).reshape(-1, 7)
        span = np.ptp(samples[:, 1:5], axis=0) if len(samples) else np.zeros(4)
        quiet = float(samples[:, 6].mean()) if len(samples) else 0.
        raised_s = float(np.count_nonzero(samples[:, 5] > 0.)) * self.dt
        complete = (len(samples) > 1 and samples[0, 0] <= self.dt + 1e-8
                    and samples[-1, 0] + self.dt >= self.duration - 1e-8
                    and np.allclose(np.diff(samples[:, 0]), self.dt, atol=1e-8))
        pulses = 0
        for start in (.80, 2.08):
            phase = samples[:, 0] - start
            early, middle, late = [samples[(phase >= a) & (phase < b), 2]
                                   for a, b in ((0., .28), (.48, .92), (1.08, 1.28))]
            if min(len(early), len(middle), len(late)):
                pulses += bool(min(np.median(early), np.median(late)) - np.median(middle) >= .12)
        return dict(start_s=self.start, duration_s=self.duration, elbow_pulses=pulses, hand_above_shoulder_s=round(raised_s, 3),
                    shoulder_elbow_neck_range_rad=np.round(span[:3], 3).tolist(),
                    wrist_roll_range_rad=round(float(span[3]), 3), supported_still_fraction=round(quiet, 3),
                    success=bool(complete and pulses == 2 and min(span[:3]) >= .18
                                 and span[3] >= .20 and quiet >= .80 and raised_s >= .40))
