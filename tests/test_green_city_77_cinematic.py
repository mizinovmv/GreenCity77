import json

import numpy as np
import pytest

from green_city.green_city_77_cinematography import FPS, RESOLUTION, plan_shots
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
    poses = np.zeros((1500, len(missions), 2, 7), dtype=np.float32)
    for index, mission in enumerate(missions):
        mission['success'] = True
        mission['depart_at_s'] = 3.
        poses[:, index, 0, :3] = np.linspace([*mission['start_xy'], .9], mission['final_xyz'], len(poses))
        poses[:, index, 1, :3] = poses[:, index, 0, :3] + [0., 0., .70]
    poses[..., 6] = 1.
    observations = tmp_path / 'physics-observations.npz'
    np.savez_compressed(observations, body_poses=poses, body_names=['root', 'neck_pitch_link'],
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


def test_recorded_ball_orientations_are_optional_but_must_be_unit_quaternions(take_directory):
    assert RecordedTake(take_directory).ball_orientations is None
    path = take_directory / 'physics-observations.npz'
    with np.load(path) as recording:
        samples = dict(recording)
    report_path = take_directory / 'fleet-result.json'
    report = json.loads(report_path.read_text())

    def save_rotations(rotations):
        np.savez_compressed(path, **samples, ball_orientations=rotations)
        report['observations_sha256'] = file_sha256(path)
        report_path.write_text(json.dumps(report))

    rotations = np.zeros((*samples['ball_positions'].shape[:2], 4), dtype=np.float32)
    rotations[..., 3] = 1.
    rotations[-1, 0] = (0., 1., 0., 0.)
    save_rotations(rotations)
    np.testing.assert_array_equal(RecordedTake(take_directory).ball_orientations, rotations)

    rotations[-1, 0] = 0.
    save_rotations(rotations)
    with pytest.raises(ValueError, match='Invalid native ball orientations'):
        RecordedTake(take_directory)


def test_every_shot_moves_the_camera(take_directory):
    take = RecordedTake(take_directory)
    for shot in plan_shots(take):
        start_eye, start_target = shot.framing(0., take)
        end_eye, end_target = shot.framing((shot.frames - 1) / FPS, take)
        assert np.linalg.norm(end_eye - start_eye) > .05, shot.name
        assert np.linalg.norm(end_target - start_target) > .05, shot.name


def test_head_closeup_tracks_the_recorded_neck(take_directory):
    take = RecordedTake(take_directory)
    closeup = plan_shots(take, head_closeup=True)[-1]
    assert closeup.name == '08-head' and closeup.actor == 2
    assert closeup.frames == 120
    eye, target = closeup.framing(0., take)
    _, target_later = closeup.framing(1., take)
    assert target[2] == pytest.approx(1.74)
    assert target_later[0] < target[0] and target_later[1] == pytest.approx(target[1])
    assert .8 < np.linalg.norm(eye - target) < 1.1


def test_showcase_cut_covers_measured_actions(take_directory):
    from green_city.showcase import plan_showcase

    take = RecordedTake(take_directory)
    missions = take.report['missions']
    missions[0].update(route='quay_2_0', harbor_signal={'start_s': 17.2, 'duration_s': 4.2})
    missions.append({'route': 'run_quay', 'duty': 'quay_run', 'start_xy': [-59., 9.],
                     'checkpoint_xy': [[-36., 9.]], 'running': {'window_s': [6.2, 13.9]}})
    take.report.update(layout='neighborhood', shared_motor_sha256='a' * 64, robots=6, successful=6,
                       conversation={'turns': [{'route': 'market_0_1', 'start_s': 9.4, 'duration_s': 2.8},
                                               {'route': 'market_0_1', 'start_s': 12.2, 'duration_s': 2.8}]})
    original_xy = take.smoothed_xy
    take.smoothed_xy = lambda t, actor, **kwargs: original_xy(t, actor % 4, **kwargs)
    shots = plan_showcase(take)
    assert [shot.name for shot in shots] == [
        'green-approach', 'port-arrival', 'crossing-release', 'market-check-in',
        'court-strike', 'quay-courier', 'ferry-signal', 'port-afterglow',
    ]
    assert 34 <= sum(shot.frames for shot in shots) / FPS <= 40
    assert shots[2].time(shots[2].frames - 1) - missions[3]['depart_at_s'] >= 5.0
    for shot in shots:
        assert take.first_s <= shot.time(0) < shot.time(shot.frames - 1) <= take.last_s
    for shot, events in ((shots[2], (2.8, 3.)), (shots[3], (9.4, 15.)),
                         (shots[4], (7.97, 8.62)), (shots[6], (17.2, 21.4))):
        assert all(shot.time(0) <= event <= shot.time(shot.frames - 1) for event in events)

    opening = shots[0]
    assert opening.actor == 2 and opening.frames == 87
    half_sensor_height = 18. * RESOLUTION[1] / RESOLUTION[0]
    for frame in (0, round(opening.still_s * FPS), opening.frames - 1):
        eye, target = opening.framing(frame / FPS, take)
        forward = target - eye
        forward /= np.linalg.norm(forward)
        right = np.cross(forward, [0., 0., 1.])
        right /= np.linalg.norm(right)
        up = np.cross(right, forward)
        root = take.smoothed_xy(opening.time(frame), opening.actor)
        offsets = np.array([[*root, 0.], [*root, 1.82]]) - eye
        depth = offsets @ forward
        assert np.all(depth > 0.)
        horizontal = offsets @ right / depth * opening.lens_mm
        assert np.all((0. < horizontal) & (horizontal < .95 * 18.))
        assert np.all(np.abs(offsets @ up / depth * opening.lens_mm) < .95 * half_sensor_height)

    missions[opening.actor]['walking'] = {'measured': True, 'window_s': [3., 6.25]}
    assert plan_showcase(take)[0].start_s == opening.start_s
    take.report['motion_refinement'] = {'market_swing_dorsiflexion_rad': .16}
    steady_opening = plan_showcase(take)[0]
    assert steady_opening.frames == opening.frames
    assert steady_opening.start_s == 101 / FPS
    assert steady_opening.time(steady_opening.frames - 1) <= 6.25


def test_showcase_shell_is_black_and_preserves_the_green_wave():
    pytest.importorskip('pxr')
    from pxr import Sdf, Usd, UsdGeom, UsdShade

    from green_city.green_head_finish import SHELL_FINISH, WAVE_EMISSION
    from green_city.showcase import dress_green_shells

    stage = Usd.Stage.CreateInMemory()
    actor = '/World/Fleet/Green_0'
    panel = UsdGeom.Mesh.Define(stage, actor + '/torso_yaw_link').GetPrim()
    head = '/World/GreenHeadFinishes/Shell'
    tint = UsdShade.Shader.Define(stage, head + '/TrimMask')
    tint_scale = tint.CreateInput('scale', Sdf.ValueTypeNames.Float4)
    tint_scale.Set((*SHELL_FINISH[0], 1.))
    wave = UsdShade.Shader.Define(stage, head + '/LightMask')
    wave_scale = wave.CreateInput('scale', Sdf.ValueTypeNames.Float4)
    wave_scale.Set((*WAVE_EMISSION, 1.))

    dress_green_shells(stage, [actor])

    material, _ = UsdShade.MaterialBindingAPI(panel).ComputeBoundMaterial()
    surface, _, _ = material.ComputeSurfaceSource()
    rgb = tuple(surface.GetInput('diffuseColor').Get())
    assert max(rgb) <= .04 and max(rgb) - min(rgb) <= .008
    assert not surface.GetInput('emissiveColor')
    assert tuple(tint_scale.Get()) == pytest.approx((*SHELL_FINISH[0], 1.))
    assert tuple(wave_scale.Get()) == pytest.approx((*WAVE_EMISSION, 1.))


def test_showcase_master_requires_the_rendered_scene_digest(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Sdf, Usd, UsdUtils
    from types import SimpleNamespace

    from scripts.finish_green_city_77_showcase import verify_showcase_scene

    root = tmp_path / 'scene.usda'
    package = tmp_path / 'GreenCity77.usdz'
    stage = Usd.Stage.CreateNew(str(root))
    stage.SetDefaultPrim(stage.DefinePrim('/World', 'Xform'))
    stage.GetRootLayer().customLayerData = {'fleet_result_sha256': 'report', 'observations_sha256': 'poses'}
    stage.Save()
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(root)), str(package))
    take = SimpleNamespace(report_sha256='report', observations_sha256='poses')

    with pytest.raises(ValueError, match='scene digest'):
        verify_showcase_scene(take, package, None)
    assert verify_showcase_scene(take, package, file_sha256(package)) == file_sha256(package)


