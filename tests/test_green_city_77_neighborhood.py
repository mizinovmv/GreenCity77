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


def test_harbor_signal_requires_two_observed_pulses_and_stable_support():
    names = HarborSignal.joints
    robot = SimpleNamespace(joint_names=list(names), body_names=['right_hand_base_link', 'right_shoulder_pitch_link'])
    signal = HarborSignal(0, SimpleNamespace(commands=np.zeros((1, len(names))), command_names=list(names)), robot, .02)
    signal.start = 1.
    for t in np.arange(0., 4.2, .02):
        command = {}
        signal.apply(command, SimpleNamespace(complete=True), t + 1.)
        signal.samples.append((t, *(command[name][0] for name in names[:3]), .12, True))
    assert signal.report()['success']
    samples = signal.samples
    release = [row[2] for row in samples if row[0] >= 3.36]
    assert np.all(np.diff(release) >= -1e-8)
    signal.samples = [(t, arm, elbow if t < 2.08 else -.4, neck, height, quiet) for t, arm, elbow, neck, height, quiet in samples]
    assert signal.report()['elbow_pulses'] == 1 and not signal.report()['success']
    signal.samples = [(*row[:-1], False) for row in samples]
    assert not signal.report()['success']
    signal.samples = samples[:-20]
    assert not signal.report()['success']
    signal.samples = [(*row[:4], -.10, row[-1]) for row in samples]
    assert not signal.report()['success']
    signal.samples = [(t, arm, -.20 * t, neck, height, quiet) for t, arm, elbow, neck, height, quiet in samples]
    assert signal.report()['elbow_pulses'] == 0
