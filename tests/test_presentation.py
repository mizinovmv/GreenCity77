"""Presentation must reject anything that could change physics or playback time."""
import unittest
from green_presentation.profile import load_profile, frame_physics_time, changed_paths


class PresentationTests(unittest.TestCase):
    def test_unknown_physics_field_rejected(self):
        with self.assertRaises(ValueError):
            load_profile({'name': 'test', 'camera': {}, 'lights': [], 'floor': {},
                          'background': [], 'mass': 1})

    def test_configuration_diff_catches_controller_changes(self):
        before = {'scene': {'robot': {'mass': 80}, 'sky_light': 700}, 'seed': 17}
        after = {'scene': {'robot': {'mass': 79}, 'sky_light': 1400}, 'seed': 43}
        self.assertEqual(set(changed_paths(before, after)),
                         {'scene.robot.mass', 'scene.sky_light', 'seed'})

    def test_native_frame_time(self):
        self.assertAlmostEqual(frame_physics_time(99, step_dt=.02, stride=2), 4.)
        with self.assertRaises(ValueError):
            frame_physics_time(-1, step_dt=.02, stride=2)


if __name__ == '__main__':
    unittest.main()
