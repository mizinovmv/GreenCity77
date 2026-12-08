"""Measure Green loads in turn, stop, push and low-step scenarios in one CPU environment."""
import argparse
import json
import os
from pathlib import Path

import numpy as np

from .measure import WARMUP_CONTROLS, JointMeter, rpm_limits, stats

SEED = 17
STEP_FRONT_X = 1.5
PUSH_AT = 200
PUSH_CONTROLS = 5


def scenarios():
    cases = {}
    for sign, label in ((1, 'left'), (-1, 'right')):
        cases[f'arc-{label}'] = dict(kind='turn', speed=.5, yaw=.5 * sign, controls=500)
        cases[f'spin-{label}-0.5'] = dict(kind='turn', speed=0., yaw=.5 * sign, controls=500)
        cases[f'spin-{label}-1.0'] = dict(kind='turn', speed=0., yaw=1. * sign, controls=500)
    for speed in (.5, .9):
        cases[f'stop-{speed}'] = dict(kind='stop', speed=speed, yaw=0., controls=550, stop_at=300)
    for impulse in (20, 40, 60, 80):
        cases[f'push-forward-{impulse}'] = dict(kind='push', speed=.5, yaw=0., controls=450, impulse=impulse, axis=(1., 0., 0.))
        cases[f'push-side-{impulse}'] = dict(kind='push', speed=.5, yaw=0., controls=450, impulse=impulse, axis=(0., 1., 0.))
    for height in (.02, .04, .06, .08):
        cases[f'step-{int(height * 100)}cm'] = dict(kind='step', speed=.5, yaw=0., controls=1300, height=height)
    return cases


