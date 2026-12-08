"""Train and evaluate a bounded correction to the shared GreenCity77 courier."""

import argparse
from dataclasses import replace
from io import BytesIO
import json
import os
from pathlib import Path
from time import monotonic

import numpy as np

from green_city.green_city_77_gait import ArmSwing
from green_city.green_city_77_neighborhood import (
    COURIER_STANDING_REFERENCE_GAIN,
    RUNNING_RESPONSE,
    assign_residents,
    joint_response_times,
)
from green_city.green_city_77_routes import Duty

from .contact_stride import ContactStride, ease
from .courier_residual import residual_metadata, verify_shared_motor
from .forward_evidence import fallen_from_pose
from .human_motion import HumanMotionPolicy
from .phase_gait import PhaseGait, SPRING_RUN_SPEED
from .sim_profile import apply_sim_profile
from .wbc_policy import NativeGreenWBC


CONTROL_PERIOD_S = .02
GAIT_GAINS = (.75, 1.10)
REFERENCE_GAIN = .75
CRUISE_M_S = 2.
SHOULDERS = ('left_shoulder_pitch_joint', 'right_shoulder_pitch_joint')
ANKLES = ('left_ankle_roll_link', 'right_ankle_roll_link')


def courier_fall(env):
    import torch

    robot = env.scene['robot'].data
    height = robot.root_pos_w.torch[:, 2]
    upright = robot.projected_gravity_b.torch[:, 2]
    return fallen_from_pose(height, upright) | ~torch.isfinite(height) | ~torch.isfinite(upright)


def replica_assignments(seed, origins):
    """Place city-sized routes around each independent Green spawn."""
    assignments = []
    for row, (x, y, _) in enumerate(origins):
        city = next(item for item in assign_residents((seed + row) % 2**32) if item.running)
        route = replace(city.route, start=(float(x) - city.start_offset, float(y)))
        assignments.append(replace(city, route=route))
    return assignments


def sole_velocity(torch, poses, velocity, corners):
    """World velocity of the lowest corner of each ankle collision box."""
    q = poses[..., None, 3:6]
    w = poses[..., None, 6:7]
    corner = corners.expand(*poses.shape[:2], -1, -1)
    twice_cross = 2. * torch.linalg.cross(q, corner)
    offsets = corner + w * twice_cross + torch.linalg.cross(q, twice_cross)
    lowest = offsets[..., 2].argmin(dim=-1, keepdim=True)
    offset = offsets.gather(2, lowest[..., None].expand(-1, -1, -1, 3)).squeeze(2)
    return (velocity[..., :3] + torch.linalg.cross(velocity[..., 3:], offset))[..., :2]


