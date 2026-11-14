import unittest
from green_locomotion.forward_evidence import GaitEpisode


class GaitEvidenceTests(unittest.TestCase):
    def test_sliding_stance_is_not_a_step(self):
        run = GaitEpisode(0., [.08, .08])
        for i in range(10):
            run.sample(i * .1, i * .1, .9, .03, [True, True], [.08, .08], False, True)
        self.assertEqual(run.steps, [0, 0])
        self.assertFalse(run.walking_success)

    def test_clearance_then_landing_and_alternation(self):
        run = GaitEpisode(0., [.08, .08])
        run.sample(.1, .1, .9, .03, [False, True], [.11, .08], False, True)
        run.sample(.2, .2, .9, .03, [True, True], [.08, .08], False, True)
        run.sample(.3, .3, .9, .03, [True, False], [.08, .11], False, True)
        run.sample(.4, .4, .9, .03, [True, True], [.08, .08], False, True)
        self.assertEqual(run.steps, [1, 1])
        self.assertEqual(run.alternations, 1)
        self.assertFalse(run.walking_success)

    def test_fall_is_terminal_and_environments_are_independent(self):
        a, b = GaitEpisode(0., [.08, .08]), GaitEpisode(25., [.08, .08])
        a.sample(.1, -.2, .4, 1., [False, False], [.2, .2], True, True)
        a.sample(.2, 11., .9, .01, [True, True], [.08, .08], False, True)
        b.sample(.1, 25.1, .9, .01, [True, True], [.08, .08], False, True)
        self.assertAlmostEqual(a.displacement_m, -.2)
        self.assertAlmostEqual(b.displacement_m, .1)
        self.assertTrue(a.fallen)
        self.assertFalse(a.walking_success)

    def test_nonfinite_state_cannot_recover_into_acceptance(self):
        run = GaitEpisode(0., [.08, .08])
        run.sample(.1, .1, .9, .03, [True, True], [.08, .08], False, False)
        run.sample(.2, 12., .9, .03, [True, True], [.08, .08], False, True)
        self.assertFalse(run.finite)
        self.assertEqual(run.displacement_m, .1)
        self.assertFalse(run.walking_success)

    def test_forward_training_requires_explicit_bounded_updates(self):
        from green_locomotion.resume_forward import native_arguments
        for args in [[], ['--max_iterations', '5000'], ['--max_iterations=0']]:
            with self.assertRaisesRegex(ValueError, '1..30 updates'):
                native_arguments('/manifest/must/not/be/read', args)

    def test_new_episode_cannot_inherit_previous_displacement_or_steps(self):
        old = GaitEpisode(0., [.08, .08])
        old.sample(.1, 6., .9, .03, [True, True], [.08, .08], False, True)
        fresh = GaitEpisode(25., [.08, .08])
        fresh.sample(.1, 29.5, .9, .03, [True, True], [.08, .08], False, True)
        self.assertEqual(fresh.displacement_m, 4.5)
        self.assertEqual(fresh.steps, [0, 0])
        self.assertFalse(fresh.walking_success)

    def test_ten_metres_requires_upright_alternating_steps(self):
        stable, tilted = GaitEpisode(0., [.08, .08]), GaitEpisode(0., [.08, .08])
        for i in range(20):
            swing = (i // 2) % 2
            contact, height = [True, True], [.08, .08]
            if i % 2 == 0:
                contact[swing], height[swing] = False, .11
            stable.sample(i * .1, (i + 1) * .6, .9, .03, contact, height, False, True)
            tilted.sample(i * .1, (i + 1) * .6, .9, .6, contact, height, False, True)
        self.assertTrue(stable.walking_success)
        self.assertFalse(tilted.walking_success)

    def test_forward_resume_keeps_own_digest_guard_and_native_task(self):
        import hashlib
        import json
        import tempfile
        from pathlib import Path
        from green_locomotion.resume_forward import native_arguments
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / 'owned.pt'
            checkpoint.write_bytes(b'test fixture; no physics claim')
            manifest = root / 'manifest.json'
            manifest.write_text(json.dumps({'origin_run': 'OWN fresh test', 'full_model': [106, 53, 41],
                                           'own_checkpoint': str(checkpoint),
                                           'checkpoint_sha256': hashlib.sha256(checkpoint.read_bytes()).hexdigest()}))
            args = native_arguments(manifest, ['--num_envs', '2', '--max_iterations', '1'])
            self.assertIn('Green-Forward-Pilot-v0', args)
            self.assertIn('green_locomotion.forward_task.register', args)
            self.assertEqual(args[-1], str(checkpoint))
            checkpoint.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                native_arguments(manifest, ['--max_iterations', '1'])

    def test_report_is_a_snapshot_not_a_live_view_of_future_steps(self):
        run = GaitEpisode(0., [.08, .08])
        run.sample(.1, .1, .9, .03, [False, True], [.11, .08], False, True)
        saved = run.report()
        run.sample(.2, .2, .9, .03, [True, True], [.08, .08], False, True)
        self.assertEqual(saved['steps'], [0, 0])
        self.assertEqual(run.report()['steps'], [1, 0])

    def test_unsteady_flight_cannot_count_as_stable_step(self):
        run = GaitEpisode(0., [.08, .08])
        run.sample(.1, .1, .9, .03, [False, True], [.11, .08], False, True)
        run.sample(.2, .2, .9, .6, [False, True], [.12, .08], False, True)
        run.sample(.3, .3, .9, .03, [False, True], [.12, .08], False, True)
        run.sample(.5, .5, .9, .03, [True, True], [.08, .08], False, True)
        self.assertEqual(run.steps, [0, 0])

    def test_step_events_retain_lift_and_landing_time(self):
        run = GaitEpisode(0., [.08, .08])
        run.sample(.1, .1, .9, .03, [False, True], [.11, .08], False, True)
        run.sample(.2, .2, .9, .03, [True, True], [.08, .08], False, True)
        event = run.report()['step_events'][0]
        self.assertEqual(event['lift_s'], .1)
        self.assertEqual(event['landing_s'], .2)
        self.assertEqual(event['foot'], 0)

    def test_initial_air_gap_does_not_hide_later_ground_referenced_step(self):
        run = GaitEpisode(0., [.10, .10])
        run.sample(.1, .0, .9, .03, [True, True], [.06, .06], False, True)
        run.sample(.2, .1, .9, .03, [False, True], [.08, .06], False, True)
        run.sample(.3, .2, .9, .03, [True, True], [.06, .06], False, True)
        self.assertEqual(run.steps, [1, 0])
        self.assertAlmostEqual(run.step_events[0]['clearance_m'], .02)
