"""Run randomized Green assignments with live physics in one coastal district."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from secrets import randbits
import time

from green_locomotion.phase_gait import PhaseGait
from green_locomotion.contact_stride import ContactStride

from .green_city_77_gait import ArmSwing, FleetGait, verified_walk
from .green_city_77_routes import CONTACT_N, Duty, FLEET_RANGE, MIN_START_SPACING_M, assign, assign_waterfront
from .green_city_77_sport import observe_balls, spawn_balls


def attach_fleet_actor(policy, env, checkpoints):
    """Use checkpoint row groups with the same native WBC joint mapping."""
    import torch

    groups = []
    metadata = {}
    for name, checkpoint, ids in checkpoints:
        weights = checkpoint.read_bytes()
        actor = torch.jit.load(BytesIO(weights), map_location=env.device).eval()
        groups.append((actor, torch.as_tensor(ids, device=env.device, dtype=torch.long)))
        metadata[name] = str(checkpoint)
        metadata[f'{name}_sha256'] = sha256(weights).hexdigest()
    robot = env.scene['robot']
    pelvis = robot.body_names.index('pelvis_link')
    actions = len(policy.controller.joint_names)
    tracing = os.environ.get('GREEN_MOTOR_DEMONSTRATIONS') == '1'
    if tracing and not hasattr(policy, 'demonstrations'):
        policy.demonstrations = []

    def infer(observations):
        proprioception = torch.as_tensor(observations, device=env.device)
        # The collision deck is at z=0, so all 153 scan points have the same height.
        height = (robot.data.body_link_pos_w.torch[:, pelvis, 2:3] - .9).clamp(-.5, .5)
        inputs = torch.cat((proprioception, height.expand(-1, 153)), dim=1)
        output = inputs.new_empty((len(inputs), actions))
        for actor, ids in groups:
            output[ids] = actor(inputs[ids])
        bounded = output.clamp(-10., 10.)
        if tracing:
            policy.demonstrations.append(torch.cat((proprioception, height, bounded), dim=1).cpu().numpy())
        return bounded.cpu().numpy()

    policy.controller.inference = infer
    return metadata


def attach_courier_residual(policy, env, assignments, checkpoint, scale, shared_motor_sha256):
    import torch
    from green_locomotion.courier_residual import CourierResidual, residual_metadata

    rows = [i for i, assignment in enumerate(assignments) if assignment.route.name == 'run_quay']
    if (len(rows) != 1 or assignments[rows[0]].route.duty != 'quay_run'
            or not assignments[rows[0]].running):
        raise ValueError('The courier residual requires one running Green on the quay courier route')
    weights = checkpoint.read_bytes()
    extras = {'courier-residual.json': ''}
    actor = torch.jit.load(BytesIO(weights), map_location=env.device, _extra_files=extras).eval()
    metadata = dict(courier_residual=str(checkpoint), courier_residual_sha256=sha256(weights).hexdigest(),
                    courier_residual_scale=scale)
    artifact = residual_metadata(extras, shared_motor_sha256)
    if artifact is not None:
        metadata['courier_residual_metadata'] = artifact
    if scale == 0.:
        return None, metadata

    controller = CourierResidual(env, policy, rows=rows)

    def action(phase, blend, forward, rest_blend):
        targets = policy.prepare_targets(env)
        observation = controller.observe(phase, blend, forward)
        correction = actor(observation)
        if scale != 1.:
            correction = torch.clamp(correction, -1., 1.) * scale
        controller.apply(targets, correction, blend, forward)
        return policy.finish_targets(env, targets, rest_blend=rest_blend)

    return action, metadata


def reset_fleet(env, env_ids, starts):
    import torch
    from isaaclab.envs.mdp import reset_scene_to_default
    from isaaclab.utils.math import quat_from_euler_xyz

    reset_scene_to_default(env, env_ids, reset_joint_targets=True)
    robot = env.scene['robot']
    assigned = torch.as_tensor(starts, dtype=torch.float32, device=env.device)[env_ids]
    pose = robot.data.default_root_pose.torch[env_ids].clone()
    pose[:, :2] = assigned[:, :2]
    zero = torch.zeros_like(assigned[:, 2])
    pose[:, 3:] = quat_from_euler_xyz(zero, zero, assigned[:, 2])
    robot.write_root_pose_to_sim_index(root_pose=pose, env_ids=env_ids)


def world_geometry(cfg, district, surroundings):
    import isaaclab.sim as sim
    from isaaclab.assets import AssetBaseCfg

    cfg.scene.ground = AssetBaseCfg(prim_path='/World/green_city_77_', collision_group=-1,
                                    spawn=sim.UsdFileCfg(usd_path=str(district)))
    if surroundings:
        cfg.scene.coast = AssetBaseCfg(prim_path='/World/Coast',
                                      spawn=sim.UsdFileCfg(usd_path=str(surroundings)))


def run_episode(env, assignments, seconds, seed, view=None, *, checkpoint=None, phase_checkpoint=None,
                run_checkpoint=None, walk_rhythm=False, lane_feedback=False, run_airborne=False, run_spring=False,
                conversation_pair=None, record_poses=False, controller_config=None, neighborhood=False,
                human_motion_checkpoint=None, human_motion_gain=.75, human_gait_gains=None, shared_motor=None,
                courier_residual=None, courier_residual_scale=1., record_support_trace=False, refined_motion=False):
    import numpy as np
    import torch
    from isaaclab.utils.math import euler_xyz_from_quat
    from pxr import UsdPhysics
    from green_diagnostic.run import guard_root
    from green_locomotion.contact_stride import ease
    from green_locomotion.wbc_policy import NativeGreenWBC
    from .green_city_77_dialogue import MarketDialogue
    from .green_city_77_neighborhood import (
        COURIER_STANDING_REFERENCE_GAIN, HARBOR_LOWERING_S, MARKET_SETTLING_S, MARKET_SWING_DORSIFLEXION_RAD,
        RUNNING_RESPONSE, TARGET_RESPONSE_S, WALKING_TOE_CLEARANCE_RAD, WalkingToeClearance, joint_response_times,
        walking_approach_speed, walking_hold_command,
    )

    from .quay_approach import guide

    if courier_residual is not None and (shared_motor is None or not 0. <= courier_residual_scale <= 1.):
        raise ValueError('The courier residual requires a shared motor and a scale in [0, 1]')
    if record_support_trace and not record_poses:
        raise ValueError('Recording the support trace requires recorded poses')
    if refined_motion and shared_motor is None:
        raise ValueError('Refined motion requires the shared city motor')
    toe_corrections = {'cross_0_2': (.11, 0.), 'quay_2_0': (.11, 0.)} if refined_motion else {}
    walking_approach = {
        'cross_0_2': dict(launch_s=.72, brake_preview_s=.20),
        'market_0_1': dict(brake_preview_s=.10),
        'quay_2_0': dict(brake_preview_s=.20),
    } if refined_motion else {}
    market_hold_s = .40 if refined_motion else 0.
    market_walk_response_s = .085 if refined_motion else None
    market_response_s = .10 if refined_motion else None
    harbor_response_s = .14 if refined_motion else None
    football_recovery_gain = 1. if refined_motion else 0.
    football_approach_brake = .04 if refined_motion else 0.
    approach_steps = 0
    duties = [Duty(assignment) for assignment in assignments]
    robot = env.scene['robot']
    if robot.num_instances != len(duties) or env.scene.cfg.filter_collisions:
        raise RuntimeError('Expected all assigned robots in the same physical city')
    if not env.scene.stage.GetPrimAtPath('/World/green_city_77_/Collision/Deck').HasAPI(UsdPhysics.CollisionAPI):
        raise RuntimeError('The shared district deck has no collision')
    sensor = env.scene.sensors['contact_forces']
    ankle_names = ['left_ankle_roll_link', 'right_ankle_roll_link']
    feet, _ = sensor.find_bodies(ankle_names, preserve_order=True)
    ankles, _ = robot.find_bodies(ankle_names, preserve_order=True)
    pitch_names = ('left_shoulder_pitch_joint', 'right_shoulder_pitch_joint')
    shoulders = [robot.joint_names.index(name) for name in pitch_names]
    env.reset(seed=seed)
    policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'], controller_config=controller_config)
    settling_s = MARKET_SETTLING_S if shared_motor else 0.
    dialogue = (MarketDialogue(conversation_pair, assignments, policy.controller, robot, settling_s=settling_s)
                if conversation_pair else None)
    signal = None
    passive_arm = ()
    if neighborhood and conversation_pair:
        from .green_city_77_neighborhood import HarborSignal
        attendant = next(i for i, duty in enumerate(duties) if duty.assignment.route.name == 'quay_2_0')
        wrist_neutral = policy.defaults[attendant, policy.leaders.index(HarborSignal.wrist)]
        signal = HarborSignal(attendant, policy.controller, robot, env.step_dt,
                              wrist_neutral=wrist_neutral,
                              max_start_tilt_deg=9.44 if shared_motor else None,
                              lowering_s=HARBOR_LOWERING_S if shared_motor else HarborSignal.default_lowering_s,
                              smooth_gestures=refined_motion)
        if shared_motor:
            passive_arm = [policy.leaders.index(name) for name in signal.passive_arm_joints]
    human = None
    toe_clearance = None
    courier_action = None
    checkpoint_metadata = {}
    if shared_motor:
        from green_locomotion.human_motion import HumanMotionPolicy
        from green_locomotion.kick_context import collect_kick_context
        from green_locomotion.shared_motor import attach_shared_motor
        motion_data, checkpoint_metadata = attach_shared_motor(policy, env, assignments, shared_motor)
        standing_by_duty = {'quay_run': COURIER_STANDING_REFERENCE_GAIN, 'market_checkin': .45}
        standing_gain = [standing_by_duty.get(a.route.duty, 1.) for a in assignments]
        human = HumanMotionPolicy(BytesIO(motion_data), robot, env.step_dt, gait_gains=human_gait_gains,
                                  standing_reference_gain=standing_gain, football_recovery_gain=football_recovery_gain,
                                  football_approach_brake=football_approach_brake)
        toe_clearance = WalkingToeClearance(assignments, env.step_dt, scuff_clearance_rad=toe_corrections)
        policy.motion_reference = human
        base_response = joint_response_times(policy.leaders, assignments)
        policy.set_target_response(base_response)
        if refined_motion:
            harbor_drives = [i for i, name in enumerate(policy.leaders)
                            if name.startswith(('right_shoulder_', 'neck_'))]
            market_drives = [i for i, name in enumerate(policy.leaders)
                            if name.startswith(('left_shoulder_', 'right_shoulder_', 'left_elbow_', 'right_elbow_'))]
        checkpoint_metadata.update(human_motion_sha256=sha256(motion_data).hexdigest(),
                                   human_motion_gain=human_motion_gain,
                                   target_response_s=TARGET_RESPONSE_S, market_settling_s=settling_s)
        refinement = dict(market_swing_dorsiflexion_rad=MARKET_SWING_DORSIFLEXION_RAD,
                          walking_toe_clearance_rad=WALKING_TOE_CLEARANCE_RAD,
                          courier_standing_reference_gain=COURIER_STANDING_REFERENCE_GAIN, **RUNNING_RESPONSE)
        if passive_arm:
            refinement['harbor_passive_arm_blend'] = signal.passive_arm_blend
            refinement['harbor_lowering_s'] = signal.lowering_s
        if refined_motion:
            refinement.update(walk_scuff_clearance_rad=toe_corrections, walking_approach=walking_approach,
                              market_hold_response_s=market_hold_s, market_walking_response_s=market_walk_response_s,
                              market_gesture_response_s=market_response_s, harbor_gesture_response_s=harbor_response_s,
                              harbor_return_hold_deadband_m=.10, football_recovery_gain=football_recovery_gain,
                              football_approach_brake_m_s=football_approach_brake)
        checkpoint_metadata['motion_refinement'] = refinement
        if courier_residual is not None:
            courier_action, courier_metadata = attach_courier_residual(
                policy, env, assignments, courier_residual, courier_residual_scale,
                checkpoint_metadata['shared_motor_sha256'],
            )
            checkpoint_metadata.update(courier_metadata)
    elif human_motion_checkpoint:
        from green_locomotion.human_motion import HumanMotionPolicy
        human = HumanMotionPolicy(human_motion_checkpoint, robot, env.step_dt, gait_gains=human_gait_gains)
        checkpoint_metadata.update(human_motion_sha256=sha256(human_motion_checkpoint.read_bytes()).hexdigest(),
                                   human_motion_gain=human_motion_gain)
    if human is not None and human_gait_gains is not None:
        checkpoint_metadata['human_gait_gains'] = dict(zip(('walk', 'run'), human_gait_gains))
    phased = np.array([a.route.duty != 'football' for a in assignments]) if (phase_checkpoint or shared_motor) else np.zeros(len(assignments), bool)
    running = np.array([a.running for a in assignments])
    lane_rows = np.flatnonzero(phased & (~running | run_spring)) if lane_feedback else ()
    waterfront = assignments[0].route.duty == 'waterfront_run'
    switch_step = None
    if waterfront:
        ids = np.arange(len(duties))
        checkpoint_metadata = attach_fleet_actor(policy, env, [('phase_checkpoint', phase_checkpoint, ids)])
        checkpoint_metadata.update(checkpoint=str(phase_checkpoint),
                                   checkpoint_sha256=checkpoint_metadata['phase_checkpoint_sha256'])
    elif checkpoint is not None and shared_motor is None:
        groups = [('checkpoint', checkpoint, np.flatnonzero(~phased))]
        if phase_checkpoint:
            walking_rows = phased & ~running if run_checkpoint else phased
            groups.append(('phase_checkpoint', phase_checkpoint, np.flatnonzero(walking_rows)))
        if run_checkpoint:
            groups.append(('run_checkpoint', run_checkpoint, np.flatnonzero(running)))
        checkpoint_metadata.update(attach_fleet_actor(policy, env, groups))
    contact_stride = ContactStride.from_weights(human.weights, len(assignments)) if shared_motor else None
    market_pitch = None
    running_response = {}
    if shared_motor:
        market_pitch = MARKET_SWING_DORSIFLEXION_RAD * np.array(
            [a.route.duty == 'market_checkin' for a in assignments])
        running_response = RUNNING_RESPONSE
    phase_gait = (PhaseGait(policy.controller, env.step_dt, propulsion=bool(run_checkpoint or shared_motor),
                           walk_rhythm=walk_rhythm, airborne=run_airborne, spring_run=run_spring,
                           contact_stride=contact_stride, walk_dorsiflexion_rad=market_pitch, **running_response)
                  if (phase_checkpoint or shared_motor) else None)
    guard_root(robot)
    pose = robot.data.root_pose_w.torch.cpu().numpy().copy()
    starts = [a.start_xy for a in assignments]
    if not np.allclose(pose[:, :2], starts, atol=1e-4, rtol=0.):
        raise RuntimeError('Robot indices do not match their assigned spawn locations')
    first, second = np.triu_indices(len(starts), k=1)

    def minimum_spacing(xy):
        return float(np.linalg.norm(xy[first] - xy[second], axis=1).min())

    start_gap = minimum_spacing(pose[:, :2])
    if start_gap < MIN_START_SPACING_M:
        raise RuntimeError(f'Closest spawned robots are {start_gap:.3f} m apart')
    dt = env.step_dt
    steps = round(seconds / dt)
    gait = FleetGait(assignments, steps, dt, env.cfg.decimation)
    arm_swing = ArmSwing(len(duties), dt)
    mass_weights = None
    if running.any():
        masses = robot.data.body_mass.torch.clone()
        mass_weights = masses / masses.sum(dim=1, keepdim=True)
    pitch_indices = [policy.controller.command_names.index(name) for name in pitch_names]
    neutral_pitch = policy.controller.commands[:, pitch_indices].copy()
    feet_xyz = robot.data.body_link_pos_w.torch[:, ankles].cpu().numpy()
    velocity = robot.data.root_lin_vel_w.torch[:, :2].cpu().numpy().copy()
    vy = np.zeros(len(duties))
    recording = None
    if record_poses:
        from .green_city_77_recording import PoseRecorder, file_sha256

        recording = PoseRecorder(robot, assignments, steps, dt)
    support_trace = (np.empty((steps, len(duties), env.cfg.decimation, 2), dtype=np.float32)
                     if record_support_trace else None)
    now = time.monotonic()
    minimum_gap = start_gap
    smooth_crossing = neighborhood and shared_motor is not None
    with torch.inference_mode(), observe_balls(env, assignments) as balls:
        for step in range(steps):
            t = step * dt
            if view:
                view.before_step(t)
            _, _, yaw = euler_xyz_from_quat(robot.data.root_quat_w.torch)
            yaw = yaw.cpu().numpy()
            vx, wz = np.array([duty.command(t, p, y, smooth_crossing=smooth_crossing)
                               for duty, p, y in zip(duties, pose, yaw)]).T
            if refined_motion:
                for i, duty in enumerate(duties):
                    approach = walking_approach.get(duty.assignment.route.name)
                    if approach is not None:
                        vx[i] = walking_approach_speed(duty, t, pose[i], velocity[i], vx[i], **approach)
            if waterfront and switch_step is None:
                # Regroup at the first supported stop before changing the actor.
                # Preserve the physical state, proprioception and action history.
                if all(d.ready_to_run(t) for d in duties):
                    checkpoint_metadata.update(attach_fleet_actor(policy, env, [('run_checkpoint', run_checkpoint, ids)]))
                    phase_gait.reset(ids)
                    switch_step = step
                    checkpoint_metadata['muster_release_s'] = round(t, 3)
                else:
                    vx[[bool(d.reached) for d in duties]] = 0.
            if waterfront and switch_step is not None:
                vx = np.minimum(vx, .30 + (step - switch_step) * dt * 1.05)
            holding = dialogue.hold(t, duties) if dialogue else []
            if signal and duties[signal.index].complete:
                holding = [*holding, signal.index]
            if holding:
                vx[holding] = dialogue.hold_forward(holding, pose, velocity, yaw)
                wz[holding] = 0.
            elif dialogue:
                resumed = dialogue.resume(t, vx)
                if resumed and phase_gait is not None:
                    phase_gait.reset(list(resumed))
            if shared_motor and 'intercept' in human.weights:
                for i, assignment in enumerate(assignments):
                    ball = balls.get(assignment.route.name)
                    if ball:
                        vx[i] = human.football_speed(i, vx[i], pose[i, 0], ball, t, assignment.depart_at)
            if human:
                for i in np.flatnonzero(running):
                    route = assignments[i].route
                    progress, lateral_error = route.coordinates(pose[i])
                    forward = np.array([np.cos(route.heading), np.sin(route.heading)])
                    along = velocity[i] @ forward
                    if vx[i] > .2 and shared_motor and 'steering_preview_s' in human.weights:
                        left = np.array([-forward[1], forward[0]])
                        preview = float(human.weights['steering_preview_s'])
                        predicted = lateral_error + preview * (velocity[i] @ left)
                        desired = route.heading - np.arctan2(predicted, .72)
                        error = desired - yaw[i]
                        wz[i] = np.clip(2.25 * np.arctan2(np.sin(error), np.cos(error)), -1.05, 1.05)
                    remaining = route.checkpoints[-1] - progress
                    if vx[i] > 0. and shared_motor and 'brake_preview_s' in human.weights:
                        predicted = remaining - float(human.weights['brake_preview_s']) * max(0., along)
                        vx[i] = min(vx[i], max(.24, .53 * predicted))
                    elif vx[i] > 0. and remaining < 3.:
                        vx[i] = min(vx[i], max(.22, .68 * remaining))
            station_control = human and (human.velocity_model or (shared_motor and 'clips' in human.weights))
            if station_control and holding:
                for i in holding:
                    # Resolve the full station error in the current base frame.
                    # Allow small recovery steps once the stationary deadband is exceeded.
                    anchor = dialogue.hold_positions[i]
                    forward = np.array([np.cos(yaw[i]), np.sin(yaw[i])])
                    lateral = np.array([-forward[1], forward[0]])
                    error_xy = anchor - pose[i, :2]
                    forward_error = error_xy @ forward
                    lateral_error = error_xy @ lateral
                    relax = signal.station_relaxation(t) if signal and signal.index == i else 0.
                    # Leave room for a supported weight shift without chasing the arrival pose.
                    deadband = .07 if shared_motor and i in dialogue.pair else .10 * relax
                    forward_error -= np.clip(forward_error, -deadband, deadband)
                    lateral_error -= np.clip(lateral_error, -deadband, deadband)
                    forward_request = .98 * forward_error
                    lateral_request = .85 * lateral_error
                    if relax:
                        # Limit pull toward the old stance while retaining motion damping.
                        forward_request = np.clip(forward_request, -.38 + .28 * relax, .42 - .30 * relax)
                        lateral_request = np.clip(lateral_request, -.25 + .15 * relax, .25 - .15 * relax)
                    vx[i] = np.clip(forward_request - .71 * (velocity[i] @ forward), -.38, .42)
                    vy[i] = np.clip(lateral_request - .41 * (velocity[i] @ lateral), -.25, .25)
                    heading = assignments[i].route.heading - yaw[i]
                    wz[i] = np.clip(.70 * np.arctan2(np.sin(heading), np.cos(heading)), -.22, .22)
                    if refined_motion and i in dialogue.pair:
                        vx[i], vy[i], wz[i] = walking_hold_command(duties[i], t, pose[i], velocity[i], yaw[i],
                                                                  (vx[i], vy[i], wz[i]), fade_s=market_hold_s)
            shoulder_pitch = neutral_pitch + arm_swing.advance(feet_xyz[:, :, :2], yaw, vx)
            command = {'lin_vel_x': vx, 'ang_vel_z': wz, **dict(zip(pitch_names, shoulder_pitch.T))}
            if lane_feedback:
                for i in lane_rows:
                    if not (station_control and i in holding):
                        vy[i] = duties[i].lateral_command(t, pose[i], velocity[i], yaw[i])
                        if running[i] and shared_motor and 'lane_gain' in human.weights:
                            vy[i] *= float(human.weights['lane_gain'])
                if signal and shared_motor:
                    i = signal.index
                    duty = duties[i]
                    if len(duty.reached) == len(duty.assignment.route.checkpoints)-1 and not duty.failure and vx[i] > .36:
                        previous = vx[i], vy[i]
                        vx[i], vy[i] = guide(duty.assignment.route, pose[i], velocity[i], yaw[i], vx[i], vy[i])
                        approach_steps += (vx[i], vy[i]) != previous
                command['lin_vel_y'] = vy
            if phase_gait is not None:
                contact_time = sensor.data.current_contact_time.torch[:, feet].cpu().numpy() if run_spring else None
                running_now = running if not waterfront or switch_step is not None else np.zeros_like(running)
                walking_phase = phased
                striker_phase = None
                if shared_motor and 'post_kick_walk_delay_s' in human.weights and balls:
                    walking_phase = phased.copy()
                    delay = float(human.weights['post_kick_walk_delay_s'])
                    for i, assignment in enumerate(assignments):
                        ball = balls.get(assignment.route.name)
                        if ball is not None and ball.first_contact_s is not None:
                            walking_phase[i] = t - ball.first_contact_s >= delay
                    if 'post_kick_walk_gain' in human.weights:
                        recovering = walking_phase & ~phased
                        if recovering.any():
                            striker_phase = recovering
                            sensed = contact_time
                            if sensed is None:
                                sensed = sensor.data.current_contact_time.torch[:, feet].cpu().numpy()
                            entering = recovering & (phase_gait.blend <= 0.)
                            right_loaded = sensed[entering, 1] > sensed[entering, 0]
                            phase_gait.phase[entering] = np.where(right_loaded, .5, 0.)
                refs, _, blend, run = phase_gait.advance(
                    np.where(walking_phase, vx, 0.), running_now, contact_time=contact_time, turn=wz
                )
                if striker_phase is not None:
                    gain = float(human.weights['post_kick_walk_gain'])
                    for j, name in enumerate(phase_gait.names):
                        neutral = phase_gait.neutral[striker_phase, j]
                        refs[name][striker_phase] = neutral + gain * (refs[name][striker_phase] - neutral)
                    if 'roll' in refs:
                        refs['roll'][striker_phase] *= gain
                command.update(refs, pitch=(.03 + .06 * run) * blend)
                if toe_clearance is not None:
                    foot_pose = robot.data.body_link_pose_w.torch[:, ankles].cpu().numpy()
                    air_time = sensor.data.current_air_time.torch[:, feet].cpu().numpy()
                    walking = blend * np.array([
                        not d.complete if d.assignment.route.name in toe_corrections else not d.reached for d in duties
                    ])
                    offsets = toe_clearance.advance(foot_pose, air_time, walking)
                    for name, offset in zip(phase_gait.ankles, offsets.T):
                        command[name] = command[name] + offset
            if dialogue:
                command.update(dialogue.references(t, pose, yaw, command))
            wrist = signal.apply(command, duties[signal.index], t) if signal else None
            if human:
                human.apply(command, robot, assignments, running, dialogue, signal, balls, t, human_motion_gain)
            if refined_motion:
                response = base_response.copy()
                if dialogue is not None:
                    arms = np.ix_(dialogue.pair, market_drives)
                    walking = ease((vx[list(dialogue.pair)] - .24) / .35)[:, None]
                    response[arms] += walking * np.maximum(0., market_walk_response_s - response[arms])
                    dialogue.target_response(t, response, market_drives, response_s=market_response_s)
                if signal is not None:
                    signal.target_response(t, response, harbor_drives, response_s=harbor_response_s)
                policy.set_target_response(response)
            if getattr(policy, 'needs_kick_context', False):
                policy.kick_context = collect_kick_context(pose, assignments, balls)
            policy.command(command)
            if wrist is not None:
                policy.command({signal.wrist: wrist}, env_ids=[signal.index])
            rest_blend = None
            if passive_arm and signal.envelope > 0.:
                rest_blend = (signal.index, passive_arm, signal.passive_arm_blend * signal.envelope)
            if courier_action is None:
                targets = policy.action(env, rest_blend=rest_blend)
            else:
                targets = courier_action(phase_gait.phase, blend, vx, rest_blend)
            _, _, terminated, truncated, _ = env.step(targets)
            if bool((terminated | truncated).any()):
                raise RuntimeError('Unexpected episode reset')
            pose = robot.data.root_pose_w.torch.cpu().numpy().copy()
            gravity = robot.data.projected_gravity_b.torch[:, 2].cpu().numpy()
            velocity = robot.data.root_lin_vel_w.torch[:, :2].cpu().numpy().copy()
            speeds = np.linalg.norm(velocity, axis=1)
            foot_forces = sensor.data.net_normal_forces_w_history.torch[:, :, feet]
            if support_trace is not None:
                support_trace[step] = foot_forces[..., 2].flip(1).cpu().numpy()
            force_history = foot_forces.norm(dim=-1)
            normal = foot_forces[:, 0, :, 2].cpu().numpy() if shared_motor or record_support_trace else None
            force = force_history.amax(1).cpu().numpy()
            contact = (force_history[:, 0] > CONTACT_N).cpu().numpy()
            flight = ~(force_history.flip(1) > CONTACT_N).any(dim=-1).cpu().numpy()
            feet_xyz = robot.data.body_link_pos_w.torch[:, ankles].cpu().numpy()
            shoulder_actual = robot.data.joint_pos.torch[:, shoulders].cpu().numpy()
            dynamics = None
            if mass_weights is not None:
                com_z = (robot.data.body_com_pos_w.torch[..., 2] * mass_weights).sum(dim=1)
                fz = foot_forces[:, 0, :, 2].sum(dim=1)
                dynamics = torch.stack((com_z, fz), dim=1).cpu().numpy()
            gait.record(step, vx, speeds, pose, gravity, contact, feet_xyz, shoulder_actual, flight, dynamics)
            minimum_gap = min(minimum_gap, minimum_spacing(pose[:, :2]))
            hold_support = ~flight.any(axis=1) if waterfront else force.max(axis=1) > CONTACT_N
            for duty, p, g, f, v, held in zip(duties, pose, gravity, force, speeds, hold_support):
                duty.observe((step+1)*dt, dt, p[:2], g, p[2], f, v, hold_support=held)
            if dialogue:
                dialogue.observe(t, robot, speeds, force)
            if signal:
                signal.observe(t, robot, speeds, force, current_load=normal)
            if recording is not None:
                standing = None
                if human and 'standing_support' in human.weights:
                    standing = np.column_stack((human.idle_age, human.standing_feedback[:, 0]))
                recording.capture(step, robot, balls, standing if shared_motor else None, normal)
            if (step+1) % 250 == 0:
                print(f'{(step+1)*dt:.1f}s: {sum(d.complete for d in duties)}/{len(duties)} reached checkpoints', flush=True)
    elapsed = time.monotonic() - now
    if hasattr(policy, 'demonstrations'):
        np.savez_compressed('motor-demonstrations.npz', transitions=np.asarray(policy.demonstrations),
                            skills=np.array([2 if a.running else int(a.route.duty == 'football') for a in assignments]))
    if recording is not None:
        checkpoint_metadata['observations_sha256'] = recording.save(Path('physics-observations.npz'))
    if support_trace is not None:
        trace_path = Path('support-trace.npz')
        np.savez_compressed(trace_path, foot_normal_n=support_trace, sim_dt=env.cfg.sim.dt)
        checkpoint_metadata['support_trace_sha256'] = file_sha256(trace_path)
    rows = [dict(duty.report(), start_xy=start, final_xyz=p[:3].tolist(), depart_at_s=a.depart_at,
                 speed_command_m_s=a.speed, checkpoint_xy=[a.route.point(d) for d in a.route.checkpoints])
            for duty, a, start, p in zip(duties, assignments, starts, pose)]
    for row, walk in zip(rows, gait.reports()):
        if row['requested_gait'] == 'run':
            row['running'] = walk
            if row['success'] and not walk.get('running_verified'):
                row.update(success=False, reason='running_unverified')
        else:
            row['walking'] = walk
        if row['route'] in balls:
            row['ball'] = balls[row['route']].report()
            if row['success'] and not row['ball']['success']:
                row.update(success=False, reason=row['ball']['reason'])
    if waterfront:
        walks = gait.reports(walk_until=switch_step if switch_step is not None else steps)
        for row, walk, duty in zip(rows, walks, duties):
            row.update(requested_gait='walk_run', walking=walk, walking_verified=verified_walk(walk),
                       final_supported_hold_s=round(duty.held_s, 3) if duty.complete else 0.)
            if row['success'] and not row['walking_verified']:
                row.update(success=False, reason='walking_unverified')
    if shared_motor:
        checkpoint_metadata['shared_motor_steps_per_robot'] = policy.shared_motor_steps
    if human:
        checkpoint_metadata['human_motion_mode_steps'] = human.counts.tolist()
    if dialogue:
        conversation = dialogue.report()
        checkpoint_metadata['conversation'] = conversation
        for i, turn in zip(dialogue.pair, conversation['turns']):
            if rows[i]['success'] and not turn['success']:
                rows[i].update(success=False, reason='conversation_unverified')
    if neighborhood:
        from .green_city_77_neighborhood import peak_neighbors
        xy = np.concatenate((np.asarray(starts)[None], gait.pose[:, :, :2]))
        for row, count in zip(rows, peak_neighbors(xy)):
            row['peak_residents_within_4m'] = int(count)
            if count > 2:
                row.update(success=False, reason='crowded_residents')
            elif waterfront and minimum_gap < 20.:
                row.update(success=False, reason='paired_routes_converged')
        if signal:
            row = rows[signal.index]
            row['harbor_signal'] = signal.report()
            if row['success'] and not row['harbor_signal']['success']:
                row.update(success=False, reason='harbor_signal_unverified')
            if shared_motor:
                row['guided_approach_controls'] = int(approach_steps)
        checkpoint_metadata['layout'] = 'resident_pair' if waterfront else 'neighborhood'
    return dict(seed=seed, robots=robot.num_instances, joints_per_robot=robot.num_joints,
                shared_world=True, physics_dt_s=env.cfg.sim.dt, control_dt_s=dt,
                physics_steps=steps*env.cfg.decimation, sim_seconds=steps*dt, wall_seconds=elapsed,
                minimum_start_spacing_m=round(start_gap, 3), minimum_robot_spacing_m=round(minimum_gap, 3),
                successful=sum(row['success'] for row in rows),
                missions=rows, **checkpoint_metadata)


def main():
    from isaaclab.app import add_launcher_args, launch_simulation

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--robots', type=int)
    parser.add_argument('--seconds', type=int, help='Episode duration (43 s for the waterfront course, 32 s otherwise)')
    parser.add_argument('--profile', choices=('fast', 'balanced', 'reference'), default='balanced')
    parser.add_argument('--coast', type=Path, help='Built Sirocco city pack')
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--record-poses', action='store_true',
                        help='Save native body and ball observations for an offline cinematic')
    parser.add_argument('--record-support-trace', action='store_true',
                        help='Save native ankle forces for every physics step alongside the recorded poses')
    parser.add_argument('--shared-motor', type=Path, help='One trained neighborhood actuator policy with embedded reference clips')
    parser.add_argument('--refined-motion', action='store_true', help='Use the tuned neighborhood motion references')
    parser.add_argument('--courier-residual', type=Path, help='TorchScript joint target correction for the quay courier')
    parser.add_argument('--courier-residual-scale', type=float, help='Scale the courier correction from 0 to 1 (default: 1)')
    parser.add_argument('--human-motion-checkpoint', type=Path, help='Trained human-marker reference policy for the neighborhood')
    parser.add_argument('--human-motion-gain', type=float, default=.75)
    parser.add_argument('--human-gait-gains', type=float, nargs=2, metavar=('WALK', 'RUN'),
                        help='Override the human-reference gain during walking and running')
    parser.add_argument('--checkpoint', type=Path, help='Frozen unified Green TorchScript actor')
    parser.add_argument('--phase-checkpoint', type=Path,
                        help='Phase-conditioned actor for pedestrians, trained with --phase-gait')
    parser.add_argument('--runners', type=int, choices=range(4), default=0,
                        help='Number of experimental runners (default: zero)')
    parser.add_argument('--run-checkpoint', type=Path, help='Optional actor trained with --run-propulsion for runners')
    run_modes = parser.add_mutually_exclusive_group()
    run_modes.add_argument('--run-airborne', action='store_true', help='Use the extended flight schedule for runners')
    run_modes.add_argument('--run-spring', action='store_true', help='Use the spring-loaded running references')
    parser.add_argument('--walk-rhythm', action='store_true', help='Use an actor trained for longer walking steps')
    parser.add_argument('--lane-feedback', action='store_true', help='Correct sideways drift for phase-conditioned walkers')
    parser.add_argument('--conversation', action='store_true', help='Add a supported two-turn conversation at the market')
    parser.add_argument('--waterfront-run', action='store_true',
                        help='Every Green walks to the muster point, runs along the quay, then stops')
    parser.add_argument('--neighborhood', action='store_true', help='Six residents on separate city errands')
    parser.add_argument('--resident-pair', type=int, choices=(1, 2, 3), help='Walk and run two named residents on distant lanes')
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    if args.refined_motion and args.shared_motor is None:
        parser.error('--refined-motion requires --shared-motor')
    if args.record_support_trace and not args.record_poses:
        parser.error('--record-support-trace requires --record-poses')
    if args.courier_residual_scale is not None:
        if args.courier_residual is None:
            parser.error('--courier-residual-scale requires --courier-residual')
        if not 0. <= args.courier_residual_scale <= 1.:
            parser.error('--courier-residual-scale must be in [0, 1]')
    else:
        args.courier_residual_scale = 1.
    if args.courier_residual is not None:
        if args.shared_motor is None:
            parser.error('--courier-residual requires --shared-motor')
        args.courier_residual = args.courier_residual.resolve()
        if not args.courier_residual.is_file():
            parser.error('--courier-residual requires an existing checkpoint file')
    if args.human_gait_gains is not None:
        if not ((args.shared_motor or args.human_motion_checkpoint)
                and all(0. < gain <= 3. for gain in args.human_gait_gains)):
            parser.error('--human-gait-gains requires a human-motion policy and two gains in (0, 3]')
    if args.shared_motor:
        if not args.neighborhood or any((args.checkpoint, args.phase_checkpoint, args.run_checkpoint,
                                         args.human_motion_checkpoint)):
            parser.error('--shared-motor runs the neighborhood on its own')
        args.shared_motor = args.shared_motor.resolve()
        if not args.shared_motor.is_file() or not 0. < args.human_motion_gain <= 3.:
            parser.error('Expected an existing shared motor checkpoint and a reference gain in (0,3]')
        if args.device != 'cpu':
            parser.error('--shared-motor uses deterministic CPU physics in the shared city')
    if args.neighborhood or args.resident_pair:
        if args.neighborhood and (args.resident_pair or args.waterfront_run):
            parser.error('Choose the six-resident street or a resident pair')
        if args.robots not in (None, 6 if args.neighborhood else 2):
            parser.error('The neighborhood has six residents and each gait take has two')
        if args.neighborhood:
            if not (args.shared_motor or (args.checkpoint and args.phase_checkpoint and args.run_checkpoint)):
                parser.error('The neighborhood requires the street, walking and running checkpoints')
            args.runners = 1
            args.run_spring = args.walk_rhythm = args.lane_feedback = args.conversation = True
        else:
            args.waterfront_run = True
    elif args.robots is not None and not FLEET_RANGE[0] <= args.robots <= FLEET_RANGE[1]:
        parser.error(f'The full fleet takes {FLEET_RANGE[0]} to {FLEET_RANGE[1]} robots')
    if args.waterfront_run:
        if (args.conversation or args.runners or args.checkpoint or not args.phase_checkpoint or not args.run_checkpoint
                or args.run_airborne):
            parser.error('--waterfront-run takes --phase-checkpoint and --run-checkpoint, with no other street duties')
        args.walk_rhythm = args.lane_feedback = args.run_spring = True
    if args.seconds is None:
        args.seconds = 43 if args.waterfront_run else (36 if args.neighborhood else 32)
    if not 1 <= args.seconds <= 120:
        parser.error('--seconds must be between 1 and 120')
    if args.seed is not None and not 0 <= args.seed < 2**32:
        parser.error('--seed must be an unsigned 32-bit integer')
    if args.human_motion_checkpoint:
        args.human_motion_checkpoint = args.human_motion_checkpoint.resolve()
        if not (args.neighborhood and args.human_motion_checkpoint.is_file() and 0 < args.human_motion_gain <= 3.):
            parser.error('Human motion requires --neighborhood, an existing checkpoint and a gain in (0, 3]')
    checkpoint = args.checkpoint.resolve() if args.checkpoint else None
    if checkpoint is not None and not checkpoint.is_file():
        parser.error('--checkpoint must be a file')
    phase_checkpoint = args.phase_checkpoint.resolve() if args.phase_checkpoint else None
    has_walk = phase_checkpoint is not None or args.shared_motor is not None
    if args.lane_feedback and not has_walk:
        parser.error('--lane-feedback requires --phase-checkpoint')
    if phase_checkpoint is not None and (not phase_checkpoint.is_file() or (checkpoint is None and not args.waterfront_run)):
        parser.error('--phase-checkpoint requires a valid actor file and a --checkpoint for football')
    runners = args.runners
    if runners and not has_walk:
        parser.error('--runners requires --phase-checkpoint')
    run_checkpoint = args.run_checkpoint.resolve() if args.run_checkpoint else None
    if run_checkpoint is not None and (not (runners or args.waterfront_run) or not run_checkpoint.is_file()):
        parser.error('--run-checkpoint requires a valid actor file and at least one runner')
    has_run = run_checkpoint is not None or args.shared_motor is not None
    if args.run_airborne and not has_run:
        parser.error('--run-airborne requires a running actor')
    if args.run_spring and not has_run:
        parser.error('--run-spring requires --run-checkpoint')
    if args.walk_rhythm and (not has_walk or (runners and not has_run)):
        parser.error('--walk-rhythm requires a walking checkpoint and a separate actor for any runners')
    coast = args.coast.resolve() if args.coast else None
    if coast and not (coast / 'surroundings.usda').is_file():
        parser.error('--coast must contain surroundings.usda')
    if args.record or args.record_poses:
        if not coast or any(not (coast / f'{preset}.jpg').is_file() for preset in ('sunset', 'twilight')):
            parser.error('Recording requires --coast with sunset.jpg and twilight.jpg')
    if args.record_poses and checkpoint is None and not args.waterfront_run and not args.shared_motor:
        parser.error('--record-poses requires --checkpoint for the frozen actor')

    from green_locomotion import wbc_task
    from green_locomotion.old_wbc import load_controller_config
    from green_locomotion.actuator_profile import enable_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile

    seed = randbits(32) if args.seed is None else args.seed
    if args.neighborhood or args.resident_pair:
        from .green_city_77_neighborhood import assign_residents
        assignments = assign_residents(seed, args.resident_pair)
    elif args.waterfront_run:
        assignments = assign_waterfront(seed, args.robots)
    else:
        assignments = assign(seed, args.robots, phase_gait=phase_checkpoint is not None,
                             runners=runners, spring_run=args.run_spring)
    conversation_pair = None
    if args.conversation:
        from .green_city_77_dialogue import plan_dialogue
        try:
            conversation_pair = plan_dialogue(assignments, stay_at_market=args.neighborhood)
        except ValueError as exc:
            parser.error(str(exc))
    print(f'green_city_77_: seed {seed}, {len(assignments)} Green', flush=True)
    cfg = wbc_task.GreenWBCCfg()
    apply_sim_profile(cfg, args.profile)
    enable_profile(wbc_task, 'real-v1', load_sim_profile(args.profile)['dt'])
    cfg.scene.num_envs = len(assignments)
    cfg.scene.filter_collisions = False
    cfg.scene.sky_light = None
    cfg.terminations.fall = None
    cfg.episode_length_s, cfg.seed = args.seconds + 2, seed
    cfg.events.reset.func = reset_fleet
    cfg.events.reset.params = {'starts': [(*a.start_xy, a.route.heading) for a in assignments]}
    if args.record:
        from .green_city_77_camera import configure_video
        configure_video(cfg, args)
    if args.shared_motor:
        from isaaclab_physx.physics.physx_manager_cfg import PhysxCfg
        if cfg.sim.physics is None:
            cfg.sim.physics = PhysxCfg()
        if not isinstance(cfg.sim.physics, PhysxCfg):
            raise RuntimeError('The shared motor requires the native IsaacSim PhysX backend')
        cfg.sim.physics.enable_enhanced_determinism = True
    with launch_simulation(cfg, args):
        from .assets.green_city_77_ import write_district, stage_waterfront_coast
        district = write_district(Path('green_city_77_.usda').resolve(), coast,
                                  course=assignments if args.waterfront_run else ())
        surroundings = coast / 'surroundings.usda' if coast else None
        if args.waterfront_run and surroundings:
            surroundings = stage_waterfront_coast(Path('waterfront-coast.usda').resolve(), surroundings)
        world_geometry(cfg, district, surroundings)
        spawn_balls(cfg, assignments)
        controller_config = (load_controller_config(os.environ['GREEN_WBC_FREEZE'])
                             if checkpoint is not None or args.waterfront_run or args.shared_motor else None)
        env = wbc_task.make_env(cfg, shared_world=True, controller_config=controller_config)
        try:
            if args.shared_motor:
                from pxr import UsdPhysics
                scene, = (p for p in env.scene.stage.Traverse() if p.IsA(UsdPhysics.Scene))
                flag = scene.GetAttribute('physxScene:enableEnhancedDeterminism').Get()
                solver = scene.GetAttribute('physxScene:solverType').Get()
                if not flag or solver != 'TGS' or str(env.device) != 'cpu':
                    raise RuntimeError(f'Native deterministic mode failed preflight: {flag}, {solver}, {env.device}')
            view = None
            if args.record or (coast and env.sim.has_gui):
                from .green_city_77_camera import GreenCity77Camera
                view = GreenCity77Camera(env, coast, args.seconds)
            result = run_episode(env, assignments, args.seconds, seed, view, checkpoint=checkpoint,
                                 phase_checkpoint=phase_checkpoint, run_checkpoint=run_checkpoint, walk_rhythm=args.walk_rhythm,
                                 human_motion_checkpoint=args.human_motion_checkpoint, human_motion_gain=args.human_motion_gain,
                                 human_gait_gains=args.human_gait_gains,
                                 shared_motor=args.shared_motor, courier_residual=args.courier_residual,
                                 courier_residual_scale=args.courier_residual_scale,
                                 lane_feedback=args.lane_feedback, run_airborne=args.run_airborne, run_spring=args.run_spring,
                                 conversation_pair=conversation_pair, record_poses=args.record_poses,
                                 record_support_trace=args.record_support_trace, refined_motion=args.refined_motion,
                                 neighborhood=bool(args.neighborhood or args.resident_pair),
                                 controller_config=controller_config)
            result.update(profile=args.profile, coast=str(coast) if coast else None, recorded=args.record,
                          actuator_profile='real-v1 (simulation assumptions)', lane_feedback=args.lane_feedback,
                          run_airborne=args.run_airborne, run_spring=args.run_spring)
            if args.waterfront_run and surroundings:
                result['waterfront_coast_sha256'] = sha256(surroundings.read_bytes()).hexdigest()
            if args.shared_motor:
                result['native_physics'] = {'determinism': bool(flag), 'solver': str(solver), 'device': str(env.device)}
            Path('fleet-result.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
            print(f'green_city_77_: {result["successful"]}/{result["robots"]} successful', flush=True)
        finally:
            env.close()
        if args.record:
            from .green_city_77_camera import VIDEO_NAME
            video = Path(VIDEO_NAME)
            if not video.is_file() or not video.stat().st_size:
                raise RuntimeError('Kit did not write the requested video')
        if result['successful'] != result['robots']:
            raise SystemExit(1)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
