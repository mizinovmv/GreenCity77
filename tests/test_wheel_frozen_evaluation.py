"""Comparable frozen-policy gates, exposure and terminal censoring witnesses."""
import copy
import unittest


class EvaluationTests(unittest.TestCase):
    def report(self, duration=1., count=64):
        from green_wheels.evaluation import EpisodeExposure
        data = EpisodeExposure(count, 500, .01)
        for step in range(500):
            done = [(step+1) % round(duration/.01) == 0]*count
            data.record(done, done, [False]*count, [False]*count)
        return data.finish(dict(seed=20261116, sampling='mean', initial_state='same',
                                layout='same', normalization='frozen checkpoint stats', contract='same'))

    def test_comparable_improvement_is_not_exploration_regression(self):
        from green_wheels.evaluation import compare_frozen
        from green_wheels.train import duration_regression
        self.assertTrue(duration_regression([1.065]*64, [.21]*2262))
        before, after = self.report(1.), self.report(1.2)
        self.assertFalse(compare_frozen(before, after)['stop'])
        # Old gate calls .21s stochastic windows regressed against 1.065s mean.
        # Here a population mismatch must be rejected, never a learning verdict.
        after['protocol']['sampling'] = 'stochastic'
        with self.assertRaises(ValueError):
            compare_frozen(before, after)

    def test_equal_exposure_keeps_additional_episodes_and_censored_residuals(self):
        from green_wheels.evaluation import EpisodeExposure
        data = EpisodeExposure(2, 5, 1.)
        for step in range(5):
            data.record([step in (0, 2), step == 3], [step in (0, 2), False],
                        [False, step == 3], [False, False])
        result = data.finish({})
        self.assertEqual(result['first'][0]['duration_s'], 1.)
        self.assertEqual(result['first'][1]['duration_s'], 4.)
        self.assertEqual(len(result['completed']), 3)
        self.assertEqual(result['censored_s'], [2., 1.])
        self.assertEqual(result['exposure_env_s'], 10.)
        self.assertEqual(result['terminal_count'], 3)

    def test_real_matched_regression_stops_and_malformed_denominator_rejects(self):
        from green_wheels.evaluation import compare_frozen
        before, after = self.report(1.2), self.report(.5)
        self.assertTrue(compare_frozen(before, after)['stop'])
        for key, value in [('first', after['first'][:-1]), ('exposure_env_s', 319.),
                           ('censored_s', [-1.]*64)]:
            bad = copy.deepcopy(after); bad[key] = value
            with self.assertRaises(ValueError):
                compare_frozen(before, bad)
        for key in ('seed', 'initial_state', 'layout', 'normalization', 'contract'):
            bad = copy.deepcopy(after); bad['protocol'][key] = 'different'
            with self.assertRaises(ValueError):
                compare_frozen(before, bad)

    def test_survivors_are_censored_once_not_missing_or_counted_as_falls(self):
        from green_wheels.evaluation import EpisodeExposure
        data = EpisodeExposure(2, 2, .5)
        data.record([True, False], [False]*2, [True, False], [False]*2)
        data.record([False, False], [False]*2, [False]*2, [False]*2)
        result = data.finish({})
        self.assertTrue(result['first'][1]['survived'])
        self.assertEqual(result['first'][1]['duration_s'], 1.)
        self.assertEqual(result['terminal_count'], 1)
        self.assertEqual(result['censored_s'], [.5, 1.])
        with self.assertRaises(ValueError):
            data.record([False]*2, [False]*2, [False]*2, [False]*2)

    def test_unclassified_terminal_and_failure_timeout_cannot_enter_evaluation(self):
        from green_wheels.evaluation import EpisodeExposure
        for flags in (([True], [False], [False], [False]),
                      ([True], [False], [True], [True])):
            with self.assertRaises(ValueError):
                EpisodeExposure(1, 1, .01).record(*flags)

    def test_expanded_velocity_cannot_fall_back_to_incomparable_legacy_gate(self):
        from types import SimpleNamespace
        from green_wheels.train import validate_evaluation_protocol
        config = dict(mode='train', wheel_control='velocity-v1', iterations=128,
                      matched_evaluation=False, checkpoint=None, safe_terminal=True,
                      balance_objective='legacy', entropy_coef=0., stage='stand', actor_transfer=False)
        with self.assertRaises(ValueError):
            validate_evaluation_protocol(SimpleNamespace(**config))
        config.update(matched_evaluation=True, checkpoint='compatible.pt')
        validate_evaluation_protocol(SimpleNamespace(**config))
        for bad in ({'checkpoint':None}, {'safe_terminal':False}, {'balance_objective':'lateral-v1'},
                    {'entropy_coef':.005}, {'stage':'translate'}, {'actor_transfer':True}):
            with self.assertRaises(ValueError):
                validate_evaluation_protocol(SimpleNamespace(**dict(config, **bad)))

    def test_larger_training_population_cannot_be_compared_as_frozen_eval(self):
        from green_wheels.evaluation import compare_frozen
        for count in (128, 256):
            with self.assertRaises(ValueError):
                compare_frozen(self.report(count=64), self.report(count=count))
