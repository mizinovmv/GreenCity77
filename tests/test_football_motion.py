from types import SimpleNamespace

import numpy as np
import pytest

from green_city.green_city_77_sport import BallScore
from green_locomotion.human_motion import HumanMotionPolicy, LANDMARKS, MODES, SIDES


@pytest.fixture
def football_scene(tmp_path):
    class Positions(np.ndarray):
        def cpu(self):
            return self

        def numpy(self):
            return np.asarray(self)

    positions = np.zeros((2, len(LANDMARKS), len(SIDES), 3))
    positions[..., 1] = [.15, -.15]
    positions[..., 2] = np.array([.9, .5, .1, 1.3, 1.1, .9])[:, None]
    positions[:, 3:, :, 0] = [-.15, .15]
    robot = SimpleNamespace(
        num_instances=2,
        body_names=[f'{side}_{part}' for part in LANDMARKS for side in SIDES],
        data=SimpleNamespace(body_link_pos_w=SimpleNamespace(torch=positions.reshape(2, -1, 3).view(Positions))),
    )
    orders = [SimpleNamespace(route=SimpleNamespace(name=name), depart_at=.2) for name in ('striker', 'walker')]
    checkpoint = tmp_path / 'football.npz'
    np.savez(checkpoint, version=1, clips=np.zeros((len(MODES), 2, 24)), intercept=.62,
             strike_brake_m_s=.38)
    return checkpoint, robot, orders


def test_approach_brake_is_local_to_the_final_approach(football_scene):
    checkpoint, robot, _ = football_scene
    baseline = HumanMotionPolicy(checkpoint, robot, .02)
    braked = HumanMotionPolicy(checkpoint, robot, .02, football_approach_brake=.08)
    ball = BallScore(0., (2., 0., .12))

    def speed(policy, distance):
        return policy.football_speed(0, .49, ball.xyz[0] - distance, ball, 1.2, .2)

    assert speed(braked, 1.) == pytest.approx(speed(baseline, 1.) - .08)
    for distance in (1.5, .45):
        assert speed(braked, distance) == speed(baseline, distance)

    ball.observe(1.12, ball.xyz, 20., foot='left')
    assert speed(braked, 1.) == speed(baseline, 1.)


def test_recovery_follows_observed_impact_and_isolated_to_the_striker(football_scene):
    checkpoint, robot, orders = football_scene
    baseline = HumanMotionPolicy(checkpoint, robot, .02)
    recovery = HumanMotionPolicy(checkpoint, robot, .02, football_recovery_gain=1.)
    ball = BallScore(0., (2., 0., .12))
    for policy in (baseline, recovery):
        policy.kick_start[0] = .6

    def controls(policy, t):
        speed = policy.football_speed(0, .49, 0., ball, t, .2)
        command = {'lin_vel_x': np.array([speed, .49]), 'ang_vel_z': np.zeros(2)}
        policy.apply(command, robot, orders, np.zeros(2, dtype=bool), None, None, {'striker': ball}, t, .75)
        return command

    for t in (1.18, 1.3):
        if t > 1.2:
            ball.observe(1.2, ball.xyz, 20., foot='left')
        before, after = controls(baseline, t), controls(recovery, t)
        for name in before:
            np.testing.assert_array_equal(after[name], before[name])

    before, after = controls(baseline, 1.5), controls(recovery, 1.5)
    assert .49 < after['lin_vel_x'][0] <= .70
    assert -.27 <= after['torso_yaw_joint'][0] - before['torso_yaw_joint'][0] < 0.
    for name in before:
        np.testing.assert_array_equal(after[name][1], before[name][1])

    before, after = controls(baseline, 2.2), controls(recovery, 2.2)
    assert after['lin_vel_x'][0] == before['lin_vel_x'][0]
    assert after['torso_yaw_joint'][0] == before['torso_yaw_joint'][0]

    recovery.reset(robot, [0])
    assert recovery.football_speed(0, .49, 0., ball, 1.5, .2) == .49
    recovery.kick_start[0] = 1.4
    assert recovery.football_speed(0, .49, 0., ball, 1.5, .2) == .49
