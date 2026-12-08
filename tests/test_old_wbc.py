"""Independent source parity and batched state behavior (external frozen artifacts)."""
import json
import os
from pathlib import Path
import unittest
import numpy as np


class ProofGateTest(unittest.TestCase):
    def test_handoff_tracks_native_target_from_either_gait_arm_phase(self):
        from green_locomotion.probe_wbc import handoff_metrics
        # Actual r69 seed17: shoulder was already ahead of its next command at10m.
        result = handoff_metrics([.1640157253, .0066056494], [.1299127042, .0812134594], [.1427912861, .08])
        self.assertTrue(result['pass'])
        self.assertLess(result['shoulder_wrist_delta_rad'][0], 0)
        self.assertFalse(handoff_metrics([.164, .0066], [.164, .0066], [.164, .0066])['pass'])
        self.assertFalse(handoff_metrics([.164, .0066], [.13, .081], [.3, .08])['pass'])

    def test_selected_reset_grace_does_not_exempt_survivor(self):
        from green_locomotion.probe_wbc import support_gate
        self.assertTrue(support_gate([[0., 0.], [300., 0.]], [1, 1200]))
        self.assertFalse(support_gate([[0., 0.], [0., 0.]], [1, 1200]))
        self.assertFalse(support_gate([[0., 0.], [300., 0.]], [16, 1200]))


