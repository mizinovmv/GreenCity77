import json

import numpy as np
import pytest

from green_train.reward_dashboard import REWARD_GROUPS, RewardDashboard, reward_scalars
from green_train.trailer_motion import GESTURE_JOINTS, TrailerSchedule, pulse_count


def test_exercises_have_a_stationary_gesture_and_reset_independently():
    schedule = TrailerSchedule(8, .02, dict.fromkeys(GESTURE_JOINTS, 0.), 13)
    schedule.step[:] = np.rint((schedule.wait + schedule.travel + 3.38) / schedule.dt).astype(int)
    refs, still, gesture, _, _ = schedule.references()
    assert still.all()
    assert not refs['lin_vel_x'].any()
    assert gesture.tolist() == [False, False, True, True] * 2
    assert refs['right_elbow_pitch_joint'][2] < 0.
    assert refs['right_elbow_pitch_joint'][3] < refs['right_elbow_pitch_joint'][2]
    unchanged = np.arange(1, 8)
    schedule.reset(np.array([0]))
    following, _, _, _, _ = schedule.references()
    assert schedule.step[0] == 0
    np.testing.assert_array_equal(following['right_elbow_pitch_joint'][unchanged], refs['right_elbow_pitch_joint'][unchanged])


def test_pulse_requires_elbow_to_bend_and_return_with_enough_samples():
    torch = pytest.importorskip('torch')
    means = torch.tensor([[[0., -.4, 0.], [0., -.5, 0.]], [[0., -.4, -.5], [0., -.5, 0.]]])
    counts = torch.ones_like(means) * 10
    counts[1, 1, 1] = 1
    assert pulse_count(torch, means * counts, counts).tolist() == [2, 0]


def test_reward_panel_signed_groups_reconcile_to_actual_return():
    terms = {key: i * (-1 if i % 2 else 1) for i, key in enumerate(k for group in REWARD_GROUPS.values() for k in group)}
    series = reward_scalars(terms)
    assert series['Reward/total'] == sum(terms.values())
    assert series['RewardTerms/fall_penalty'] == terms['fall_penalty']


def test_evaluation_panel_excludes_inactive_replicas_and_logs_coverage(tmp_path):
    torch = pytest.importorskip('torch')
    pytest.importorskip('tensorboard')
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

    dashboard = RewardDashboard(tmp_path, {'seed': 3}, interval=1)
    terms = {key: torch.tensor([0., 100.]) for group in REWARD_GROUPS.values() for key in group}
    terms['fall_penalty'][0] = -50.
    active = torch.tensor([True, False])
    dashboard.observe(terms, active, {'Motion/gesture_error_rad': (torch.tensor([.2, .3]), torch.zeros_like(active))})
    dashboard.flush()
    dashboard.close()

    row = json.loads((tmp_path / 'reward-progress.jsonl').read_text())
    assert row['transitions'] == 1
    assert row['metrics']['Samples/Motion/gesture_error_rad'] == 0
    assert 'Motion/gesture_error_rad' not in row['metrics']
    assert row['metrics']['Reward/total'] == -50.
    events = EventAccumulator(str(tmp_path / 'rewards')).Reload()
    scalar = events.Scalars('Reward/total')[0]
    assert (scalar.step, scalar.value) == (1, -50.)
    assert 'custom_scalars__config__' in events.Tags()['tensors']


def test_trailer_reset_discards_previous_delayed_targets_only_for_reset_replica():
    from types import SimpleNamespace

    from green_train.trailer_motion import TrailerMotion

    motion = TrailerMotion.__new__(TrailerMotion)
    motion.schedule = TrailerSchedule(4, .02, dict.fromkeys(GESTURE_JOINTS, 0.), 13)
    motion.reset_targets = np.arange(8, dtype=float).reshape(4, 2)
    history = np.full((3, 4, 2), -100.)
    queued = np.full((4, 2), -200.)
    motion.drive = SimpleNamespace(delay_history=history, delayed_targets=[queued])
    for field in ('previous', 'previous_air', 'last_swing', 'progress', 'still', 'gesture',
                  'beats', 'beat_samples', 'hand_high', 'span'):
        setattr(motion, field, np.ones((4, 2)))

    motion.reset(np.array([2]))

    np.testing.assert_array_equal(history[:, 2], np.tile(motion.reset_targets[2], (3, 1)))
    np.testing.assert_array_equal(queued[2], motion.reset_targets[2])
    np.testing.assert_array_equal(history[:, [0, 1, 3]], -100.)
    np.testing.assert_array_equal(queued[[0, 1, 3]], -200.)


def test_trailer_cli_rejects_replica_counts_unsupported_by_wbc(monkeypatch, capsys):
    import sys
    from types import SimpleNamespace

    from green_train.train import main

    monkeypatch.setitem(sys.modules, 'isaaclab.app', SimpleNamespace(
        add_launcher_args=lambda parser: None, launch_simulation=None))
    monkeypatch.setattr(sys, 'argv', [
        'train', '--trailer-motion', '--num_envs', '12', '--iterations', '1', '--output', 'unused',
    ])
    with pytest.raises(SystemExit, match='2'):
        main()
    assert '--trailer-motion requires --num_envs 100, 512, 1024 or 2048' in capsys.readouterr().err
