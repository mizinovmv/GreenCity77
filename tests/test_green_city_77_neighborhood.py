from itertools import chain
from math import dist
from types import SimpleNamespace

import numpy as np
import pytest

from green_city.green_city_77_dialogue import plan_dialogue
from green_city.green_city_77_neighborhood import HarborSignal, RESIDENTS, assign_residents, peak_neighbors


@pytest.mark.parametrize('seed', (17, 43))
def test_residents_have_distinct_street_errands_and_three_distant_gait_pairs(seed):
    street = assign_residents(seed)
    assert tuple(a.route.name for a in street) == RESIDENTS
    assert len({a.route.duty for a in street}) == 5
    pair = plan_dialogue(street, stay_at_market=True)
    assert all(street[i].route.checkpoints == (4.,) for i in pair)
    takes = [assign_residents(seed, number) for number in (1, 2, 3)]
    assert tuple(a.route.name for a in chain.from_iterable(takes)) == RESIDENTS
    for first, second in takes:
        assert dist(first.start_xy, second.start_xy) > 22.
        assert first.route.checkpoints == second.route.checkpoints == (6., 33.)
    assert len({a.start_xy for a in chain.from_iterable(takes)}) == 6


def test_transient_cluster_counts_for_every_resident():
    xy = np.array([[[0., 0.], [4., 0.], [9., 0.]], [[0., 0.], [3., 0.], [5., 0.]]])
    assert peak_neighbors(xy).tolist() == [2, 3, 2]


def test_ferry_hold_releases_position_correction_during_the_return():
    joints = (*HarborSignal.joints, HarborSignal.wrist)
    controller = SimpleNamespace(commands=np.zeros((1, len(joints))), command_names=joints)
    robot = SimpleNamespace(joint_names=joints, body_names=('right_hand_base_link', 'right_shoulder_pitch_link'))
    signal = HarborSignal(0, controller, robot, .02, wrist_neutral=0., smooth_gestures=True)
    assert signal.station_relaxation(12.) == 0.
    signal.start = 12.
    assert signal.station_relaxation(15.15) == 0.
    assert signal.station_relaxation(15.34) == pytest.approx(.5)
    assert signal.station_relaxation(15.5) == signal.station_relaxation(23.) == 1.
    signal.smooth_gestures = False
    assert signal.station_relaxation(23.) == 0.


def test_low_unloaded_toe_correction_is_filtered_and_local_to_each_walker_and_foot():
    from green_city.green_city_77_neighborhood import WALKING_TOE_CLEARANCE_RAD, WalkingToeClearance

    assignments = assign_residents(1739)
    clearance = WalkingToeClearance(assignments, .02)
    pose = np.zeros((len(assignments), 2, 7))
    half_pitch = np.deg2rad(20.)
    pose[..., 2] = .153
    pose[..., 4] = np.sin(half_pitch)
    pose[..., 6] = np.cos(half_pitch)
    pose[2, 1, 2] = .25
    air_time = np.full((len(assignments), 2), .12)
    air_time[1, 1] = 0.
    air_time[2, 0] = .02
    blend = np.ones(len(assignments))

    initial = clearance.advance(pose, air_time, blend)
    rise = -.957 * (1. - np.exp(-.02 / .040))
    np.testing.assert_allclose(initial[0], rise * WALKING_TOE_CLEARANCE_RAD.get('crosswalk', 0.))
    np.testing.assert_allclose(initial[1, :2], rise * WALKING_TOE_CLEARANCE_RAD['market_checkin'])
    np.testing.assert_array_equal(initial[1, 2:], 0.)
    np.testing.assert_array_equal(initial[2:], 0.)

    raised = clearance.advance(pose, air_time, blend)
    assert raised[1, 0] < initial[1, 0]
    air_time[1, 0] = 0.
    released = clearance.advance(pose, air_time, blend)
    assert raised[1, 0] < released[1, 0] < 0.
    np.testing.assert_array_equal(released[2:], 0.)

    air_time[1, 0] = .12
    blend[1] = 0.
    settled = clearance.advance(pose, air_time, blend)
    np.testing.assert_allclose(settled[1], released[1] * np.exp(-.02 / .040))


