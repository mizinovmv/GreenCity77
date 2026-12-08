import numpy as np

from green_locomotion.courier_reward import CourierReward


def step(reward, forces, *, speed=2., valid=True, residual=0., sole_speed=0., angular=0., pelvis_velocity=None):
    count = len(forces)
    linear_xy = np.column_stack((np.broadcast_to(speed, (count,)), np.zeros(count)))
    if pelvis_velocity is None:
        pelvis_velocity = np.column_stack((linear_xy, np.zeros(count)))
    return reward.step(
        target_speed=np.full(count, 2.), velocity_xy=linear_xy, pelvis_velocity_w=pelvis_velocity,
        gravity_xy=np.zeros((count, 2)), angular_xy=np.full((count, 2), angular),
        sole_velocity_xy=np.full((count, 2, 2), sole_speed), normal_force_history=forces,
        residual=np.full((count, 3), residual), valid=np.broadcast_to(valid, (count,)),
    )


def test_speed_tracking_prefers_city_pace_over_avoiding_motion():
    reward = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    force = np.zeros((2, 10, 2))
    force[:, :, 0] = np.array([2400., 350.])[:, None]
    terms, _ = step(reward, force, speed=[1.98, .65], sole_speed=1.1)
    total = sum(terms.values())
    assert total[0] > total[1]


def test_40_ms_impact_window_crosses_control_boundaries_and_ignores_short_reloads():
    reward = CourierReward(np, 1, physics_dt=.002, control_dt=.02)
    for _ in range(4):
        step(reward, np.zeros((1, 10, 2)))
    onset = np.zeros((1, 10, 2))
    onset[0, -2:, 0] = [500., 1000.]
    contacts = np.zeros((1, 10, 2))
    contacts[0, :, 0] = 1200.
    measurements = [step(reward, force)[1] for force in (onset, contacts, contacts)]
    peaks = [row['early_landing_peak_n'][0] for row in measurements]
    impulse = sum(row['early_landing_impulse_ns'][0] for row in measurements)
    assert peaks == [1000., 1200., 1200.]
    np.testing.assert_allclose(impulse, (500. + 1000. + 18 * 1200.) * .002)

    reload = contacts.copy()
    reload[0, :6, 0] = 0.
    reload[0, 6, 0] = 6200.
    _, metrics = step(reward, reload)
    assert metrics['early_landing_peak_n'][0] == 0.
    assert metrics['touchdown_count'][0] == 0.


def test_alternation_and_directional_timing_require_sustained_landings():
    reward = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    contacts = np.zeros((2, 500, 2))
    contacts[:, 50:100, 0] = 500.
    contacts[:, 109:154, 0] = 500.  # A replant after only 18 ms in the air.
    contacts[0, 220:270, 1] = 500.
    contacts[1, 180:230, 1] = 500.
    contacts[:, 390:435, 0] = 500.
    contacts[:, 465:485, 1] = 500.  # A 40 ms touch cannot confirm a swing landing.
    touchdown_count = np.zeros(2)
    alternating_count = np.zeros(2)
    max_gap_ms = np.zeros(2)
    timing_reward = np.zeros(2)
    for start in range(0, contacts.shape[1], 10):
        terms, metrics = step(reward, contacts[:, start:start + 10])
        touchdown_count += metrics['touchdown_count']
        alternating_count += metrics['alternating_count']
        max_gap_ms = np.maximum(max_gap_ms, metrics['directional_gap_ms'])
        timing_reward += terms['rhythm']
    np.testing.assert_array_equal(touchdown_count, [3., 3.])
    np.testing.assert_array_equal(alternating_count, [2., 2.])
    np.testing.assert_allclose(max_gap_ms, [0., 160.], atol=1e-4)
    assert timing_reward[0] > timing_reward[1]


def test_flight_credit_requires_a_complete_gap_and_forward_progress():
    reward = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    contacts = np.zeros((2, 200, 2))
    contacts[:, 50:105, 0] = 550.
    contacts[:, 130:178, 1] = 550.
    running_credit = np.zeros(2)
    for start in range(0, contacts.shape[1], 10):
        terms, _ = step(reward, contacts[:, start:start + 10], speed=[2., .3])
        running_credit += terms['flight']
    assert running_credit[0] > 0.
    assert running_credit[1] == 0.


