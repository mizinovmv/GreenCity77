import json

import numpy as np
import pytest

from green_city.green_city_77_gait import ArmSwing, summarize_walk, verified_walk


def walk_samples():
    dt = .02
    time = np.arange(400) * dt
    phase = (time[:, None] + np.array([0., .8])) % 1.6
    airborne = phase < .5
    feet = np.zeros((len(time), 2, 3))
    feet[..., 2] = .06 + np.where(airborne, .06 * np.sin(np.pi * phase / .5), 0.)
    speed = np.full(len(time), .48)
    lead = np.sin(2 * np.pi * time / 1.6)
    shoulders = .12 * np.stack((lead, -lead), axis=1)
    return (dt, speed, speed, ~airborne, feet, time * speed, np.full(len(time), .9), -np.ones(len(time)),
            shoulders, lead)


def test_audit_counts_alternating_loaded_steps_at_walking_speed():
    report = summarize_walk(*walk_samples())
    assert report['measured']
    assert min(report['landings_left_right']) >= 4
    assert report['alternation_fraction'] == 1.
    assert report['cadence_steps_per_min'] == pytest.approx(75., abs=10.)
    assert report['median_ankle_lift_m'] == pytest.approx(.06, abs=.002)
    assert report['double_support_fraction'] == pytest.approx(.375, abs=.06)
    assert report['no_support_fraction'] == 0.
    assert report['median_supported_ankle_speed_m_s'] == 0.
    assert report['reciprocal_arm_swing_correlation'] == 1.
    assert min(report['shoulder_pitch_range_rad_left_right']) > .2


def test_contact_without_swing_does_not_count_as_a_step():
    dt, command, speed, contact, feet, *pose = walk_samples()
    report = summarize_walk(dt, command, speed, np.ones_like(contact), feet, *pose)
    assert report['landings_left_right'] == [0, 0]
    assert report['alternation_fraction'] is None
    assert report['double_support_fraction'] == 1.
    assert not verified_walk(report)


def test_walk_needs_reciprocal_arms_and_planted_feet_in_the_same_window():
    samples = walk_samples()
    assert verified_walk(summarize_walk(*samples))
    report = summarize_walk(*samples[:-2], -samples[-2], samples[-1])
    assert not verified_walk(report)
    lead = samples[-1]
    same_direction = np.stack((.32 * lead, .16 * lead), axis=1)
    assert not verified_walk(summarize_walk(*samples[:-2], same_direction, lead))
    dt, _, _, _, feet, *_ = samples
    feet[:, 1, 0] += .2 * np.arange(len(feet)) * dt
    assert not verified_walk(summarize_walk(*samples))


def test_standing_and_failed_samples_do_not_supplant_the_walk():
    dt, command, speed, contact, feet, *pose = walk_samples()
    assert summarize_walk(dt, np.zeros_like(command), speed, contact, feet, *pose) == {'measured': False}
    feet[80, 0, 2] = np.nan
    report = summarize_walk(dt, command, speed, contact, feet, *pose)
    assert report['measured']
    assert report['window_s'][0] > 80 * dt


@pytest.mark.parametrize('side', (0, 1))
def test_both_ankles_must_clear_the_ground(side):
    samples = walk_samples()
    feet = samples[4]
    feet[:, side, 2] = .06 + (feet[:, side, 2] - .06) / 3.
    report = summarize_walk(*samples)
    assert report['median_ankle_lift_m_left_right'][side] == pytest.approx(.02, abs=.001)
    assert not verified_walk(report)


def test_arm_reference_follows_each_robots_own_stride_and_relaxes_at_a_stop():
    swing = ArmSwing(2, .02)
    feet = np.array([[[.5, 0.], [-.5, 0.]], [[.5, 0.], [-.5, 0.]]])
    yaw = np.array([0., np.pi])
    for _ in range(35):
        offsets = swing.advance(feet, yaw, np.array([.5, .5]))
    assert np.allclose(offsets, [[.23, -.23], [-.23, .23]], atol=.002)
    for _ in range(35):
        offsets = swing.advance(feet, yaw, np.zeros(2))
    assert np.allclose(offsets, 0., atol=.002)


def test_fast_walking_and_force_dropouts_do_not_count_as_running():
    dt, command, speed, contacts, feet, *pose = walk_samples()
    result = summarize_walk(dt, command * 4, speed * 3.5, contacts, feet, *pose, running=True)
    assert result['measured'] and not result['running_verified']
    time = np.arange(len(speed)) * dt
    phase = (time[:, None] + [0., .4]) % .8
    contacts = phase < .29
    lifted = (~contacts) * .065 * np.sin(np.pi * np.clip((phase - .29) / .51, 0, 1))
    feet[..., 2] = .06 + lifted
    result = summarize_walk(dt, command * 4, speed * 3.5, contacts, feet, *pose, running=True)
    assert result['running_verified'] and result['flight_phases'] >= 2
    json.dumps(result, allow_nan=False)
    feet[..., 2] = .06
    result = summarize_walk(dt, command * 4, speed * 3.5, contacts, feet, *pose, running=True)
    assert not result['running_verified'] and result['flight_phases'] == 0


def test_grounded_running_requires_body_compression_and_a_matching_load_peak():
    from green_city.green_city_77_gait import grounded_stride

    contact = np.ones((95, 2), dtype=bool)
    z = np.full(95, .9)
    force = np.full(95, 500.)
    for i, start in enumerate((8, 35, 62)):
        block = slice(start, start + 18)
        contact[block, i % 2] = False
        z[block] -= .045 * np.sin(np.linspace(0, np.pi, 18))
        force[block] += 320 * np.sin(np.linspace(0, np.pi, 18))
    passing, drop = grounded_stride(contact, z, force, .02)
    assert passing == 3 and drop > .006
    json.dumps({'passing': passing, 'drop': drop}, allow_nan=False)
    assert grounded_stride(contact, 1.8 - z, force, .02)[0] == 0
    assert grounded_stride(contact, z, 1000. - force, .02)[0] == 0
