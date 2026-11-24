"""Six residents on separate city errands and the harbour attendant's signal."""
from math import cos, pi
from random import Random

import numpy as np

from green_locomotion.phase_gait import SPRING_RUN_SPEED
from .green_city_77_routes import Assignment, QUAY_RUN, Route, district_routes

RESIDENTS = ('cross_0_2', 'market_0_0', 'market_0_1', 'football_1', 'quay_2_0', 'run_quay')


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

    duration = 4.20
    joints = ('right_shoulder_pitch_joint', 'right_elbow_pitch_joint', 'neck_yaw_joint')

    def __init__(self, index, controller, robot):
        self.index = index
        self.neutral = {name: controller.commands[:, controller.command_names.index(name)].copy()
                        for name in self.joints}
        self.indices = [robot.joint_names.index(name) for name in self.joints]
        self.start = None
        self.samples = []

    def apply(self, command, duty, t):
        if self.start is None and duty.complete:
            self.start = round(t + .90, 3)
        if self.start is None or not 0. <= t - self.start <= self.duration:
            return
        age = t - self.start
        envelope = min(1., age / .48, (self.duration - age) / .54)
        beat = .5 - .5 * cos(2 * pi * (age - .62) / 1.28)
        for joint, offset in zip(self.joints, (-.64, -.27 - .58 * beat, .42)):
            values = command.get(joint, self.neutral[joint]).copy()
            values[self.index] = self.neutral[joint][self.index] + offset * envelope
            command[joint] = values

    def observe(self, t, robot, speeds, force):
        if self.start is not None and 0. <= t - self.start < self.duration:
            angles = robot.data.joint_pos.torch[self.index, self.indices].cpu().numpy()
            self.samples.append((t - self.start, *angles, speeds[self.index] <= .20 and max(force[self.index]) > 5.))

    def report(self):
        samples = np.asarray(self.samples).reshape(-1, 5)
        span = np.ptp(samples[:, 1:4], axis=0) if len(samples) else np.zeros(3)
        quiet = float(samples[:, 4].mean()) if len(samples) else 0.
        pulses = 0
        for start in (.62, 1.90):
            elbow = samples[(samples[:, 0] >= start) & (samples[:, 0] < start + 1.28), 2]
            pulses += bool(len(elbow) >= 50 and np.ptp(elbow) >= .20)
        return dict(start_s=self.start, duration_s=self.duration, elbow_pulses=pulses,
                    shoulder_elbow_neck_range_rad=np.round(span, 3).tolist(), supported_still_fraction=round(quiet, 3),
                    success=bool(pulses == 2 and min(span) >= .18 and quiet >= .80))
