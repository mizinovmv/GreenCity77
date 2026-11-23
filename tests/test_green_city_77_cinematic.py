import json

import numpy as np
import pytest

from green_city.green_city_77_cinematography import FPS, plan_shots
from green_city.green_city_77_recording import RecordedTake, file_sha256


@pytest.fixture
def take_directory(tmp_path):
    missions = [
        dict(route='quay_1_1', duty='quay_patrol', start_xy=[-34., 8.15], checkpoint_xy=[[-27., 8.15]],
             reached_at_s=[9., 18.], final_xyz=[-27., 8.15, .9]),
        dict(route='football_1', duty='football', start_xy=[-62.7, -1.2], checkpoint_xy=[[-58.5, -1.2]],
             reached_at_s=[13.], final_xyz=[-58.5, -1.2, .9],
             ball=dict(first_contact_s=7.97, goal_s=8.62, success=True)),
        dict(route='market_0_1', duty='market_checkin', start_xy=[-42., -8.15], checkpoint_xy=[[-48., -8.15]],
             reached_at_s=[16.], final_xyz=[-48., -8.15, .9]),
        dict(route='cross_0_1', duty='crosswalk', start_xy=[-38.2, -3.35], checkpoint_xy=[[-38.2, 3.8]],
             reached_at_s=[17.4], final_xyz=[-38.2, 3.8, .9]),
    ]
    poses = np.zeros((1500, len(missions), 1, 7), dtype=np.float32)
    for index, mission in enumerate(missions):
        mission['success'] = True
        poses[:, index, 0, :3] = np.linspace([*mission['start_xy'], .9], mission['final_xyz'], len(poses))
    poses[..., 6] = 1.
    observations = tmp_path / 'physics-observations.npz'
    np.savez_compressed(observations, body_poses=poses, body_names=['root'],
                        route_names=[mission['route'] for mission in missions], ball_names=['football_1'],
                        ball_positions=np.broadcast_to([-60.7, -1.09, .12], (len(poses), 1, 3)),
                        frame_period_s=.02, first_sample_s=.02, signal_times_s=[2.8, 4.1])
    report = dict(shared_world=True, robots=len(missions), successful=len(missions), missions=missions,
                  checkpoint_sha256='a' * 64, observations_sha256=file_sha256(observations),
                  control_dt_s=.02, sim_seconds=30.)
    (tmp_path / 'fleet-result.json').write_text(json.dumps(report))
    return tmp_path


def test_shots_cover_native_events_at_one_to_one_clock_rate(take_directory):
    take = RecordedTake(take_directory)
    shots = plan_shots(take)
    assert len(shots) == 7
    assert 60 <= sum(shot.frames for shot in shots) / FPS <= 90
    for shot in shots:
        assert take.first_s <= shot.time(0) < shot.time(shot.frames - 1) <= take.last_s
        assert shot.time(shot.frames) - shot.time(0) == pytest.approx(shot.frames / FPS)
    _, _, market, football, quay, _, _ = shots
    assert (market.actor, football.actor, quay.actor, football.ball) == (2, 1, 0, 0)
    assert football.time(0) < 7.97 < 8.62 < football.time(football.frames - 1)


def test_every_shot_moves_the_camera(take_directory):
    take = RecordedTake(take_directory)
    for shot in plan_shots(take):
        start_eye, start_target = shot.framing(0., take)
        end_eye, end_target = shot.framing((shot.frames - 1) / FPS, take)
        assert np.linalg.norm(end_eye - start_eye) > .05, shot.name
        assert np.linalg.norm(end_target - start_target) > .05, shot.name


def test_timeline_uses_the_stage_time_code_rate():
    from green_city.render_green_city_77_ import sync_timeline_rate

    class Stage:
        @staticmethod
        def GetTimeCodesPerSecond():
            return 50.

    class Timeline:
        def __init__(self):
            self.rate = 24.

        def set_time_codes_per_second(self, value):
            self.rate = value

        def get_time_codes_per_second(self):
            return self.rate

    timeline = Timeline()
    sync_timeline_rate(timeline, Stage())
    assert timeline.rate == 50.


def test_render_rejects_an_unverified_take(take_directory):
    report_path = take_directory / 'fleet-result.json'
    report = json.loads(report_path.read_text())
    report['successful'] -= 1
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match='successful shared-world fleet'):
        RecordedTake(take_directory)

    report['successful'] += 1
    report_path.write_text(json.dumps(report))
    with (take_directory / 'physics-observations.npz').open('ab') as observations:
        observations.write(b'changed')
    with pytest.raises(ValueError, match='do not match the fleet result'):
        RecordedTake(take_directory)


def test_cinematic_rejects_fast_walk_labeled_as_run(take_directory):
    report_path = take_directory / 'fleet-result.json'
    report = json.loads(report_path.read_text())
    report['missions'][3]['requested_gait'] = 'run'
    report['phase_checkpoint_sha256'] = 'b' * 64
    report['missions'][3]['running'] = {'running_verified': False}
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match='verified running'):
        RecordedTake(take_directory)
    report['missions'][3]['running']['running_verified'] = True
    report_path.write_text(json.dumps(report))
    assert RecordedTake(take_directory).report['missions'][3]['running']['running_verified']
