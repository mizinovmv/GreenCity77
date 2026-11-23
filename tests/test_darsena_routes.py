from collections import Counter
from dataclasses import replace
from itertools import combinations
from math import cos, dist, sin

import pytest

from green_city import darsena_routes
from green_city.darsena_routes import (
    CORRIDOR_M, Duty, GOAL_M, X_MAX, X_MIN, Y_MAX, Y_MIN, assign, district_routes,
)


def test_seed_selects_fleet_size_when_count_is_omitted():
    assert assign(17) == assign(17)
    assert len(assign(17)) == 20
    assert len(assign(43)) == 12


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
    monkeypatch.setattr(darsena_routes, 'district_routes', lambda: iter(crowded_routes))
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