def test_traffic_closeups_frame_the_existing_parking_bays(take_directory):
    take = RecordedTake(take_directory)
    sedan, suv = plan_shots(take, traffic_closeups=True)[1:3]
    assert [shot.name for shot in (sedan, suv)] == ['10-traffic-sedan', '11-traffic-suv']
    assert sedan.target[:2] == (-45.6, -4.15)
    assert suv.target[:2] == (-23.4, 3.88)
    for shot in (sedan, suv):
        assert shot.frames == 135
        assert take.first_s <= shot.time(0) < shot.time(shot.frames - 1) <= take.last_s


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
    report['missions'][3]['running'] = {'running_verified': True, 'window_s': [7.2, 10.1]}
    report_path.write_text(json.dumps(report))
    crosswalk = plan_shots(RecordedTake(take_directory))[1]
    assert crosswalk.actor == 3
    assert crosswalk.start_s + .8 <= 7.2 < 10.1 <= crosswalk.start_s + 5.8


def test_cinematic_accepts_a_running_take_from_one_shared_policy(take_directory):
    path = take_directory / 'fleet-result.json'
    report = json.loads(path.read_text())
    report.update(shared_motor_sha256=report['checkpoint_sha256'], shared_motor_steps_per_robot=1500)
    report['missions'][3].update(requested_gait='run', running={'running_verified': True, 'window_s': [7.2, 10.1]})
    path.write_text(json.dumps(report))
    assert plan_shots(RecordedTake(take_directory))[1].actor == 3

    for override in (dict(shared_motor_sha256='b' * 64), dict(shared_motor_steps_per_robot=1499),
                     dict(shared_motor_steps_per_robot=None)):
        path.write_text(json.dumps(report | override))
        with pytest.raises(ValueError, match='Shared motor evidence does not cover the whole take'):
            RecordedTake(take_directory)


