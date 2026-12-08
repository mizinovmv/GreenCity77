import numpy as np

from green_locomotion.courier_reward import CourierReward


def step(reward, forces, *, speed=2., target_speed=2., valid=True, residual=0.,
         sole_speed=0., angular=0., pelvis_velocity=None):
    count = len(forces)
    linear_xy = np.column_stack((np.broadcast_to(speed, (count,)), np.zeros(count)))
    if pelvis_velocity is None:
        pelvis_velocity = np.column_stack((linear_xy, np.zeros(count)))
    return reward.step(
        target_speed=np.broadcast_to(target_speed, (count,)), velocity_xy=linear_xy, pelvis_velocity_w=pelvis_velocity,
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


def test_peak_cost_is_unchanged_when_a_strike_crosses_control_boundaries():
    reward = CourierReward(np, 3, physics_dt=.002, control_dt=.02)
    forces = np.zeros((3, 100, 2))
    onsets = [40, 47, 50]
    for row, onset in enumerate(onsets):
        forces[row, onset:onset + 42, 0] = 500.
        forces[row, onset + 2, 0] = 4800.
        forces[row, onset + 13, 0] = 7900.
        forces[row, onset + 20, 0] = 14000.  # First sample outside the 40 ms window.

    costs = []
    events = []
    for start in range(0, forces.shape[1], 10):
        terms, metrics = step(reward, forces[:, start:start + 10], speed=[2., 2., 0.], target_speed=[2., 2., 0.])
        costs.append(terms['impact_peak'])
        events.append(metrics['left_landing_peak_n'])

    # The staggered row pays two increments. The same physical strike while
    # stopping still incurs the same cost.
    assert costs[4][1] < 0. and costs[6][1] < 0.
    np.testing.assert_allclose(np.sum(costs, axis=0), -.3096, atol=1e-6)
    for row, onset in enumerate(onsets):
        expected = np.zeros(len(events))
        expected[(onset + 34) // 10] = 7900.
        np.testing.assert_array_equal(np.asarray(events)[:, row], expected)
    np.testing.assert_array_equal(np.asarray(costs)[8:], 0.)


def test_peak_cost_adds_concurrent_feet_and_keeps_increasing_above_nine_kn():
    reward = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    forces = np.zeros((2, 100, 2))
    forces[:, 41:90, 0] = 350.
    forces[:, 46:95, 1] = 390.
    forces[:, 54, 0] = [9000., 11000.]
    forces[:, 56, 1] = 10000.
    cost = np.zeros(2)
    left_peaks = np.zeros(2)
    right_peaks = np.zeros(2)
    for start in range(0, forces.shape[1], 10):
        terms, metrics = step(reward, forces[:, start:start + 10])
        cost += terms['impact_peak']
        left_peaks += metrics['left_landing_peak_n']
        right_peaks += metrics['right_landing_peak_n']

    # Both peaks occur in one control slice, on opposite feet and at different landing ages.
    np.testing.assert_allclose(cost, [-1.08, -1.368], atol=1e-6)
    np.testing.assert_array_equal(left_peaks, [9000., 11000.])
    np.testing.assert_array_equal(right_peaks, [10000., 10000.])


def test_peak_cost_and_confirmation_cannot_cross_a_reset():
    reward = CourierReward(np, 2, physics_dt=.002, control_dt=.02)
    force = np.zeros((2, 10, 2))
    for _ in range(4):
        step(reward, force)
    force[:, :, 0] = 500.
    force[:, 2, 0] = 9500.
    terms, _ = step(reward, force, valid=[False, True])
    assert terms['impact_peak'][0] == 0.
    assert terms['impact_peak'][1] < 0.

    force[:, 2, 0] = 500.
    for _ in range(3):
        terms, metrics = step(reward, force)
        np.testing.assert_array_equal(terms['impact_peak'], 0.)
    np.testing.assert_array_equal(metrics['left_landing_peak_n'], [0., 9500.])

    reward.reset([1])
    for _ in range(4):
        step(reward, np.zeros_like(force))
    force[:, 3, 0] = 7000.
    terms, metrics = step(reward, force)
    np.testing.assert_allclose(terms['impact_peak'], -.18, atol=1e-6)
    np.testing.assert_array_equal(metrics['left_landing_peak_n'], 0.)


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


def test_confirmed_impact_reports_a_peak_across_a_single_sample_contact_gap():
    strict = CourierReward(np, 1, physics_dt=.002, control_dt=.02)
    city = CourierReward(np, 1, physics_dt=.002, control_dt=.02, confirmed_impact=True)
    contacts = np.zeros((1, 160, 2))
    contacts[:, 54:115, 0] = 800.
    contacts[:, 56, 0] = 7800.
    contacts[:, 77, 0] = 0.

    peaks = []
    for reward in (strict, city):
        values = []
        for start in range(0, contacts.shape[1], 10):
            _, metrics = step(reward, contacts[:, start:start + 10])
            values.extend(metrics['left_landing_peak_n'])
        peaks.append([value for value in values if value > 0.])

    assert peaks == [[], [7800.]]
