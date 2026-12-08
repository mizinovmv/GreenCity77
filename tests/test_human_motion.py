import numpy as np

from green_locomotion.human_motion import anatomy, features, MODES


def test_anatomy_is_independent_of_city_heading_translation_and_uniform_scale():
    rng = np.random.default_rng(7)
    p = rng.normal(size=(16, 6, 2, 3))
    q, feet, lengths = anatomy(p)
    a = 0.91
    rotation = np.array([[np.cos(a), -np.sin(a), 0.0], [np.sin(a), np.cos(a), 0.0], [0.0, 0.0, 1.0]])
    turned, moved, longer = anatomy(2 * (p @ rotation.T) + [17.0, -12.0, 0.3])
    np.testing.assert_allclose(turned, q, atol=1e-7)
    np.testing.assert_allclose(moved, feet, atol=1e-7)
    np.testing.assert_allclose(longer, 2 * lengths)


def test_batched_modes_and_event_phase_are_independent_per_robot():
    modes = np.arange(len(MODES))
    clocks = np.linspace(0, 1, len(modes))
    stride = np.zeros((len(modes), 2))
    x = features(stride, stride, np.ones(len(modes)), clocks, modes)
    np.testing.assert_array_equal(x[:, -len(modes) :], np.eye(len(modes)))
    for i in modes:
        single = features(stride[i : i + 1], stride[i : i + 1], [1.0], clocks[i : i + 1], [i])
        np.testing.assert_allclose(single[0], x[i])


def test_gait_gain_calibration_only_applies_during_walk_and_run():
    from green_locomotion.human_motion import reference_gains

    active_modes = np.array([0, 1, 2, 3, 4, 5, 0])
    np.testing.assert_allclose(reference_gains(active_modes, .75), np.full((7, 1), .75))
    np.testing.assert_allclose(
        reference_gains(active_modes, .75, (.85, 1.1))[:, 0],
        [.85, 1.1, .75, .75, .75, .75, .85],
    )


def test_phase_comparison_handles_heading_wrap_and_reports_velocity_separately():
    import pytest

    pytest.importorskip('scipy')
    from green_locomotion.evaluate_human_motion import compare, signature

    t = 2 * np.pi * np.arange(150) / 50
    stride = np.column_stack((np.sin(t), np.cos(t)))
    slow = np.tile((0.4 * np.sin(t))[:, None], (1, 12))
    rotated = slow + 2 * np.pi
    np.testing.assert_allclose(
        compare(signature(slow, stride, 'walk'), signature(rotated, stride, 'walk')), 0.0, atol=1.0e-9
    )
    fast = np.tile((0.4 * np.sin(2 * t))[:, None], (1, 12))
    errors = compare(signature(slow, stride, 'walk'), signature(fast, stride, 'walk'))
    assert errors[0] > 0 and errors[1] > 0 and errors[2] > 0


def test_recording_rejects_a_policy_that_only_controls_the_footballers_walk():
    import pytest
    from green_city.green_city_77_recording import verify_human_control

    report = dict(
        missions=[dict(route='football_1', requested_gait='walk', ball={})],
        conversation={'turns': []},
        human_motion_mode_steps=[[6, 0, 2, 0, 0, 2]],
    )
    verify_human_control(report, 10)
    report['human_motion_mode_steps'] = [[8, 0, 0, 0, 0, 2]]
    with pytest.raises(ValueError, match='football_1'):
        verify_human_control(report, 10)
    report['human_motion_mode_steps'] = [[6, 0, 2, 0, 0, 1]]
    with pytest.raises(ValueError, match='every control step'):
        verify_human_control(report, 10)


def test_standing_reference_can_be_disabled_for_one_robot_without_changing_idle_modes(tmp_path):
    from types import SimpleNamespace

    from green_locomotion.human_motion import HumanMotionPolicy, LANDMARKS, SIDES

    class Positions(np.ndarray):
        def cpu(self):
            return self

        def numpy(self):
            return np.asarray(self)

    positions = np.zeros((2, len(LANDMARKS), len(SIDES), 3))
    positions[..., 1] = [0.15, -0.15]
    positions[..., 2] = np.array([.9, .5, .1, 1.3, 1.1, .9])[:, None]
    robot = SimpleNamespace(
        num_instances=2,
        body_names=[f'{side}_{part}' for part in LANDMARKS for side in SIDES],
        data=SimpleNamespace(body_link_pos_w=SimpleNamespace(torch=positions.reshape(2, -1, 3).view(Positions))),
    )
    checkpoint = tmp_path / 'references.npz'
    np.savez(checkpoint, version=1, clips=np.zeros((len(MODES), 2, 24)),
             standing_sequence=np.zeros((2, 24)), standing_support=np.full((2, 1), .025), rest_period_s=4.)
    policy = HumanMotionPolicy(checkpoint, robot, .02, standing_reference_gain=[0., 1.])
    policy.counts[:, 0] = 1
    policy.idle_age[:] = 6.
    command = dict(lin_vel_x=np.zeros(2), ang_vel_z=np.zeros(2), root_height=np.full(2, .9))
    orders = [SimpleNamespace(route=SimpleNamespace(name=name), depart_at=2.) for name in ('courier', 'walker')]
    policy.apply(command, robot, orders, np.array([True, False]), None, None, {}, 20., .75)

    np.testing.assert_allclose(command['root_height'], [.9, .925])
    np.testing.assert_array_equal(policy.standing_feedback[:, 0], [0., 1.])
    np.testing.assert_array_equal(policy.motor_feedback[:, 24:30], np.eye(len(MODES))[[5, 5]])

    positions[0, :, :, 0] += 2.
    policy.reset(robot, [0])
    policy.apply(command, robot, orders, np.array([True, False]), None, None, {}, np.array([.5, 5.]), .75)
    np.testing.assert_array_equal(policy.speed, [0., 0.])
    np.testing.assert_array_equal(policy.event_feedback[:, 0], [.625, .75])
    np.testing.assert_array_equal(policy.counts[:, 0], [0, 1])
    assert policy.idle_age[0] == 0. < policy.idle_age[1]
