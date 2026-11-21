import unittest

import numpy as np

from green_locomotion.reference_gait import LegChain, ReferenceGait, foot_cycle, height_drop, needs_stepping_reference, stride_command


def leg(side):
    sign = 1. if side == 'left' else -1.
    rows = [('hip_pitch', (0., sign * .105, -.086), (sign * -.5236, 0., 0.), (0., 1., 0.), -1.34, 1.34),
            ('hip_roll', (.0365, sign * .066, -.054), (sign * .5236, 0., 0.), (1., 0., 0.), -.785, 1.047),
            ('hip_yaw', (-.0365, 0., -.08), (0., 0., 0.), (0., 0., 1.), -2.7, 2.7),
            ('knee_pitch', (0., 0., -.313), (0., 0., 0.), (0., 1., 0.), 0., 2.),
            ('ankle_pitch', (0., 0., -.425), (0., 0., 0.), (0., 1., 0.), -1.22, .87),
            ('ankle_roll', (0., 0., -.012), (0., 0., 0.), (1., 0., 0.), -.436, .436)]
    return LegChain([dict(name=f'{side}_{n}_joint', xyz=x, rpy=r, axis=a, lower=l, upper=u) for n, x, r, a, l, u in rows])


class ReferenceGaitTests(unittest.TestCase):
    def setUp(self):
        self.chains = {side: leg(side) for side in ('left', 'right')}
        values = dict(hip_pitch=-.25, hip_roll=0., hip_yaw=0., knee_pitch=.55, ankle_pitch=-.3, ankle_roll=0.)
        self.default = {f'{side}_{name}_joint': value for side in self.chains for name, value in values.items()}

    def test_ik_recovers_reachable_foot_pose(self):
        chain = self.chains['left']
        target = np.array([.1, .05, .2, .7, -.35, .05])
        rotation, position, _, _ = chain.fk(target)
        _, error = chain.ik(np.array([-.2, 0., 0., .5, -.25, 0.]), rotation, position)
        self.assertLess(error, 1e-3)

    def test_foot_cycle_swings_then_stances(self):
        self.assertEqual(foot_cycle(0.), (-.5, 0.))
        self.assertAlmostEqual(foot_cycle(.25)[1], 1.)
        self.assertAlmostEqual(foot_cycle(.75)[0], 0.)
        self.assertEqual(foot_cycle(.75)[1], 0.)

    def test_zero_command_keeps_default_pose(self):
        gait = ReferenceGait(self.chains, self.default)
        output = gait.step(.3)
        np.testing.assert_allclose([output[name] for name in self.default], list(self.default.values()), atol=2e-3)

    def test_commands_move_legs_inside_limits_and_alternate(self):
        for command in (dict(vy=.3), dict(vx=-.3), dict(yaw_rate=1.)):
            gait = ReferenceGait(self.chains, self.default)
            rows = [gait.step(step * .02, **command) for step in range(100)]
            left = np.array([[row[name] for name in self.chains['left'].names] for row in rows])
            right = np.array([[row[name] for name in self.chains['right'].names] for row in rows])
            self.assertGreater(left[40:].std(axis=0).max(), .01)
            self.assertLess(gait.max_ik_error, .01)
            self.assertTrue((left >= self.chains['left'].lower - 1e-9).all() and (left <= self.chains['left'].upper + 1e-9).all())
            self.assertFalse(np.allclose(left[60:, 3], right[60:, 3], atol=1e-3))

    def test_forward_walking_and_arcs_keep_the_frozen_tracker_path(self):
        self.assertFalse(needs_stepping_reference(.5, 0., 0.))
        self.assertFalse(needs_stepping_reference(.5, 0., .5))
        self.assertTrue(needs_stepping_reference(-.3, 0., 0.))
        self.assertTrue(needs_stepping_reference(0., .3, 0.))
        self.assertTrue(needs_stepping_reference(0., 0., .5))

    def test_stride_compensation_is_limited_to_back_steps_and_slow_turns(self):
        self.assertEqual(stride_command(.5, 0.)[0], .5)
        self.assertAlmostEqual(stride_command(-.3, 0.)[0], -.345)
        self.assertAlmostEqual(stride_command(0., .5)[1], .675)
        self.assertAlmostEqual(stride_command(0., -1.)[1], -1.)

    def test_lean_keeps_the_feet_flat_in_the_world(self):
        gait = ReferenceGait(self.chains, self.default)
        output = gait.step(0., pitch=.2, roll=.05)
        self.assertLess(gait.max_ik_error, .01)
        rotation_now = self.chains['left'].fk(np.array([output[n] for n in self.chains['left'].names]))[0]
        nominal = self.chains['left'].fk(np.array([self.default[n] for n in self.chains['left'].names]))[0]
        from green_locomotion.reference_gait import rpy_matrix
        np.testing.assert_allclose(rpy_matrix(.06, .24, 0.) @ rotation_now, nominal, atol=.02)

    def test_height_compensation_tapers_for_small_moves(self):
        self.assertEqual(height_drop(0., 2.5), 0.)
        self.assertAlmostEqual(height_drop(.02, 2.5), .032)
        self.assertAlmostEqual(height_drop(.1, 2.5), .25)

    def test_lower_height_bends_knees(self):
        gait = ReferenceGait(self.chains, self.default)
        self.assertGreater(gait.step(0., height=.75)['left_knee_pitch_joint'], self.default['left_knee_pitch_joint'] + .1)
