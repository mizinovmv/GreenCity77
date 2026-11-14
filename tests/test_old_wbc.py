"""Independent source parity and batched state behavior (external frozen artifacts)."""
import json
import os
from pathlib import Path
import unittest
import numpy as np


class ProofGateTest(unittest.TestCase):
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
