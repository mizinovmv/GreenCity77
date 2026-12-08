"""Metre-scale assignments for Green in the shared green_city_77_ district."""
from dataclasses import dataclass, field, replace
from itertools import combinations, groupby
from math import atan2, cos, dist, hypot, isfinite, pi, sin
from random import Random

from green_locomotion.phase_gait import RUN_SPEED, SPRING_RUN_SPEED

X_MIN, X_MAX = -64., 3.
Y_MIN, Y_MAX = -13.45, 12.75
ROAD_HALF_WIDTH = 2.55
CROSSINGS = ((-37.5, 2.8), (-13.5, 4.1))  # x, time when the walk signal turns green
FLEET_RANGE = (12, 20)
MIN_START_SPACING_M = .8
CONTACT_N = 5.
CORRIDOR_M = .61
GOAL_M = .57
HOLD_S = .50
COURT_Y = (1.2, -1.2)
COURT_START_X, BALL_X, GOAL_X = -62.7, -60.7, -59.94
BALL_RADIUS, GOAL_HALF_WIDTH, GOAL_HEIGHT = .12, 1.13, 2.05


@dataclass(frozen=True)
class Route:
    name: str
    duty: str
    start: tuple[float, float]
    heading: float
    checkpoints: tuple[float, ...]  # signed distance along the route from start
    opens_at: float = 2.0

    def point(self, distance):
        return (self.start[0] + cos(self.heading) * distance,
                self.start[1] + sin(self.heading) * distance)

    def coordinates(self, xy):
        x, y = xy[0] - self.start[0], xy[1] - self.start[1]
        c, s = cos(self.heading), sin(self.heading)
        return x*c + y*s, y*c - x*s


QUAY_RUN = Route('run_quay', 'quay_run', (-59., 9.35), 0., (22.2,))


def district_routes():
    for index, (center, opens_at) in enumerate(CROSSINGS):
        for lane, offset in enumerate((-2.1, -.7, .7, 2.1)):
            side = (-1)**(lane + index)
            yield Route(f'cross_{index}_{lane}', 'crosswalk', (center+offset, side*3.35),
                        -side*pi/2, (7.15,), opens_at)
    for index, (left, right) in enumerate(((-52.7, -42.5), (-34.2, -23.7), (-20.5, -10.0))):
        for lane, y in enumerate((6.3, 8.15)):
            direction = (index + lane) % 2
            yield Route(f'quay_{index}_{lane}', 'quay_patrol', ((left, right)[direction], y),
                        direction*pi, (2.85, 7.0))
    for index, (left, right) in enumerate(((-52.5, -42.2), (-34.1, -23.9), (-9.6, .9))):
        for lane, y in enumerate((-6.35, -8.15)):
            direction = (index + lane) % 2
            yield Route(f'market_{index}_{lane}', 'market_checkin', ((left, right)[direction], y),
                        direction*pi, (6.15,))
    for lane, y in enumerate(COURT_Y):
        yield Route(f'football_{lane}', 'football', (COURT_START_X, y), 0., (4.2,), (4.34, 3.34)[lane])


@dataclass(frozen=True)
class Assignment:
    route: Route
    depart_at: float
    speed: float
    start_offset: float
    running: bool = False

    @property
    def start_xy(self):
        return self.route.point(self.start_offset)


