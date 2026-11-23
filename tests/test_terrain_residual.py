import importlib.util
import pathlib
import unittest

import numpy as np

path = pathlib.Path(__file__).parents[1] / 'green_locomotion' / 'terrain_residual.py'
spec = importlib.util.spec_from_file_location('terrain_residual', path)
terrain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(terrain)


class TerrainResidualTest(unittest.TestCase):
    def test_commands_stay_in_the_frozen_tracker_range(self):
        commands = terrain.sample_terrain_commands(np.random.default_rng(1), 2000)
        self.assertGreaterEqual(commands[:, 0].min(), 0.)
        self.assertLessEqual(commands[:, 0].max(), .8)
        self.assertTrue((commands[:, 1] == 0.).all())
        self.assertLessEqual(abs(commands[:, 2]).max(), .5)

    def test_curriculum_promotes_walkers_and_demotes_early_falls(self):
        up, down = terrain.level_changes(np.array([3.2, .5, 2., .5]), np.array([False, True, True, False]))
        self.assertEqual(up.tolist(), [True, False, False, False])
        self.assertEqual(down.tolist(), [False, True, False, False])

    def test_legs_get_more_authority_than_the_body(self):
        scales = terrain.joint_scales(['left_knee_pitch_joint', 'waist_yaw_joint', 'left_shoulder_pitch_joint'])
        self.assertAlmostEqual(float(scales[0]), terrain.LEG_SCALE_RAD)
        self.assertAlmostEqual(float(scales[1]), terrain.BODY_SCALE_RAD)
        self.assertAlmostEqual(float(scales[2]), terrain.BODY_SCALE_RAD)


    def test_torque_penalty_starts_above_the_safe_margin(self):
        torch = __import__('pytest').importorskip('torch')
        ratios = torch.tensor([[.5, -.8], [.9, -1.]])
        penalty = terrain.torque_margin_penalty(ratios)
        self.assertAlmostEqual(float(penalty[0]), 0.)
        self.assertAlmostEqual(float(penalty[1]), -2. * (.1 ** 2 + .2 ** 2), places=5)


    def test_height_is_measured_from_the_local_surface(self):
        torch = __import__('pytest').importorskip('torch')
        height = terrain.height_above_ground(torch.tensor([.5, .9]), torch.tensor([-.4, float('inf')]), torch.tensor([-.4, 0.]))
        self.assertAlmostEqual(float(height[0]), .9, places=5)
        self.assertAlmostEqual(float(height[1]), .9, places=5)


    def test_gate_stays_closed_on_flat_ground(self):
        gate = terrain.TerrainGate()
        self.assertEqual([gate.update(.005) for _ in range(100)], [0.] * 100)

    def test_gate_opens_near_a_step_and_fades_after_it(self):
        gate = terrain.TerrainGate(hold_controls=5, rise=.5, fall=.25)
        self.assertEqual([gate.update(.1), gate.update(.1)], [.5, 1.])
        weights = [gate.update(0.) for _ in range(10)]
        self.assertEqual(weights[:3], [1., 1., 1.])
        self.assertEqual(weights[-1], 0.)
        self.assertTrue(all(a >= b for a, b in zip(weights, weights[1:])))


if __name__ == '__main__':
    unittest.main()