def test_reset_clears_only_its_row_and_invalid_frames_add_no_reward_or_history():
    active = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    fresh = CourierReward(np, 1, physics_dt=.002, control_dt=.02)
    force = np.zeros((2, 10, 2))
    for _ in range(4):
        step(active, force, residual=.5, angular=2.)
    force[:, :, 0] = 1400.
    terms, metrics = step(active, force, valid=[False, True], residual=.8, angular=1.)
    assert all(value[0] == 0. for value in (*terms.values(), *metrics.values()))
    assert metrics['early_landing_peak_n'][1] == 1400.
    terms, metrics = step(active, force, residual=.8, angular=1.)
    fresh_terms, fresh_metrics = step(fresh, force[:1], residual=.8, angular=1.)
    for name in terms:
        np.testing.assert_allclose(terms[name][0], fresh_terms[name][0])
    for name in metrics:
        np.testing.assert_allclose(metrics[name][0], fresh_metrics[name][0])
    assert metrics['early_landing_peak_n'][1] == 1400.

    active.reset([0])
    terms, metrics = step(active, force, residual=.8, angular=1.)
    np.testing.assert_allclose(terms['action_rate'][0], fresh_terms['action_rate'][0])
    assert terms['action_rate'][1] == 0.


def test_pelvis_jerk_filters_impulses_and_retains_weighted_vertical_motion():
    reward = CourierReward(np, 3, physics_dt=.002, control_dt=.02)
    forces = np.zeros((3, 10, 2))
    velocities = np.tile([2., 0., 0.], (3, 1))
    for control in range(2):
        velocities[0, 2] = -.20 * control
        terms, _ = step(reward, forces, pelvis_velocity=velocities)
        np.testing.assert_array_equal(terms['pelvis_jerk'], 0.)
    velocities[0, 2] = -.40  # Constant acceleration during free flight.
    velocities[1, 0] += .20
    velocities[2, 2] += .20
    terms, metrics = step(reward, forces, pelvis_velocity=velocities)
    jerk = metrics['pelvis_jerk_m_s3']
    expected = .20 / .02 ** 2 * (1. - np.exp(-.02 / .045))
    np.testing.assert_allclose(jerk, [0., expected, .65 * expected], rtol=1e-5, atol=1e-5)
    assert terms['pelvis_jerk'][1] < terms['pelvis_jerk'][2] < 0.


def test_pelvis_jerk_disregards_the_velocity_discontinuity_at_an_indexed_reset():
    reward = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    forces = np.zeros((2, 10, 2))
    for velocity in ([2., 0., 0.], [2.14, 0., 0.], [2.08, 0., .15]):
        step(reward, forces, pelvis_velocity=np.tile(velocity, (2, 1)))
    reward.reset([0])
    terms, _ = step(reward, forces, pelvis_velocity=np.array([[0., 0., -5.], [2.25, 0., -.20]]))
    assert terms['pelvis_jerk'][0] == 0.
    assert terms['pelvis_jerk'][1] < 0.
    terms, _ = step(reward, forces, pelvis_velocity=np.array([[0., 0., 1.], [2.29, 0., .25]]))
    assert terms['pelvis_jerk'][0] == 0.
    assert terms['pelvis_jerk'][1] < 0.


def test_landing_balance_uses_full_impulses_of_sustained_opposite_feet_at_pace():
    reward = CourierReward(np, 3, physics_dt=.002, control_dt=.02)
    forces = np.zeros((3, 300, 2))
    forces[:, 41:95, 0] = 340.
    forces[:, 41:61, 0] = 1500.
    forces[:, 104:150, 0] = 2200.  # Only 18 ms since the original left support.
    forces[:, 153:172, 1] = 2400.  # A touch too short to confirm.
    forces[:, 221:270, 1] = 520.
    forces[:, 221:241, 1] = np.array([750., 1500., 750.])[:, None]
    impulse_gap = np.zeros(3)
    cost = np.zeros(3)
    nonzero_controls = []
    for start in range(0, forces.shape[1], 10):
        terms, metrics = step(reward, forces[:, start:start + 10], speed=[2., 2., .8])
        impulse_gap += metrics['landing_impulse_gap_ns']
        cost += terms['landing_balance']
        if terms['landing_balance'][0] != 0.:
            nonzero_controls.append(start)
    np.testing.assert_allclose(impulse_gap, [30., 0., 0.], atol=1e-5)
    assert cost[0] < cost[1] == cost[2] == 0.
    assert nonzero_controls == [250]


def test_landing_balance_cannot_compare_across_an_invalid_row():
    reward = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    forces = np.zeros((2, 300, 2))
    forces[:, 50:100, 0] = 1500.
    forces[:, 220:270, 1] = 750.
    cost = np.zeros(2)
    for start in range(0, forces.shape[1], 10):
        terms, _ = step(reward, forces[:, start:start + 10], valid=[start != 120, True])
        cost += terms['landing_balance']
    assert cost[0] == 0.
    assert cost[1] < 0.
