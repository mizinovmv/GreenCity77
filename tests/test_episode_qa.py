"""Independent public-contract checks for issue #12; no simulator imports."""
import unittest
from dataclasses import replace

from green_factory.episode import EpisodeMonitor, Observation, ToolObservation

IDS = ('handTool_hammer_rubberMallet_a01', 'handTool_pliers_combination_a01',
       'handTool_screwdriver_phillips_ph2_a01', 'handTool_wrench_adjustable_a01')


def sample(**changes):
    tool = ToolObservation((2., -4., 1.), (3., -2., 2.), True, (0., 0., 0.), (0., 0., 0.))
    return replace(Observation((16., 28.), False, False, .2,
                               {key: tool for key in reversed(IDS)}), **changes)


def monitor():
    result = EpisodeMonitor(crate_min_C=(2., -4., 1.), crate_max_C=(3., -2., 2.),
                            dwell_s=.5, linear_limit=.02, angular_limit=.1)
    result.reset('a', (10., 20.))
    return result


class IndependentEpisodeQA(unittest.TestCase):
    def test_phase_gate_net_displacement_and_round_up(self):
        m = monitor()
        for xy in ((13., 20.), (10., 20.), (13., 20.), (10., 20.), (15.99, 28.)):
            self.assertEqual(m.update('a', sample(base_xy_E=xy)).phase, 'walk')
        self.assertEqual(m.update('a', sample()).consecutive_steps, 0)  # 6-8-10 triangle
        for expected in (1, 2, 3, 3):
            state = m.update('a', sample(base_xy_E=(10., 20.)))
            self.assertEqual(state.consecutive_steps, expected)
            self.assertEqual(state.success, expected == 3)

    def test_every_tool_and_face_release_norm_and_streak_restart(self):
        good = sample()
        tool = good.tools[IDS[0]]
        variants = [replace(tool, released=False),
                    replace(tool, linear_velocity_W=(.015, .015, 0.)),
                    replace(tool, angular_velocity_W=(.08, .08, 0.)),
                    replace(tool, linear_velocity_W=(.02, 0., 0.)),
                    replace(tool, angular_velocity_W=(0., 0., .1))]
        for axis in range(3):
            for field, delta in (('min_C', -.001), ('max_C', .001)):
                extent = list(getattr(tool, field))
                extent[axis] += delta
                variants.append(replace(tool, **{field: tuple(extent)}))
        for key in IDS:
            for bad in variants:
                with self.subTest(tool=key, bad=bad):
                    m = monitor()
                    for _ in range(4):
                        state = m.update('a', good)
                    self.assertTrue(state.success)  # inclusive full bounds, crate-local
                    state = m.update('a', replace(good, tools={**good.tools, key: bad}))
                    self.assertEqual((state.success, state.consecutive_steps), (False, 0))
                    for expected in (False, False, True):
                        self.assertEqual(m.update('a', good).success, expected)

    def test_no_individual_tool_completion_history(self):
        m = monitor()
        m.update('a', sample())
        for key in IDS * 2:
            tools = dict(sample().tools)
            tools[key] = replace(tools[key], released=False)
            self.assertFalse(m.update('a', sample(tools=tools)).success)
        self.assertFalse(m.update('a', sample()).success)

    def test_invalid_flags_data_and_dt_fail_closed_until_reset(self):
        good = sample()
        cases = [replace(good, **{flag: value}) for flag in ('fallen', 'forbidden_motion')
                 for value in (True, None, 0, 1)]
        cases += [sample(dt_s=x) for x in (0., -.2, float('nan'), float('inf'), .1)]
        cases += [sample(base_xy_E=(float('inf'), 0.)), sample(tools={}), None]
        for field in ('min_C', 'max_C', 'linear_velocity_W', 'angular_velocity_W'):
            for value in (float('nan'), float('inf'), -float('inf')):
                tool = replace(good.tools[IDS[0]], **{field: (value, 0., 0.)})
                cases.append(sample(tools={**good.tools, IDS[0]: tool}))
        for bad in cases:
            with self.subTest(bad=bad):
                m = monitor()
                m.update('a', good)
                state = m.update('a', bad)
                self.assertEqual((state.phase, state.success), ('failed', False))
                self.assertEqual(m.update('a', good).phase, 'failed')
                m.reset('a', (10., 20.))
                for _ in range(4):
                    state = m.update('a', good)
                self.assertTrue(state.success)

    def test_reset_isolates_origin_dt_failure_and_dwell(self):
        m = monitor()
        m.reset('b', (16., 28.))
        for _ in range(4):
            a = m.update('a', sample())
            self.assertEqual(m.update('b', sample(dt_s=.1)).phase, 'walk')
        self.assertTrue(a.success)
        m.update('b', sample(dt_s=.1, fallen=True))
        self.assertTrue(m.update('a', sample()).success)
        m.reset('b', (0., 0.))
        self.assertEqual(m.update('b', sample(dt_s=.5)).consecutive_steps, 0)
        m.reset('a', (16., 28.))
        self.assertTrue(m.update('b', sample(dt_s=.5)).success)
        self.assertEqual(m.update('a', sample(dt_s=.1)).phase, 'walk')
