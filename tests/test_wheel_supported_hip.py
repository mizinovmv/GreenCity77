"""Fixed residual dispatch and first-attempt matched validity, independent of simulator."""
import unittest
from green_wheels.supported_hip import dispatch, summarize

NAMES = ['left_hip_roll_joint', 'right_hip_roll_joint'] + [f'joint{i}' for i in range(39)]


class SupportedHipTests(unittest.TestCase):
    def test_temporal_channels_bounds_and_nonfinite(self):
        raw = [[0.2]*43, [0.99]*43]
        self.assertEqual(dispatch(raw, NAMES, 79, 1)[0], raw[0])
        during = dispatch(raw, NAMES, 80, 1)
        self.assertEqual(during[0][:3], [0.25, 0.25, 0.2])
        self.assertEqual(during[1][:3], [1., 1., .99])
        self.assertEqual(dispatch(raw, NAMES, 89, -1)[0][:3], [.15000000000000002]*2+[.2])
        self.assertEqual(dispatch(raw, NAMES, 90, 1)[0], raw[0])
        self.assertEqual(raw[1][0], .99)
        shuffled = NAMES[2:] + NAMES[:2]
        selected = dispatch([[0.]*43], shuffled, 80, -1)[0]
        self.assertEqual(selected[:39], [0.]*39)
        self.assertEqual(selected[39:], [-.05, -.05, 0., 0.])
        self.assertEqual(dispatch([[2.]*43], NAMES, 81, -1)[0], [1.]*43)
        raw[0][4] = float('nan')
        with self.assertRaises(ValueError): dispatch(raw, NAMES, 0, 0)
        with self.assertRaises(ValueError): dispatch([[0.]*42], NAMES, 80, 1)
        with self.assertRaises(ValueError): dispatch([[0.]*43], ['bad']*41, 80, 1)

    def arms(self):
        arms = []
        for sign in (0, 1, -1):
            rows = []
            for k in range(120):
                rows.append(dict(control=k, done=[False]*8, force_z=[[30., 40.] for _ in range(8)],
                    omega_x=[-.06*sign if k >= 80 else 0. for _ in range(8)],
                    state=[[1., 2.] for _ in range(8)]))
            arms.append(dict(rows=rows, initial=[[0.] for _ in range(8)]))
        return arms

    def test_pair_masks_do_not_borrow_reset_endpoint_or_neighbor(self):
        arms = self.arms()
        # Huge post-reset response cannot rescue environment0; neighbors remain independent.
        arms[1]['rows'][85]['done'][0] = True
        arms[1]['rows'][89]['omega_x'][0] = -99.
        arms[2]['rows'][79]['force_z'][1][1] = 20.
        result = summarize(arms)
        self.assertEqual(result['decision'], 'PASS')
        self.assertEqual(result['valid_pairs'], 6)
        self.assertIsNone(result['pairs'][0]['half_difference'])
        self.assertIsNone(result['pairs'][1]['half_difference'])
        self.assertAlmostEqual(result['median_abs_half_difference'], .06)
        arms[1]['rows'][5]['state'][2][0] += .001
        result = summarize(arms)
        self.assertEqual(result['decision'], 'FAIL')
        self.assertEqual(result['valid_pairs'], 5)
        self.assertFalse(result['pairs'][2]['same_prefix'])

    def test_incomplete_and_nonfinite_do_not_form_pairs(self):
        arms = self.arms()
        arms[2]['rows'].pop()
        self.assertEqual(summarize(arms)['valid_pairs'], 0)
        arms = self.arms()
        arms[1]['rows'][89]['omega_x'][3] = float('inf')
        self.assertFalse(summarize(arms)['pairs'][3]['valid'])
        arms = self.arms()
        for e in range(4): arms[1]['rows'][89]['omega_x'][e] = .06
        self.assertEqual(summarize(arms)['decision'], 'FAIL')
