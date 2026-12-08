from types import SimpleNamespace

import numpy as np
import pytest

from green_city.green_city_77_dialogue import ARMS, SETTLE_S, TURN_S, MarketDialogue, plan_dialogue
from green_city.green_city_77_routes import Duty, assign


@pytest.mark.parametrize('seed,count,settling_s', [(17, 20, 0.), (43, 12, .44)])
def test_conversation_holds_the_pair_until_both_turns_and_preserves_final_checkpoints(seed, count, settling_s):
    assignments = assign(seed, count, phase_gait=True, runners=1)
    finals = [a.route.checkpoints[-1] for a in assignments]
    pair = plan_dialogue(assignments)
    assert all(assignments[i].route.checkpoints == (4., finals[i]) for i in pair)
    assert all(a.route.checkpoints[-1] == final for a, final in zip(assignments, finals))
    names = (*ARMS[0], *ARMS[1], 'neck_yaw_joint')
    controller = SimpleNamespace(command_names=names, commands=np.zeros((count, len(names))))
    dialogue = MarketDialogue(pair, assignments, controller, SimpleNamespace(joint_names=names),
                              settling_s=settling_s)
    duties = [Duty(a) for a in assignments]
    assert dialogue.hold(8., duties) == []
    duties[pair[0]].reached.append(8.)
    assert dialogue.hold(8.5, duties) == [pair[0]] and dialogue.start is None
    duties[pair[1]].reached.append(9.)
    if settling_s:
        assert dialogue.hold(9. + settling_s - .02, duties) == list(pair)
        assert dialogue.start is None
    start = 9. + settling_s
    assert dialogue.hold(start, duties) == list(pair)
    assert dialogue.start == start
    pose = np.array([(*a.route.point(4.), .9) for a in assignments])
    yaw = np.array([a.route.heading for a in assignments])
    velocity = np.zeros((count, 2))
    assert dialogue.hold_forward(pair, pose, velocity, yaw) == [0., 0.]
    displaced = pose.copy()
    direction = np.array([np.cos(yaw[pair[1]]), np.sin(yaw[pair[1]])])
    displaced[pair[1], :2] += .2 * direction
    velocity[pair[1]] = .25 * direction
    first_command, second_command = dialogue.hold_forward(pair, displaced, velocity, yaw)
    assert first_command == 0. and second_command == -.19
    first = dialogue.references(start + TURN_S / 2, pose, yaw, {})
    second = dialogue.references(start + 1.5 * TURN_S, pose, yaw, {})
    assert first[ARMS[0][0]][pair[0]] < -.4 and not first[ARMS[1][0]].any()
    assert second[ARMS[1][0]][pair[1]] < -.4 and not second[ARMS[0][0]].any()
    resume_at = start + 2 * TURN_S + SETTLE_S
    assert dialogue.hold(resume_at + 1., duties) == []
    forward = np.full(count, .44)
    assert dialogue.resume(resume_at - .04, forward) == ()
    assert (forward == .44).all()
    assert dialogue.resume(resume_at + .325, forward) == pair
    assert forward[list(pair)] == pytest.approx([.265, .265])
    forward[list(pair)] = [0., .4]
    assert dialogue.resume(resume_at + .7, forward) == ()
    assert forward[list(pair)] == pytest.approx([0., .53])
    assert not dialogue.report()['success']
    dialogue.samples[0] = [(0., 0., True)] * 40 + [(-.4, -.5, True)] * 20
    dialogue.samples[1] = [(0., 0., True)] * 40 + [(-.4, -.5, False)] * 20
    assert [turn['success'] for turn in dialogue.report()['turns']] == [True, False]
