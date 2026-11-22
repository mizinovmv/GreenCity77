import unittest

import numpy as np

from green_locomotion.residual import ACTOR_OBS, MODES, reward_terms, sample_commands


class ResidualTests(unittest.TestCase):
    def test_commands_stay_on_the_frozen_tracker_path(self):
        commands = sample_commands(np.random.default_rng(1), 6000)
        self.assertEqual(MODES, ('forward', 'arc', 'stand'))
        self.assertEqual(commands[:, 1].max(), 0.)
        self.assertGreaterEqual(commands[:, 0].min(), 0.)
        self.assertLessEqual(commands[:, 0].max(), 1.2)
        self.assertLessEqual(np.abs(commands[:, 2]).max(), .7)
        self.assertTrue((np.abs(commands).sum(1) == 0).any())

    def terms(self, velocity=.5, residual=0.):
        one = np.ones((1, 25))
        return reward_terms(np, np.array([[.5, 0., 0.]]), np.array([[velocity, 0.]]), np.zeros(1), np.zeros((1, 2)), np.zeros(1),
                            np.zeros((1, 2)), one * residual, np.zeros((1, 25)), np.zeros((1, 41)), np.zeros(1))

    def test_reward_prefers_tracking_and_small_residual(self):
        self.assertGreater(self.terms()['track_linear'][0], self.terms(velocity=0.)['track_linear'][0])
        self.assertLess(self.terms(residual=.5)['residual'][0], self.terms()['residual'][0])
        self.assertLess(self.terms(residual=.5)['action_rate'][0], 0.)

    def test_actor_observation_size_is_stable(self):
        self.assertEqual(ACTOR_OBS, 376)
