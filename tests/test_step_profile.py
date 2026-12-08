"""Wall-clock attribution excludes warmup and never double counts nested calls."""
from types import SimpleNamespace
import pytest
from green_diagnostic.profiling import StepProfile


def test_nested_measurement_partitions_wall_time_and_restores_method():
    now = [0.]
    profile = StepProfile(clock=lambda: now[0])
    def native():
        now[0] += 2
        return 17
    target = SimpleNamespace(step=native)
    profile.wrap(target, 'step', 'physics')
    assert target.step() == 17  # Warmup is excluded.
    profile.start()
    with profile.section('isolation'):
        now[0] += 1
        assert target.step() == 17
        now[0] += 1
    now[0] += 1  # Uninstrumented host work.
    report = profile.finish(250, .02)
    assert report['wall_seconds'] == 5
    assert report['seconds']['physics'] == 2
    assert report['seconds']['isolation'] == 2
    assert report['seconds']['other'] == 1
    assert sum(report['seconds'].values()) == 5
    assert report['real_time_factor'] == 1
    profile.close()
    assert target.step is native


def test_failed_call_keeps_exception_and_accounting():
    now = [0.]
    profile = StepProfile(clock=lambda: now[0])
    profile.start()
    with pytest.raises(ValueError, match='original'):
        with profile.section('sensors'):
            now[0] = 3
            raise ValueError('original')
    report = profile.finish(1, .02)
    assert report['seconds']['sensors'] == 3
    assert report['seconds']['other'] == 0


def test_no_measurements_are_claimed_before_warmup():
    assert StepProfile().finish(0, .02) is None
