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
