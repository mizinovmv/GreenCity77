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


def test_standing_fit_preserves_input_phase_and_bounds_all_actuators():
    import pytest

    pytest.importorskip('scipy')
    from green_locomotion.identify_standing_response import BINS, PERIOD, SCALES, command_curve

    gain = np.zeros((len(BINS), 12, len(SCALES)), dtype=complex)
    gain[:, 8, 3] = 0.8j
    joint = np.zeros((PERIOD, 12))
    t = 2 * np.pi * np.arange(PERIOD) / PERIOD
    joint[:, 8] = np.sin(3 * t)
    motion = command_curve(gain, joint, 1.0)
    assert abs(motion[:, 3]).max() <= SCALES[3] + 1e-9
    np.testing.assert_allclose(np.delete(motion, 3, axis=1), 0, atol=1e-10)
    tracked = np.fft.rfft(motion[:, 3])[3] * gain[0, 8, 3]
    np.testing.assert_allclose(np.angle(tracked / np.fft.rfft(joint[:, 8])[3]), 0, atol=1e-10)


def test_standing_windows_weight_each_human_equally_and_drop_incomplete_tails():
    import pytest

    pytest.importorskip('scipy')
    from green_locomotion.evaluate_standing_windows import distances, recording_windows

    q = np.zeros((279, 12))
    q[250:] = 1.0
    stride = np.zeros((279, 2))
    windows = recording_windows(q, stride, 125)
    other = recording_windows(q[:125] + 0.3, stride[:125], 125)
    assert len(windows) == 2
    np.testing.assert_allclose(
        distances(windows[0], [windows, other]), [np.degrees(0.15), 0, 0], atol=1e-8
    )


def test_running_control_releases_per_resident_only_in_settled_stance():
    import pytest

    torch = pytest.importorskip('torch')
    pytest.importorskip('scipy')
    from green_locomotion.standing_context import StandingContext

    class ReadCommand(torch.nn.Module):
        def forward(self, x, commands, feedback):
            return commands

    commands = torch.tensor([[0.0, 1.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0]])
    observations = torch.zeros(4, 117)
    feedback = torch.zeros(4, 65)
    feedback[:, 52] = torch.tensor([0.0, 1.0, 0.5, 1.0])
    out = StandingContext(ReadCommand(), 1.0)(observations, commands, feedback)
    torch.testing.assert_close(out, torch.tensor([[0.0, 1.0], [1.0, 0.0], [0.0, 0.5], [0.0, 0.0]]))
