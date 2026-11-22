import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from green_train import terrain

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'run_green_training.sh'
HAS_TORCH = importlib.util.find_spec('torch') is not None


def launch(*args, run_root=None, **env):
    with tempfile.TemporaryDirectory() as work:
        environment = {**os.environ, 'GREEN_RUN_ROOT': run_root or os.path.join(work, 'run'),
                       'GREEN_ARENA_RUNTIME': os.path.join(work, 'missing-runtime'), **env}
        result = subprocess.run(['bash', str(SCRIPT), *args], env=environment, capture_output=True, text=True, timeout=30)
        return result, Path(environment['GREEN_RUN_ROOT'])


class LauncherTest(unittest.TestCase):
    def test_shell_syntax(self):
        subprocess.run(['bash', '-n', str(SCRIPT)], check=True)

    def test_runs_the_unified_trainer(self):
        text = SCRIPT.read_text()
        self.assertIn('-m green_train.train', text)
        self.assertNotIn('green_locomotion.run', text)

    def test_requires_arguments_and_iterations(self):
        self.assertEqual(launch()[0].returncode, 64)
        result, run = launch('--num_envs', '512')
        self.assertEqual(result.returncode, 64)
        self.assertIn('--iterations', result.stderr)
        self.assertFalse(run.exists())

    def test_evaluation_replaces_iterations(self):
        result, run = launch('--evaluate', '1500')
        self.assertEqual(result.returncode, 69)
        self.assertFalse(run.exists())

    def test_refuses_options_owned_by_the_launcher(self):
        for option in ('--output', '--device=cpu', '--visualizer'):
            result, run = launch('--iterations', '5', option, 'x')
            self.assertEqual(result.returncode, 64, option)
            self.assertFalse(run.exists())

    def test_never_reuses_a_run_directory(self):
        with tempfile.TemporaryDirectory() as old:
            marker = Path(old) / 'train.log'
            marker.write_text('previous run')
            result, _ = launch('--iterations', '5', run_root=old)
            self.assertEqual(result.returncode, 73)
            self.assertEqual(marker.read_text(), 'previous run')

    def test_missing_runtime_stops_before_creating_the_run(self):
        result, run = launch('--iterations', '5')
        self.assertEqual(result.returncode, 69)
        self.assertFalse(run.exists())


class CurriculumTest(unittest.TestCase):
    def test_levels_move_by_walked_distance_and_falls(self):
        distance = np.array([3.5, 2., .5, .5])
        fallen = np.array([False, False, True, False])
        up, down = terrain.level_changes(distance, fallen)
        self.assertEqual(up.tolist(), [True, False, False, False])
        self.assertEqual(down.tolist(), [False, False, True, False])

    def test_only_last_columns_are_stairs(self):
        columns = np.arange(terrain.TERRAIN_COLUMNS)
        self.assertEqual(int(terrain.is_step_column(columns).sum()), terrain.TERRAIN_COLUMNS - terrain.FLAT_COLUMNS)


@unittest.skipUnless(HAS_TORCH, 'needs torch from the mlrig runtime')
class SingleStanceRewardTest(unittest.TestCase):
    def reward(self, contact, air, command=(.5, 0.)):
        import torch
        from green_train.rewards import single_stance
        return single_stance(torch, torch.tensor([contact]), torch.tensor([air]), torch.tensor([command])).item()

    def test_rewards_one_foot_in_the_air(self):
        self.assertAlmostEqual(self.reward((.3, 0.), (0., .25)), .25, places=6)

    def test_double_support_and_flight_earn_nothing(self):
        self.assertEqual(self.reward((.3, .2), (0., 0.)), 0.)
        self.assertEqual(self.reward((0., 0.), (.1, .1)), 0.)

    def test_long_swing_is_capped(self):
        from green_train.rewards import SINGLE_STANCE_MAX_S
        self.assertAlmostEqual(self.reward((1.5, 0.), (0., 1.2)), SINGLE_STANCE_MAX_S, places=6)

    def test_standing_command_earns_nothing(self):
        self.assertEqual(self.reward((.3, 0.), (0., .25), command=(0., .05)), 0.)


if __name__ == '__main__':
    unittest.main()
