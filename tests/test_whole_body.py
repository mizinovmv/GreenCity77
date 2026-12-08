from types import SimpleNamespace
import unittest

import numpy as np

from green_locomotion.actuator_profile import clip_bus_power, clip_torque_speed, load_profile, rpm_limits
from green_locomotion.whole_body import WholeBodyCommand, attach_direct_targets


class FakeController:
    joint_names = ['left_ankle_u_crank_joint', 'left_ankle_b_crank_joint', 'right_ankle_u_crank_joint',
                   'right_ankle_b_crank_joint', 'left_knee_crank_joint', 'neck_yaw_joint']
    def __init__(self):
        self.j2m = np.eye(6, dtype=np.float32)
        self.j2m[np.ix_([0, 1], [0, 1])] = [[.957, -.826], [.957, .826]]
        self.j2m[np.ix_([2, 3], [2, 3])] = [[.957, .826], [.957, -.826]]
        self.m2j = np.linalg.inv(self.j2m)
        self.commands = np.zeros((2, 6), np.float32)

    def _ids(self, env_ids):
        return np.arange(2) if env_ids is None else np.asarray(env_ids)

    def reference(self):
        return self.commands @ self.m2j.T


class FakePolicy:
    leaders = ['left_ankle_pitch_joint', 'left_ankle_roll_joint', 'right_ankle_pitch_joint', 'right_ankle_roll_joint',
               'left_knee_pitch_joint', 'neck_yaw_joint', 'left_wrist_pitch_joint']
    def __init__(self):
        self.controller = FakeController()
        self.limits = np.tile(np.array([[-1., 1.]]), (2, len(self.leaders), 1))
        self.calls = []

    def command(self, references, ids):
        self.calls.append(references)
        for name, value in references.items():
            if name in self.controller.joint_names:
                self.controller.commands[ids, self.controller.joint_names.index(name)] = value


class WholeBodyCommandTests(unittest.TestCase):
    def setUp(self):
        self.policy = FakePolicy()
        self.command = WholeBodyCommand(self.policy)

    def test_physical_ankle_targets_round_trip_through_motor_commands(self):
        self.command.apply(joints={'left_ankle_pitch_joint': .1, 'left_ankle_roll_joint': -.05})
        np.testing.assert_allclose(self.policy.controller.reference()[:, :2], [[.1, -.05]] * 2, atol=1e-6)

    def test_single_ankle_axis_keeps_the_other_axis(self):
        self.command.apply(joints={'right_ankle_pitch_joint': .2, 'right_ankle_roll_joint': .07})
        self.command.apply(joints={'right_ankle_pitch_joint': -.1})
        np.testing.assert_allclose(self.policy.controller.reference()[0, 2:4], [-.1, .07], atol=1e-6)

    def test_routes_velocity_pose_body_and_direct_joints(self):
        sent = self.command.apply(velocity={'lin_vel_x': .5}, pose={'root_height': .8},
                                  joints={'left_knee_pitch_joint': .4, 'neck_yaw_joint': .1, 'left_wrist_pitch_joint': .2})
        self.assertEqual(set(sent), {'lin_vel_x', 'root_height', 'left_knee_crank_joint', 'neck_yaw_joint', 'left_wrist_pitch_joint'})

    def test_rejected_command_changes_nothing(self):
        bad = [dict(joints={'follower_joint': 0.}), dict(joints={'neck_yaw_joint': 1.5}), dict(joints={'neck_yaw_joint': np.nan}),
               dict(joints={'neck_yaw_joint': 'x'}), dict(joints={'neck_yaw_joint': True}), dict(velocity={'lin_vel_x': 2.}),
               dict(velocity={'speed': .1}), dict(pose={'root_height': .2}), dict(joints={'neck_yaw_joint': [.1, .1, .1]})]
        for kwargs in bad:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.command.apply(velocity={'lin_vel_x': .1, **kwargs.get('velocity', {})}, pose=kwargs.get('pose'),
                                   joints=kwargs.get('joints'))
        self.assertEqual(self.policy.calls, [])


class DirectTargetTests(unittest.TestCase):
    def policy(self):
        return SimpleNamespace(leaders=['a', 'b'], limits=np.array([[[-1., 1.], [-1., 1.]]]), action=lambda env: np.array([[1., 2.]]))

    def test_only_selected_joints_are_overridden_and_released(self):
        policy = self.policy()
        targets = attach_direct_targets(policy, lambda name: .5)
        targets['b'] = .5
        np.testing.assert_allclose(policy.action(None), [[1., .5]])
        targets.clear()
        np.testing.assert_allclose(policy.action(None), [[1., 2.]])

    def test_bias_grows_against_steady_error_inside_limits(self):
        policy = self.policy()
        targets = attach_direct_targets(policy, lambda name: .4)
        targets['b'] = .5
        values = [policy.action(None)[0, 1] for _ in range(200)]
        self.assertGreater(values[1], values[0])
        self.assertAlmostEqual(values[-1], .6)


class ActuatorProfileTests(unittest.TestCase):
    def test_real_profile_is_named_configuration(self):
        self.assertEqual(load_profile('real-v1')['action_delay_steps'], 8)
        with self.assertRaises(ValueError):
            load_profile('missing')

    def test_rpm_conversion_changes_only_speed(self):
        row = rpm_limits({'joint_velocity_limit': 60., 'actuator_velocity_limit': 60., 'joint_effort_limit': 10.})
        self.assertAlmostEqual(row['joint_velocity_limit'], 2 * np.pi)
        self.assertEqual(row['joint_effort_limit'], 10.)

    def test_torque_speed_envelope_limits_motoring_but_not_braking(self):
        effort = np.array([10., 10., 10., -10.])
        velocity = np.array([5., 8., 10., 8.])
        clipped = clip_torque_speed(effort, velocity, 10., 10., .6, np)
        np.testing.assert_allclose(clipped, [10., 5., 0., -10.])

    def test_bus_budget_is_shared_per_robot_across_motoring_joints(self):
        effort = np.array([[10., -10., -10.], [2., -2., -10.]])
        velocity = np.array([[4., -4., 2.], [4., -4., 2.]])
        limited = clip_bus_power(effort, velocity, 40., np)
        np.testing.assert_allclose(limited, [[5., -5., -10.], effort[1]])
        np.testing.assert_allclose(np.clip(limited * velocity, 0., None).sum(axis=1), [40., 16.])
