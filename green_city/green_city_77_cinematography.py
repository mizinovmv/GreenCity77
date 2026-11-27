"""Frame the seven green_city_77_ shots on the observed episode clock."""

from dataclasses import dataclass
from math import ceil, cos, floor, sin

import numpy as np


FPS = 30
RESOLUTION = (2560, 1440)


def gait_window(interval, seconds):
    first, last = interval
    low = (round(first * 1000) * FPS + 999) // 1000
    high = round(last * 1000) * FPS // 1000
    frames = min(round(seconds * FPS), high - low + 1)
    start = min(max(round((first + last) * FPS / 2 - frames / 2), low), high - frames + 1)
    return start / FPS, frames / FPS


@dataclass(frozen=True)
class Shot:
    name: str
    light: str
    start_s: float
    duration_s: float
    still_s: float
    eye: tuple
    dolly: tuple
    target: tuple
    pan: tuple
    lens_mm: float
    f_stop: float
    actor: int | None = None
    ball: int | None = None
    tracking: tuple = (1., 1.)

    @property
    def frames(self):
        return round(self.duration_s * FPS)

    def time(self, frame):
        return self.start_s + frame / FPS

    def framing(self, elapsed, take):
        u = np.clip(elapsed / self.duration_s, 0., 1.)
        eased = u * u * (3. - 2. * u)
        eye = np.asarray(self.eye) + np.asarray(self.dolly) * eased
        target = np.asarray(self.target) + np.asarray(self.pan) * eased
        if self.actor is not None:
            t = self.start_s + elapsed
            origin = take.smoothed_xy(t, self.actor)
            offset = (origin - take.smoothed_xy(self.start_s, self.actor)) * self.tracking
            eye[:2] += offset
            target[:2] += offset
        if self.ball is not None:
            # Pan toward the observed ball as it travels to goal.
            target[:2] = .48 * target[:2] + .52 * take.smoothed_xy(t, self.ball, ball=True)
        return eye, target


@dataclass(frozen=True)
class HeadShot(Shot):
    """Dolly with the market pedestrian using its observed neck pose."""

    def framing(self, elapsed, take):
        neck = take.body_names.index('neck_pitch_link')
        samples = take.body_poses[:, self.actor, neck]
        time = self.start_s + elapsed
        x, y, z = (np.interp(time, take.times, col) for col in samples[:, :3].T)
        qx, qy, qz, qw = samples[:, 3:].T
        headings = np.arctan2(2. * (qw * qz + qx * qy), 1. - 2. * (qy * qy + qz * qz))
        yaw = np.interp(time, take.times, np.unwrap(headings))
        front, side = np.array((cos(yaw), sin(yaw))), np.array((-sin(yaw), cos(yaw)))
        progress = elapsed / self.duration_s
        eye = (x, y) + (.94 - .12 * progress) * front + (.42 + .15 * progress) * side
        target = (x, y) + .065 * front
        return np.r_[eye, z + .23], np.r_[target, z + .14]


