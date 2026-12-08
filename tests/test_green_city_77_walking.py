import numpy as np
import pytest

from green_city.green_city_77_neighborhood import WalkingToeClearance, assign_residents
from green_city.green_city_77_routes import Duty


def test_scuff_clearance_targets_the_selected_route_and_foot():
    assignments = assign_residents(1739)
    clearance = WalkingToeClearance(assignments, .02, scuff_clearance_rad={'cross_0_2': (.11, 0.)})
    original = WalkingToeClearance(assignments, .02)
    pose = np.zeros((len(assignments), 2, 7))
    pose[..., 2] = .153
    pose[..., 4] = np.sin(np.deg2rad(20.))
    pose[..., 6] = np.cos(np.deg2rad(20.))
    air_time = np.full((len(assignments), 2), .15)
    blend = np.ones(len(assignments))

    offset = clearance.advance(pose, air_time, blend)
    np.testing.assert_array_equal(offset[0, 2:], 0.)
    assert offset[0, 0] == pytest.approx(offset[0, 1])
    assert -.11 < offset[0, 0] < -.03
    np.testing.assert_array_equal(offset[1:], original.advance(pose, air_time, blend)[1:])


@pytest.mark.parametrize(('ankle_height', 'toe_pitch_deg', 'air_s', 'walking'), (
    (.153, 40., 0., 1.),
    (.153, 40., .06, 1.),
    (.26, 40., .15, 1.),
    (.153, 15., .15, 1.),
    (.153, 40., .15, 0.),
))
def test_scuff_clearance_waits_for_a_low_downward_toe_in_walking_swing(ankle_height, toe_pitch_deg, air_s, walking):
    assignments = assign_residents(1739)
    clearance = WalkingToeClearance(assignments, .02, scuff_clearance_rad={'quay_2_0': (.11, 0.)})
    pose = np.zeros((len(assignments), 2, 7))
    pose[..., 2] = ankle_height
    pose[..., 4] = np.sin(np.deg2rad(toe_pitch_deg / 2.))
    pose[..., 6] = np.cos(np.deg2rad(toe_pitch_deg / 2.))
    air_time = np.full((len(assignments), 2), air_s)
    blend = np.full(len(assignments), walking)

    np.testing.assert_array_equal(clearance.advance(pose, air_time, blend)[4], 0.)


def test_crosswalk_launch_stays_in_hold_until_departure_and_builds_speed_gradually():
    from green_city.green_city_77_neighborhood import walking_approach_speed

    assignment = assign_residents(1739)[0]
    duty = Duty(assignment)
    departure = assignment.depart_at

    def command_at(t):
        vx, _ = duty.command(t, assignment.start_xy, assignment.route.heading)
        return walking_approach_speed(duty, t, assignment.start_xy, (0., 0.), vx, launch_s=.72)

    assert command_at(assignment.route.opens_at) == 0.
    assert command_at(departure) == pytest.approx(.26)
    assert .26 < command_at(departure + .36) < command_at(departure + .7) < assignment.speed
    assert command_at(departure + 1.) == pytest.approx(assignment.speed)


def test_walking_brake_uses_approach_velocity_and_preserves_the_checkpoint_hold():
    from green_city.green_city_77_neighborhood import walking_approach_speed

    assignment = assign_residents(1739)[1]
    duty = Duty(assignment)
    t = assignment.depart_at + 4.
    route = assignment.route
    near = route.point(route.checkpoints[0] - .92)
    vx, _ = duty.command(t, near, route.heading)

    still = walking_approach_speed(duty, t, near, (0., 0.), vx, brake_preview_s=.22)
    arriving = walking_approach_speed(duty, t, near, (.65, 0.), vx, brake_preview_s=.22)
    backing = walking_approach_speed(duty, t, near, (-.65, 0.), vx, brake_preview_s=.22)
    assert .28 < arriving < still < vx
    assert backing == still
    settled = route.point(route.checkpoints[0] - .54)
    vx, _ = duty.command(t, settled, route.heading)
    assert walking_approach_speed(duty, t, settled, (.28, 0.), vx, brake_preview_s=.22) == 0.


def test_market_arrival_blends_from_lane_tracking_to_the_station_hold():
    from green_city.green_city_77_neighborhood import walking_hold_command

    assignment = assign_residents(2213)[1]
    duty = Duty(assignment)
    arrival = 9.32
    duty.reached.append(arrival)
    route = assignment.route
    goal_x, goal_y = route.point(route.checkpoints[0])
    xy = (goal_x - .22, goal_y - .14)
    velocity = (.12, 0.)
    station = (-.085, -.001, .080)

    def command_at(t, fade=.40):
        return walking_hold_command(duty, t, xy, velocity, route.heading, station, fade_s=fade)

    arrival_command = command_at(arrival)
    assert arrival_command == pytest.approx((0., .069, 0.))
    assert command_at(arrival + .20) == pytest.approx((-.0425, .034, .040))
    assert command_at(arrival + .40) == station
    assert command_at(arrival, fade=0.) == station
