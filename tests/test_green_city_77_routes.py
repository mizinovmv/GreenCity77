from collections import Counter
from dataclasses import replace
from itertools import combinations
from math import cos, dist, pi, sin

import pytest

from green_city import green_city_77_routes
from green_city.green_city_77_routes import (
    CORRIDOR_M, Duty, GOAL_M, X_MAX, X_MIN, Y_MAX, Y_MIN, assign, assign_waterfront, district_routes,
)


def test_seed_selects_fleet_size_when_count_is_omitted():
    assert assign(17) == assign(17)
    assert len(assign(17)) == 20
    assert len(assign(43)) == 12


def test_waterfront_runners_walk_first_and_brake_at_each_assigned_station():
    fleet = assign_waterfront(17, 20)
    assert fleet == assign_waterfront(17, 20)
    assert min(dist(a.start_xy, b.start_xy) for a, b in combinations(fleet, 2)) > 1.5
    for assignment in fleet:
        duty = Duty(assignment)
        route = assignment.route
        assert X_MIN < route.start[0] < route.point(route.checkpoints[-1])[0] < X_MAX
        assert 0. < duty.command(3., route.start, 0.)[0] < 1.
        for step in range(round(route.checkpoints[0] / .02) + 1):
            progress = step * .02
            sample(duty, 3. + progress * 2, progress, speed=.5)
        assert duty.command(16., route.point(route.checkpoints[0]), 0.) == (0., 0.)
        for step in range(25):
            sample(duty, 16. + step * .02, route.checkpoints[0])
        assert len(duty.reached) == 1 and not duty.complete
        assert duty.command(18., route.point(route.checkpoints[0]), 0.)[0] > 2.
        assert not duty.ready_to_run(duty.reached[0] + .5)
        assert duty.ready_to_run(duty.reached[0] + 1.)
        assert duty.command(35., route.point(route.checkpoints[-1]), 0.) == (0., 0.)


def test_finish_hold_is_lost_if_the_runner_moves_or_loses_support():
    duty = Duty(assign_waterfront(43, 12)[0])
    t = duty.assignment.depart_at
    for gate in duty.assignment.route.checkpoints:
        progress = duty.assignment.route.coordinates(duty.previous)[0]
        while progress < gate:
            progress = min(progress + .02, gate)
            t += .02
            sample(duty, t, progress, speed=1.)
        for _ in range(50):
            t += .02
            sample(duty, t, gate)
    assert duty.report()['success']
    duty.observe(t + .02, .02, duty.previous, -1., .9, (400., 0.), 0., hold_support=False)
    assert duty.report()['reason'] == 'finish_unsettled'
    for speed, force in ((.3, 400.), (0., 0.)):
        sample(duty, t + .02, gate, speed=speed, foot=force)
        assert duty.report()['reason'] == 'finish_unsettled'
        t += .02
        for _ in range(50):
            t += .02
            sample(duty, t, gate)
        assert duty.report()['success']


@pytest.mark.parametrize('count', range(12, 21))
def test_requested_fleet_has_distinct_spaced_starts_and_all_duties(count):
    for seed in (*range(30), 43, 91):
        fleet = assign(seed, count)
        assert fleet == assign(seed, count)
        assert len(fleet) == count
        assert len({a.route.name for a in fleet}) == count
        duties = Counter(a.route.duty for a in fleet)
        assert duties.keys() == {'crosswalk', 'quay_patrol', 'market_checkin', 'football'}
        assert all(count >= (1 if duty == 'football' else 3) for duty, count in duties.items())
        assert duties['football'] <= 2
        for a in fleet:
            assert a.depart_at >= a.route.opens_at
            x, y = a.start_xy
            assert X_MIN < x < X_MAX and Y_MIN < y < Y_MAX
            progress, lateral = a.route.coordinates(a.start_xy)
            assert -.30 <= progress <= .05 + 1e-9
            assert lateral == pytest.approx(0.)
        assert all(dist(a.start_xy, b.start_xy) >= .8 for a, b in combinations(fleet, 2))


@pytest.mark.parametrize('count', [11, 21])
def test_count_outside_supported_range_is_rejected(count):
    with pytest.raises(ValueError):
        assign(17, count)


