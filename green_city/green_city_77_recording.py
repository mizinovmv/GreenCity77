"""Read native green_city_77_ poses at the end of every control step."""

from hashlib import sha256
import json

import numpy as np

from .green_city_77_routes import CROSSINGS


def file_sha256(path):
    digest = sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify_human_control(report, frames):
    from green_locomotion.human_motion import MODES

    counts = np.asarray(report['human_motion_mode_steps'])
    missions = report['missions']
    if (counts.shape != (len(missions), len(MODES)) or counts.dtype.kind not in 'iu'
            or np.any(counts < 0) or np.any(counts.sum(axis=1) != frames)):
        raise ValueError('Every recorded robot needs a policy decision on every control step')
    speakers = {turn['route'] for turn in report.get('conversation', {}).get('turns', ())}
    for mission, row in zip(missions, counts):
        required = {mission['requested_gait'], 'rest'}
        if 'ball' in mission:
            required.add('kick')
        if 'harbor_signal' in mission:
            required.add('signal')
        if mission['route'] in speakers:
            required.add('speak')
        if any(row[MODES.index(mode)] == 0 for mode in required):
            raise ValueError(f"Missing trained motion for {mission['route']}")


class PoseRecorder:
    def __init__(self, robot, assignments, steps, period):
        self.route_names = [assignment.route.name for assignment in assignments]
        self.body_names = list(robot.body_names)
        self.ball_names = [a.route.name for a in assignments if a.route.duty == 'football']
        self.body_poses = np.empty((steps, len(assignments), len(self.body_names), 7), dtype=np.float32)
        self.ball_positions = np.empty((steps, len(self.ball_names), 3), dtype=np.float32)
        self.ball_orientations = np.empty((steps, len(self.ball_names), 4), dtype=np.float32)
        self.period = period

    def capture(self, step, robot, balls):
        # Isaac Lab body_link_pose_w is world position followed by an XYZW quaternion.
        self.body_poses[step] = robot.data.body_link_pose_w.torch.cpu().numpy()
        for index, name in enumerate(self.ball_names):
            self.ball_positions[step, index] = balls[name].xyz
            self.ball_orientations[step, index] = balls[name].orientation_xyzw

    def save(self, path):
        np.savez_compressed(path, body_poses=self.body_poses, body_names=self.body_names,
                            route_names=self.route_names, ball_positions=self.ball_positions,
                            ball_orientations=self.ball_orientations,
                            ball_names=self.ball_names, frame_period_s=self.period,
                            first_sample_s=self.period, signal_times_s=[t for _, t in CROSSINGS])
        return file_sha256(path)


