import unittest
import sys
from types import SimpleNamespace
import numpy as np
import pytest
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


def test_single_environment_sets_physics_threads_without_overriding_kit_args():
    from green_diagnostic.run import diagnostic_kit_args
    setting = '--/persistent/physics/numThreads'
    assert diagnostic_kit_args(1, '') == setting + '=0'
    other = '--/renderer/multiGpu/enabled=false'
    assert diagnostic_kit_args(1, other) == other + ' ' + setting + '=0'
    for value in ('0', '4'):
        explicit = other + ' ' + setting + '=' + value
        assert diagnostic_kit_args(1, explicit) == explicit
        assert diagnostic_kit_args(1, diagnostic_kit_args(1, explicit)) == explicit
    similar = setting + 'Extra=4'
    assert diagnostic_kit_args(1, similar) == similar + ' ' + setting + '=0'
    for count in (2, 100):
        for original in ('', other, setting + '=4'):
            assert diagnostic_kit_args(count, original) == original


@pytest.mark.parametrize('count,kit_args,expected', [
    (1, '', '--/persistent/physics/numThreads=0'),
    (1, '--/persistent/physics/numThreads=4', '--/persistent/physics/numThreads=4'),
    (2, '--/renderer/multiGpu/enabled=false', '--/renderer/multiGpu/enabled=false'),
    (100, '', ''),
])
def test_cli_passes_physics_threads_to_launcher(monkeypatch, tmp_path, count, kit_args, expected):
    from green_diagnostic.run import main

    def add_args(parser):
        parser.add_argument('--device')
        parser.add_argument('--kit_args', default='')

    def launch(cfg, args):
        assert cfg.scene.num_envs == count
        assert args.kit_args == expected
        raise RuntimeError('launcher reached')

    modules = {
        'isaaclab.app': SimpleNamespace(add_launcher_args=add_args, launch_simulation=launch),
        'green_locomotion.wbc_task': SimpleNamespace(
            GreenWBCCfg=lambda: SimpleNamespace(scene=SimpleNamespace()), make_env=None),
        'green_locomotion.wbc_policy': SimpleNamespace(NativeGreenWBC=None),
        'torch': SimpleNamespace(),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, 'argv', ['diagnostic', '--num_envs', str(count), '--kit_args=' + kit_args])
    with pytest.raises(RuntimeError, match='^launcher reached$'):
        main()
