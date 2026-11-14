"""Bounded forward pilot inheriting the frozen OWN standing physics and actions."""
import json
from pathlib import Path
from . import standing_task as standing
from .forward_evidence import GaitEpisode
from isaaclab.utils import configclass


def register():
    import gymnasium as gym
    gym.register(id='Green-Forward-Pilot-v0', entry_point='green_locomotion.forward_task:make_env',
                 disable_env_checker=True, kwargs={
                     'env_cfg_entry_point': 'green_locomotion.forward_task:GreenForwardCfg',
                     'rsl_rl_cfg_entry_point': 'green_locomotion.forward_task:GreenForwardPPOCfg'})


def sample_forward(env):
    """Read terminal state before automatic resets; never accumulate across resets."""
    import torch
    fallen = standing.sample_fall(env)
    robot, sensor = env.scene['robot'], env.scene.sensors['contact_forces']
    names = ['left_ankle_roll_link', 'right_ankle_roll_link']
    feet, _ = robot.find_bodies(names, preserve_order=True)
    sensor_feet, _ = sensor.find_bodies(names, preserve_order=True)
    positions = robot.data.root_pos_w.torch
    feet_z = robot.data.body_link_pose_w.torch[:, feet, 2]
    force = sensor.data.net_normal_forces_w_history.torch[:, :, sensor_feet].norm(dim=-1).amax(1)
    tilt = torch.acos(torch.clamp(-robot.data.projected_gravity_b.torch[:, 2], -1., 1.))
    finite = (torch.isfinite(robot.data.body_link_pose_w.torch).flatten(1).all(1)
              & torch.isfinite(robot.data.body_link_vel_w.torch).flatten(1).all(1)
              & torch.isfinite(robot.data.joint_pos.torch).all(1)
              & torch.isfinite(robot.data.joint_vel.torch).all(1)
              & torch.isfinite(force).all(1))
    data = torch.cat((positions, tilt[:, None], feet_z, (force > 5.).float(),
                      fallen[:, None].float(), finite[:, None].float(),
                      env.episode_length_buf[:, None].float()), dim=1).cpu().tolist()
    if not hasattr(env, 'green_forward_runs'):
        env.green_forward_runs = [None] * env.num_envs
        env.green_forward_completed = []
        env.green_forward_controls = 0
    for index, row in enumerate(data):
        x, y, z, angle, left_z, right_z, left_c, right_c, fall, valid, step = row
        run = env.green_forward_runs[index]
        if run is None or step <= 1:
            if run is not None:
                env.green_forward_completed.append({'env': index, **run.report()})
            # First control sample is the reference; report excludes its tiny initial motion.
            run = env.green_forward_runs[index] = GaitEpisode(x, [left_z, right_z])
        run.sample(step * env.step_dt, x, z, angle, [left_c, right_c],
                   [left_z, right_z], fall, valid)
    env.green_forward_controls += 1
    env.green_forward_state_finite = bool(finite.all())
    if env.green_forward_controls % 32 == 0 or bool(fallen.any()) or not env.green_forward_state_finite:
        write_diagnostic(env)
    return fallen


def write_diagnostic(env):
    report = {'controls': getattr(env, 'green_forward_controls', 0), 'num_envs': env.num_envs,
              'completed': getattr(env, 'green_forward_completed', []),
              'active': [r.report() for r in getattr(env, 'green_forward_runs', [])],
              'walking_acceptance': False, 'finite_state': getattr(env, 'green_forward_state_finite', False),
              'clearance_definition': 'ankle link rise >=15mm above lowest stable supported sample, unloaded >=66ms then stable landing; diagnostic only'}
    Path('forward-runtime.json').write_text(json.dumps(report, indent=2))


@configclass
class GreenForwardCfg(standing.GreenWalkCfg):
    def __post_init__(self):
        super().__post_init__()
        self.commands.base_velocity.ranges.lin_vel_x = (.20, .20)
        self.rewards.track_lin_vel_xy_exp.params['std'] = .12
        self.rewards.track_lin_vel_xy_exp.weight = 4.
        self.rewards.feet_air_time.weight = 1.
        self.scene.contact_forces.history_length = 33
        self.terminations.fall.func = sample_forward


@configclass
class GreenForwardPPOCfg(standing.GreenPPOCfg):
    experiment_name = 'green_forward_pilot'


def make_env(cfg, **kwargs):
    return standing.make_env(cfg, **kwargs)