def build_vec_env(env, config, checkpoint, seed, motion_weight=1., peak_weight=1., confirmed_impact=False,
                  quay_replicas=False, flight_weight=1.):
    import torch
    from isaaclab.utils.math import euler_xyz_from_quat
    from rsl_rl.env import VecEnv
    from tensordict import TensorDict

    from .actuator_profile import reset_delay_history
    from .courier_residual import CourierResidual
    from .courier_reward import CourierReward
    from .shared_motor import attach_shared_motor

    class CourierVecEnv(VecEnv):
        def __init__(self):
            self.env, self.cfg, self.device = env, env.cfg, env.device
            self.num_envs, self.max_episode_length = env.num_envs, env.max_episode_length
            self.robot = env.scene['robot']
            self.drive = self.robot.actuators['green_wbc']
            self.sensor = env.scene.sensors['contact_forces']
            self.pelvis = self.robot.body_names.index('pelvis_link')
            self.feet = self.robot.find_bodies(ANKLES, preserve_order=True)[0]
            self.sensor_feet = self.sensor.find_bodies(ANKLES, preserve_order=True)[0]
            self.sole_corners = torch.tensor([
                [x, y, -.0451] for x in (-.045, .155) for y in (-.053, .053)
            ], dtype=torch.float32, device=self.device)
            env.reset(seed=seed)

            assign = replica_assignments
            if quay_replicas:
                from .courier_quay import quay_assignments
                assign = quay_assignments
            self.orders = assign(seed, env.scene.env_origins.cpu().numpy())
            self.duties = [Duty(order) for order in self.orders]
            self.running = np.ones(self.num_envs, dtype=bool)
            self.origins = np.array([order.route.start for order in self.orders])
            self.departures = np.array([order.depart_at for order in self.orders])
            self.age = np.zeros(self.num_envs)
            self.policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'], controller_config=config)
            motion, self.metadata = attach_shared_motor(self.policy, env, self.orders, checkpoint)
            self.human = HumanMotionPolicy(BytesIO(motion), self.robot, env.step_dt,
                                           gait_gains=GAIT_GAINS,
                                           standing_reference_gain=COURIER_STANDING_REFERENCE_GAIN)
            self.policy.motion_reference = self.human
            self.policy.set_target_response(joint_response_times(self.policy.leaders, self.orders))
            self.gait = PhaseGait(self.policy.controller, env.step_dt, propulsion=True, walk_rhythm=True,
                                  spring_run=True, contact_stride=ContactStride.from_weights(self.human.weights,
                                                                                             self.num_envs),
                                  **RUNNING_RESPONSE)
            self.arms = ArmSwing(self.num_envs, env.step_dt)
            shoulder_indices = [self.policy.controller.command_names.index(name) for name in SHOULDERS]
            self.neutral_pitch = self.policy.controller.commands[:, shoulder_indices].copy()
            self.residual = CourierResidual(env, self.policy)
            self.num_actions = self.residual.num_actions
            self.reward = CourierReward(torch, self.num_envs, device=self.device,
                                        physics_dt=env.physics_dt, control_dt=env.step_dt,
                                        confirmed_impact=confirmed_impact)
            self.defaults = self.robot.data.default_joint_pos.torch[:, self.drive.joint_indices].clone()
            self._prepare()

        @property
        def episode_length_buf(self):
            return self.env.episode_length_buf

        @episode_length_buf.setter
        def episode_length_buf(self, value):
            self.env.episode_length_buf = value

        def _command(self):
            data = self.robot.data
            pose = data.root_pose_w.torch.cpu().numpy()
            velocity = data.root_lin_vel_w.torch[:, :2].cpu().numpy()
            feet = data.body_link_pos_w.torch[:, self.feet, :2].cpu().numpy()
            _, _, yaw = euler_xyz_from_quat(data.root_quat_w.torch)
            yaw = yaw.cpu().numpy()
            forward, turn = np.array([d.command(t, p, h) for d, t, p, h in
                                      zip(self.duties, self.age, pose, yaw)]).T
            # These straight training lanes have heading zero, just like the city quay.
            progress, lateral_error = (pose[:, :2] - self.origins).T
            moving = forward > .20
            if 'steering_preview_s' in self.human.weights:
                preview = float(self.human.weights['steering_preview_s'])
                desired = -np.arctan2(lateral_error + preview * velocity[:, 1], .72)
                error = desired - yaw
                turn[moving] = np.clip(2.25 * np.arctan2(np.sin(error[moving]), np.cos(error[moving])), -1.05, 1.05)
            remaining = self.orders[0].route.checkpoints[-1] - progress
            if 'brake_preview_s' in self.human.weights:
                predicted = remaining - float(self.human.weights['brake_preview_s']) * np.maximum(velocity[:, 0], 0.)
                forward = np.where(forward > 0., np.minimum(forward, np.maximum(.24, .53 * predicted)), forward)
            else:
                slow = (forward > 0.) & (remaining < 3.)
                forward[slow] = np.minimum(forward[slow], np.maximum(.22, .68 * remaining[slow]))
            lateral = np.array([d.lateral_command(t, p, v, h) for d, t, p, v, h in
                                zip(self.duties, self.age, pose, velocity, yaw)])
            lateral *= float(self.human.weights.get('lane_gain', 1.))
            arm_pitch = self.neutral_pitch + self.arms.advance(feet, yaw, forward)
            contacts = self.sensor.data.current_contact_time.torch[:, self.sensor_feet].cpu().numpy()
            refs, _, self.blend, run = self.gait.advance(forward, self.running, contact_time=contacts, turn=turn)
            command = {'lin_vel_x': forward, 'lin_vel_y': lateral, 'ang_vel_z': turn,
                       **dict(zip(SHOULDERS, arm_pitch.T)), **refs, 'pitch': (.03 + .06 * run) * self.blend}
            # In the courier row, HumanMotionPolicy uses time only for the optional idle clock.
            self.human.apply(command, self.robot, self.orders, self.running, None, None, {}, self.age, REFERENCE_GAIN)
            self.policy.command(command)
            self.forward = forward

        def _prepare(self):
            self._command()
            self.targets = self.policy.prepare_targets(self.env)
            observation = self.residual.observe(self.gait.phase, self.blend, self.forward)
            self.observations = TensorDict({'policy': observation}, batch_size=[self.num_envs])

        def get_observations(self):
            return self.observations

        def _reset(self, ids):
            numpy_ids = ids.cpu().numpy()
            self.policy.reset(numpy_ids)
            self.policy.reset_shared(numpy_ids)
            self.gait.reset(numpy_ids)
            self.arms.reset(numpy_ids)
            self.residual.reset(numpy_ids)
            self.reward.reset(ids)
            reset_delay_history(self.drive, ids, self.defaults)
            self.age[numpy_ids] = 0.
            for row in numpy_ids:
                self.duties[row] = Duty(self.orders[row])

        def step(self, actions):
            applied = self.residual.apply(self.targets, actions, self.blend, self.forward)
            requested = self.policy.finish_targets(self.env, self.targets)
            _, _, terminated, truncated, _ = self.env.step(requested)
            dones = terminated | truncated
            data = self.robot.data
            normal = self.sensor.data.net_normal_forces_w_history.torch[:, :, self.sensor_feet, 2].flip(1)
            normal = normal.clamp_min(0.)
            sole = sole_velocity(torch, data.body_link_pose_w.torch[:, self.feet],
                                 data.body_link_vel_w.torch[:, self.feet], self.sole_corners)
            pelvis_velocity = data.body_link_vel_w.torch[:, self.pelvis, :3]
            target = self.forward * (CRUISE_M_S / SPRING_RUN_SPEED) * ease((self.age - self.departures) / .65)
            self.age += self.env.step_dt
            pose = data.root_pos_w.torch.cpu().numpy()
            gravity = data.projected_gravity_b.torch[:, 2].cpu().numpy()
            speeds = data.root_lin_vel_w.torch[:, :2].norm(dim=1).cpu().numpy()
            loads = normal.amax(dim=1).cpu().numpy()
            for duty, t, p, g, f, speed, done in zip(self.duties, self.age, pose, gravity, loads, speeds,
                                                    dones.cpu().numpy()):
                if not done:
                    duty.observe(t, self.env.step_dt, p[:2], g, p[2], f, speed)
            complete = torch.as_tensor([d.complete for d in self.duties], device=self.device)
            failed = torch.as_tensor([bool(d.failure) for d in self.duties], device=self.device)
            progress = torch.tensor([d.progress_m for d in self.duties], device=self.device)
            valid = ~dones & ~failed
            terms, metrics = self.reward.step(
                target_speed=torch.as_tensor(target, dtype=torch.float32, device=self.device),
                velocity_xy=data.root_lin_vel_b.torch[:, :2],
                pelvis_velocity_w=pelvis_velocity,
                gravity_xy=data.projected_gravity_b.torch[:, :2],
                angular_xy=data.root_ang_vel_b.torch[:, :2],
                sole_velocity_xy=sole, normal_force_history=normal, residual=applied, valid=valid,
            )
            ids = dones.nonzero().flatten()
            if len(ids):
                self._reset(ids)
            moving = torch.as_tensor(self.forward > .2, device=self.device) & valid
            self._prepare()
            feedback = torch.as_tensor(self.human.motor_feedback, device=self.device)
            pose_error = feedback[:, 6:12].square().mean(1)
            rate_error = feedback[:, 18:24].square().mean(1)
            terms['human_tracking'] = -.15 * (pose_error + .5 * rate_error) * moving
            for name in ('impact', 'approach', 'torso_jerk', 'pelvis_jerk', 'rhythm', 'landing_balance', 'human_tracking'):
                terms[name] *= motion_weight
            terms['impact_peak'] *= peak_weight
            terms['flight'] *= flight_weight
            reward = sum(terms.values()) - 30. * terminated.float() - .50 * failed.float()
            self.metrics = {**metrics, 'reward': reward, 'done': dones, 'fall': terminated,
                            'complete': complete, 'route_failed': failed, 'progress_m': progress}
            log = {f'Reward/{name}': value.mean() for name, value in terms.items()}
            log.update({f'Courier/{name}': value.float().mean() for name, value in self.metrics.items()})
            return self.get_observations(), reward, dones.long(), {'time_outs': truncated, 'log': log}

    return CourierVecEnv()


