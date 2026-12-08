from hashlib import sha256
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from green_city import run_green_city_77_ as city
from green_locomotion import courier_residual


@pytest.mark.parametrize(('options', 'error'), [
    (['--record-support-trace'], '--record-support-trace requires --record-poses'),
    (['--courier-residual', 'courier.pt'], '--courier-residual requires --shared-motor'),
    (['--courier-residual-scale', '0'], '--courier-residual-scale requires --courier-residual'),
    (['--courier-residual', 'courier.pt', '--courier-residual-scale', 'nan'],
     '--courier-residual-scale must be in [0, 1]'),
])
def test_courier_options_reject_invalid_settings(options, error, monkeypatch, capsys):
    app = SimpleNamespace(add_launcher_args=lambda _parser: None, launch_simulation=None)
    monkeypatch.setitem(sys.modules, 'isaaclab.app', app)
    monkeypatch.setattr(sys, 'argv', ['city', *options])

    with pytest.raises(SystemExit, match='2'):
        city.main()
    assert error in capsys.readouterr().err


def assignment(name, duty, running=False):
    return SimpleNamespace(route=SimpleNamespace(name=name, duty=duty), running=running)


def setup_checkpoint(tmp_path, monkeypatch, base_sha256):
    path = tmp_path / 'courier.pt'
    path.write_bytes(b'courier checkpoint')
    calls = []

    def infer(observation):
        calls.append('infer')
        return 2. * observation

    def load(source, map_location, _extra_files):
        assert source.read() == b'courier checkpoint'
        assert map_location == 'cpu'
        _extra_files['courier-residual.json'] = json.dumps({'shared_motor_sha256': base_sha256}).encode()
        return SimpleNamespace(eval=lambda: infer)

    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(clamp=np.clip, jit=SimpleNamespace(load=load)))
    return path, calls


def test_courier_residual_changes_only_the_selected_native_row(tmp_path, monkeypatch):
    base_sha256 = 'd' * 64
    checkpoint, calls = setup_checkpoint(tmp_path, monkeypatch, base_sha256)
    assignments = [assignment('cross_0_2', 'crossing'), assignment('run_quay', 'quay_run', running=True)]
    env = SimpleNamespace(device='cpu')

    class Controller:
        def __init__(self, active_env, policy, rows):
            assert active_env is env
            self.rows = rows

        def observe(self, phase, blend, speed):
            calls.append('observe')
            return speed[self.rows]

        def apply(self, targets, correction, blend, speed):
            calls.append('apply')
            targets[self.rows, 0] += correction * blend[self.rows]

    def prepare_targets(active_env):
        assert active_env is env
        calls.append('prepare')
        return np.zeros((2, 2))

    def finish_targets(active_env, targets, *, rest_blend):
        assert active_env is env
        assert rest_blend == (0, [1], .4)
        calls.append('finish')
        return targets

    monkeypatch.setattr(courier_residual, 'CourierResidual', Controller)
    policy = SimpleNamespace(prepare_targets=prepare_targets, finish_targets=finish_targets)
    action, metadata = city.attach_courier_residual(policy, env, assignments, checkpoint, .5, base_sha256)

    result = action(np.zeros(2), np.ones(2), np.array([.1, .8]), (0, [1], .4))
    np.testing.assert_array_equal(result, [[0., 0.], [.5, 0.]])
    assert calls == ['prepare', 'observe', 'infer', 'apply', 'finish']
    assert metadata['courier_residual'] == str(checkpoint)
    assert metadata['courier_residual_sha256'] == sha256(checkpoint.read_bytes()).hexdigest()
    assert metadata['courier_residual_scale'] == .5


def test_zero_scale_records_lineage_without_constructing_a_controller(tmp_path, monkeypatch):
    base_sha256 = 'd' * 64
    checkpoint, calls = setup_checkpoint(tmp_path, monkeypatch, base_sha256)
    assignments = [assignment('run_quay', 'quay_run', running=True)]
    def unexpected_controller(*args, **kwargs):
        pytest.fail('Zero scale should not construct a controller')

    monkeypatch.setattr(courier_residual, 'CourierResidual', unexpected_controller)

    action, metadata = city.attach_courier_residual(None, SimpleNamespace(device='cpu'), assignments, checkpoint,
                                                    0., base_sha256)
    assert action is None and calls == []
    assert metadata['courier_residual_scale'] == 0.
    assert metadata['courier_residual_metadata']['shared_motor_sha256'] == base_sha256


def test_residual_cannot_be_loaded_with_the_wrong_base_checkpoint(tmp_path, monkeypatch):
    checkpoint, _ = setup_checkpoint(tmp_path, monkeypatch, 'd' * 64)
    assignments = [assignment('run_quay', 'quay_run', running=True)]

    with pytest.raises(ValueError, match='shared motor SHA-256'):
        city.attach_courier_residual(None, SimpleNamespace(device='cpu'), assignments, checkpoint, 0., 'e' * 64)
