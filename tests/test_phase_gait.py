from types import SimpleNamespace

import numpy as np

from green_locomotion.phase_gait import HIP_KNEE, PhaseGait, human_step_period


def test_phases_alternate_and_only_running_schedule_requests_airborne_steps():
    names = [f'{side}_{joint}' for side in ('left', 'right') for joint in HIP_KNEE]
    controller = SimpleNamespace(num_envs=3, command_names=names, commands=np.zeros((3, len(names))))
    gait = PhaseGait(controller, .02)
    contacts = []
    for _ in range(150):
        refs, stance, blend, run = gait.advance(np.array([.70, 1.8, 0.]), np.array([False, True, False]))
        contacts.append(stance.copy())
        assert all(ref[2] == 0. for ref in refs.values())
    assert blend.tolist() == [1., 1., 0.]
    assert run.tolist() == [0., 1., 0.]
    assert np.asarray(contacts)[:, 0].any(axis=1).all()
    assert np.count_nonzero(~np.asarray(contacts)[:, 1].any(axis=1)) >= 4
    saved_phase = gait.phase[1]
    gait.reset([0])
    assert gait.phase[0] == gait.blend[0] == 0.
    assert gait.phase[1] == saved_phase
    assert human_step_period(.55) > human_step_period(.85)


def test_propulsion_changes_only_the_running_bodies():
    names = [f'{side}_{joint}' for side in ('left', 'right') for joint in
             (*HIP_KNEE, 'ankle_u_crank_joint', 'ankle_b_crank_joint')]
    names.append('root_height')
    commands = np.zeros((2, len(names)))
    commands[:, -1] = .9
    controller = SimpleNamespace(num_envs=2, command_names=names, commands=commands)
    plain = PhaseGait(controller, .02)
    propelled = PhaseGait(controller, .02, propulsion=True)
    airborne = PhaseGait(controller, .02, propulsion=True, airborne=True)
    spring = PhaseGait(controller, .02, propulsion=True, spring_run=True)
    heights, ankle, spring_ankle = [], [], []
    flight, extended_flight = 0, 0
    for _ in range(50):
        speed, running = np.array([.78, 1.8]), np.array([False, True])
        original, _, _, _ = plain.advance(speed, running)
        refs, stance, _, _ = propelled.advance(speed, running)
        extended, extended_stance, _, _ = airborne.advance(speed, running)
        spring_refs, _, _, _ = spring.advance(speed, running)
        assert all(original[name][0] == refs[name][0] for name in original)
        assert all(extended[name][0] == refs[name][0] for name in refs)
        assert all(spring_refs[name][0] == refs[name][0] for name in refs)
        flight += not stance[1].any()
        extended_flight += not extended_stance[1].any()
        assert refs['root_height'][0] == .9
        assert refs['left_ankle_u_crank_joint'][0] == 0.
        heights.append(refs['root_height'][1])
        ankle.append(refs['left_ankle_u_crank_joint'][1])
        spring_ankle.append(spring_refs['left_ankle_u_crank_joint'][1])
    assert min(heights) < .88 < .92 < max(heights)
    assert min(ankle) < -.05 < .10 < max(ankle)
    assert extended_flight > flight
    assert max(spring_ankle) > max(ankle) + .1


def test_walking_rhythm_keeps_runner_references_and_adds_walk_weight_transfer():
    names = [f'{side}_{joint}' for side in ('left', 'right') for joint in HIP_KNEE]
    controller = SimpleNamespace(num_envs=2, command_names=names, commands=np.zeros((2, len(names))))
    plain = PhaseGait(controller, .02)
    rhythm = PhaseGait(controller, .02, walk_rhythm=True)
    hip_difference, roll = [], []
    for _ in range(70):
        speed, running = np.array([.8, 1.8]), np.array([False, True])
        before, before_contacts, _, _ = plain.advance(speed, running)
        after, after_contacts, _, _ = rhythm.advance(speed, running)
        assert np.array_equal(before_contacts, after_contacts)
        assert all(before[name][1] == after[name][1] for name in before)
        assert after['roll'][1] == 0.
        hip_difference.append(abs(after['left_hip_pitch_joint'][0] - before['left_hip_pitch_joint'][0]))
        roll.append(after['roll'][0])
    assert max(hip_difference) > .1
    assert min(roll) < -.03 < .03 < max(roll)


