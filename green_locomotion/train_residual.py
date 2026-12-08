"""Train the bounded omnidirectional residual on mlrig with the real-v1 actuator profile."""
import argparse
import json
import os
from pathlib import Path

import numpy as np

from .residual import ACTOR_OBS, WBC_ACTIONS, ResidualObserver, apply_residual, command_vector, reward_terms, sample_commands


def build_vec_env(env, policy, seed, sampler=sample_commands, apply=apply_residual, scan=None, stumble=None, torque_margin=None):
    import torch
    from green_locomotion.actuator_profile import resample_delay
    from rsl_rl.env import VecEnv
    from tensordict import TensorDict

    class ResidualVecEnv(VecEnv):
        def __init__(self):
            self.env, self.policy, self.num_envs, self.device = env, policy, env.num_envs, env.device
            self.num_actions, self.cfg, self.max_episode_length = WBC_ACTIONS, env.cfg, env.max_episode_length
            self.rng = np.random.default_rng(seed)
            self.observer = ResidualObserver(self.num_envs, self.device)
            self.robot, self.drive = env.scene['robot'], env.scene['robot'].actuators['green_wbc']
            self.sensor = env.scene.sensors['contact_forces']
            names = ['left_ankle_roll_link', 'right_ankle_roll_link']
            self.sensor_feet = self.sensor.find_bodies(names, preserve_order=True)[0]
            self.feet = self.robot.find_bodies(names, preserve_order=True)[0]
            self.timer = torch.zeros(self.num_envs, device=self.device, dtype=torch.long)
            self.commands = torch.zeros((self.num_envs, 3), device=self.device)
            env.reset(seed=seed)
            self._resample(torch.arange(self.num_envs, device=self.device))
            self.targets = policy.action(env)
            env.green_terrain_ready = True

        @property
        def episode_length_buf(self):
            return self.env.episode_length_buf

        @episode_length_buf.setter
        def episode_length_buf(self, value):
            self.env.episode_length_buf = value

        def _resample(self, ids):
            values = sampler(self.rng, len(ids))
            self.commands[ids] = torch.as_tensor(values, device=self.device)
            self.timer[ids] = torch.as_tensor(self.rng.integers(200, 400, len(ids)), device=self.device)
            self.policy.command({'lin_vel_x': values[:, 0], 'lin_vel_y': values[:, 1], 'ang_vel_z': values[:, 2]},
                                ids.cpu().numpy())

        def _contacts(self):
            return self.sensor.data.net_normal_forces_w_history.torch[:, :, self.sensor_feet].norm(dim=-1).amax(1) > 5.

        def get_observations(self):
            wbc = torch.as_tensor(self.policy.controller.last_obs, device=self.device).clone()
            actor = self.observer.update(wbc, command_vector(self.policy, self.device))
            if scan is not None:
                actor = torch.cat((actor, scan(self.env)), dim=1)
            data = self.robot.data
            privileged = torch.cat((data.root_lin_vel_b.torch, data.root_pos_w.torch[:, 2:3], self._contacts().float()), dim=1)
            return TensorDict({'policy': actor, 'critic': torch.cat((actor, privileged), dim=1)}, batch_size=[self.num_envs])

        def step(self, actions):
            residual = actions.clamp(-1., 1.)
            _, _, terminated, truncated, _ = self.env.step(apply(self.policy, self.targets, residual))
            data = self.robot.data
            feet_speed = data.body_link_vel_w.torch[:, self.feet, :2].norm(dim=-1)
            limits = self.drive.actuator_effort_limit
            terms = reward_terms(torch, self.commands, data.root_lin_vel_b.torch[:, :2], data.root_ang_vel_b.torch[:, 2],
                                 data.projected_gravity_b.torch[:, :2], data.root_lin_vel_b.torch[:, 2],
                                 data.root_ang_vel_b.torch[:, :2], residual, self.observer.previous,
                                 self.drive.applied_effort / limits, (self._contacts().float() * feet_speed ** 2).sum(1))
            if stumble is not None:
                terms['stumble'] = -.5 * stumble(self.sensor, self.sensor_feet)
            if torque_margin is not None:
                terms['torque_margin'] = torque_margin(self.drive.applied_effort / limits)
            reward = sum(terms.values()) - 50. * terminated.float()
            self.observer.previous = residual.detach().clone()
            dones = terminated | truncated
            self.timer -= 1
            done_ids = dones.nonzero().flatten()
            if len(done_ids):
                numpy_ids = done_ids.cpu().numpy()
                self.policy.reset(numpy_ids)
                resample_delay(self.drive, done_ids)
                self.observer.reset(done_ids)
            resample = (dones | (self.timer <= 0)).nonzero().flatten()
            if len(resample):
                self._resample(resample)
            self.targets = self.policy.action(self.env)
            log = {f'Reward/{name}': value.mean() for name, value in terms.items()}
            log['Metrics/fall_rate'] = terminated.float().mean()
            if scan is not None:
                log['Metrics/terrain_level'] = self.env.scene.terrain.terrain_levels.float().mean()
            return self.get_observations(), reward, dones.long(), {'time_outs': truncated, 'log': log}

    return ResidualVecEnv()


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--num_envs', type=int, default=2048)
    parser.add_argument('--iterations', type=int, required=True)
    parser.add_argument('--seed', type=int, default=17)
    parser.add_argument('--output', required=True)
    parser.add_argument('--terrain', action='store_true')
    parser.add_argument('--high-steps', action='store_true', help='Train on 8-18 cm steps with a torque margin penalty')
    parser.add_argument('--resume', help='Checkpoint to continue from')
    add_launcher_args(parser)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    import green_locomotion.wbc_task as wbc_task
    from green_locomotion.actuator_profile import attach_sensor_noise, enable_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile
    from green_locomotion.standing_task import GreenPPOCfg, sample_fall
    from green_locomotion.wbc_policy import NativeGreenWBC
    import isaaclab.envs.mdp as mdp
    from isaaclab.managers import EventTermCfg, SceneEntityCfg
    from isaaclab_rl.rsl_rl import RslRlMLPModelCfg, create_rsl_rl_runner, handle_deprecated_rsl_rl_cfg, check_rsl_rl_version
    from isaaclab.utils import configclass
    profile = enable_profile(wbc_task, 'real-v1', load_sim_profile('balanced')['dt'], delay_range_s=(0., .04))
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs, cfg.scene.env_spacing, cfg.seed, cfg.episode_length_s = args.num_envs, 4., args.seed, 16.
    apply_sim_profile(cfg, 'balanced')
    cfg.terminations.fall.func = sample_fall
    for name in list(vars(cfg.rewards)):
        setattr(cfg.rewards, name, None)
    cfg.events.push = EventTermCfg(func=mdp.push_by_setting_velocity, mode='interval', interval_range_s=(3., 6.),
                                   params={'velocity_range': {'x': (-.9, .9), 'y': (-.9, .9)}})
    cfg.events.material = EventTermCfg(func=mdp.randomize_rigid_body_material, mode='startup', params={
        'asset_cfg': SceneEntityCfg('robot', body_names='.*'), 'static_friction_range': (.4, 1.2),
        'dynamic_friction_range': (.4, 1.), 'restitution_range': (0., .2), 'num_buckets': 64})
    cfg.events.mass = EventTermCfg(func=mdp.randomize_rigid_body_mass, mode='startup', params={
        'asset_cfg': SceneEntityCfg('robot', body_names='.*'), 'mass_distribution_params': (.9, 1.1), 'operation': 'scale'})
    cfg.events.com = EventTermCfg(func=mdp.randomize_rigid_body_com, mode='startup', params={
        'asset_cfg': SceneEntityCfg('robot', body_names='torso'), 'com_range': {'x': (-.03, .03), 'y': (-.03, .03), 'z': (-.03, .03)}})

    if args.terrain:
        from .terrain_residual import HIGH_STEP_HEIGHTS_M, STEP_HEIGHTS_M, apply_terrain_scene
        apply_terrain_scene(cfg, HIGH_STEP_HEIGHTS_M if args.high_steps else STEP_HEIGHTS_M)

    @configclass
    class ResidualPPOCfg(GreenPPOCfg):
        num_steps_per_env = 24
        max_iterations = args.iterations
        save_interval = 25
        experiment_name = 'green_residual'
        obs_groups = {'actor': ['policy'], 'critic': ['critic']}
        actor = RslRlMLPModelCfg(hidden_dims=[512, 256, 128], activation='elu', obs_normalization=True,
                                 distribution_cfg=RslRlMLPModelCfg.GaussianDistributionCfg(init_std=.25))
        critic = RslRlMLPModelCfg(hidden_dims=[512, 256, 128], activation='elu', obs_normalization=True)

    agent = handle_deprecated_rsl_rl_cfg(ResidualPPOCfg(), check_rsl_rl_version())
    agent.algorithm.entropy_coef, agent.algorithm.learning_rate = .003, 3e-4
    with launch_simulation(cfg, args):
        env = wbc_task.make_env(cfg)
        try:
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            attach_sensor_noise(policy, profile, args.seed)
            options = {}
            if args.terrain:
                import torch
                from .terrain_residual import joint_scales, normalized_scan, sample_terrain_commands, scaled_residual, stumble, torque_margin_penalty
                scales = torch.as_tensor(joint_scales(policy.native_names), device=env.device)
                options = dict(sampler=sample_terrain_commands, stumble=stumble,
                               torque_margin=torque_margin_penalty if args.high_steps else None,
                               apply=lambda active, targets, residual: scaled_residual(active, targets, residual, scales),
                               scan=lambda active: normalized_scan(active.scene.sensors['height_scanner']))
            vec_env = build_vec_env(env, policy, args.seed, **options)
            runner = create_rsl_rl_runner(vec_env, agent, str(output))
            if args.resume:
                runner.load(args.resume)
            runner.learn(args.iterations, init_at_random_ep_len=False)
            runner.save(str(output / 'final.pt'))
            runner.export_policy_to_jit(str(output), 'residual.pt')
            (output / 'training.json').write_text(json.dumps({'iterations': args.iterations, 'num_envs': args.num_envs,
                'seed': args.seed, 'actor_obs': ACTOR_OBS, 'terrain': args.terrain, 'high_steps': args.high_steps, 'resume': args.resume, 'profile': 'real-v1', 'sim_profile': 'balanced', 'delay_range_ms': [0, 40]}, indent=1))
        finally:
            env.close()


if __name__ == '__main__':
    main()
