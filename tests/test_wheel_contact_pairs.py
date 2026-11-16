import unittest

from green_wheels.contact_pairs import contact_points


class ContactPointsTest(unittest.TestCase):
    def test_uses_only_pair_slice_and_keeps_impulse_units(self):
        rows = contact_points([[999.], [3.]], [[9., 9., 9.], [1., 2., 0.]],
                              [[0., 0., 1.]]*2, [[99.], [-.002]], 1, 1)
        self.assertEqual(rows, [{'normal_impulse_ns': 3., 'point_w': [1., 2., 0.],
                                'normal_w': [0., 0., 1.], 'separation_m': -.002}])
        self.assertEqual(contact_points([], [], [], [], 0, 999), [])

    def test_rejects_truncated_or_nonfinite_live_pair(self):
        with self.assertRaises(ValueError):
            contact_points([[1.]], [[0., 0., 0.]], [[0., 0., 1.]], [[0.]], 2, 0)
        with self.assertRaises(ValueError):
            contact_points([[float('nan')]], [[0., 0., 0.]], [[0., 0., 1.]], [[0.]], 1, 0)


if __name__ == '__main__':
    unittest.main()