def test_quay_shot_tracks_the_verified_runner_at_speed(take_directory):
    path = take_directory / 'fleet-result.json'
    report = json.loads(path.read_text())
    report['phase_checkpoint_sha256'] = 'b' * 64
    report['missions'][0].update(duty='quay_run', requested_gait='run',
                                 running={'running_verified': True, 'window_s': [7., 13.]})
    path.write_text(json.dumps(report))
    quay = next(shot for shot in plan_shots(RecordedTake(take_directory)) if shot.name == '05-quay')
    assert quay.actor == 0
    assert 7. < quay.start_s + 2. < quay.start_s + 6. < 13.


def test_conversation_coverage_requires_both_physical_turns(take_directory):
    path = take_directory / 'fleet-result.json'
    report = json.loads(path.read_text())
    report['conversation'] = {'success': True, 'turns': [
        {'route': 'market_0_1', 'start_s': 9., 'success': True},
        {'route': 'quay_1_1', 'start_s': 11.8, 'success': False},
    ]}
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match='both verified conversation turns'):
        RecordedTake(take_directory)
    report['conversation']['turns'][1]['success'] = True
    path.write_text(json.dumps(report))
    shot = plan_shots(RecordedTake(take_directory))[-1]
    assert shot.name == '09-dialogue' and shot.start_s < 9. < 11.8 < shot.time(shot.frames - 1)