def plan_shots(take, *, head_closeup=False, traffic_closeups=False, third_person=False,
               harbor_reveal=False):
    """Locate duties and the strike in the report instead of assuming fleet indices."""
    missions = take.report['missions']

    def actor(duty, key):
        return min((i for i, mission in enumerate(missions) if mission['duty'] == duty),
                   key=lambda i: key(missions[i]))

    def window(anchor, lead, length):
        earliest = ceil(max(take.first_s, .1) * FPS)
        latest = floor((take.last_s - length) * FPS + 1 + 1e-6)
        if latest < earliest:
            raise ValueError(f'The recorded episode is too short for a {length:g}s shot')
        return min(max(round((anchor - lead) * FPS), earliest), latest) / FPS

    def follow(name, index, start, length):
        mission = missions[index]
        forward = np.subtract(mission['checkpoint_xy'][-1], mission['start_xy'])
        forward = forward / np.linalg.norm(forward)
        right = np.array((forward[1], -forward[0]))
        root = np.asarray(take.smoothed_xy(start, index))
        eye = root - 3.25 * forward + .74 * right
        aim = root + 1.20 * forward + .52 * right
        return Shot(name, 'sunset', start, length, length / 2.,
                    (*eye, 1.87), (0., 0., 0.), (*aim, .99), (0., 0., 0.), 24., 16., index)

    dialogue = take.report.get('conversation')

    def dialogue_shot():
        turns = dialogue['turns']
        route_indices = {mission['route']: i for i, mission in enumerate(missions)}
        talk_start = window(turns[0]['start_s'], .25, 6.5)
        tx, ty = np.mean([take.smoothed_xy(talk_start, route_indices[turn['route']]) for turn in turns], axis=0)
        return Shot('09-dialogue', 'sunset', talk_start, 6.5, 2.,
                    (tx + .8, ty + 4.6, 2.2), (-1.1, -.35, -.15),
                    (tx, ty, 1.15), (.08, .07, .06), 31., 5.6)

    if take.report.get('layout') == 'task_plan':
        speakers = {turn['route'] for turn in (dialogue or {}).get('turns', ())}
        shots = []
        for i, mission in enumerate(missions):
            if mission['route'] in speakers:
                continue
            lead = .8
            if 'harbor_signal' in mission:
                event = mission['harbor_signal']['start_s']
            elif 'ball' in mission:
                event = mission['ball']['first_contact_s']
            elif 'running' in mission:
                event = mission['running']['window_s'][0]
            else:
                event = mission['reached_at_s'][-1]
                lead = 3.
            start = window(event, lead, 6.)
            shots.append(follow(f'{i+1:02d}-{mission["assigned_task"]}', i, start, 6.))
        if dialogue:
            shots.append(dialogue_shot())
        return tuple(shots)

    if missions[0]['duty'] == 'waterfront_run':
        # Face the front rank at street level. Keep the lens clear of the
        # parked vehicles on the road side and the kiosks on the water side.
        front = sorted(range(len(missions)), key=lambda i: (
            missions[i]['start_xy'][1], -missions[i]['start_xy'][0]))

        def steady_shot(gait, seconds, order=front):
            candidates = [(i, *gait_window(missions[i][gait]['window_s'], seconds)) for i in order]
            return max(candidates, key=lambda candidate: candidate[2])

        walker, walk_start, walk_length = steady_shot('walking', 4.)
        runner, run_start, run_length = steady_shot('running', 6.)
        finish = missions[runner]
        settled = max(finish['reached_at_s'][-1], take.last_s - finish['final_supported_hold_s'])
        finish_start = window(settled, 2.8, 4.)
        wx, wy = take.smoothed_xy(walk_start, walker)
        rx, ry = take.smoothed_xy(run_start, runner)
        fx, fy = take.smoothed_xy(finish_start, runner)
        shots = (
            Shot('12-muster', 'sunset', walk_start, walk_length, walk_length/2.,
                 (wx+5.5, wy-1.0, 1.02), (-.72, -.48, .32),
                 (wx-.45, wy+.75, .99), (-.2, .1, .02), 34., 6.3, walker),
            Shot('13-pack', 'sunset', run_start, run_length, run_length/2.,
                 (rx+7.2, ry+3.6, 2.05), (-1.9, -.82, -.68),
                 (rx-.64, ry+.27, .90), (.55, .02, .10), 32., 5.6, runner),
            Shot('14-finish', 'twilight', finish_start, 4., 2.6,
                 (fx+2.2, fy-4.6, 1.58), (.85, -.55, .35),
                 (fx-.40, fy+.25, .94), (-.6, .22, .02), 27., 5.6, runner),
        )
        if third_person:
            middle = np.median([m['start_xy'][1] for m in missions])
            rear = sorted(front, key=lambda i: (abs(missions[i]['start_xy'][1] - middle),
                                                 missions[i]['start_xy'][0]))
            index, start, duration = steady_shot('running', 8., rear)
            shots += (follow('16-pack-follow', index, start, duration),)
        return shots

    crossing = actor('crosswalk', lambda m: (m.get('requested_gait') != 'run', abs(m['start_xy'][0] + 37.5),
                                             m['start_xy'][1] > 0))
    cross_row = missions[crossing]
    cross_x, cross_y = cross_row['start_xy']
    run_evidence = cross_row.get('running', {})
    if run_evidence.get('running_verified'):
        cross_start = window(run_evidence['window_s'][0], 1.1, 10.)
        rx, ry = take.smoothed_xy(cross_start, crossing)
        direction = np.sign(cross_row['checkpoint_xy'][0][1] - cross_y)
        cross_shot = Shot('02-crosswalk', 'sunset', cross_start, 10., 2.5,
                          (rx - 3.4, ry + 2.9 * direction, 1.85), (.52, -.38 * direction, -.14),
                          (rx + .20, ry + .24 * direction, .94), (.08, .18 * direction, .03),
                          28., 4.5, crossing, tracking=(1., .90))
    else:
        cross_start = window(cross_row['reached_at_s'][0], 11.8, 10.)
        cross_shot = Shot('02-crosswalk', 'sunset', cross_start, 10., 5.,
                          (cross_x - 5.2, 5.2, 2.65), (1.18, -.52, -.26),
                          (cross_x + .45, -.32, 1.2), (.45, .85, -.08), 28., 6.3)

    market = actor('market_checkin', lambda m: (m.get('requested_gait') == 'run', np.linalg.norm(
        np.asarray(m['checkpoint_xy'][0]) - (-47.5, -8.15))))
    market_row = missions[market]
    market_start = window(market_row['reached_at_s'][0], 7.2, 9.)
    mx, my = take.smoothed_xy(market_start, market)
    md = np.sign(market_row['checkpoint_xy'][0][0] - market_row['start_xy'][0])

    football = actor('football', lambda m: m['start_xy'][1])
    football_row = missions[football]
    fx, fy = football_row['start_xy']
    court_side = np.sign(fy)
    ball = take.ball_names.index(football_row['route'])
    contact = football_row['ball']['first_contact_s']
    goal = football_row['ball']['goal_s']
    football_start = window(contact, 3.8, 8.)

    quay_runner = next((i for i, m in enumerate(missions) if m['duty'] == 'quay_run'
                        and m.get('running', {}).get('running_verified')), None)
    quay = quay_runner if quay_runner is not None else actor('quay_patrol', lambda m: np.linalg.norm(
        np.asarray(m['checkpoint_xy'][-1]) - (-27., 8.15)))
    quay_row = missions[quay]
    if quay_runner is None:
        quay_start = window(quay_row['reached_at_s'][-1], 8.2, 10.)
    else:
        quay_start = window(quay_row['running']['window_s'][0], 1.5, 10.)
    qx, qy = take.smoothed_xy(quay_start, quay)
    qd = np.sign(quay_row['checkpoint_xy'][-1][0] - quay_row['start_xy'][0])

    shots = (
        Shot('01-district', 'sunset', window(1.1, 0., 9.), 9., 6.,
             (-62.5, 11.7, 11.7), (6.6, -.8, -2.6), (-35., -1.7, 2.7), (4., 1., -.4), 24., 9.),
        cross_shot,
        Shot('03-market', 'sunset', market_start, 9., 5.8,
             (mx + md * 4.2, my + 4.65, 2.02), (-md * .60, -.24, -.13),
             (mx + .10 * md, my - .54, .84), (md * .55, -.04, -.02), 26., 3.2, market),
        Shot('04-football', 'sunset', football_start, 8., goal + .82 - football_start,
             (fx + .78, fy + court_side * 1.64, 1.73), (1.34, -court_side * .12, .04),
             (fx + .48, fy - court_side * .10, 1.02), (1.70, 0., -.02),
             21., 4.5, football, ball, (.38, .08)),
        Shot('05-quay', 'sunset', quay_start, 10., 5.5,
             (qx + 5.4 * qd, qy - 4.6, 2.76), (-.96 * qd, .42, -.37),
             (qx - .2 * qd, qy + .20, .92), (.45 * qd, .18, .02), 25., 3.5, quay),
        Shot('06-marina', 'twilight', window(11., 0., 8.), 8., 4.2,
             (-14.4, 28.3, 6.9), (4.1, -3.6, -.45), (-25.7, 7.3, 1.8), (2.6, .40, .10), 27., 8.),
        Shot('07-combined', 'twilight', window(13.4, 0., 9.), 9., 4.,
             (-34.5, 43.7, 17.2), (4.8, -1.4, 2.6), (-31.9, .65, 2.2), (-1.5, -1.35, .24), 21., 8.),
    )
    if head_closeup:
        closeup = HeadShot('08-head', 'twilight', window(market_start + 3.8, 0., 4.), 4., 1.7,
                           (), (), (), (), 48., 8., market)
        shots += (closeup,)
    if harbor_reveal:
        # Rise from the boats toward the promenade, with the hulls crossing
        # the foreground as the camera travels parallel to the waterfront.
        shots += (Shot('20-harbor-reveal', 'sunset', window(1.2, 0., 6.), 6., 2.9,
                       (-54.6, 22.7, 1.55), (9.6, -1.45, 1.95),
                       (-44.2, 5.4, 3.15), (6.3, -1.0, .75), 25., 8.),)
    if traffic_closeups:
        parked = (
            Shot('10-traffic-sedan', 'sunset', window(4.8, 0., 4.5), 4.5, 1.8,
                 (-41.2, -1.03, 1.28), (-1.65, .48, -.10), (-45.6, -4.15, .67), (-.22, .04, .05), 32., 5.6),
            Shot('11-traffic-suv', 'sunset', window(7.5, 0., 4.5), 4.5, 1.8,
                 (-27.7, .78, 1.4), (1.55, -.38, -.14), (-23.4, 3.88, .76), (.20, -.04, .02), 32., 5.6),
        )
        shots = shots[:1] + parked + shots[1:]
    if dialogue:
        shots += (dialogue_shot(),)
    if third_person:
        walker = actor('crosswalk', lambda m: (m['start_xy'][1] < 0, abs(m['start_xy'][0] + 37.5)))
        crossing_start = window(missions[walker]['depart_at_s'], .25, 8.5)
        shots += (follow('15-crossing-follow', walker, crossing_start, 8.5),
                  follow('17-football-follow', football, football_start, 8.))
    if take.report.get('layout') == 'neighborhood':
        attendant = next(i for i, m in enumerate(missions) if m.get('harbor_signal'))
        signal_start = window(missions[attendant]['harbor_signal']['start_s'], .45, 5.5)
        sx, sy = take.smoothed_xy(signal_start, attendant)
        start, length = gait_window(quay_row['running']['window_s'], 8.)
        shots += (Shot('18-harbor-signal', 'sunset', signal_start, 5.5, 2.8,
                       (sx+2.75, sy-2.55, 1.68), (-.32, -.12, .10),
                       (sx, sy, .99), (.10, .05, .04), 27., 8., attendant),
                  follow('19-courier-follow', quay, start, length))
    return shots
