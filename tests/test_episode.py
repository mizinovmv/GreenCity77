import unittest
from dataclasses import replace

from green_factory.episode import EpisodeMonitor, Observation, ToolObservation, TOOL_IDS


def observation(**changes):
    tool = ToolObservation((-0.1, -0.1, 0.1), (0.1, 0.1, 0.2), True,
                           (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    return replace(Observation((10.0, 0.0), False, False, 0.25,
                               {name: tool for name in TOOL_IDS}), **changes)


class EpisodeTests(unittest.TestCase):
    def setUp(self):
        self.monitor = EpisodeMonitor(crate_min_C=(-0.5, -0.5, 0.0),
                                      crate_max_C=(0.5, 0.5, 0.5),
                                      dwell_s=0.5, linear_limit=0.02, angular_limit=0.1)
        self.monitor.reset(0, (0.0, 0.0))

    def test_walk_gate_and_simultaneous_dwell(self):
        for _ in range(4):
            self.assertEqual(self.monitor.update(0, observation(base_xy_E=(9.99, 0.0))).phase,
                             'walk')
        self.assertFalse(self.monitor.update(0, observation()).success)
        self.assertFalse(self.monitor.update(0, observation()).success)
        self.assertTrue(self.monitor.update(0, observation()).success)

    def test_positive_dwell_handles_extreme_finite_time_ratios(self):
        for dwell, dt in ((5e-324, 2.0), (1.0, 5e-324)):
            with self.subTest(dwell=dwell, dt=dt):
                monitor = EpisodeMonitor(crate_min_C=(-0.5, -0.5, 0.0),
                                         crate_max_C=(0.5, 0.5, 0.5),
                                         dwell_s=dwell, linear_limit=0.02, angular_limit=0.1)
                monitor.reset(0, (0.0, 0.0))
                good = observation(dt_s=dt)
                monitor.update(0, good)
                for bad_tool in (replace(good.tools[TOOL_IDS[0]], released=False),
                                 replace(good.tools[TOOL_IDS[0]], max_C=(0.6, 0.1, 0.2))):
                    bad = replace(good, tools={**good.tools, TOOL_IDS[0]: bad_tool})
                    state = monitor.update(0, bad)
                    self.assertFalse(state.success)
                    self.assertEqual(state.consecutive_steps, 0)
                state = monitor.update(0, good)
                self.assertEqual(state.consecutive_steps, 1)
                self.assertEqual(state.success, dwell < dt)

    def settled(self, env_id=0):
        for _ in range(3):
            state = self.monitor.update(env_id, observation())
        self.assertTrue(state.success)

    def test_hand_extent_speed_and_fallout_clear_dwell(self):
        tool = observation().tools[TOOL_IDS[0]]
        cases = [replace(tool, released=False), replace(tool, min_C=(-0.51, 0.0, 0.1)),
                 replace(tool, max_C=(0.51, 0.1, 0.2)),
                 replace(tool, min_C=(-0.1, -0.51, 0.1)),
                 replace(tool, max_C=(0.1, 0.51, 0.2)),
                 replace(tool, min_C=(-0.1, -0.1, -0.01)),
                 replace(tool, max_C=(0.1, 0.1, 0.51)),
                 replace(tool, linear_velocity_W=(0.02, 0.0, 0.0)),
                 replace(tool, angular_velocity_W=(0.0, 0.1, 0.0))]
        for bad in cases:
            with self.subTest(bad=bad):
                self.monitor.reset(0, (0.0, 0.0))
                self.settled()
                tools = dict(observation().tools)
                tools[TOOL_IDS[0]] = bad
                state = self.monitor.update(0, observation(tools=tools))
                self.assertFalse(state.success)
                self.assertEqual(state.consecutive_steps, 0)
                self.assertFalse(self.monitor.update(0, observation()).success)
                self.assertTrue(self.monitor.update(0, observation()).success)

    def test_tools_do_not_accumulate_individual_completion(self):
        self.monitor.update(0, observation())
        for name in reversed(TOOL_IDS):
            tools = dict(reversed(list(observation().tools.items())))
            tools[name] = replace(tools[name], released=False)
            self.assertFalse(self.monitor.update(0, observation(tools=tools)).success)
        self.assertFalse(self.monitor.update(0, observation()).success)
        self.assertTrue(self.monitor.update(0, observation()).success)

    def test_failure_is_sticky_until_reset(self):
        for field in ('fallen', 'forbidden_motion'):
            self.monitor.reset(0, (0.0, 0.0))
            self.settled()
            self.assertEqual(self.monitor.update(0, observation(**{field: True})).phase, 'failed')
            self.assertEqual(self.monitor.update(0, observation()).phase, 'failed')
            self.monitor.reset(0, (0.0, 0.0))
            self.settled()

    def test_missing_nonfinite_and_bad_dt_cannot_succeed(self):
        tool = observation().tools[TOOL_IDS[0]]
        bad_tools = [replace(tool, min_C=(float('nan'), 0.0, 0.0)),
                     replace(tool, max_C=(0.0, float('inf'), 0.0)),
                     replace(tool, released=None), replace(tool, min_C=None),
                     replace(tool, linear_velocity_W=(float('inf'), 0.0, 0.0)),
                     replace(tool, angular_velocity_W=(0.0, float('nan'), 0.0)),
                     replace(tool, min_C=(0.3, 0.3, 0.3))]
        cases = [observation(base_xy_E=(float('nan'), 0.0)),
                 observation(fallen=None), observation(forbidden_motion=None),
                 observation(tools={}), observation(base_xy_E=None), observation(dt_s=0.0),
                 observation(dt_s=-0.1), observation(dt_s=float('inf')),
                 observation(dt_s=float('nan')), observation(dt_s=0.5)]
        for bad in bad_tools:
            tools = dict(observation().tools)
            tools[TOOL_IDS[0]] = bad
            cases.append(observation(tools=tools))
        for bad in cases:
            with self.subTest(bad=bad):
                self.monitor.reset(0, (0.0, 0.0))
                self.settled()
                self.assertEqual(self.monitor.update(0, bad).phase, 'failed')

    def test_two_environments_reset_and_horizontal_distance(self):
        self.monitor.reset(1, (100.0, 20.0))
        self.settled()
        self.assertEqual(self.monitor.update(1, observation(base_xy_E=(106.0, 28.0))).phase,
                         'collect')
        self.monitor.reset(0, (10.0, 0.0))
        self.assertFalse(self.monitor.update(1, observation()).success)
        self.assertTrue(self.monitor.update(1, observation()).success)
        self.assertEqual(self.monitor.update(0, observation()).phase, 'walk')
        self.assertEqual(self.monitor.update(0, observation(base_xy_E=(20.0, 0.0))).phase,
                         'collect')


if __name__ == '__main__':
    unittest.main()
