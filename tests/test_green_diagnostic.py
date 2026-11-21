import unittest
import numpy as np
from green_diagnostic.evidence import compare_neighbors, batch_result


class DiagnosticBehavior(unittest.TestCase):
    def test_selected_reset_cannot_hide_neighbor_action_or_clock_mutation(self):
        before = {'pose': np.arange(12).reshape(3, 4), 'actions': np.ones((3, 2)),
                  'counts': np.array([10, 11, 12]), 'clock': np.array(50)}
        after = {k: v.copy() for k, v in before.items()}
        after['pose'][0] = 0
        after['counts'][0] = 0
        self.assertTrue(compare_neighbors(before, after, 0)['pass'])
        after['actions'][2, 1] = 0
        self.assertFalse(compare_neighbors(before, after, 0)['pass'])
        after['actions'][2, 1] = 1
        after['clock'] += 1
        self.assertFalse(compare_neighbors(before, after, 0)['pass'])

    def test_batch_keeps_failed_rows_in_denominator(self):
        result = batch_result([{'walking_success': True}, {'walking_success': False}], 2)
        self.assertEqual(result['success_rate'], .5)
        self.assertFalse(result['all_walked_10m'])
        with self.assertRaises(ValueError):
            batch_result([{'walking_success': True}], 100)

    def test_contact_isolation_rejects_touching_or_invalid_envelopes(self):
        from green_diagnostic.evidence import separated_envelopes
        self.assertTrue(separated_envelopes([[0, 0, 0], [3, 0, 0]], [[1, 1, 1], [4, 1, 1]]))
        self.assertFalse(separated_envelopes([[0, 0, 0], [1, 0, 0]], [[1, 1, 1], [2, 1, 1]]))
        self.assertFalse(separated_envelopes([[float('nan'), 0, 0]], [[1, 1, 1]]))


def test_single_environment_defaults_to_cpu_but_preserves_explicit_device():
    from green_diagnostic.run import diagnostic_device
    assert diagnostic_device(1, None) == 'cpu'
    assert diagnostic_device(2, None) == 'cuda:0'
    assert diagnostic_device(100, None) == 'cuda:0'
    assert diagnostic_device(1, 'cuda:0') == 'cuda:0'
    assert diagnostic_device(100, 'cpu') == 'cpu'
