import math
import unittest
from xml.etree.ElementTree import fromstring

import numpy as np

from green_city.curb import (BOX_SIGNS, FOOT_NAMES, CurbApproach, clearance_at_edge,
                             curb_start, foot_box_vertices, guard_root_writes)
from green_city.street_slice import load_layout


class CurbTest(unittest.TestCase):
    def test_clearance_is_measured_on_edge_plane_during_pitch(self):
        corners = BOX_SIGNS * [.1, .05, .004]
        pitch = math.pi / 6
        rotation = np.array([[math.cos(pitch), 0., math.sin(pitch)], [0., 1., 0.],
                             [-math.sin(pitch), 0., math.cos(pitch)]])
        corners = corners @ rotation.T + [4., 0., .13]
        self.assertAlmostEqual(clearance_at_edge(corners, 4., .1), .03 - .004 / math.cos(pitch))
        self.assertIsNone(clearance_at_edge(corners, 4.5, .1))
        self.assertAlmostEqual(clearance_at_edge(corners, 4., .14), -.01 - .004 / math.cos(pitch))

    def test_attempt_keeps_separate_clearance_for_each_foot(self):
        links = ''.join(
            f'<link name="{name}"><collision><origin xyz="0.055 0 -0.0411"/>'
            '<geometry><box size="0.2 0.106 0.008"/></geometry></collision>'
            '<collision><geometry><mesh filename="ankle.stl"/></geometry></collision></link>'
            for name in FOOT_NAMES
        )
        vertices = foot_box_vertices(fromstring(f'<robot>{links}</robot>'))
        route = CurbApproach(curb_start(load_layout()), vertices)
        ground, raised = [3.9, .1, .125, 0., 0., 0., 1.], [3.6, -.1, .2, 0., 0., 0., 1.]
        route.sample(.1, [ground, raised], .9, -1.)
        result = route.metrics()
        self.assertAlmostEqual(result['sole_min_clearance_m'][FOOT_NAMES[0]], -.0201)
        self.assertIsNone(result['sole_min_clearance_m'][FOOT_NAMES[1]])
        self.assertAlmostEqual(result['sole_distance_to_edge_m'][FOOT_NAMES[1]], .245)
        self.assertAlmostEqual(result['sole_height_at_closest_m'][FOOT_NAMES[1]], .0549)
        raised[0] = 3.9
        route.sample(.11, [ground, raised], .9, -1.)
        self.assertAlmostEqual(route.metrics()['sole_min_clearance_m'][FOOT_NAMES[1]], .0549)
        self.assertTrue(route.sample(.111, [ground, ground], .549, -1.))
        self.assertFalse(route.sample(.112, [ground, ground], .9, -1.))
        self.assertAlmostEqual(route.metrics()['sole_min_clearance_m'][FOOT_NAMES[1]], .0549)
        self.assertEqual(route.metrics()['fall_time_s'], .111)

    def test_velocity_commands_latch_stop_and_root_writes_are_guarded(self):
        route = CurbApproach(curb_start(load_layout()), None)
        pose = [0., .25, .9, 0., 0., 0., 1.]
        self.assertEqual(route.command(pose, 0., walking=False)['lin_vel_x'], 0.)
        self.assertLess(route.command(pose, 1., walking=True)['ang_vel_z'], 0.)
        pose[0] = route.stop_x
        self.assertEqual(route.command(pose, 11., walking=True)['lin_vel_x'], 0.)
        pose[0] -= .1
        self.assertEqual(route.command(pose, 12., walking=True)['lin_vel_x'], 0.)
        self.assertEqual(route.stopped_at, 11.)

        class Robot:
            def write_root_state_to_sim_index(self):
                return None

        robot = Robot()
        guard_root_writes(robot)
        with self.assertRaisesRegex(RuntimeError, 'Root write attempted'):
            robot.write_root_state_to_sim_index()

    def test_delayed_landing_can_complete_and_interrupted_hold_restarts(self):
        layout = curb_start(load_layout())
        route = CurbApproach(layout, None)
        route.command([route.stop_x, 0., .9, 0., 0., 0., 1.], 10., walking=True)
        feet = [route.stop_x, .1, .145, route.stop_x, -.1, .145]
        row = dict(sim_time_s=10.9, foot_pos=feet, contact_force=[250., 250.])
        self.assertFalse(route.hold_complete(row, layout))
        self.assertFalse(route.hold_complete({**row, 'sim_time_s': 11.3, 'contact_force': [250., 0.]}, layout))
        self.assertFalse(route.hold_complete({**row, 'sim_time_s': 11.5}, layout))
        self.assertTrue(route.hold_complete({**row, 'sim_time_s': 12.5}, layout))