class RecordedTake:
    def __init__(self, directory):
        self.directory = directory
        report_path = directory / 'fleet-result.json'
        self.report = json.loads(report_path.read_text())
        self.report_sha256 = file_sha256(report_path)
        missions = self.report['missions']
        robots = self.report['robots']
        if not (self.report['shared_world'] and robots == self.report['successful'] == len(missions)
                and all(mission['success'] for mission in missions)):
            raise ValueError('The cinematic needs a successful shared-world fleet result')
        if not self.report.get('checkpoint_sha256'):
            raise ValueError('The fleet result is missing the trained checkpoint SHA-256')
        dialogue = self.report.get('conversation')
        layout = self.report.get('layout')
        plan_file = directory / 'task-plan.json'
        plan_sha = self.report.get('task_plan_sha256')
        if plan_sha or layout == 'task_plan' or plan_file.is_file() or any('assigned_task' in m for m in missions):
            from .task_planner import MARKET_TASKS, missions_by_route, parse_plan

            raw_plan = plan_file.read_bytes() if plan_file.is_file() else None
            if raw_plan is None or sha256(raw_plan).hexdigest() != plan_sha:
                raise ValueError('The task plan does not match the fleet result')
            plan = parse_plan(raw_plan)
            assigned = missions_by_route(plan)
            reported = {m['route']: {'robot': m.get('robot'), 'task': m.get('assigned_task')} for m in missions}
            speakers = {turn['route'] for turn in (dialogue or {}).get('turns', ())}
            expected_speakers = {route for route, m in assigned.items()
                                 if plan['market_conversation'] and m['task'] in MARKET_TASKS}
            if (reported != assigned or len(reported) != robots or speakers != expected_speakers
                    or any((m['assigned_task'] == 'harbor_signal') != bool(m.get('harbor_signal', {}).get('success'))
                           for m in missions)):
                raise ValueError('The recorded missions do not match the task plan')
        if layout in ('neighborhood', 'resident_pair'):
            from .green_city_77_neighborhood import RESIDENTS
            by_route = {mission['route']: mission for mission in missions}
        if layout == 'neighborhood':
            signal = by_route.get('quay_2_0', {}).get('harbor_signal', {})
            if (robots != len(RESIDENTS) or set(by_route) != set(RESIDENTS) or dialogue is None
                    or not signal.get('success') or signal.get('elbow_pulses') != 2
                    or signal.get('hand_above_shoulder_s', 0.) < .40
                    or not all(1 <= m.get('peak_residents_within_4m', 0) <= 2 for m in missions)):
                raise ValueError('The neighborhood needs six dispersed residents and the measured harbor signal')
        if layout == 'resident_pair':
            pairs = [set(RESIDENTS[i:i+2]) for i in range(0, len(RESIDENTS), 2)]
            if (robots != 2 or set(by_route) not in pairs or self.report.get('minimum_robot_spacing_m', 0.) < 20.
                    or any(m['duty'] != 'waterfront_run' for m in missions)):
                raise ValueError('The gait take needs one named resident pair on separate waterfront routes')
        if dialogue is not None and not (dialogue['success'] and len(dialogue['turns']) == 2
                                         and all(turn['success'] for turn in dialogue['turns'])):
            raise ValueError('The cinematic needs both verified conversation turns')
        if any(m.get('requested_gait') == 'run' for m in missions):
            if not self.report.get('phase_checkpoint_sha256') or any(
                    not m.get('running', {}).get('running_verified')
                    for m in missions if m.get('requested_gait') == 'run'):
                raise ValueError('The fleet result lacks verified running or the phase checkpoint SHA-256')
        waterfront = [m for m in missions if m['duty'] == 'waterfront_run']
        if waterfront:
            from .green_city_77_gait import verified_walk

            coast_hash = self.report.get('waterfront_coast_sha256')
            if coast_hash and file_sha256(directory / 'waterfront-coast.usda') != coast_hash:
                raise ValueError('Race-day scenery does not match the fleet result')
            release = self.report.get('muster_release_s')
            if (len(waterfront) != robots or not self.report.get('phase_checkpoint_sha256')
                    or not self.report.get('run_checkpoint_sha256') or release is None or any(
                        not (m.get('requested_gait') == 'walk_run' and verified_walk(m.get('walking', {}))
                             and m.get('running', {}).get('running_verified') and len(m['reached_at_s']) == 2
                             and m.get('final_supported_hold_s', 0.) >= 1.
                             and m['walking']['window_s'][1] < m['reached_at_s'][0]
                             and round(m['reached_at_s'][0] + 1., 3) <= release <= m['running']['window_s'][0]
                             and m['running']['window_s'][1] < m['reached_at_s'][1]) for m in waterfront)):
                raise ValueError('The waterfront cut needs a measured walk, run and both stops for every Green')

        path = directory / 'physics-observations.npz'
        self.observations_sha256 = file_sha256(path)
        if self.observations_sha256 != self.report.get('observations_sha256'):
            raise ValueError('Pose observations do not match the fleet result')
        with np.load(path, allow_pickle=False) as recording:
            self.body_poses = recording['body_poses']
            self.body_names = recording['body_names'].tolist()
            self.ball_positions = recording['ball_positions']
            self.ball_orientations = recording.get('ball_orientations')
            self.ball_names = recording['ball_names'].tolist()
            self.period = float(recording['frame_period_s'])
            self.first_s = float(recording['first_sample_s'])
            self.signal_times = recording['signal_times_s'].tolist()
            routes = recording['route_names'].tolist()

        if not np.isclose(self.period, self.report['control_dt_s']) or self.period <= 0:
            raise ValueError('Recording interval does not match the physics control interval')
        frames = round(self.report['sim_seconds'] / self.period)
        if self.report.get('human_motion_sha256'):
            verify_human_control(self.report, frames)
        expected_routes = [mission['route'] for mission in missions]
        expected_balls = [mission['route'] for mission in missions if mission['duty'] == 'football']
        if (routes != expected_routes or self.ball_names != expected_balls
                or self.body_poses.shape != (frames, robots, len(self.body_names), 7)
                or self.ball_positions.shape != (frames, len(self.ball_names), 3)
                or not np.isclose(self.first_s, self.period)
                or not np.isfinite(self.body_poses).all() or not np.isfinite(self.ball_positions).all()):
            raise ValueError('Invalid native pose samples or fleet ordering')
        rotations = self.ball_orientations
        if rotations is not None and (
                rotations.shape != (frames, len(self.ball_names), 4)
                or not np.allclose(np.linalg.norm(rotations, axis=-1), 1., atol=1e-3)):
            raise ValueError('Invalid native ball orientations')
        self.root = self.body_names.index('root')
        self.times = self.first_s + np.arange(frames) * self.period
        self.last_s = float(self.times[-1])
        if not np.allclose(self.body_poses[-1, :, self.root, :3],
                           [mission['final_xyz'] for mission in missions], atol=1e-4, rtol=0.):
            raise ValueError('The last recorded root poses disagree with the fleet result')

    def smoothed_xy(self, t, index, *, ball=False):
        if ball:
            points = self.ball_positions[:, index]
        else:
            points = self.body_poses[:, index, self.root, :3]
        # Smoothing changes the camera aim only. The replay uses the original samples.
        window = t + np.array([-.36, -.18, 0., .18, .36])
        weights = (.08, .24, .36, .24, .08)
        return np.asarray([np.dot(np.interp(window, self.times, points[:, axis]), weights)
                           for axis in (0, 1)])