def settled_index(speeds, threshold=.05, window=25):
    """First control after which planar speed stays below the threshold for a full window."""
    speeds = np.asarray(speeds)
    return next((i for i in range(len(speeds) - window + 1) if speeds[i:i + window].max() < threshold), None)


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=sorted(scenarios()), required=True)
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    case = scenarios()[args.case]
    from .run import diagnostic_kit_args
    args.kit_args = diagnostic_kit_args(1, args.kit_args)

    import green_locomotion.wbc_task as wbc_task
    original = wbc_task.parameters
    wbc_task.parameters = lambda name, config: rpm_limits(original(name, config))
    from green_locomotion.wbc_policy import NativeGreenWBC
    import torch
    import warp as wp
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs = 1
    total = WARMUP_CONTROLS + case['controls']
    cfg.episode_length_s = total * .02 + 2
    cfg.seed = SEED
    if case['kind'] == 'step':
        import isaaclab.sim as sim
        from isaaclab.assets import AssetBaseCfg
        height = case['height']
        cfg.scene.step_box = AssetBaseCfg(prim_path='/World/step_box', collision_group=-1,
            spawn=sim.CuboidCfg(size=(30., 8., height), collision_props=sim.CollisionPropertiesCfg()),
            init_state=AssetBaseCfg.InitialStateCfg(pos=(STEP_FRONT_X + 15., 0., height / 2)))
    report = {'case': args.case, 'scenario': case, 'limits': 'rpm', 'seed': SEED, 'execution_error': None,
              'source': 'Isaac simulation, not hardware', 'success': False}
    with launch_simulation(cfg, args):
        env = wbc_task.make_env(cfg)
        original_step = env.sim.step
        try:
            robot = env.scene['robot']
            env.reset(env_ids=torch.tensor([0], device=env.device), seed=SEED)
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            mass = float(robot.data.body_mass.torch[0].sum())
            weight = mass * 9.81
            drive = robot.actuators['green_wbc']
            ids = torch.as_tensor(drive.joint_indices, device=env.device, dtype=torch.long)
            meter = JointMeter([robot.joint_names[i] for i in ids.tolist()],
                               robot.data.joint_effort_limits.torch[0, ids].cpu().numpy(),
                               robot.data.joint_vel_limits.torch[0, ids].cpu().numpy(), cfg.sim.dt)
            measuring = False

            def measured_step(*step_args, **step_kwargs):
                if measuring:
                    meter.update(wp.to_torch(robot.root_view.get_dof_velocities())[0, ids].cpu().numpy(),
                                 drive.applied_effort[0].detach().cpu().numpy())
                return original_step(*step_args, **step_kwargs)

            env.sim.step = measured_step
            sensor = env.scene.sensors['contact_forces']
            feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
            torso = robot.body_names.index('torso')
            env_ids = torch.tensor([0], device=env.device)
            contacts, planar, yaw_rates, row = [], [], [], None
            report['stop_reason'] = 'completed'

            def apply_force(vector):
                forces = torch.tensor([[vector]], device=env.device, dtype=torch.float32)
                robot.permanent_wrench_composer.set_forces_and_torques_index(
                    forces=forces, torques=torch.zeros_like(forces), body_ids=[torso], env_ids=env_ids, is_global=True)

            with torch.inference_mode():
                for step in range(total):
                    active = step - WARMUP_CONTROLS
                    measuring = active >= 0
                    speed, yaw = 0., 0.
                    if active >= 0:
                        speed, yaw = case['speed'], case['yaw']
                        if case['kind'] == 'stop' and active >= case['stop_at']:
                            speed = 0.
                    if case['kind'] == 'push':
                        if active == PUSH_AT:
                            force = case['impulse'] / (PUSH_CONTROLS * env.step_dt)
                            apply_force([force * value for value in case['axis']])
                        elif active == PUSH_AT + PUSH_CONTROLS:
                            apply_force([0., 0., 0.])
                    policy.command({'lin_vel_x': speed, 'ang_vel_z': yaw})
                    _, _, terminated, truncated, _ = env.step(policy.action(env))
                    row = env.green_forward_runs[0].report()
                    if active >= 0:
                        velocity = robot.data.root_vel_w.torch[0].cpu().numpy()
                        planar.append(float(np.hypot(velocity[0], velocity[1])))
                        yaw_rates.append(float(velocity[5]))
                        history = sensor.data.net_normal_forces_w_history.torch[0, :, feet].norm(dim=-1)
                        contacts.append(history.amax(1).cpu().numpy())
                    if bool((terminated | truncated).any()) or not env.green_forward_state_finite:
                        report['stop_reason'] = 'termination_or_nonfinite'
                        break
                    if row['fallen']:
                        report['stop_reason'] = 'fall'
                        break
                    if case['kind'] == 'step' and row['walking_success']:
                        report['stop_reason'] = 'walked_10m'
                        break
            if meter.samples == 0:
                raise RuntimeError('No samples after warmup')
            planar_array, yaw_array = np.asarray(planar), np.asarray(yaw_rates)
            distance = float(planar_array.sum() * env.step_dt)
            stable = not row['fallen'] and row['finite'] and row['min_height_m'] >= .8 and row['max_tilt_rad'] <= .35
            report.update(success=bool(stable and (row['walking_success'] if case['kind'] == 'step'
                                                   else report['stop_reason'] == 'completed')),
                          fallen=bool(row['fallen']), controls=step + 1, physics_samples=meter.samples, mass_kg=mass,
                          path_length_m=distance, displacement_x_m=row['displacement_m'],
                          max_tilt_rad=row['max_tilt_rad'], min_height_m=row['min_height_m'],
                          mean_yaw_rate_rad_s=float(yaw_array[len(yaw_array) // 5:].mean()),
                          mean_planar_speed_mps=float(planar_array[len(planar_array) // 5:].mean()),
                          contact_peak_body_weights=stats(np.concatenate(contacts) / weight),
                          **meter.summary(weight, distance))
            if case['kind'] == 'stop' and len(planar_array) > case['stop_at']:
                after = planar_array[case['stop_at']:]
                settled = settled_index(after)
                report['stop_time_s'] = None if settled is None else settled * env.step_dt
                report['stop_distance_m'] = float(after[:settled if settled is not None else len(after)].sum() * env.step_dt)
        except Exception as error:
            report['execution_error'] = repr(error)
        finally:
            env.sim.step = original_step
            Path('result.json').write_text(json.dumps(report, indent=1) + '\n')
            env.close()


if __name__ == '__main__':
    main()
