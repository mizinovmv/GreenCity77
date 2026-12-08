"""Turn-taking arm references and physical evidence for a market conversation."""

from dataclasses import replace
from itertools import combinations
from math import atan2, cos, dist, pi, sin

import numpy as np

from green_locomotion.contact_stride import ease

TURN_S = 2.8
SETTLE_S = .7
LINES = ('Evening. Is the quay clear?', 'All clear. The ferry leaves in five.')
ARMS = (('right_shoulder_pitch_joint', 'right_elbow_pitch_joint'),
        ('left_shoulder_pitch_joint', 'left_elbow_pitch_joint'))


def plan_dialogue(assignments, *, stay_at_market=False):
    market = [i for i, a in enumerate(assignments) if a.route.duty == 'market_checkin' and not a.running]
    pairs = [(i, j) for i, j in combinations(market, 2)
             if assignments[i].route.name.rsplit('_', 1)[0] == assignments[j].route.name.rsplit('_', 1)[0]]
    if not pairs:
        raise ValueError('Conversation requires two walking market routes in the same block')
    pair = min(pairs, key=lambda ids: dist(*(assignments[i].route.point(4.) for i in ids)))
    for i in pair:
        a = assignments[i]
        checkpoints = (4.,) if stay_at_market else (4., *a.route.checkpoints)
        assignments[i] = replace(a, route=replace(a.route, checkpoints=checkpoints))
    return pair


class MarketDialogue:
    def __init__(self, pair, assignments, controller, robot, *, settling_s=0.):
        self.pair = pair
        self.stay = all(len(assignments[i].route.checkpoints) == 1 for i in pair)
        self.routes = [assignments[i].route.name for i in pair]
        self.start = None
        self.settling_s = settling_s
        self.resumed = False
        self.hold_positions = {}
        self.names = (*ARMS[0], *ARMS[1], 'neck_yaw_joint')
        self.neutral = {name: controller.commands[:, controller.command_names.index(name)].copy()
                        for name in self.names}
        self.joints = [[robot.joint_names.index(name) for name in arm] for arm in ARMS]
        self.samples = [[], []]

    def hold(self, t, duties):
        if any(duties[i].failure for i in self.pair):
            return []
        at_meeting = [i for i in self.pair if duties[i].reached]
        if len(at_meeting) == 2 and self.start is None:
            arrival = max(duties[i].reached[-1] for i in self.pair)
            if t + 1e-8 >= arrival + self.settling_s:
                self.start = t
        if self.stay or self.start is None or t < self.start + 2 * TURN_S + SETTLE_S:
            return at_meeting
        return []

    def hold_forward(self, holding, pose, velocity, yaw):
        """Use the pose at arrival to correct forward drift during a gesture."""
        commands = []
        for i in holding:
            xy = pose[i, :2]
            anchor = self.hold_positions.setdefault(i, xy.copy())
            direction = np.array((cos(yaw[i]), sin(yaw[i])))
            error = float((xy - anchor) @ direction)
            speed = float(velocity[i] @ direction)
            drift = error - np.clip(error, -.07, .07)
            motion = speed - np.clip(speed, -.05, .05)
            commands.append(np.clip(-1.10 * drift - .72 * motion, -.19, .15))
        return commands

    def resume(self, t, forward):
        """Reapply forward commands gradually when the pair leaves the conversation."""
        if self.start is None:
            return ()
        elapsed = t - (self.start + 2 * TURN_S + SETTLE_S)
        if elapsed < 0.:
            return ()
        gain = min(1., elapsed / .65)
        for i in self.pair:
            if forward[i] > 0.:
                forward[i] = gain * max(.53, forward[i])
        just_resumed = not self.resumed
        self.resumed = True
        return self.pair if just_resumed else ()

    def references(self, t, pose, yaw, command):
        refs = {name: command.get(name, self.neutral[name]).copy() for name in self.names}
        if self.start is None:
            return refs
        age = t - self.start
        gaze = max(0., min(1., age / .35, (2 * TURN_S + SETTLE_S - age) / .40))
        for i, j in (self.pair, self.pair[::-1]):
            dx, dy = pose[j, :2] - pose[i, :2]
            error = (atan2(dy, dx) - yaw[i] + pi) % (2 * pi) - pi
            refs['neck_yaw_joint'][i] += gaze * np.clip(error, -.62, .62)
        if 0. <= age < 2 * TURN_S:
            speaker = int(age // TURN_S)
            elapsed = age - speaker * TURN_S
            i = self.pair[speaker]
            shoulder, elbow = ARMS[speaker]
            beat = elapsed / TURN_S
            emphasis = sin(pi * beat) ** 2 * (.78 + .22 * sin(4 * pi * beat))
            refs[shoulder][i] -= .61 * emphasis
            refs[elbow][i] -= .78 * emphasis
        return refs

    def target_response(self, t, seconds, arm_drives, *, response_s=None):
        """Ease the initial stroke of each speaker's arm."""
        if self.start is None or response_s is None:
            return
        for turn, i in enumerate(self.pair):
            age = t - self.start - turn * TURN_S
            blend = ease(min((age + .16) / .16, (.64 - age) / .24))
            baseline = seconds[i, arm_drives]
            seconds[i, arm_drives] = baseline + blend * np.maximum(0., response_s - baseline)

    def observe(self, t, robot, speed, feet_n):
        if self.start is None or not self.start <= t < self.start + 2 * TURN_S:
            return
        speaker = int((t - self.start) // TURN_S)
        i = self.pair[speaker]
        actual = robot.data.joint_pos.torch[i, self.joints[speaker]].cpu().numpy()
        quiet = speed[i] <= .20 and max(feet_n[i]) > 5.
        self.samples[speaker].append((*actual.tolist(), bool(quiet)))

    def report(self):
        turns = []
        for i, (route, line, samples) in enumerate(zip(self.routes, LINES, self.samples)):
            span = np.ptp(np.asarray(samples)[:, :2], axis=0) if samples else np.zeros(2)
            quiet = sum(row[2] for row in samples) / len(samples) if samples else 0.
            turns.append(dict(route=route, line=line, start_s=self.start + i * TURN_S if self.start is not None else None,
                              duration_s=TURN_S, shoulder_range_rad=round(float(span[0]), 3),
                              elbow_range_rad=round(float(span[1]), 3), supported_stationary_fraction=round(quiet, 3),
                              success=bool(len(samples) >= 50 and min(span) >= .20 and quiet >= .80)))
        return dict(success=all(turn['success'] for turn in turns), turns=turns)