def test_assignment_rejects_overlapping_starts(monkeypatch):
    crowded_routes = [replace(route, start=(0., 0.)) for route in district_routes()]
    monkeypatch.setattr(green_city_77_routes, 'district_routes', lambda: iter(crowded_routes))
    with pytest.raises(ValueError, match='starts must be at least 0.8 m apart'):
        assign(17, 20)


def test_routes_have_separate_lanes_inside_district():
    bounds = []
    for route in district_routes():
        start, end = route.point(-.30), route.point(route.checkpoints[-1] + GOAL_M)
        x0, x1 = sorted((start[0], end[0]))
        y0, y1 = sorted((start[1], end[1]))
        box = (x0-CORRIDOR_M, y0-CORRIDOR_M, x1+CORRIDOR_M, y1+CORRIDOR_M)
        assert X_MIN < box[0] < box[2] < X_MAX
        assert Y_MIN < box[1] < box[3] < Y_MAX
        bounds.append(box)
    for a, b in combinations(bounds, 2):
        assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]


def sample(duty, t, d, *, foot=150., height=.9, speed=0., lateral=0.):
    route = duty.assignment.route
    x, y = route.point(d)
    xy = (x - lateral*sin(route.heading), y + lateral*cos(route.heading))
    duty.observe(t, .02, xy, -1., height, (foot, 0.), speed)


def test_patrol_requires_ordered_supported_stops_and_keeps_other_duties_independent():
    assignments = [a for a in assign(17) if a.route.duty == 'quay_patrol']
    patrol, neighbor = map(Duty, assignments[:2])
    a = patrol.assignment
    d, t = a.start_offset, a.depart_at
    for gate in a.route.checkpoints:
        while d < gate:
            d += .01
            t += .02
            sample(patrol, t, d, speed=.50)
        for _ in range(24):
            t += .02
            sample(patrol, t, d)
        assert not patrol.complete
        t += .02
        sample(patrol, t, d)
    assert len(patrol.reached) == 2
    assert patrol.report()['success']
    assert neighbor.report()['reason'] == 'timeout'
    assert not Duty(a).reached


def test_crossing_on_red_or_discontinuous_motion_cannot_pass():
    duty = Duty(next(a for a in assign(43) if a.route.duty == 'crosswalk'))
    a = duty.assignment
    assert duty.command(a.route.opens_at-.01, duty.previous, a.route.heading) == (0., 0.)
    for i in range(51):
        sample(duty, 1.+i*.02, a.start_offset + .025*i)
    assert duty.report()['reason'] == 'entered_on_red'
    other = Duty(a)
    sample(other, a.depart_at, a.route.checkpoints[0])
    assert other.report()['reason'] == 'discontinuous_motion'


def test_showcase_crossing_eases_into_the_first_stride():
    crossing = next(a for a in assign(17) if a.route.duty == 'crosswalk')
    crossing = replace(crossing, speed=.78, depart_at=3.)
    duty = Duty(crossing)
    start, heading = crossing.start_xy, crossing.route.heading

    assert duty.command(2.99, start, heading, smooth_crossing=True) == (0., 0.)
    assert duty.command(3., start, heading, smooth_crossing=True)[0] == pytest.approx(.26)
    assert duty.command(3.275, start, heading, smooth_crossing=True)[0] == pytest.approx(.52)
    assert duty.command(3.55, start, heading, smooth_crossing=True)[0] == pytest.approx(.78)
    assert duty.command(3., start, heading)[0] == pytest.approx(.78)
    assert duty.command(3.25, crossing.route.point(7.15), heading, smooth_crossing=True) == (0., 0.)

    market = Duty(next(a for a in assign(17) if a.route.duty == 'market_checkin'))
    route = market.assignment.route
    t = market.assignment.depart_at
    assert market.command(t, market.assignment.start_xy, route.heading, smooth_crossing=True) == market.command(
        t, market.assignment.start_xy, route.heading)