@unittest.skipUnless(os.environ.get('GREEN_WBC_FREEZE'), 'requires frozen authorized WBC artifacts')
class OldWBCTest(unittest.TestCase):
    def controller(self, count=1, closed=False):
        from green_locomotion.old_wbc import GreenWBC, load_frozen
        cfg, model, _ = load_frozen(Path(os.environ['GREEN_WBC_FREEZE']))
        return GreenWBC(cfg, model, count, closed=closed)

    def test_unmodified_source_sequential_parity(self):
        fixture = json.loads(Path(os.environ['GREEN_WBC_PARITY']).read_text())
        for closed in (False, True):
            controller = self.controller(closed=closed)
            for row in [r for r in fixture['rows'] if r['closed'] == closed]:
                controller.command({'lin_vel_x': row['command_x']})
                target = controller.step({k: np.asarray([v], np.float32) for k, v in row['input'].items()})
                np.testing.assert_allclose(controller.last_obs[0], row['packed_obs'], atol=2e-6, rtol=0)
                np.testing.assert_allclose(target[0], row['target'], atol=2e-6, rtol=0)
                np.testing.assert_allclose(controller.actions[0], row['previous_raw_action_after'], atol=2e-6, rtol=0)

    def test_native_owner_routes25body_and16direct_targets_and_selected_reset(self):
        from types import SimpleNamespace as NS
        import xml.etree.ElementTree as ET
        import torch
        from green_locomotion.old_wbc import NATIVE_JOINT_MAP
        from green_locomotion.wbc_policy import NativeGreenWBC
        body = self.controller()
        source = ET.parse('/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf').getroot()
        joints = [j for j in source.findall('joint') if j.get('type') != 'fixed']
        names = [j.get('name') for j in reversed(joints)]
        leaders = [j.get('name') for j in joints if j.find('mimic') is None]
        self.assertEqual((len(names), len(leaders)), (53, 41))
        row = json.loads(Path(os.environ['GREEN_WBC_PARITY']).read_text())['rows'][0]
        native_body = [NATIVE_JOINT_MAP.get(n, n) for n in body.joint_names]
        q, dq = np.zeros((2, 53), np.float32), np.zeros((2, 53), np.float32)
        for i, name in enumerate(native_body):
            q[:, names.index(name)] = row['input']['dof_pos'][i]
            dq[:, names.index(name)] = row['input']['dof_vel'][i]
        limits_by_name = {j.get('name'): [float(j.find('limit').get(k)) for k in ('lower', 'upper')] for j in joints}
        def buffer(value):
            return NS(torch=torch.tensor(value, dtype=torch.float32))
        data = NS(default_joint_pos=buffer(q), joint_pos=buffer(q), joint_vel=buffer(dq),
                  joint_pos_limits=buffer(np.tile([limits_by_name[n] for n in names], (2, 1, 1))),
                  projected_gravity_b=buffer(np.tile(row['input']['projected_gravity'], (2, 1))),
                  root_ang_vel_b=buffer(np.tile(row['input']['base_ang_vel'], (2, 1))))
        env = NS(num_envs=2, step_dt=.02, scene={'robot': NS(joint_names=names, data=data)},
                 cfg=NS(actions=NS(joints=NS(joint_names=leaders))), device='cpu')
        policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
        policy.command({'left_shoulder_pitch_joint': .2, 'left_wrist_pitch_joint': .12, 'lin_vel_x': .5}, [0])
        target = policy.action(env).numpy()
        np.testing.assert_allclose(target[1, [leaders.index(n) for n in native_body]], row['target'], atol=2e-6, rtol=0)
        self.assertAlmostEqual(target[0, leaders.index('left_wrist_pitch_joint')], .12, places=6)
        self.assertEqual(target[1, leaders.index('left_wrist_pitch_joint')], 0.)
        self.assertEqual(policy.controller.last_obs[0, body.joint_names.index('left_shoulder_pitch_joint')], np.float32(.2))
        before = {n: getattr(policy, n).copy() for n in ('direct', 'last_targets', 'limit_clips')}
        history = {n: getattr(policy.controller, n).copy() for n in ('commands', 'actions', 'last_obs', 'last_target')}
        policy.reset([0])
        for name, value in before.items():
            np.testing.assert_array_equal(getattr(policy, name)[1], value[1])
        for name, value in history.items():
            np.testing.assert_array_equal(getattr(policy.controller, name)[1], value[1])
        self.assertTrue(np.all(policy.controller.actions[0] == 0))
        np.testing.assert_array_equal(policy.direct[0], policy.defaults[0])

        policy.reset()
        shoulder = policy.leaders.index('left_shoulder_pitch_joint')
        tau = np.zeros_like(policy.defaults)
        tau[0, shoulder] = .065
        policy.set_target_response(tau)
        policy.command({'left_shoulder_pitch_joint': .48})
        targets = policy.action(env).numpy()
        expected = policy.defaults[0, shoulder] - np.expm1(-.02 / .065) * (
            targets[1, shoulder] - policy.defaults[0, shoulder])
        self.assertAlmostEqual(targets[0, shoulder], expected, places=6)
        other = np.arange(len(leaders)) != shoulder
        np.testing.assert_array_equal(targets[0, other], targets[1, other])
        policy.reset([0])
        np.testing.assert_array_equal(policy.last_targets[0], policy.defaults[0])
        np.testing.assert_array_equal(policy.last_targets[1], targets[1])

        policy.reset()
        policy.set_target_response(np.zeros_like(policy.defaults))
        policy.command({'left_shoulder_pitch_joint': .48})
        targets = policy.action(env, rest_blend=(0, [shoulder], .24)).numpy()
        rest = policy.defaults[0, shoulder]
        self.assertAlmostEqual(targets[0, shoulder], .76 * targets[1, shoulder] + .24 * rest, places=6)
        np.testing.assert_array_equal(targets[0, other], targets[1, other])
        np.testing.assert_array_equal(targets, policy.last_targets)

    def test_same_batch_survivors_are_independent_of_env1_and_reset(self):
        baseline, changed = self.controller(100), self.controller(100)
        row = json.loads(Path(os.environ['GREEN_WBC_PARITY']).read_text())['rows'][0]
        obs = {k: np.tile(v, (100, 1)).astype(np.float32) for k, v in row['input'].items()}
        altered = {k: v.copy() for k, v in obs.items()}
        altered['dof_pos'][1] += .07
        survivors = np.arange(100) != 1
        for tick in range(6):
            if tick == 3:
                changed.reset([1])
            changed.command({'lin_vel_x': .5, 'root_height': .85}, env_ids=[1])
            expected, actual = baseline.step(obs), changed.step(altered)
            np.testing.assert_allclose(actual[survivors], expected[survivors], atol=2e-6, rtol=0)
            np.testing.assert_array_equal(changed.commands[survivors], baseline.commands[survivors])
            self.assertFalse(np.array_equal(actual[1], expected[1]))

    def test_batch100_selected_reset_and_reference_handoff(self):
        batch, single = self.controller(100), self.controller()
        row = json.loads(Path(os.environ['GREEN_WBC_PARITY']).read_text())['rows'][0]
        obs = {k: np.tile(v, (100, 1)).astype(np.float32) for k, v in row['input'].items()}
        for _ in range(3):
            targets = batch.step(obs)
            expected = single.step({k: v[:1] for k, v in obs.items()})
            np.testing.assert_allclose(targets, np.repeat(expected, 100, axis=0), atol=2e-6, rtol=0)
        batch.command({'left_shoulder_pitch_joint': .2, 'lin_vel_x': .5}, env_ids=[1])
        before = {k: getattr(batch, k).copy() for k in ('commands', 'actions', 'last_obs', 'last_target')}
        batch.reset([1])
        for name, value in before.items():
            np.testing.assert_array_equal(getattr(batch, name)[2:], value[2:])
            np.testing.assert_array_equal(getattr(batch, name)[:1], value[:1])
        self.assertTrue(np.all(batch.actions[1] == 0))
        self.assertEqual(batch.commands[1, batch.command_names.index('lin_vel_x')], 0)
        targets = batch.step(obs)
        self.assertTrue(np.isfinite(targets).all())
        batch.command({'left_shoulder_pitch_joint': .2}, env_ids=[1])
        modified = batch.step(obs)
        self.assertEqual(batch.last_obs[1, batch.joint_names.index('left_shoulder_pitch_joint')], np.float32(.2))
        np.testing.assert_allclose(modified[2:], np.repeat(modified[:1], 98, axis=0), atol=2e-6, rtol=0)
        self.assertFalse(np.array_equal(modified[1], modified[0]))


if __name__ == '__main__':
    unittest.main()