def assign(seed, count=None, *, phase_gait=False, runners=0, spring_run=False):
    if not 0 <= runners <= 3 or (runners and not phase_gait):
        raise ValueError('Choose up to three runners with phase gait enabled')
    rng = Random(seed)
    low, high = FLEET_RANGE
    if count is not None and not low <= count <= high:
        raise ValueError(f'Robot count must be between {low} and {high}')
    size = rng.randint(low, high) if count is None else count
    selected, spare = [], []
    for duty, group in groupby(district_routes(), key=lambda route: route.duty):
        routes = list(group)
        rng.shuffle(routes)
        minimum = 1 if duty == 'football' else 3
        selected.extend(routes[:minimum])
        spare.extend(routes[minimum:])
    selected.extend(rng.sample(spare, size - len(selected)))
    rng.shuffle(selected)
    assignments = []
    for route in selected:
        if route.duty == 'football':
            assignments.append(Assignment(route, route.opens_at, .49, 0.))
        else:
            assignments.append(Assignment(route, route.opens_at + rng.uniform(.1, 1.0),
                                          rng.uniform(.43, .56), rng.uniform(-.27, .05)))
    if phase_gait:
        # Use continuous lanes with room to build speed and brake for the supported stop.
        crossing = [i for i, a in enumerate(assignments) if a.route.duty == 'crosswalk']
        market = [i for i, a in enumerate(assignments) if a.route.duty == 'market_checkin']
        selector = Random(seed ^ 0x77)
        running_ids = set(selector.sample(crossing, min(runners, 1)))
        running_ids.update(selector.sample(market, max(0, runners - 1)))
        run_speed = SPRING_RUN_SPEED if spring_run else RUN_SPEED
        assignments = [replace(a, speed=run_speed if i in running_ids else .72 + (a.speed - .43),
                               running=i in running_ids)
                       if a.route.duty != 'football' else a for i, a in enumerate(assignments)]
        if spring_run:
            for i in running_ids.intersection(crossing):
                assignments[i] = replace(assignments[i], route=QUAY_RUN)
    if any(dist(a.start_xy, b.start_xy) < MIN_START_SPACING_M for a, b in combinations(assignments, 2)):
        raise ValueError(f'green_city_77_ starts must be at least {MIN_START_SPACING_M} m apart')
    return assignments


def assign_waterfront(seed, count=None):
    """Stage a walk and a distance run in the three clear lanes along the quay."""
    rng = Random(seed)
    low, high = FLEET_RANGE
    size = rng.randint(low, high) if count is None else count
    if not low <= size <= high:
        raise ValueError(f'Robot count must be between {low} and {high}')
    entries = []
    for index in range(size):
        rank, lane = divmod(index, 3)
        x = -32. - 4.6 * rank + rng.uniform(-.18, .18)
        y = (5.95, 7.65, 9.35)[lane]
        route = Route(f'waterfront_{rank}_{lane}', 'waterfront_run', (x, y), 0., (6., 33.))
        entries.append(Assignment(route, 2. + .07 * rank + rng.uniform(0., .22),
                                  SPRING_RUN_SPEED, 0., running=True))
    return entries