def test_harbor_wave_turns_the_palm_twice_and_releases_the_wrist():
    wrist = 'right_wrist_roll_joint'
    names = HarborSignal.joints
    robot = SimpleNamespace(joint_names=[*names, wrist], body_names=['right_hand_base_link', 'right_shoulder_pitch_link'])
    controller = SimpleNamespace(commands=np.zeros((2, len(names))), command_names=names)
    signal = HarborSignal(1, controller, robot, .02, wrist_neutral=-.08)
    signal.start = 1.
    duty = SimpleNamespace(complete=True)
    assert signal.apply({}, duty, .98) is None
    for pulse_start in (1.8, 3.08):
        command = {}
        assert .08 < signal.apply(command, duty, pulse_start + .32) < .22
        assert signal.envelope == 1.
        assert -.38 < signal.apply(command, duty, pulse_start + .96) < -.24
        assert wrist not in command
    assert signal.apply(command, duty, 5.22) == -.08
    assert signal.envelope == 0.
    assert signal.apply({}, duty, 5.24) is None


def test_harbor_lowering_preserves_the_wave_and_retimes_its_return():
    names = HarborSignal.joints
    robot = SimpleNamespace(joint_names=[*names, HarborSignal.wrist],
                            body_names=['right_hand_base_link', 'right_shoulder_pitch_link'])
    controller = SimpleNamespace(commands=np.zeros((1, len(names))), command_names=names)
    original = HarborSignal(0, controller, robot, .02, wrist_neutral=-.08)
    slower = HarborSignal(0, controller, robot, .02, wrist_neutral=-.08, lowering_s=1.16)
    original.start = slower.start = 1.
    duty = SimpleNamespace(complete=True)
    for age in (.84, 1.12, 2.4, 3.48):
        earlier, revised = {}, {}
        t = 1. + age
        assert slower.apply(revised, duty, t) == pytest.approx(original.apply(earlier, duty, t))
        np.testing.assert_allclose(list(revised.values()), list(earlier.values()))
        assert slower.motion_phase(t) == pytest.approx(original.motion_phase(t))

    phase = slower.motion_phase(4.48)
    elapsed = 1e-4
    left_slope = (phase - slower.motion_phase(4.48 - elapsed)) / elapsed
    right_slope = (slower.motion_phase(4.48 + elapsed) - phase) / elapsed
    assert left_slope == pytest.approx(right_slope, abs=1e-4)
    assert np.all(np.diff([slower.motion_phase(t) for t in np.linspace(4.48, 5.64, 60)]) > 0.)
    assert slower.motion_phase(5.64) == pytest.approx(1.)
    assert slower.duration == pytest.approx(4.64)
    command = {}
    slower.apply(command, duty, 5.2)
    assert command['right_shoulder_pitch_joint'][0] < 0.
    assert slower.apply({}, duty, 5.66) == -.08
    assert slower.envelope == 0.


