import math
import unittest
from green_wheels.evaluation import score_segment


class WheelEvaluationTests(unittest.TestCase):
    def rows(self, vx=.5, seconds=24.):
        return [dict(time=i*.01, vx=vx, yaw=0., speed=abs(vx), displacement=vx*i*.01, fall=False)
                for i in range(round(seconds/.01)+1)]

    def test_straight_requires_real_signed_progress(self):
        self.assertTrue(score_segment(self.rows(), (.5, 0.), straight=True)['pass'])
        self.assertTrue(score_segment(self.rows(-.5), (-.5, 0.), straight=True)['pass'])
        rows = self.rows()
        for r in rows:
            r['displacement'] = 0.
        self.assertFalse(score_segment(rows, (.5, 0.), straight=True)['pass'])

    def test_fall_is_not_hidden_by_good_tracking(self):
        rows = self.rows(); rows[500]['fall'] = True
        self.assertFalse(score_segment(rows, (.5, 0.), straight=True)['pass'])

    def test_stop_requires_full_continuous_second(self):
        self.assertTrue(score_segment(self.rows(0., 1.), (0., 0.), stop=True)['pass'])
        self.assertFalse(score_segment(self.rows(0., .99), (0., 0.), stop=True)['pass'])
        rows = self.rows(0., 2.); rows[-25]['speed'] = .11
        self.assertFalse(score_segment(rows, (0., 0.), stop=True)['pass'])

    def test_sparse_samples_cannot_prove_continuous_stop(self):
        self.assertFalse(score_segment(self.rows(0., 1.)[::100], (0., 0.), stop=True)['pass'])

    def test_lateral_slip_counts_in_planar_speed_error(self):
        rows = self.rows()
        for row in rows:
            row['speed'] = math.sqrt(1.25)  # vx=.5, lateral velocity=1.
        self.assertFalse(score_segment(rows, (.5, 0.), straight=True)['pass'])

    def test_negative_planar_speed_cannot_pass_stop(self):
        rows = self.rows(0., 1.)
        for row in rows:
            row['speed'] = -1.
        self.assertFalse(score_segment(rows, (0., 0.), stop=True)['pass'])

    def test_bad_data_cannot_pass(self):
        rows = self.rows(); rows[-1]['vx'] = math.nan
        self.assertFalse(score_segment(rows, (.5, 0.))['pass'])
        rows = self.rows(); rows[-1]['time'] = rows[-2]['time']
        self.assertFalse(score_segment(rows, (.5, 0.))['pass'])


if __name__ == '__main__':
    unittest.main()
