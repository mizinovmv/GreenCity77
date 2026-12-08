"""Whole-body capability matrix for Green under a conservative simulation actuator profile."""
import argparse
import json
import math
import os
from pathlib import Path

import numpy as np

from green_locomotion.actuator_profile import attach_sensor_noise, enable_profile, load_profile
from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile

from .measure import WARMUP_CONTROLS, JointMeter, stats

SEED = 17
REAL_PROFILE = load_profile('real-v1')
CONTINUOUS_TORQUE_FRACTION = REAL_PROFILE['continuous_torque_fraction']
BUS_POWER_LIMIT_W = REAL_PROFILE['bus_power_limit_w']
RAMP, HOLD = 75, 150
LEG_LINK_M, KNEE_DEFAULT = .42, .299
ARM_FORWARD_PITCH = -1.4
STEP_FRONT_X = 1.5
CURB_LENGTH_M = 2.5
CURB_WIDTH_M = 8.
JOINT_GROUPS = ('shoulder_pitch', 'shoulder_roll', 'shoulder_yaw', 'elbow_pitch', 'elbow_yaw',
                'wrist_pitch', 'wrist_roll', 'torso_yaw', 'neck_yaw', 'neck_pitch')


def catalog():
    cases = {}
    def add(name, group, **spec):
        cases[name] = dict(group=group, vx=0., vy=0., wz=0., controls=350, **spec)
    for speed in (.25, .5, .75, .9, 1.2):
        add(f'walk-{speed}', 'locomotion', channel='vx', vx_cmd=speed)
    add('walk-back-0.3', 'locomotion', channel='vx', vx_cmd=-.3)
    add('side-left-0.3', 'locomotion', channel='vy', vy_cmd=.3)
    add('side-right-0.3', 'locomotion', channel='vy', vy_cmd=-.3)
    add('arc-left', 'locomotion', channel='wz', vx_cmd=.5, wz_cmd=.5)
    add('arc-right', 'locomotion', channel='wz', vx_cmd=.5, wz_cmd=-.5)
    for rate in (.5, 1.):
        add(f'spin-left-{rate}', 'locomotion', channel='wz', wz_cmd=rate)
        add(f'spin-right-{rate}', 'locomotion', channel='wz', wz_cmd=-rate)
    add('stop-0.9', 'locomotion', channel='stop', vx_cmd=.9, stop_at=200)
    for joint in JOINT_GROUPS:
        for sign, label in ((1, 'pos'), (-1, 'neg')):
            for base, speed in (('stand', 0.), ('walk', .5)):
                add(f'{joint}-{label}-{base}', 'upper_body', channel='joint', joint=joint, sign=sign, vx_cmd=speed)
    add('hands-close-stand', 'hands', channel='joint', joint='fingers', sign=1, vx_cmd=0.)
    add('hands-close-walk', 'hands', channel='joint', joint='fingers', sign=1, vx_cmd=.5)
    for height in (.85, .8, .75, .7, .65):
        add(f'height-{height}', 'posture', channel='height', root_height=height)
    for bend in (.2, .4, .6, .8):
        height = .9 - 2 * LEG_LINK_M * (math.cos(KNEE_DEFAULT / 2) - math.cos((KNEE_DEFAULT + bend) / 2))
        add(f'squat-{bend}', 'posture', channel='height', root_height=height, squat=bend)
    for value in (.15, .3, -.15, -.3):
        add(f'lean-pitch{value:+}', 'posture', channel='pitch', pitch=value)
    for value in (.1, -.1):
        add(f'lean-roll{value:+}', 'posture', channel='roll', roll=value)
    for kg in (1, 2, 3, 5, 10):
        add(f'payload-{kg}kg-stand', 'payload', channel='alive', payload=kg, vx_cmd=0.)
        add(f'payload-{kg}kg-walk', 'payload', channel='vx', payload=kg, vx_cmd=.5)
    for label, axis in (('forward', (1., 0., 0.)), ('back', (-1., 0., 0.)), ('left', (0., 1., 0.)), ('right', (0., -1., 0.))):
        for impulse in (20, 40, 60):
            add(f'push-{label}-{impulse}', 'push', channel='alive', vx_cmd=.5, impulse=impulse, axis=axis)
    for height in (.02, .04, .06, .08, .10):
        add(f'step-{int(height * 100)}cm', 'step', channel='step', vx_cmd=.5, height=height)
        cases[f'step-{int(height * 100)}cm']['controls'] = 800
    return cases


