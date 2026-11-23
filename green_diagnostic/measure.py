"""Measure Green actuator and contact loads at every 1 ms physics step in one CPU environment."""
import argparse
import json
import math
import os
from pathlib import Path

import numpy as np

WARMUP_CONTROLS = 100
BUS_VOLTAGE = 48.0
OFFICIAL_MASS = 75.0


def stats(values):
    values = np.asarray(values, dtype=float)
    return {'p50': float(np.percentile(values, 50)), 'p95': float(np.percentile(values, 95)),
            'p99': float(np.percentile(values, 99)), 'max': float(values.max())}


def rpm_limits(row):
    """Hypothesis profile: read configured speed numbers as rpm and convert them to rad/s."""
    row = dict(row)
    for key in ('actuator_velocity_limit', 'joint_velocity_limit'):
        row[key] = row[key] * 2 * math.pi / 60
    return row


class JointMeter:
    """Accumulate applied torque and pre-step joint speed for each physics sample."""

    def __init__(self, names, effort_limits, speed_limits, dt):
        self.names, self.dt = list(names), dt
        self.effort_limits, self.speed_limits = np.asarray(effort_limits), np.asarray(speed_limits)
        count = len(self.names)
        self.peak_speed, self.peak_torque, self.peak_power = np.zeros(count), np.zeros(count), np.zeros(count)
        self.torque_sq, self.absolute_energy = np.zeros(count), np.zeros(count)
        self.positive_energy = np.zeros(count)
        self.torque_saturated = np.zeros(count, dtype=np.int64)
        self.torque_saturated_steps = 0
        self.speed_saturated = np.zeros(count, dtype=np.int64)
        self.total_power, self.samples = [], 0

    def update(self, speed, torque):
        power = torque * speed
        self.peak_speed = np.maximum(self.peak_speed, np.abs(speed))
        self.peak_torque = np.maximum(self.peak_torque, np.abs(torque))
        self.peak_power = np.maximum(self.peak_power, np.abs(power))
        self.torque_sq += torque ** 2
        self.positive_energy += np.maximum(power, 0.) * self.dt
        self.absolute_energy += np.abs(power) * self.dt
        at_limit = np.abs(torque) >= .99 * self.effort_limits
        self.torque_saturated += at_limit
        self.torque_saturated_steps += int(at_limit.any())
        self.speed_saturated += np.abs(speed) >= .99 * self.speed_limits
        self.total_power.append(float(np.maximum(power, 0.).sum()))
        self.samples += 1

    def joints(self):
        duration = self.samples * self.dt
        return {name: {
            'effort_limit_nm': float(self.effort_limits[i]), 'speed_limit_rad_s': float(self.speed_limits[i]),
            'peak_speed_rad_s': float(self.peak_speed[i]), 'peak_torque_nm': float(self.peak_torque[i]),
            'rms_torque_nm': math.sqrt(self.torque_sq[i] / self.samples), 'peak_power_w': float(self.peak_power[i]),
            'mean_abs_power_w': float(self.absolute_energy[i] / duration),
            'torque_saturation_fraction': float(self.torque_saturated[i] / self.samples),
            'speed_saturation_fraction': float(self.speed_saturated[i] / self.samples),
        } for i, name in enumerate(self.names)}

    def summary(self, weight, distance):
        power = np.asarray(self.total_power)
        energy = float(self.positive_energy.sum())
        return {'mechanical_power_w': {**stats(power), 'mean': float(power.mean())},
                'positive_mechanical_energy_j': energy,
                'any_joint_torque_saturation_fraction': self.torque_saturated_steps / self.samples,
                'cost_of_transport': energy / (weight * distance) if distance > .1 else None,
                'bus_current_lower_bound_a': {'mean': float(power.mean()) / BUS_VOLTAGE,
                                              'peak': float(power.max()) / BUS_VOLTAGE},
                'joints': self.joints()}


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--limits', choices=('current', 'rpm', 'rpm-75kg'), required=True)
    parser.add_argument('--speed', type=float, required=True)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--controls', type=int, default=1400)
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    from .run import diagnostic_kit_args
    args.kit_args = diagnostic_kit_args(1, args.kit_args)

    import green_locomotion.wbc_task as wbc_task
    if args.limits != 'current':
        original = wbc_task.parameters
        wbc_task.parameters = lambda name, config: rpm_limits(original(name, config))

    from green_locomotion.wbc_policy import NativeGreenWBC
    import torch
    import warp as wp
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs = 1
    cfg.episode_length_s = args.controls * .02 + 2
    cfg.seed = args.seed
    report = {'limits': args.limits, 'speed_command_mps': args.speed, 'seed': args.seed, 'execution_error': None,
              'source': 'Isaac simulation, not hardware', 'walking_success': False}
    with launch_simulation(cfg, args):
        env = wbc_task.make_env(cfg)
        original_step = env.sim.step
        try:
            robot = env.scene['robot']
            source_mass = float(robot.data.body_mass.torch[0].sum())
            if args.limits == 'rpm-75kg':
                scale = OFFICIAL_MASS / source_mass
                robot.set_masses_index(masses=robot.data.body_mass.torch.clone() * scale)
                robot.set_inertias_index(inertias=robot.data.body_inertia.torch.clone() * scale)
            env.reset(env_ids=torch.tensor([0], device=env.device), seed=args.seed)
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
            contacts, start_distance, row = [], 0., None
            report['stop_reason'] = 'control_budget'
            with torch.inference_mode():
                for step in range(args.controls):
                    if step == WARMUP_CONTROLS:
                        measuring = True
                        start_distance = env.green_forward_runs[0].report()['displacement_m']
                    policy.command({'lin_vel_x': args.speed if step >= WARMUP_CONTROLS else 0.})
                    _, _, terminated, truncated, _ = env.step(policy.action(env))
                    row = env.green_forward_runs[0].report()
                    if step >= WARMUP_CONTROLS:
                        history = sensor.data.net_normal_forces_w_history.torch[0, :, feet].norm(dim=-1)
                        contacts.append(history.amax(1).cpu().numpy())
                    if bool((terminated | truncated).any()) or not env.green_forward_state_finite:
                        report['stop_reason'] = 'termination_or_nonfinite'
                        break
                    if row['fallen'] or row['walking_success']:
                        report['stop_reason'] = 'fall' if row['fallen'] else 'walked_10m'
                        break
            if meter.samples == 0:
                raise RuntimeError('No samples after warmup')
            duration, distance = meter.samples * cfg.sim.dt, row['displacement_m'] - start_distance
            report.update(walking_success=bool(row['walking_success']), fallen=bool(row['fallen']),
                          displacement_m=row['displacement_m'], measured_distance_m=distance,
                          measured_seconds=duration, mean_speed_mps=distance / duration, controls=step + 1,
                          physics_samples=meter.samples, mass_kg=mass, source_mass_kg=source_mass,
                          max_tilt_rad=row['max_tilt_rad'],
                          contact_peak_body_weights=stats(np.concatenate(contacts) / weight),
                          **meter.summary(weight, distance))
        except Exception as error:
            report['execution_error'] = repr(error)
        finally:
            env.sim.step = original_step
            Path('result.json').write_text(json.dumps(report, indent=1) + '\n')
            env.close()


if __name__ == '__main__':
    main()