def test_waterfront_cut_checks_both_gaits_of_each_robot(take_directory):
    path = take_directory / 'fleet-result.json'
    report = json.loads(path.read_text())
    report.update(phase_checkpoint_sha256='b' * 64, run_checkpoint_sha256='c' * 64, muster_release_s=11.)
    for mission in report['missions']:
        mission.update(duty='waterfront_run', requested_gait='walk_run', reached_at_s=[10., 25.],
                       final_supported_hold_s=2.,
                       walking={'measured': True, 'window_s': [3., 8.], 'landings_left_right': [4, 4],
                                'cadence_steps_per_min': 94., 'human_reference_steps_per_min': 88.,
                                'alternation_fraction': 1., 'no_support_fraction': 0.,
                                'median_ankle_lift_m': .06, 'median_supported_ankle_speed_m_s': .01,
                                'median_ankle_lift_m_left_right': [.06, .06],
                                'reciprocal_arm_swing_correlation': .9,
                                'arm_stride_correlation_left_right': [.91, .89],
                                'supported_ankle_speed_m_s_left_right': [.01, .02],
                                'shoulder_pitch_range_rad_left_right': [.45, .43]},
                       running={'window_s': [13., 22.], 'running_verified': True})
    recordings = take_directory / 'physics-observations.npz'
    with np.load(recordings, allow_pickle=False) as data:
        values = dict(data)
    values.update(ball_names=[], ball_positions=np.empty((len(values['body_poses']), 0, 3)))
    np.savez_compressed(recordings, **values)
    report['observations_sha256'] = file_sha256(recordings)
    path.write_text(json.dumps(report))
    shots = plan_shots(RecordedTake(take_directory))
    assert [shot.name for shot in shots] == ['12-muster', '13-pack', '14-finish']
    assert 3. <= shots[0].start_s < shots[0].time(shots[0].frames - 1) <= 8.
    assert 13. <= shots[1].start_s < shots[1].time(shots[1].frames - 1) <= 22.
    assert shots[2].start_s < 28. < shots[2].time(shots[2].frames - 1)
    for mission in report['missions']:
        mission['running']['window_s'] = [16.10, 21.38]
    report['missions'][shots[1].actor]['running']['window_s'] = [16.10, 20.]
    path.write_text(json.dumps(report))
    pack = plan_shots(RecordedTake(take_directory))[1]
    assert pack.actor != shots[1].actor and pack.frames == 159
    assert pack.start_s == 16.10 and pack.time(pack.frames - 1) <= 21.38
    last = report['missions'][-1]
    report['muster_release_s'] = 16.24
    for mission in report['missions']:
        mission['running']['window_s'] = [17., 22.]
    last['reached_at_s'][0] = 15.24
    path.write_text(json.dumps(report))
    RecordedTake(take_directory)
    for group, key, value in [('walking', 'arm_stride_correlation_left_right', [.91, -.81]),
                              ('running', 'running_verified', False), ('running', 'window_s', [16., 22.])]:
        original = last[group][key]
        last[group][key] = value
        path.write_text(json.dumps(report))
        with pytest.raises(ValueError, match='every Green'):
            RecordedTake(take_directory)
        last[group][key] = original


def test_street_only_edit_checks_its_source_report(take_directory):
    from scripts.finish_green_city_77_trailer import read_reel

    path = take_directory / 'fleet-result.json'
    report = json.loads(path.read_text())
    video = take_directory / 'green_city_77_.mp4'
    video.write_bytes(b'source reel')
    metadata = {key: report[key] for key in ('robots', 'successful', 'checkpoint_sha256', 'observations_sha256')}
    metadata.update(fps=30, resolution=[2560, 1440], run=str(take_directory), shots=[{'shot': '01-district'}],
                    video_sha256=file_sha256(video), fleet_result_sha256=file_sha256(path))
    (take_directory / 'cinematic.json').write_text(json.dumps(metadata))
    assert '01-district' in read_reel(take_directory)
    path.write_text(json.dumps(report, indent=2))
    with pytest.raises(ValueError, match='fleet report does not match'):
        read_reel(take_directory)


