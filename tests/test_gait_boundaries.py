"""Acceptance boundary witnesses for contact-based gait scoring."""
import unittest

from green_locomotion.forward_evidence import GaitEpisode


class GaitBoundaryTests(unittest.TestCase):
    def landed(self, duration, clearance):
        run = GaitEpisode(0., [.05, .05])
        run.sample(.1, 0., .9, .03, [False, True],
                   [.05 + clearance, .05], False, True)
        run.sample(.1 + duration, .1, .9, .03, [True, True],
                   [.05, .05], False, True)
        return run

    def test_unload_shorter_than_66ms_is_not_a_step(self):
        self.assertEqual(self.landed(.06, .02).steps, [0, 0])
        self.assertEqual(self.landed(.08, .02).steps, [1, 0])

    def test_clearance_below_15mm_is_not_a_step(self):
        self.assertEqual(self.landed(.1, .014).steps, [0, 0])
        self.assertEqual(self.landed(.1, .016).steps, [1, 0])

    def test_new_episode_does_not_inherit_a_pending_swing(self):
        old = GaitEpisode(0., [.05, .05])
        old.sample(.1, 4., .9, .03, [False, True], [.08, .05], False, True)
        fresh = GaitEpisode(25., [.05, .05])
        fresh.sample(.3, 25., .9, .03, [True, True], [.05, .05], False, True)
        self.assertEqual(fresh.steps, [0, 0])
        self.assertEqual(fresh.displacement_m, 0.)
        self.assertIsNot(old.step_events, fresh.step_events)
