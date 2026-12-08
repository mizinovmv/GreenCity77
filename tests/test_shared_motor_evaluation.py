import numpy as np
import pytest

pytest.importorskip("scipy")
from green_locomotion.evaluate_human_motion import METRICS, human_variation, reference_signatures
from green_locomotion.motion_clips import sample_clip


def test_human_variation_excludes_the_recording_itself():
    unit = np.pi / 180.0
    rows = [(np.full((16, 12), angle * unit), np.zeros((16, 12)), np.zeros(12)) for angle in (0, 10, 20)]
    band = human_variation(rows)
    assert band["recordings"] == 3
    assert band["p90"][METRICS[0]] == pytest.approx(15.0)
    assert human_variation(rows[:1]) is None


def test_gait_wraps_and_gestures_stop_at_end():
    clips = np.broadcast_to(np.arange(4)[None, :, None], (6, 4, 24)).copy()
    stride = np.zeros((3, 2))
    stride[:, 0] = [1.0, 0.0, 0.0]
    value = sample_clip(
        clips, stride, np.zeros_like(stride), np.array([0, 2, 2]), np.array([0.8, -0.1, 1.3])
    )
    assert np.array_equal(value[:, 0], [0.0, 0.0, 3.0])


def test_reference_loader_requires_the_cataloged_soccer_kick(tmp_path):
    np.savez(tmp_path / 'verification-kick-10_04.npz', q=np.zeros((60, 12)), stride=np.zeros((60, 2)))
    with pytest.raises(FileNotFoundError, match="10_05"):
        reference_signatures(tmp_path, "verification")


def test_launch_frame_ignores_missing_markers_and_uses_measured_departure():
    from green_locomotion.soccer_contact import launch_frame

    valid = np.ones((90, 3), dtype=bool)
    points = np.zeros((90, 3, 3))
    points[49:, :, 0] = np.arange(41)[:, None] * 0.035
    valid[25:29] = False
    points[25:29] = 35.0
    assert launch_frame(points, valid, 120.0, 0.40) == (50, 'launch')


def test_launch_frame_distinguishes_occlusion_from_a_visible_launch():
    from green_locomotion.soccer_contact import launch_frame

    points = np.zeros((90, 3, 3))
    valid = np.ones((90, 3), dtype=bool)
    points[46, :, 0] = [0.0039, 0.0052, 0.0033]
    valid[47:] = False
    assert launch_frame(points, valid, 120.0, 0.37) == (46, 'movement_before_occlusion')
    with pytest.raises(ValueError):
        launch_frame(points * 0, valid, 120.0, 0.37)


def test_dialogue_free_take_records_exact_standing_tail_and_reports_incomplete_kick(tmp_path, monkeypatch):
    import json

    from green_locomotion import evaluate_human_motion as scoring

    rows = [dict(route='football_1', success=True, ball=dict(first_contact_s=.2, striking_foot='right'))]
    report = dict(successful=1, missions=rows, conversation=None)
    (tmp_path / 'fleet-result.json').write_text(json.dumps(report))
    np.savez(tmp_path / 'physics-observations.npz', body_poses=np.zeros((1700, 1, 1, 7)),
             body_names=['pelvis_link'], route_names=['football_1'], frame_period_s=.02, first_sample_s=.02)
    reference = scoring.signature(np.zeros((125, 12)), np.zeros((125, 2)), 'rest')
    monkeypatch.setattr(scoring, 'reference_signatures', lambda refs, split: {'rest': [reference], 'kick': [reference]})
    monkeypatch.setattr(scoring, 'joint_ids', lambda names: [0])
    monkeypatch.setattr(scoring, 'anatomy', lambda p: (np.zeros((len(p), 12)), np.zeros((len(p), 2)), None))

    actual = scoring.evaluate(tmp_path, tmp_path)

    assert [(row['mode'], row['samples']) for row in actual['scores']] == [('rest', 125)]
    assert actual['missing_windows'] == [('football_1', 'kick')]
    rows[0]['ball']['first_contact_s'] = 2.
    (tmp_path / 'fleet-result.json').write_text(json.dumps(report))
    mirrored = []
    monkeypatch.setattr(scoring, 'mirror', lambda q, stride: (mirrored.append(len(q)) or q, stride))
    complete = scoring.evaluate(tmp_path, tmp_path)
    assert complete['missing_windows'] == []
    assert [(row['mode'], row.get('striking_foot')) for row in complete['scores']] == [('kick', 'right'), ('rest', None)]
    assert mirrored == [complete['scores'][0]['samples']]


def test_standing_comparison_weights_people_equally_across_window_counts():
    from green_locomotion.evaluate_standing_windows import distances

    def sample(degrees):
        shape = (16, 12)
        return np.full(shape, np.deg2rad(degrees)), np.zeros(shape), np.zeros(12)

    result = distances(sample(0), [[sample(10)], [sample(20)] * 9])
    assert result[0] == pytest.approx(15.)


def test_grouped_teacher_capture_keeps_input_height_and_bounded_actions(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from green_city.run_green_city_77_ import attach_fleet_actor

    torch = pytest.importorskip('torch')
    actors = []
    for i, target in enumerate((12., -3.)):
        linear = torch.nn.Linear(116 + 153, 2)
        with torch.no_grad():
            linear.weight.zero_()
            linear.bias.fill_(target)
        path = tmp_path / f'teacher-{i}.pt'
        torch.jit.trace(linear, torch.zeros((1, 269))).save(str(path))
        actors.append((str(i), path, [i]))
    pos = torch.tensor([[[0., 0., .9]], [[0., 0., 1.2]]])
    robot = SimpleNamespace(body_names=['pelvis_link'], data=SimpleNamespace(body_link_pos_w=SimpleNamespace(torch=pos)))
    env = SimpleNamespace(device='cpu', scene={'robot': robot})
    policy = SimpleNamespace(controller=SimpleNamespace(joint_names=('a', 'b')))
    obs = np.ones((2, 116), dtype=np.float32)
    monkeypatch.setenv('GREEN_MOTOR_DEMONSTRATIONS', '1')
    with torch.inference_mode():
        attach_fleet_actor(policy, env, actors)
        output = policy.controller.inference(obs)
    transition, = policy.demonstrations
    assert transition.shape == (2, 119)
    np.testing.assert_array_equal(transition[:, :116], obs)
    np.testing.assert_allclose(transition[:, 116], [0., .3], atol=1e-6)
    np.testing.assert_array_equal(transition[:, 117:], output)
    np.testing.assert_array_equal(output, [[10., 10.], [-3., -3.]])