def extended_catalog():
    """Heavier checks for #59: loads in extended arms and pushes across the gait phase."""
    cases = {}
    for kg in (1, 3, 5, 10):
        for base, speed in (('stand', 0.), ('walk', .5)):
            cases[f'arms-forward-{kg}kg-{base}'] = dict(group='arm_payload', vx=0., vy=0., wz=0., controls=350,
                channel='vx' if speed else 'alive', payload=kg, vx_cmd=speed, arm_pitch=ARM_FORWARD_PITCH)
    for label, axis in (('forward', (1., 0., 0.)), ('back', (-1., 0., 0.)), ('left', (0., 1., 0.)), ('right', (0., -1., 0.))):
        for impulse in (20, 40, 60):
            for phase in range(8):
                cases[f'pushphase-{label}-{impulse}-p{phase}'] = dict(group='push_phase', vx=0., vy=0., wz=0., controls=350,
                    channel='alive', vx_cmd=.5, impulse=impulse, axis=axis, push_at=150 + phase * 5)
    return cases


def curb_catalog():
    """Step up onto and down from a platform, for #57."""
    return {f'curb-{cm}cm': dict(group='curb', vx=0., vy=0., wz=0., controls=900, channel='curb', vx_cmd=.45, height=cm / 100)
            for cm in (5, 10, 15)}


def curb_foot_contacts(positions, loads, height, start, end):
    """Identify loaded ankle links within the bounds of the upper or lower surface."""
    x, y, z = positions.T
    return ((x >= start) & (x <= end) & (np.abs(y) <= CURB_WIDTH_M / 2) &
            (np.abs(z - height - .045) <= .03) & (loads >= 20.))


def all_cases():
    return {**catalog(), **extended_catalog(), **curb_catalog()}


def ramp(active, controls):
    if active < 0:
        return 0.
    if active < RAMP:
        return active / RAMP
    if active < RAMP + HOLD:
        return 1.
    if active < 2 * RAMP + HOLD:
        return 1. - (active - RAMP - HOLD) / RAMP
    return 0.


