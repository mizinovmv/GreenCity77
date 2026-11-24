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
