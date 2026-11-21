import unittest

from green_diagnostic.scenarios import scenarios, settled_index


class GreenScenarioTests(unittest.TestCase):
    def test_catalog_covers_turn_stop_push_and_step(self):
        cases = scenarios()
        self.assertEqual(len(cases), 20)
        kinds = [case['kind'] for case in cases.values()]
        self.assertEqual({kind: kinds.count(kind) for kind in set(kinds)}, {'turn': 6, 'stop': 2, 'push': 8, 'step': 4})
        self.assertEqual(cases['step-8cm']['height'], .08)
        self.assertEqual(cases['push-side-60']['axis'], (0., 1., 0.))

    def test_settled_index_requires_a_full_quiet_window(self):
        self.assertEqual(settled_index([.2, .01, .2] + [.01] * 25), 3)
        self.assertIsNone(settled_index([.01] * 24))
        self.assertIsNone(settled_index([.01] * 24 + [.2] + [.01] * 24))