def verdict(completed, fallen, tracking, torque_use, speed_use, envelope_fraction, thermal, power_peak):
    if fallen or not completed:
        return 'FAIL', ['fall' if fallen else 'not_completed']
    reasons = []
    if tracking is not None and not .7 <= tracking <= 1.3:
        reasons.append('tracking')
    if torque_use >= .85:
        reasons.append('torque')
    if speed_use >= .85:
        reasons.append('speed')
    if envelope_fraction > .001:
        reasons.append('torque_speed_envelope')
    if thermal > CONTINUOUS_TORQUE_FRACTION:
        reasons.append('thermal')
    if power_peak > BUS_POWER_LIMIT_W:
        reasons.append('bus_power')
    return ('WARN' if reasons else 'PASS'), reasons


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=sorted(all_cases()), required=True)
    parser.add_argument('--profile', choices=('real-v1', 'config'), default='real-v1')
    parser.add_argument('--seed', type=int, default=SEED)
    parser.add_argument('--residual', help='Exported residual policy applied over the frozen WBC')
    parser.add_argument('--terrain-residual', help='Exported height-map residual applied over the frozen WBC')
    parser.add_argument('--unified-policy', type=Path, help='Use one exported whole-body actor for this case')
    parser.add_argument('--unified-history', type=int, choices=(0, 2), default=0,
                        help='Number of previous WBC observations appended to the unified actor input')
    parser.add_argument('--residual-gate', type=float, help='Angular-rate threshold that enables the residual')
    parser.add_argument('--enforce-bus-power', action='store_true', help='Apply the real-v1 power budget to drive torque')
    parser.add_argument('--sim-profile', choices=('reference', 'balanced', 'fast'), default='reference')
    parser.add_argument('--reference', action='store_true', help='Feed coherent generated leg references')
    parser.add_argument('--urdf', default='/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf')
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    if args.unified_history and not args.unified_policy:
        parser.error('--unified-history requires --unified-policy')
    if args.unified_policy:
        if args.residual or args.terrain_residual or args.reference:
            parser.error('--unified-policy runs without residuals or generated reference corrections')
        if not args.unified_policy.is_file():
            parser.error('--unified-policy must point to an exported checkpoint')
    case = all_cases()[args.case]
    from .run import diagnostic_kit_args
    args.kit_args = diagnostic_kit_args(1, args.kit_args)
    import green_locomotion.wbc_task as wbc_task
    real = args.profile == 'real-v1'
    if args.enforce_bus_power and not real:
        parser.error('--enforce-bus-power requires --profile real-v1')
    if real:
        enable_profile(wbc_task, args.profile, load_sim_profile(args.sim_profile)['dt'],
                       limit_bus_power=args.enforce_bus_power)
    from green_locomotion.wbc_policy import NativeGreenWBC
    import torch
    import warp as wp
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs = 1
    if args.sim_profile != 'reference':
        apply_sim_profile(cfg, args.sim_profile)
    total = WARMUP_CONTROLS + case['controls']
    cfg.episode_length_s = total * .02 + 2
    cfg.seed = args.seed
    curb_case = case['group'] == 'curb'
    curb_end = STEP_FRONT_X + CURB_LENGTH_M
    if curb_case:
        import isaaclab.sim as sim
        from isaaclab.assets import AssetBaseCfg
        cfg.scene.step_box = AssetBaseCfg(prim_path='/World/step_box', collision_group=-1,
            spawn=sim.CuboidCfg(size=(CURB_LENGTH_M, CURB_WIDTH_M, case['height']), collision_props=sim.CollisionPropertiesCfg()),
            init_state=AssetBaseCfg.InitialStateCfg(pos=(STEP_FRONT_X + CURB_LENGTH_M / 2, 0., case['height'] / 2)))
    if case['group'] == 'step':
        import isaaclab.sim as sim
        from isaaclab.assets import AssetBaseCfg
        cfg.scene.step_box = AssetBaseCfg(prim_path='/World/step_box', collision_group=-1,
            spawn=sim.CuboidCfg(size=(30., 8., case['height']), collision_props=sim.CollisionPropertiesCfg()),
            init_state=AssetBaseCfg.InitialStateCfg(pos=(STEP_FRONT_X + 15., 0., case['height'] / 2)))
    report = {'case': args.case, 'group': case['group'], 'profile': args.profile, 'seed': args.seed, 'reference': args.reference, 'sim_profile': args.sim_profile, 'residual': args.residual, 'terrain_residual': args.terrain_residual, 'residual_gate': args.residual_gate, 'execution_error': None,
              'source': 'Isaac simulation, not hardware', 'bus_power_enforced': args.enforce_bus_power,
              'verdict': 'FAIL', 'reasons': ['not_measured']}
    with launch_simulation(cfg, args):
        env = wbc_task.make_env(cfg)
        original_step = env.sim.step
        try:
            robot = env.scene['robot']
            env_ids = torch.tensor([0], device=env.device)
            if case.get('payload'):
                bodies = [robot.body_names.index(n) for n in ('left_wrist_roll_link', 'right_wrist_roll_link')]
                masses = robot.data.body_mass.torch[:, bodies].clone()
                ratio = (masses + case['payload']) / masses
                inertias = robot.data.body_inertia.torch[:, bodies].clone() * ratio[..., None]
                robot.set_masses_index(masses=masses + case['payload'], body_ids=bodies, env_ids=env_ids)
                robot.set_inertias_index(inertias=inertias, body_ids=bodies, env_ids=env_ids)
            env.reset(env_ids=env_ids, seed=args.seed)
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            if real:
                attach_sensor_noise(policy, REAL_PROFILE, args.seed)
            if args.residual:
                from green_locomotion.residual import attach_residual
                attach_residual(env, policy, args.residual, args.residual_gate)
            if args.terrain_residual or args.unified_policy:
                end = curb_end if curb_case else float('inf')
                height = case.get('height', 0.) if case['group'] in ('curb', 'step') else 0.

                def ground_height(x, y):
                    return height * ((x >= STEP_FRONT_X) & (x <= end)).float()

                if args.unified_policy:
                    from green_train.policy import attach_unified_actor
                    report['unified_policy'] = str(args.unified_policy)
                    report['unified_history_frames'] = args.unified_history
                    report['unified_policy_sha256'] = attach_unified_actor(policy, env, args.unified_policy, ground_height,
                                                                           history_frames=args.unified_history)
                else:
                    from green_locomotion.terrain_residual import attach_terrain_residual
                    attach_terrain_residual(env, policy, args.terrain_residual, ground_height)
            gait, whole_body = None, None
            if args.reference and case['channel'] in ('vx', 'vy', 'wz', 'height', 'stop', 'pitch', 'roll'):
                from green_locomotion.old_wbc import NATIVE_JOINT_MAP
                from green_locomotion.reference_gait import ReferenceGait, chain_from_urdf, needs_stepping_reference, stride_command
                from green_locomotion.whole_body import WholeBodyCommand
                reference = policy.controller.reference()[0]
                defaults_now = {NATIVE_JOINT_MAP.get(n, n): float(v) for n, v in zip(policy.controller.joint_names, reference)}
                gait = ReferenceGait({s: chain_from_urdf(args.urdf, s) for s in ('left', 'right')}, defaults_now)
                whole_body = WholeBodyCommand(policy)
            mass = float(robot.data.body_mass.torch[0].sum())
            weight = mass * 9.81
            drive = robot.actuators['green_wbc']
            ids = torch.as_tensor(drive.joint_indices, device=env.device, dtype=torch.long)
            names = [robot.joint_names[i] for i in ids.tolist()]
            meter = JointMeter(names, robot.data.joint_effort_limits.torch[0, ids].cpu().numpy(),
                               robot.data.joint_vel_limits.torch[0, ids].cpu().numpy(), cfg.sim.dt)
            measuring = False

            def measured_step(*step_args, **step_kwargs):
                if measuring:
                    meter.update(wp.to_torch(robot.root_view.get_dof_velocities())[0, ids].cpu().numpy(),
                                 drive.applied_effort[0].detach().cpu().numpy())
                return original_step(*step_args, **step_kwargs)

            env.sim.step = measured_step
            defaults = policy.controller.cfg['commands']['defaults']
            leader_index = {name: i for i, name in enumerate(policy.leaders)}
            targets = {}
            if case['channel'] == 'joint':
                selected = ([n for n in policy.leaders if any(f in n for f in ('thumb', 'index', 'middle', 'ring', 'little'))]
                            if case['joint'] == 'fingers' else [n for n in policy.leaders if case['joint'] in n])
                for name in selected:
                    index = leader_index[name]
                    low, high = policy.limits[0, index]
                    mirrored = name.startswith('right_') and ('roll' in name or 'yaw' in name)
                    side = high if (case['sign'] > 0) != mirrored else low
                    start = float(defaults.get(name, policy.defaults[0, index]))
                    targets[name] = (start, start + .8 * (float(side) - start))
            joint_ids = {name: robot.joint_names.index(name) for name in targets}
            leg_targets = {}
            if 'squat' in case:
                for side in ('left', 'right'):
                    for suffix, gain in (('hip_pitch', -.5), ('knee_crank', 1.), ('ankle_u_crank', -.5 * .957), ('ankle_b_crank', -.5 * .957)):
                        name = f'{side}_{suffix}_joint'
                        start = float(defaults[name])
                        leg_targets[name] = (start, start + gain * case['squat'])
            if gait is not None:
                leg_targets = {}
            direct_targets, direct_goals = None, {}
            if 'arm_pitch' in case:
                for side in ('left', 'right'):
                    name = f'{side}_shoulder_pitch_joint'
                    start = float(defaults[name])
                    targets[name] = (start, case['arm_pitch'])
                joint_ids = {name: robot.joint_names.index(name) for name in targets}
            if (args.reference and case['channel'] == 'joint' and case['joint'] != 'fingers') or 'arm_pitch' in case:
                from green_locomotion.whole_body import attach_direct_targets
                direct_targets = attach_direct_targets(policy, lambda n: float(robot.data.joint_pos.torch[0, robot.joint_names.index(n)]))
                direct_goals = {n: v for n, v in targets.items() if n in policy.native_names}
            torso = robot.body_names.index('torso')
            sensor = env.scene.sensors['contact_forces']
            ankle_names = ['left_ankle_roll_link', 'right_ankle_roll_link']
            feet, _ = sensor.find_bodies(ankle_names, preserve_order=True)
            if curb_case:
                ankles, _ = robot.find_bodies(ankle_names, preserve_order=True)
                top_contacts, down_contacts = np.zeros(2, dtype=bool), np.zeros(2, dtype=bool)
            contacts, trace, row, reference_z = [], [], None, None
            status = 'timeout' if curb_case else 'completed'

            def apply_force(vector):
                forces = torch.tensor([[vector]], device=env.device, dtype=torch.float32)
                robot.permanent_wrench_composer.set_forces_and_torques_index(forces=forces, torques=torch.zeros_like(forces),
                                                                             body_ids=[torso], env_ids=env_ids, is_global=True)

            with torch.inference_mode():
                for step in range(total):
                    active = step - WARMUP_CONTROLS
                    measuring = active >= 0
                    level = ramp(active, case['controls'])
                    moving = active >= 0 and not (case['channel'] == 'stop' and active >= case['stop_at'])
                    command = {'lin_vel_x': case.get('vx_cmd', 0.) if moving else 0.,
                               'lin_vel_y': case.get('vy_cmd', 0.) if moving else 0.,
                               'ang_vel_z': case.get('wz_cmd', 0.) if moving else 0.}
                    for key, name in (('root_height', 'root_height'), ('pitch', 'pitch'), ('roll', 'roll')):
                        if key in case:
                            command[name] = float(defaults[name]) + level * (case[key] - float(defaults[name]))
                    for name, (start, goal) in {**targets, **leg_targets}.items():
                        command[name] = start + level * (goal - start)
                    policy.command(command)
                    if direct_targets is not None:
                        direct_targets.clear()
                        if level > 0.:
                            direct_targets.update({n: start + level * (goal - start) for n, (start, goal) in direct_goals.items()})
                    if gait is not None and active == 0:
                        neutral = robot.data.projected_gravity_b.torch[0].cpu().numpy()
                        neutral_tilt = (float(np.arctan2(-neutral[1], -neutral[2])), float(np.arcsin(np.clip(neutral[0], -1., 1.))))
                    if gait is not None and active >= 0:
                        joints = gait.step(active * env.step_dt, command['lin_vel_x'], command['lin_vel_y'],
                                           command['ang_vel_z'], command.get('root_height'),
                                           roll=command.get('roll', 0.) - level * neutral_tilt[0] if 'roll' in case else 0.,
                                           pitch=command.get('pitch', 0.) - level * neutral_tilt[1] if 'pitch' in case else 0.)
                        velocity = None
                        if needs_stepping_reference(command['lin_vel_x'], command['lin_vel_y'], command['ang_vel_z']):
                            velocity = {'ang_vel_z': stride_command(command['lin_vel_x'], command['ang_vel_z'])[1]}
                        whole_body.apply(velocity=velocity, joints=joints)
                    if case['group'] in ('push', 'push_phase'):
                        push_at = case.get('push_at', 150)
                        if active == push_at:
                            force = case['impulse'] / (5 * env.step_dt)
                            apply_force([force * value for value in case['axis']])
                        elif active == push_at + 5:
                            apply_force([0., 0., 0.])
                    _, _, terminated, truncated, _ = env.step(policy.action(env))
                    row = env.green_forward_runs[0].report()
                    if active >= 0:
                        if reference_z is None:
                            reference_z = float(robot.data.root_pos_w.torch[0, 2])
                        gravity = robot.data.projected_gravity_b.torch[0].cpu().numpy()
                        trace.append({'vx': float(robot.data.root_lin_vel_b.torch[0, 0]), 'vy': float(robot.data.root_lin_vel_b.torch[0, 1]),
                                      'wz': float(robot.data.root_ang_vel_b.torch[0, 2]), 'z': float(robot.data.root_pos_w.torch[0, 2]),
                                      'pitch': float(np.arcsin(np.clip(gravity[0], -1., 1.))),
                                      'roll': float(np.arctan2(-gravity[1], -gravity[2])),
                                      'joints': {n: float(robot.data.joint_pos.torch[0, i]) for n, i in joint_ids.items()}})
                        history = sensor.data.net_normal_forces_w_history.torch[0, :, feet].norm(dim=-1)
                        contacts.append(history.amax(1).cpu().numpy())
                    if bool((terminated | truncated).any()) or not env.green_forward_state_finite:
                        status = 'nonfinite'
                        break
                    if row['fallen']:
                        status = 'fall'
                        break
                    if curb_case and active >= 0:
                        positions = robot.data.body_link_pos_w.torch[0, ankles].cpu().numpy()
                        loads = history[0].cpu().numpy()
                        top_contacts |= curb_foot_contacts(positions, loads, case['height'], STEP_FRONT_X + .15, curb_end - .15)
                        if top_contacts.all():
                            down_contacts |= curb_foot_contacts(positions, loads, 0., curb_end + .15, float('inf'))
                        if row['displacement_m'] >= curb_end + 1.5 and down_contacts.all():
                            status = 'crossed'
                            break
                    if case['channel'] == 'step' and row['displacement_m'] >= STEP_FRONT_X + 3.:
                        status = 'crossed'
                        break
            if meter.samples == 0:
                raise RuntimeError('No samples after warmup')
            window = trace[RAMP:RAMP + HOLD] if len(trace) >= RAMP + HOLD else trace[len(trace) // 2:]
            tracking = None
            mean = lambda key: float(np.mean([item[key] for item in window]))
            if case['channel'] in ('vx', 'vy', 'wz'):
                expected = case[f"{case['channel']}_cmd"]
                tracking = mean(case['channel']) / expected
            elif case['channel'] == 'joint':
                ratios = [(np.mean([item['joints'][n] for item in window]) - start) / (goal - start)
                          for n, (start, goal) in targets.items() if abs(goal - start) > .02]
                tracking = float(np.mean(ratios)) if ratios else None
            elif case['channel'] == 'height':
                tracking = (mean('z') - reference_z) / (case['root_height'] - float(defaults['root_height']))
            elif case['channel'] in ('pitch', 'roll'):
                tracking = mean(case['channel']) / case[case['channel']]
            elif case['channel'] == 'stop':
                speeds = [math.hypot(item['vx'], item['vy']) for item in trace[case['stop_at']:]]
                tracking = 1. if len(speeds) > 50 and max(speeds[-25:]) < .1 else 0.
            elif case['channel'] in ('step', 'curb'):
                tracking = 1. if status == 'crossed' else 0.
            distance = float(np.sum([math.hypot(item['vx'], item['vy']) for item in trace]) * env.step_dt)
            summary = meter.summary(weight, distance)
            joints = summary['joints']
            use_torque = {n: j['peak_torque_nm'] / j['effort_limit_nm'] for n, j in joints.items()}
            use_speed = {n: j['peak_speed_rad_s'] / j['speed_limit_rad_s'] for n, j in joints.items()}
            thermal = {n: j['rms_torque_nm'] / j['effort_limit_nm'] for n, j in joints.items()}
            hits = drive.envelope_hits.cpu().numpy() / max(drive.envelope_samples, 1) if real else np.zeros(len(names))
            completed = status in ('completed', 'crossed')
            label, reasons = verdict(completed, status == 'fall', tracking, max(use_torque.values()), max(use_speed.values()),
                                     float(hits.max()), max(thermal.values()), summary['mechanical_power_w']['max'])
            if curb_case:
                report['curb_contacts'] = {'top': top_contacts.tolist(), 'down': down_contacts.tolist()}
                report['command_speed_m_s'] = case['vx_cmd']
            report.update(reference_ik_error_m=None if gait is None else gait.max_ik_error, verdict=label, reasons=reasons, status=status, controls=step + 1, mass_kg=mass, tracking=tracking,
                          max_tilt_rad=row['max_tilt_rad'], min_height_m=row['min_height_m'],
                          torque_use=max(use_torque.values()), torque_joint=max(use_torque, key=use_torque.get),
                          speed_use=max(use_speed.values()), speed_joint=max(use_speed, key=use_speed.get),
                          thermal_use=max(thermal.values()), thermal_joint=max(thermal, key=thermal.get),
                          envelope_fraction=float(hits.max()), envelope_joint=names[int(hits.argmax())],
                          contact_peak_body_weights=stats(np.concatenate(contacts) / weight),
                          mechanical_power_w=summary['mechanical_power_w'], bus_current_lower_bound_a=summary['bus_current_lower_bound_a'],
                          any_joint_torque_saturation_fraction=summary['any_joint_torque_saturation_fraction'],
                          cost_of_transport=summary['cost_of_transport'], joints=joints)
        except Exception as error:
            report['execution_error'] = repr(error)
        finally:
            env.sim.step = original_step
            Path('result.json').write_text(json.dumps(report, indent=1) + '\n')
            env.close()


if __name__ == '__main__':
    main()