@dataclass
class Duty:
    assignment: Assignment
    reached: list[float] = field(default_factory=list)
    failure: str | None = None
    previous: tuple[float, float] = field(init=False)
    held_s: float = 0.
    support_controls: int = 0
    valid_support_controls: int = 0
    controls: int = 0
    progress_m: float = 0.

    def __post_init__(self):
        self.previous = self.assignment.start_xy

    @property
    def complete(self):
        return len(self.reached) == len(self.assignment.route.checkpoints)

    def ready_to_run(self, t):
        route = self.assignment.route
        return (not self.failure and bool(self.reached) and t >= self.reached[0] + 1.
                and dist(self.previous, route.point(route.checkpoints[0])) <= GOAL_M)

    def command(self, t, xy, yaw, *, smooth_crossing=False):
        task = self.assignment
        if self.failure or self.complete or t < task.depart_at:
            return 0., 0.
        progress, lateral = task.route.coordinates(xy)
        remaining = task.route.checkpoints[len(self.reached)] - progress
        if hypot(remaining, lateral) <= GOAL_M:
            return 0., 0.
        desired_yaw = task.route.heading - atan2(lateral, 1.5)
        error = (desired_yaw - yaw + pi) % (2*pi) - pi
        approach = remaining * .63
        warmup = task.route.duty == 'waterfront_run' and not self.reached
        if task.running and not warmup and remaining > GOAL_M:
            # Brake before the checkpoint, with a slow final approach and stand.
            approach = max(approach, (2. * 1.15 * max(remaining - .85, 0.)) ** .5)
        speed = max(.28, min(.77 if warmup else task.speed, approach)) * max(.28, cos(error))
        if smooth_crossing and task.route.duty == 'crosswalk':
            # The first drive request starts just above the stride threshold.
            # Ease toward travel speed during the initial weight transfer.
            ramp = min(1., (t - task.depart_at) / .55)
            ramp = ramp * ramp * (3. - 2. * ramp)
            speed = min(speed, .26 + (task.speed - .26) * ramp)
        return speed, max(-.45, min(.45, 1.8*error))

    def lateral_command(self, t, xy, velocity, yaw):
        """Counter cross-track drift during approach and supported stops."""
        task = self.assignment
        if self.failure or t < task.depart_at:
            return 0.
        _, lateral = task.route.coordinates(xy)
        heading = task.route.heading
        lateral_speed = velocity[1] * cos(heading) - velocity[0] * sin(heading)
        # Ignore ordinary side-to-side sway around the lane center.
        error = lateral - max(-.08, min(.08, lateral))
        if task.route.duty == 'waterfront_run':
            # Counter the lateral impulse of the first loaded running step.
            correction = -1.7 * error - .72 * lateral_speed
            return max(-.42, min(.42, correction)) * cos(yaw - heading)
        correction = -1.15 * error - .38 * lateral_speed
        return max(-.22, min(.22, correction)) * cos(yaw - heading)

    def observe(self, t, dt, xy, gravity_z, height, feet_n, speed, *, hold_support=None):
        if self.failure:
            return
        route = self.assignment.route
        if not all(map(isfinite, (*xy, gravity_z, height, *feet_n, speed))):
            self.failure = 'nonfinite_state'
            return
        if gravity_z > -.6 or height < .55:
            self.failure = 'fall'
            return
        if hypot(xy[0]-self.previous[0], xy[1]-self.previous[1]) > 3.0*dt:
            self.failure = 'discontinuous_motion'
            return
        self.previous = tuple(xy)
        progress, lateral = route.coordinates(xy)
        self.progress_m = max(self.progress_m, float(progress))
        if abs(lateral) > CORRIDOR_M:
            self.failure = 'left_route'
            return
        supported = bool(max(feet_n) > CONTACT_N)
        if hold_support is None:
            hold_support = supported
        self.controls += 1
        self.support_controls += supported
        self.valid_support_controls += (supported or (self.assignment.running and speed >= 1.10))
        if route.duty == 'crosswalk' and t < route.opens_at and progress >= 3.35 - ROAD_HALF_WIDTH:
            self.failure = 'entered_on_red'
            return
        if self.complete:
            if route.duty == 'waterfront_run':
                still = hypot(route.checkpoints[-1] - progress, lateral) <= GOAL_M and hold_support and speed <= .18
                self.held_s = self.held_s + dt if still else 0.
            return
        if t < self.assignment.depart_at:
            return
        remaining = route.checkpoints[len(self.reached)] - progress
        if remaining < -GOAL_M:
            self.failure = 'missed_checkpoint'
            return
        self.held_s = self.held_s + dt if hypot(remaining, lateral) <= GOAL_M and hold_support and speed <= .18 else 0.
        if self.held_s + 1e-9 >= HOLD_S:
            self.reached.append(round(t, 3))
            if not (route.duty == 'waterfront_run' and self.complete):
                self.held_s = 0.

    def report(self):
        fraction = self.support_controls / max(1, self.controls)
        reason = self.failure
        if reason is None:
            if not self.complete:
                reason = 'timeout'
            elif self.assignment.route.duty == 'waterfront_run' and self.held_s + 1e-9 < 1.:
                reason = 'finish_unsettled'
            else:
                reason = 'success' if self.valid_support_controls >= .95 * self.controls else 'insufficient_support'
        return dict(route=self.assignment.route.name, duty=self.assignment.route.duty,
                    success=reason == 'success', reason=reason, reached_at_s=self.reached,
                    progress_m=round(self.progress_m, 3), support_fraction=round(fraction, 4),
                    requested_gait='run' if self.assignment.running else 'walk')