def rollout(env, steps, actor):
    import torch

    rows = []
    start = monotonic()
    zero = torch.zeros((env.num_envs, env.num_actions), device=env.device)
    with torch.inference_mode():
        for step in range(steps):
            obs = env.get_observations()['policy']
            actions = zero if actor is None else actor(obs)
            env.step(actions)
            names = tuple(env.metrics)
            rows.append(torch.stack([env.metrics[name].float() for name in names]).cpu().numpy())
            if (step + 1) % 250 == 0:
                rate = (step + 1) * env.num_envs / (monotonic() - start)
                print(f'{step + 1}/{steps} controls at {rate:.0f} transitions/s', flush=True)
    elapsed = monotonic() - start
    records = np.stack(rows, axis=1)
    metrics = {name: value for name, value in zip(names, records)}
    result = {'controls': steps, 'elapsed_s': elapsed, 'sim_s': steps * CONTROL_PERIOD_S,
              'transitions_per_s': steps * env.num_envs / elapsed,
              'finished_rows': metrics['complete'].any(0).tolist(), 'falls_by_row': metrics['fall'].sum(0).tolist(),
              'resets_by_row': metrics['done'].sum(0).tolist(), 'route_failures': metrics['route_failed'].any(0).tolist(),
              'max_progress_m': metrics['progress_m'].max(0).tolist()}
    result['metrics'] = {name: {'mean': float(values.mean()), 'p90_nonzero': float(np.percentile(nonzero, 90))
                                if (nonzero := values[values != 0.]).size else None}
                         for name, values in metrics.items()}
    return result