def test_third_person_camera_follows_behind_the_full_body(take_directory):
    from scripts.finish_green_city_77_trailer import CUT, DIALOGUE_CUT, TRAFFIC_CUT, WATERFRONT_CUT

    take = RecordedTake(take_directory)
    follows = [shot for shot in plan_shots(take, third_person=True) if shot.name.endswith('-follow')]
    assert {shot.name for shot in follows} == {'15-crossing-follow', '17-football-follow'}
    for shot in follows:
        mission = take.report['missions'][shot.actor]
        direction = np.subtract(mission['checkpoint_xy'][-1], mission['start_xy'])
        direction /= np.linalg.norm(direction)
        for elapsed in (0., shot.duration_s / 2., shot.duration_s - 1 / FPS):
            root = take.smoothed_xy(shot.start_s + elapsed, shot.actor)
            eye, aim = shot.framing(elapsed, take)
            assert np.dot(eye[:2] - root, direction) < -3. and np.dot(aim[:2] - root, direction) > 1.
    for cut in (CUT, DIALOGUE_CUT, TRAFFIC_CUT, WATERFRONT_CUT):
        assert sum(length for _, _, length in cut) == 40. and all(name != '08-head' for name, _, _ in cut)


def test_resident_pair_rejects_a_mixed_city_take(take_directory):
    path = take_directory / 'fleet-result.json'
    report = json.loads(path.read_text())
    report['layout'] = 'resident_pair'
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match='named resident pair'):
        RecordedTake(take_directory)


def test_neighborhood_editor_requires_all_native_errands(take_directory):
    from scripts.finish_green_city_77_trailer import NEIGHBORHOOD_CUT, read_reel

    path = take_directory / 'fleet-result.json'
    report = json.loads(path.read_text())
    report['layout'] = 'neighborhood'
    path.write_text(json.dumps(report))
    video = take_directory / 'green_city_77_.mp4'
    video.write_bytes(b'partial reel')
    meta = dict(fps=30, resolution=[2560, 1440], robots=6, successful=6, run=str(take_directory),
                shots=[{'shot': '01-district'}], video_sha256=file_sha256(video), fleet_result_sha256=file_sha256(path))
    (take_directory / 'cinematic.json').write_text(json.dumps(meta))
    with pytest.raises(ValueError, match='all eight resident shots'):
        read_reel(take_directory)
    report['missions'][0].update(route='quay_2_0', harbor_signal={'success': True, 'elbow_pulses': 2})
    path.write_text(json.dumps(report))
    meta.update(fleet_result_sha256=file_sha256(path), shots=[{'shot': name} for name, _, _ in NEIGHBORHOOD_CUT])
    (take_directory / 'cinematic.json').write_text(json.dumps(meta))
    with pytest.raises(ValueError, match='hand raised'):
        read_reel(take_directory)


def test_port_trailer_matches_the_kick_across_angles_and_excludes_the_head_shot(take_directory):
    from scripts.finish_green_city_77_trailer import NEIGHBORHOOD_CUT, PORT_CUT

    take = RecordedTake(take_directory)
    shots = {s.name: s for s in plan_shots(take, harbor_reveal=True, third_person=True)}
    edit = {name: (offset, duration) for name, offset, duration in PORT_CUT}
    assert PORT_CUT[0][0] == '20-harbor-reveal' and shots['20-harbor-reveal'].duration_s >= sum(PORT_CUT[0][1:])
    for cut in (PORT_CUT, NEIGHBORHOOD_CUT):
        assert all(name != '08-head' for name, _, _ in cut)
        assert sum(round(duration * FPS) for _, _, duration in cut) == 1200
    follow = shots['17-football-follow'].start_s + sum(edit['17-football-follow'])
    contact = shots['04-football'].start_s + edit['04-football'][0]
    assert follow == pytest.approx(contact)
    ball = next(m['ball'] for m in take.report['missions'] if m['duty'] == 'football')
    assert contact < ball['first_contact_s'] < ball['goal_s'] < contact + edit['04-football'][1]