def test_spring_run_syncs_only_the_runner_with_an_observed_touchdown():
    names = [f'{side}_{joint}' for side in ('left', 'right') for joint in
             (*HIP_KNEE, 'ankle_u_crank_joint', 'ankle_b_crank_joint')]
    names.append('root_height')
    controller = SimpleNamespace(num_envs=2, command_names=names, commands=np.zeros((2, len(names))))
    observed = PhaseGait(controller, .02, propulsion=True, spring_run=True)
    clock = PhaseGait(controller, .02, propulsion=True, spring_run=True)
    speed, running = np.array([2.42, .76]), np.array([True, False])
    for gait in (observed, clock):
        gait.phase[:] = .19
        gait.blend[:] = 1.
    observed.advance(speed, running, contact_time=np.array([[.016, 0.], [.016, 0.]]))
    clock.advance(speed, running)
    assert .0 < clock.phase[0] - observed.phase[0] <= .066
    assert observed.phase[1] == clock.phase[1]
    observed.reset([0])
    assert not observed.previous_contact[0].any()
    assert observed.previous_contact[1, 0]


def test_touchdown_response_preserves_forward_phase_and_resets_only_selected_runner():
    names = [f'{side}_{joint}' for side in ('left', 'right') for joint in HIP_KNEE]
    controller = SimpleNamespace(num_envs=3, command_names=names, commands=np.zeros((3, len(names))))
    gait = PhaseGait(controller, .02, spring_run=True, touchdown_response_s=.065)
    clock = PhaseGait(controller, .02, spring_run=True)
    speed = np.array([2.42, 2.42, .78])
    running = np.array([True, True, False])
    contact = np.array([[.016, 0.], [.016, 0.], [.016, 0.]])
    for path in (gait, clock):
        path.phase[:] = .19
        path.blend[:] = 1.
    for tick in range(4):
        previous = gait.phase.copy()
        gait.advance(speed, running, contact_time=contact + tick * .02 * (contact > 0.))
        clock.advance(speed, running)
        assert (.01 < gait.phase[:2] - previous[:2]).all()
        assert np.array_equal(gait.phase[2:], clock.phase[2:])
        lag = clock.phase[0] - gait.phase[0]
        if tick == 0:
            first_lag = lag
            assert .0 < first_lag < .031
    assert first_lag < lag < .066
    gait.reset([0])
    assert gait.phase[0] == 0.
    assert gait.pending_phase[0] == 0.
    assert gait.pending_phase[1] < 0.


def test_walking_dorsiflexion_changes_only_the_selected_swing_foot():
    names = [f'{side}_{joint}' for side in ('left', 'right') for joint in
             (*HIP_KNEE, 'ankle_u_crank_joint', 'ankle_b_crank_joint')]
    names.append('root_height')
    controller = SimpleNamespace(num_envs=2, command_names=names, commands=np.zeros((2, len(names))))
    gait = PhaseGait(controller, .02, propulsion=True, walk_dorsiflexion_rad=[.16, 0.])
    gait.phase[:] = .63
    gait.blend[:] = 1.
    lowest_target = 0.
    for _ in range(50):
        refs, stance, _, _ = gait.advance(np.full(2, .78), np.zeros(2, dtype=bool))
        for side, label in enumerate(('left', 'right')):
            first = refs[f'{label}_ankle_u_crank_joint']
            second = refs[f'{label}_ankle_b_crank_joint']
            np.testing.assert_array_equal(first, second)
            assert first[1] == 0.
            if stance[0, side]:
                assert first[0] == 0.
            lowest_target = min(lowest_target, first[0])
    assert -.154 < lowest_target < -.14