def make_runner(env, iterations, output):
    import torch
    from isaaclab.utils import configclass
    from isaaclab_rl.rsl_rl import (
        RslRlMLPModelCfg,
        check_rsl_rl_version,
        create_rsl_rl_runner,
        handle_deprecated_rsl_rl_cfg,
    )
    from .standing_task import GreenPPOCfg

    @configclass
    class CourierPPOCfg(GreenPPOCfg):
        num_steps_per_env = 24
        max_iterations = max(1, iterations)
        save_interval = 25
        experiment_name = 'green_courier'
        actor = RslRlMLPModelCfg(hidden_dims=[128, 128, 64], activation='elu', obs_normalization=True,
                                 distribution_cfg=RslRlMLPModelCfg.GaussianDistributionCfg(init_std=.15))
        critic = RslRlMLPModelCfg(hidden_dims=[128, 128, 64], activation='elu', obs_normalization=True)

    cfg = handle_deprecated_rsl_rl_cfg(CourierPPOCfg(), check_rsl_rl_version())
    cfg.device = str(env.device)
    cfg.seed = env.cfg.seed
    cfg.algorithm.entropy_coef = .001
    cfg.algorithm.learning_rate = 2.e-4
    cfg.algorithm.desired_kl = .006
    runner = create_rsl_rl_runner(env, cfg, str(output))
    last_layer = [layer for layer in runner.alg.actor.mlp if isinstance(layer, torch.nn.Linear)][-1]
    torch.nn.init.zeros_(last_layer.weight)
    torch.nn.init.zeros_(last_layer.bias)
    save_checkpoint = runner.save

    def save_with_lineage(path, infos=None):
        lineage = dict(infos or {}, shared_motor_sha256=env.metadata['shared_motor_sha256'])
        save_checkpoint(path, lineage)

    runner.save = save_with_lineage
    return runner


def verify_resume_base(path, checkpoint, expected_sha):
    metadata = checkpoint.get('infos') or {}
    if 'shared_motor_sha256' not in metadata:
        manifest = path.with_name('training.json')
        if not manifest.is_file():
            raise ValueError('A legacy courier checkpoint requires its original training.json beside it')
        metadata = json.loads(manifest.read_text())
    verify_shared_motor(metadata, expected_sha)


def export_model(torch, runner, env, output):
    runner.export_policy_to_jit(str(output), 'residual.pt')
    target = output / 'residual.pt'
    actor = torch.jit.load(str(target), map_location='cpu').eval()
    metadata = json.dumps({'shared_motor_sha256': env.metadata['shared_motor_sha256'],
                           'num_actions': env.num_actions,
                           'iteration': runner.current_learning_iteration})
    torch.jit.save(actor, str(target), _extra_files={'courier-residual.json': metadata})
    return torch.jit.load(str(target), map_location=env.device).eval()


