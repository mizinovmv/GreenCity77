from collections import Counter
from itertools import combinations

import pytest

from green_city.darsena_routes import (
    CORRIDOR_M, Duty, GOAL_M, X_MAX, X_MIN, Y_MAX, Y_MIN, assign, district_routes,
)


def test_seed_selects_distinct_roster_and_all_duties():
    assert assign(17) == assign(17)
    assert len(assign(17)) == 20
    assert len(assign(43)) == 12
    for seed in range(30):
        fleet = assign(seed)
        assert 12 <= len(fleet) <= 20
        assert len({a.route.name for a in fleet}) == len(fleet)
        duties = Counter(a.route.duty for a in fleet)
        assert duties.keys() == {'crosswalk', 'quay_patrol', 'market_checkin', 'football'}
        assert all(count >= (1 if duty == 'football' else 3) for duty, count in duties.items())
        assert all(a.depart_at >= a.route.opens_at for a in fleet)
    with pytest.raises(ValueError):
        assign(17, 21)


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


def sample(duty, t, d, *, foot=150., height=.9, speed=0.):
    duty.observe(t, .02, duty.assignment.route.point(d), -1., height, (foot, 0.), speed)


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
