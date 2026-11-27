import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from green_city.green_city_77_cinematography import plan_shots
from green_city.green_city_77_dialogue import plan_dialogue
from green_city.green_city_77_neighborhood import assign_residents
from green_city.green_city_77_recording import RecordedTake
from green_city.task_planner import compile_plan, parse_plan, plan_with_codex


def payload(*missions, conversation=False, unresolved=()):
    return json.dumps(dict(version=1, market_conversation=conversation, unresolved=list(unresolved),
                           assignments=[dict(robot=robot, task=task) for robot, task in missions]))


def test_plan_selects_existing_routes_and_live_dialogue_in_seeded_order():
    raw = payload((6, 'market_east'), (1, 'market_west'), (2, 'crosswalk'), conversation=True)
    plan = parse_plan(raw)
    assignments, missions = compile_plan(plan, 17)
    routes = ('cross_0_2', 'market_0_0', 'market_0_1')
    assert assignments == [a for a in assign_residents(17) if a.route.name in routes]
    assert [missions[a.route.name]['robot'] for a in assignments] == [2, 1, 6]
    assert compile_plan(plan, 17) == (assignments, missions)
    assert compile_plan(plan, 43)[0] != assignments
    pair = plan_dialogue(assignments, stay_at_market=True)
    assert tuple(assignments[i].route.name for i in pair) == routes[1:]
    assert all(assignments[i].route.checkpoints == (4.,) for i in pair)


@pytest.mark.parametrize('raw, error', [
    (payload(), 'between one and six'),
    (payload((True, 'crosswalk')), 'Green number'),
    (payload((7, 'crosswalk')), 'Green number'),
    (payload((1, 'parcel_delivery')), 'catalog task'),
    (payload((1, 'crosswalk'), (1, 'football')), 'assigned only once'),
    (payload((1, 'quay_patrol'), (2, 'harbor_signal')), 'assigned only once'),
    (payload((1, 'market_east'), conversation=True), 'both market approaches'),
    (payload((1, 'crosswalk'), unresolved=['deliver a parcel']), 'deliver a parcel'),
    ('{"version":1,"position":[0,0,0]}', 'version 1'),
    (payload((1, 'market_east')).replace('"market_conversation":', '"market_conversation": true, "market_conversation":'), 'Repeated fields'),
    (payload((1, 'crosswalk')).replace('"robot":', '"robot": 2, "robot":'), 'Repeated fields'),
])
def test_invalid_plan_is_rejected(raw, error):
    with pytest.raises(ValueError, match=error):
        parse_plan(raw)


def test_codex_reads_request_as_data_and_output_is_validated(monkeypatch):
    request = 'Have Green 2 score. "Quotes" and $(example) are part of the request.'

    def run(cmd, *, input, cwd, **kwargs):
        assert cmd[:2] == ['codex', 'exec'] and cmd[-1] == '-'
        assert kwargs.get('shell', False) is False
        assert cmd[cmd.index('--sandbox') + 1] == 'read-only'
        assert json.loads(input.splitlines()[-1].split(': ', 1)[1]) == request
        schema = json.loads(Path(cmd[cmd.index('--output-schema') + 1]).read_text())
        assert schema['additionalProperties'] is False
        answer = Path(cmd[cmd.index('--output-last-message') + 1])
        assert answer.parent == Path(cwd)
        answer.write_text(payload((2, 'football')))

    monkeypatch.setattr('green_city.task_planner.subprocess.run', run)
    assert plan_with_codex(request)['assignments'] == [{'robot': 2, 'task': 'football'}]


def test_market_pair_cut_includes_both_turns():
    missions = [dict(route=route, assigned_task=task) for route, task in
                (('market_0_0', 'market_west'), ('market_0_1', 'market_east'))]
    turns = [dict(route=m['route'], start_s=t) for m, t in zip(missions, (11., 13.8))]
    take = SimpleNamespace(report=dict(layout='task_plan', missions=missions, conversation={'turns': turns}),
                           first_s=.02, last_s=36., smoothed_xy=lambda t, i: (i, 0))
    shot, = plan_shots(take)
    assert shot.name == '09-dialogue'
    assert shot.start_s < 11. and shot.start_s + shot.duration_s > 13.8 + 2.8


def test_recording_rejects_a_mission_mislabeled_with_another_robot(tmp_path):
    raw = payload((6, 'football')).encode()
    (tmp_path / 'task-plan.json').write_bytes(raw)
    report = dict(robots=1, successful=1, shared_world=True, layout='task_plan',
                  checkpoint_sha256='a' * 64, task_plan_sha256=sha256(raw).hexdigest(),
                  missions=[dict(route='football_1', robot=1, assigned_task='football', success=True)])
    (tmp_path / 'fleet-result.json').write_text(json.dumps(report))
    with pytest.raises(ValueError, match='recorded missions'):
        RecordedTake(tmp_path)