def main():
    from isaaclab.app import add_launcher_args, launch_simulation

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shared-motor', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--num_envs', type=int, choices=(1, 2, 100, 512), default=2)
    parser.add_argument('--seed', type=int, default=1739)
    parser.add_argument('--iterations', type=int, default=0)
    parser.add_argument('--smoke-steps', type=int, default=1000)
    parser.add_argument('--motion-weight', type=float, default=1.,
                        help='Relative weight of contact impulse, step timing and human motion tracking')
    parser.add_argument('--peak-weight', type=float, default=1.,
                        help='Separate weight of the highest load in the first 40 ms of a landing')
    parser.add_argument('--flight-weight', type=float, default=1.,
                        help='Relative reward for airborne transfers while running at the requested pace')
    parser.add_argument('--confirmed-impact', action='store_true',
                        help='Use the city contact definition to score landing peaks and timing')
    parser.add_argument('--quay-replicas', action='store_true',
                        help='Use copies of the city collision deck and the courier spawn locations')
    parser.add_argument('--resume', type=Path, help='Load a periodic or final PPO checkpoint')
    parser.add_argument('--evaluate', type=Path, help='Evaluate an exported residual TorchScript policy')
    add_launcher_args(parser)
    args = parser.parse_args()
    if args.iterations < 0 or args.smoke_steps < 1 or not 0 <= args.seed < 2**32:
        parser.error('Expected a valid seed, nonnegative iterations and at least one smoke step')
    if not np.isfinite(args.motion_weight) or args.motion_weight <= 0.:
        parser.error('--motion-weight must be positive and finite')
    if not np.isfinite(args.peak_weight) or args.peak_weight <= 0.:
        parser.error('--peak-weight must be positive and finite')
    if not np.isfinite(args.flight_weight) or args.flight_weight <= 0.:
        parser.error('--flight-weight must be positive and finite')
    if args.evaluate and (args.iterations or args.resume):
        parser.error('--evaluate requires a standalone rollout')
    for path in (args.shared_motor, args.resume, args.evaluate):
        if path is not None and not path.is_file():
            parser.error(f'Expected a file at {path}')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)

    import torch
    import isaaclab.envs.mdp as mdp
    import isaaclab.sim as sim
    from . import wbc_task
    from .actuator_profile import enable_profile
    from .old_wbc import load_controller_config

    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs, cfg.scene.env_spacing, cfg.seed = args.num_envs, 32., args.seed
    cfg.scene.filter_collisions = True
    # Match the contact material of /Asset/Collision/Deck in the city.
    cfg.scene.ground.spawn.physics_material = sim.RigidBodyMaterialCfg(static_friction=.88, dynamic_friction=.88)
    cfg.episode_length_s = 22.
    apply_sim_profile(cfg, 'balanced')
    enable_profile(wbc_task, 'real-v1', cfg.sim.dt)
    if args.device == 'cpu':
        cfg.sim.physics.enable_enhanced_determinism = True
    cfg.events.reset.func = mdp.reset_scene_to_default
    cfg.events.reset.params = {'reset_joint_targets': True}
    cfg.terminations.fall.func = courier_fall
    for name in vars(cfg.rewards):
        setattr(cfg.rewards, name, None)
    config = load_controller_config(os.environ['GREEN_WBC_FREEZE'])

    with launch_simulation(cfg, args):
        if args.quay_replicas:
            from .courier_quay import configure_quay
            configure_quay(cfg, output / 'quay-deck.usda')
        env = wbc_task.make_env(cfg, controller_config=config)
        try:
            with torch.no_grad():
                vec = build_vec_env(env, config, args.shared_motor, args.seed, motion_weight=args.motion_weight,
                                    peak_weight=args.peak_weight, confirmed_impact=args.confirmed_impact,
                                    quay_replicas=args.quay_replicas, flight_weight=args.flight_weight)
            manifest = {**vec.metadata, 'seed': args.seed, 'num_envs': args.num_envs,
                        'device': str(env.device), 'iterations': args.iterations, 'physics_period_s': env.physics_dt,
                        'control_period_s': env.step_dt, 'num_actions': vec.num_actions,
                        'gait_gains': GAIT_GAINS, 'reference_gain': REFERENCE_GAIN,
                        'motion_weight': args.motion_weight, 'peak_weight': args.peak_weight,
                        'flight_weight': args.flight_weight,
                        'confirmed_impact': args.confirmed_impact, 'quay_replicas': args.quay_replicas}
            (output / 'training.json').write_text(json.dumps(manifest, indent=2) + '\n')
            actor = None
            if args.iterations or args.resume:
                runner = make_runner(vec, args.iterations, output)
                if args.resume:
                    base_sha = vec.metadata['shared_motor_sha256']
                    checkpoint = torch.load(args.resume, map_location='cpu', weights_only=True)
                    verify_resume_base(args.resume, checkpoint, base_sha)
                    runner.load(str(args.resume))
                if args.iterations:
                    runner.learn(args.iterations, init_at_random_ep_len=False)
                    runner.save(str(output / 'final.pt'))
                actor = export_model(torch, runner, vec, output)
            elif args.evaluate:
                extras = {'courier-residual.json': ''}
                actor = torch.jit.load(str(args.evaluate), map_location=env.device, _extra_files=extras).eval()
                residual_metadata(extras, vec.metadata['shared_motor_sha256'])
            if not args.iterations:
                report = rollout(vec, args.smoke_steps, actor)
                (output / 'rollout.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
                print(json.dumps(report, allow_nan=False), flush=True)
        finally:
            env.close()


if __name__ == '__main__':
    main()