def test_harbor_smooths_shoulder_speed_through_lift_and_return_without_changing_palm_timing():
    names = HarborSignal.joints
    robot = SimpleNamespace(joint_names=[*names, HarborSignal.wrist],
                            body_names=['right_hand_base_link', 'right_shoulder_pitch_link'])
    controller = SimpleNamespace(commands=np.zeros((2, len(names))), command_names=names)
    original = HarborSignal(1, controller, robot, .02, wrist_neutral=-.08, lowering_s=1.16)
    smoother = HarborSignal(1, controller, robot, .02, wrist_neutral=-.08, lowering_s=1.16,
                            smooth_gestures=True)
    original.start = smoother.start = 1.
    duty = SimpleNamespace(complete=True)
    shoulder = names[0]

    def motion(signal, ages):
        wrist = []
        pitch = []
        for age in ages:
            command = {}
            wrist.append(signal.apply(command, duty, 1. + age))
            pitch.append(command.get(shoulder, np.zeros(2))[1])
        return np.array(wrist), np.array(pitch)

    for ages in (np.arange(0., .83, .01), np.arange(3.26, 4.65, .01)):
        _, before = motion(original, ages)
        _, after = motion(smoother, ages)
        assert np.max(np.abs(np.diff(after))) < .90 * np.max(np.abs(np.diff(before)))
        np.testing.assert_allclose(after[[0, -1]], before[[0, -1]], atol=1e-6)

    wave = np.arange(.80, 3.37, .01)
    old_wrist, _ = motion(original, wave)
    new_wrist, _ = motion(smoother, wave)
    np.testing.assert_array_equal(new_wrist, old_wrist)
    np.testing.assert_allclose([smoother.motion_phase(1. + t) for t in wave],
                               [original.motion_phase(1. + t) for t in wave])
    assert smoother.duration == original.duration

    response = np.full((2, 4), .06)
    smoother.target_response(1.8, response, [0, 2])
    np.testing.assert_array_equal(response, .06)
    smoother.target_response(1.8, response, [0, 2], response_s=.14)
    np.testing.assert_allclose(response, [[.06, .06, .06, .06], [.14, .06, .14, .06]])
    response.fill(.06)
    smoother.target_response(1. + smoother.duration + .16, response, [0, 2], response_s=.14)
    assert .06 < response[1, 0] < .14
    response.fill(.06)
    smoother.target_response(1. + smoother.duration + .35, response, [0, 2], response_s=.14)
    np.testing.assert_array_equal(response, .06)


def test_harbor_signal_requires_two_observed_pulses_and_stable_support():
    class Observations(np.ndarray):
        def cpu(self):
            return self

        def numpy(self):
            return np.asarray(self)

    names = HarborSignal.joints
    joint_names = [HarborSignal.wrist, *names]
    joint_positions = np.zeros((1, len(joint_names))).view(Observations)
    body_positions = np.array([[[0., 0., .12], [0., 0., 0.]]]).view(Observations)
    robot = SimpleNamespace(
        joint_names=joint_names,
        body_names=['right_hand_base_link', 'right_shoulder_pitch_link'],
        data=SimpleNamespace(joint_pos=SimpleNamespace(torch=joint_positions),
                             body_link_pos_w=SimpleNamespace(torch=body_positions)),
    )
    controller = SimpleNamespace(commands=np.zeros((1, len(names))), command_names=names)
    signal = HarborSignal(0, controller, robot, .02, wrist_neutral=0.)
    signal.start = 1.
    for t in np.arange(0., 4.2, .02):
        command = {}
        signal.apply(command, SimpleNamespace(complete=True), t + 1.)
        for name in names:
            joint_positions[0, joint_names.index(name)] = command[name][0]
        joint_positions[0, 0] = .23 if 1.2 < t < 2.8 else -.23
        signal.observe(t + 1., robot, [.02], [[90., 90.]])
    assert signal.report()['success']
    assert signal.report()['wrist_roll_range_rad'] == .46
    samples = signal.samples
    release = [row[2] for row in samples if row[0] >= 3.36]
    assert np.all(np.diff(release) >= -1e-8)
    signal.samples = [(t, arm, elbow if t < 2.08 else -.4, neck, wrist, height, quiet)
                      for t, arm, elbow, neck, wrist, height, quiet in samples]
    assert signal.report()['elbow_pulses'] == 1 and not signal.report()['success']
    signal.samples = [(*row[:-1], False) for row in samples]
    assert not signal.report()['success']
    signal.samples = samples[:-20]
    assert not signal.report()['success']
    signal.samples = [(*row[:5], -.10, row[-1]) for row in samples]
    assert not signal.report()['success']
    signal.samples = [(*row[:4], 0., *row[5:]) for row in samples]
    assert not signal.report()['success']
    signal.samples = [(t, arm, -.20 * t, neck, wrist, height, quiet)
                      for t, arm, elbow, neck, wrist, height, quiet in samples]
    assert signal.report()['elbow_pulses'] == 0