def test_lateral_feedback_respects_departure_and_counters_drift_in_either_direction():
    for a in (item for item in assign(17) if item.route.duty == 'quay_patrol'):
        duty = Duty(a)
        heading = a.route.heading
        left = (-sin(heading), cos(heading))
        xy = tuple(p + .25 * n for p, n in zip(a.start_xy, left))
        assert duty.lateral_command(a.depart_at - .01, xy, left, heading) == 0.
        assert duty.lateral_command(a.depart_at, xy, left, heading) == pytest.approx(-.22)
        assert duty.lateral_command(a.depart_at, xy, left, heading + pi) == pytest.approx(.22)
        assert duty.lateral_command(a.depart_at, a.start_xy, (0., 0.), heading) == 0.


def test_goal_without_contacts_and_fall_are_rejected():
    duty = Duty(next(a for a in assign(17) if a.route.duty == 'market_checkin'))
    a = duty.assignment
    t = a.depart_at
    d = a.start_offset
    while d < a.route.checkpoints[0]:
        t, d = t+.02, d+.01
        sample(duty, t, d, speed=.50)
    for _ in range(40):
        t += .02
        sample(duty, t, d, foot=0.)
    assert duty.report()['reason'] == 'timeout'
    sample(duty, t+.02, d, height=.40)
    assert duty.report()['reason'] == 'fall'


def test_route_departure_and_driving_past_a_checkpoint_are_rejected():
    a = next(a for a in assign(17) if a.route.duty == 'market_checkin')
    outside = Duty(a)
    for step in range(20):
        sample(outside, .02*(step+1), a.start_offset, lateral=.04*step)
    assert outside.report()['reason'] == 'left_route'

    overshot = Duty(a)
    t, d = a.depart_at, a.start_offset
    while d <= a.route.checkpoints[0] + GOAL_M:
        t, d = t+.02, d+.01
        sample(overshot, t, d, speed=.50)
    assert overshot.report()['reason'] == 'missed_checkpoint'


def test_completed_checkpoint_still_requires_support_across_the_episode():
    a = next(a for a in assign(17) if a.route.duty == 'market_checkin')
    duty = Duty(a)
    t, d = a.depart_at, a.start_offset
    while d < a.route.checkpoints[0]:
        t, d = t+.02, d+.01
        sample(duty, t, d, foot=0., speed=.50)
    for _ in range(25):
        t += .02
        sample(duty, t, d)
    assert duty.complete
    assert duty.report()['reason'] == 'insufficient_support'
    sample(duty, t+.02, d, height=.40)
    assert duty.report()['reason'] == 'fall'


@pytest.mark.parametrize('seed,count', [(17, 20), (43, 12)])
def test_mixed_fleet_preserves_spawn_task_identity_and_selects_continuous_running_lanes(seed, count):
    base = assign(seed, count)
    mixed = assign(seed, count, phase_gait=True, runners=2)
    assert len([a for a in mixed if a.running]) == 2
    for original, candidate in zip(base, mixed):
        assert candidate.start_xy == original.start_xy and candidate.route == original.route
        if candidate.running:
            assert candidate.route.duty in ('crosswalk', 'market_checkin')
            duty = Duty(candidate)
            assert duty.command(candidate.depart_at, candidate.start_xy, candidate.route.heading)[0] >= 1.5
            assert duty.command(candidate.depart_at, candidate.route.point(candidate.route.checkpoints[-1] - .72), candidate.route.heading)[0] < 1.
        elif candidate.route.duty == 'football':
            assert candidate == original


@pytest.mark.parametrize('seed,count', [(17, 20), (43, 12)])
def test_spring_run_uses_a_clear_waterfront_lane_and_keeps_other_tasks(seed, count):
    normal = assign(seed, count, phase_gait=True, runners=1)
    sprung = assign(seed, count, phase_gait=True, runners=1, spring_run=True)
    for original, candidate in zip(normal, sprung):
        if not original.running:
            assert candidate == original
            continue
        assert candidate.running and candidate.route.duty == 'quay_run'
        assert candidate.start_xy[1] > 9.
        assert candidate.depart_at == original.depart_at
        assert candidate.speed > original.speed
        assert candidate.route.checkpoints[0] > original.route.checkpoints[0]
        assert Duty(candidate).command(candidate.depart_at - .01, candidate.start_xy, candidate.route.heading) == (0., 0.)
