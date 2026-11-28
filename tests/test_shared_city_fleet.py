from types import SimpleNamespace

import numpy as np
import pytest

from green_city.green_city_77_neighborhood import HarborSignal


def attendant(max_tilt=None):
    motion = HarborSignal.joints
    controller = SimpleNamespace(command_names=motion, commands=np.zeros((2, len(motion))))
    gravity = np.array([[0., 0., -1.], [0., 0., -.94]])
    robot = SimpleNamespace(joint_names=motion, body_names=('right_hand_base_link', 'right_shoulder_pitch_link'),
                            data=SimpleNamespace(projected_gravity_b=SimpleNamespace(torch=gravity)))
    return HarborSignal(1, controller, robot, .02, max_start_tilt_deg=max_tilt), robot


def test_shared_harbor_signal_waits_for_balance_and_changes_only_attendant():
    signal, robot = attendant(9.44)
    completed = SimpleNamespace(complete=True)
    command = {}
    signal.apply(command, completed, 0.)
    for step in range(150):
        time = step * .02
        signal.observe(time, robot, [.05, .05], [(100., 100.), (100., 100.)])
        signal.apply(command, completed, time)
    assert signal.start is None and command == {}
    robot.data.projected_gravity_b.torch[1, 2] = -.999
    signal.observe(3., robot, [.02, .02], [(100., 100.), (100., 100.)])
    signal.apply(command, completed, 3.)
    assert signal.start == 3.
    signal.apply(command, completed, 3.44)
    for axis in signal.joints:
        assert command[axis][0] == 0.
        assert command[axis][1] != 0.


def test_fixed_harbor_schedule_still_uses_the_original_lead_time():
    signal, _ = attendant()
    command = {}
    signal.apply(command, SimpleNamespace(complete=True), 1.72)
    assert signal.start == 2.62 and command == {}


def test_step_clock_keeps_contact_history_independent_between_robots():
    torch = pytest.importorskip('torch')
    from green_locomotion.step_clock import StepClock

    clock = StepClock(2, 'cpu', .02)
    state = clock.update(torch.tensor([[.02, 0.], [0., .02]]), torch.tensor([True, True]))
    assert state[:, 2].tolist() == [1., -1.]
    for _ in range(12):
        clock.update(torch.zeros((2, 2)), torch.tensor([True, True]))
    state = clock.update(torch.tensor([[0., .02], [.02, 0.]]), torch.tensor([True, False]))
    assert state[0, 2] == -1. and state[0, 1] == pytest.approx(.26)
    assert torch.equal(state[1], torch.zeros(4))
