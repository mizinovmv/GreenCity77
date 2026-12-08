import numpy as np

from green_locomotion.courier_reward import CourierReward


def step(reward, forces, *, speed=2., valid=True, residual=0., sole_speed=0., angular=0.):
    count = len(forces)
    linear_xy = np.column_stack((np.broadcast_to(speed, (count,)), np.zeros(count)))
    return reward.step(
        target_speed=np.full(count, 2.), velocity_xy=linear_xy,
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
