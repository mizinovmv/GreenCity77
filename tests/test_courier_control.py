from collections import deque
import json
from types import SimpleNamespace

import numpy as np
import pytest

from green_city.green_city_77_gait import ArmSwing
from green_locomotion.actuator_profile import reset_delay_history
from green_locomotion.courier_residual import CourierResidual, JOINT_CORRECTIONS
from green_locomotion.train_courier import verify_resume_base


def test_reset_rebases_stride_without_changing_other_row():
    swing = ArmSwing(2, .02)
    feet = np.zeros((2, 2, 2))
    yaw = np.zeros(2)
    speed = np.full(2, 2.)
    swing.advance(feet, yaw, speed)
    feet[:, 0, 0] = .20
    swing.advance(feet, yaw, speed)
    previous_velocity = swing.velocity[1]

    swing.reset([0])
    feet[0, 0, 0] = 0.
    offsets = swing.advance(feet, yaw, speed)

    np.testing.assert_array_equal(offsets[0], [0., 0.])
    assert 0. < swing.velocity[1] < previous_velocity
    assert offsets[1, 0] > 0.


def test_reset_only_replaces_one_rows_physically_delayed_targets():
    torch = pytest.importorskip('torch')
    history = torch.arange(12, dtype=torch.float32).reshape(3, 2, 2)
    drive = SimpleNamespace(delay_history=history.clone(), delayed_targets=deque(history.clone()))
    defaults = torch.tensor([[.1, .2], [.3, .4]])

    reset_delay_history(drive, torch.tensor([1]), defaults)

    for delayed in (drive.delay_history, torch.stack(tuple(drive.delayed_targets))):
        torch.testing.assert_close(delayed[:, 0], history[:, 0])
        torch.testing.assert_close(delayed[:, 1], defaults[1].expand(3, 2))


def test_residual_zero_scope_and_reset():
    torch = pytest.importorskip('torch')
    joint_names = tuple(JOINT_CORRECTIONS) + ('right_wrist_roll_joint',)
    sensor = SimpleNamespace(find_bodies=lambda names, preserve_order: ([0, 1], names))
    env = SimpleNamespace(device='cpu', num_envs=3, step_dt=.02,
                          scene=SimpleNamespace(sensors={'contact_forces': sensor}))
    residual = CourierResidual(env, SimpleNamespace(leaders=joint_names), rows=[0, 2])
    targets = np.ones((3, len(joint_names)), np.float32)
    phase_blend, forward = np.ones(3), np.array([2.42, 2.42, 0.])
    residual.apply(targets, torch.zeros((2, residual.num_actions)), phase_blend, forward)
    np.testing.assert_array_equal(targets, 1.)

    applied = residual.apply(targets, torch.full((2, residual.num_actions), 10.), phase_blend, forward)
    assert np.all(targets[0, :-1] > 1.)
    assert np.all(targets[0, :-1] <= 1. + np.array(list(JOINT_CORRECTIONS.values())))
    np.testing.assert_array_equal(targets[1:], 1.)
    np.testing.assert_array_equal(targets[:, -1], 1.)
    torch.testing.assert_close(applied[1], torch.zeros_like(applied[1]))

    before = residual.previous.clone()
    with pytest.raises(ValueError, match='Nonfinite courier'):
        residual.apply(targets, torch.full_like(before, float('nan')), phase_blend, forward)
    torch.testing.assert_close(residual.previous, before)

    residual.reset([0])
    torch.testing.assert_close(residual.previous[0], torch.zeros_like(residual.previous[0]))
    assert residual.previous[1].min() > 0.


def test_resume_honors_checkpoint_lineage_even_in_another_training_directory(tmp_path):
    checkpoint = tmp_path / 'model_25.pt'
    model = {'infos': {'shared_motor_sha256': 'base-a'}}
    (tmp_path / 'training.json').write_text(json.dumps({'shared_motor_sha256': 'base-b'}))

    verify_resume_base(checkpoint, model, 'base-a')
    with pytest.raises(ValueError, match='shared motor SHA-256'):
        verify_resume_base(checkpoint, model, 'base-b')


def test_resume_uses_legacy_training_metadata_only_when_lineage_is_missing(tmp_path):
    checkpoint = tmp_path / 'final.pt'
    with pytest.raises(ValueError, match='training.json'):
        verify_resume_base(checkpoint, {'infos': None}, 'base-a')
    (tmp_path / 'training.json').write_text(json.dumps({'shared_motor_sha256': 'base-a'}))
    verify_resume_base(checkpoint, {'infos': None}, 'base-a')
    with pytest.raises(ValueError, match='shared motor SHA-256'):
        verify_resume_base(checkpoint, {'infos': None}, 'base-other')
