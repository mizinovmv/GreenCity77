import os
import unittest

import numpy as np
import pytest

from green_locomotion.old_wbc import GreenWBC
from green_train import policy, skills


class SkillTest(unittest.TestCase):
    def test_catalog_covers_every_required_ability(self):
        self.assertEqual(set(skills.SKILL_NAMES), {'stand', 'walk', 'arc', 'turn', 'side_back', 'squat', 'lean', 'arms_stand',
                                                   'arms_walk', 'push', 'payload', 'steps'})
        self.assertAlmostEqual(sum(skill.weight for skill in skills.SKILLS), 1.)

    def test_commands_stay_inside_each_skill_range(self):
        rng = np.random.default_rng(1)
        for skill in skills.SKILLS:
            values = skills.sample_commands(skill, rng, 500)
            for name, (low, high) in skill.ranges:
                self.assertTrue(((values[name] >= low - 1e-6) & (values[name] <= high + 1e-6)).all(), (skill.name, name))

    def test_sampler_starts_from_catalog_weights(self):
        sampler = skills.AdaptiveSkillSampler()
        self.assertTrue(np.allclose(sampler.probabilities(), [skill.weight for skill in skills.SKILLS]))

    def test_hard_skill_gets_more_robots_but_others_keep_a_floor(self):
        sampler = skills.AdaptiveSkillSampler(uniform_share=.6, smoothing=1.)
        hard = skills.SKILL_NAMES.index('steps')
        sampler.update([hard] * 10, [1.] * 10)
        probabilities = sampler.probabilities()
        self.assertGreater(probabilities[hard], sampler.base[hard])
        self.assertTrue((probabilities >= .6 * sampler.base - 1e-12).all())
        self.assertAlmostEqual(probabilities.sum(), 1.)

    def test_invalid_update_is_refused(self):
        with self.assertRaises(ValueError):
            skills.AdaptiveSkillSampler().update([0, 1], [1.])


class PolicyTest(unittest.TestCase):
    def test_new_inputs_start_with_zero_weight(self):
        wide = policy.widen_input(np.ones((3, 4), np.float32), 2)
        self.assertEqual(wide.shape, (3, 6))
        self.assertTrue((wide[:, 4:] == 0.).all())
        self.assertTrue((wide[:, :4] == 1.).all())

    @unittest.skipUnless(os.environ.get('GREEN_WBC_FREEZE'), 'needs the pinned model on mlrig')
    def test_actor_matches_the_original_network(self):
        import onnx
        import onnxruntime
        import torch
        path = os.path.join(os.environ['GREEN_WBC_FREEZE'], 'body_latest.onnx')
        graph = onnx.load(path)
        for dim in (graph.graph.input[0].type.tensor_type.shape.dim[0], graph.graph.output[0].type.tensor_type.shape.dim[0]):
            dim.ClearField('dim_value')
            dim.dim_param = 'batch'
        session = onnxruntime.InferenceSession(graph.SerializeToString(), providers=['CPUExecutionProvider'])
        obs = np.random.default_rng(3).normal(0., 1., (256, 116)).astype(np.float32)
        expected = session.run(None, {session.get_inputs()[0].name: obs})[0]
        actor = policy.build_actor(graph.graph, extra_obs=153).eval()
        extra = torch.as_tensor(np.random.default_rng(4).normal(0., 1., (256, 153)), dtype=torch.float32)
        with torch.no_grad():
            actual = actor(torch.cat((torch.as_tensor(obs), extra), dim=1)).numpy()
        self.assertLess(float(np.abs(actual - expected).max()), 1e-4)


class ControllerSplitTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('GREEN_WBC_FREEZE'), 'needs the pinned model on mlrig')
    def test_step_equals_observe_then_apply(self):
        from green_locomotion.old_wbc import load_frozen
        config, inference, _ = load_frozen(os.environ['GREEN_WBC_FREEZE'])
        direct, split = GreenWBC(config, inference, 4), GreenWBC(config, inference, 4)
        rng = np.random.default_rng(5)
        for _ in range(5):
            values = {'dof_pos': rng.normal(0., .1, (4, 25)), 'dof_vel': rng.normal(0., .3, (4, 25)),
                      'projected_gravity': np.tile([0., 0., -1.], (4, 1)), 'base_ang_vel': rng.normal(0., .1, (4, 3))}
            expected = direct.step(values)
            obs = split.observe(values)
            self.assertTrue(np.array_equal(split.apply(obs, inference(obs)), expected))
            self.assertTrue(np.array_equal(split.last_obs, direct.last_obs))


if __name__ == '__main__':
    unittest.main()


def test_slow_swing_reward_prefers_supported_walking_and_a_later_landing():
    torch = pytest.importorskip('torch')
    from green_train.rewards import slow_swing_timing

    contact = torch.tensor([[.48, 0.], [.18, 0.], [.4, .02], [.4, .02], [.4, .02]])
    air = torch.tensor([[0., .48], [0., .18], [0., 0.], [0., 0.], [0., 0.]])
    previous = torch.tensor([[0., .46], [0., .16], [0., .48], [0., .18], [0., .48]])
    commands = torch.tensor([.50, .50, .50, .50, 0.])
    reward = slow_swing_timing(torch, contact, air, previous, commands)
    assert reward[0] > reward[1] > 0.
    assert reward[2] > 0. > reward[3]
    assert reward[4] == 0.


def test_terrain_clearance_accounts_for_real_rise_ahead():
    torch = pytest.importorskip('torch')
    from green_train.terrain import SCAN_POINTS, relief_ahead

    middle = SCAN_POINTS // 2
    heights = torch.zeros((4, SCAN_POINTS))
    heights[0, middle + 5] = .15
    heights[1, middle + 3:middle + 8] = -.1
    heights[2, middle + 4] = float('nan')
    heights[3, middle - 4] = .15
    torch.testing.assert_close(relief_ahead(heights), torch.tensor([[.15], [0.], [0.], [0.]]))
