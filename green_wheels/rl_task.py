"""Separate whole-body RL task using #28's unchanged physical Green assembly."""
import os
import torch
from isaaclab.utils import configclass
from isaaclab.scene import InteractiveSceneCfg
from isaaclab.envs import ManagerBasedRLEnvCfg, ManagerBasedRLEnv
from isaaclab.managers import EventTermCfg, ObservationTermCfg, ObservationGroupCfg, RewardTermCfg, TerminationTermCfg
from isaaclab.assets import AssetBaseCfg
from isaaclab.sensors import ContactSensorCfg
from isaaclab.envs import mdp
from isaaclab.envs.mdp.actions import JointEffortActionCfg
import isaaclab.sim as sim
from isaaclab_physx.physics import PhysxCfg
from .learning import periodic_positions, reward_terms, command_ranges, feasible_leader_limits, balance_objective


def observations(env):
    robot = env.scene['robot']
    wheels, _ = robot.find_joints(['left_wheel_joint', 'right_wheel_joint'], preserve_order=True)
    return torch.cat((robot.data.root_lin_vel_b.torch, robot.data.root_ang_vel_b.torch,
        robot.data.projected_gravity_b.torch,
        periodic_positions(robot.data.joint_pos.torch - robot.data.default_joint_pos.torch, wheels),
        robot.data.joint_vel.torch*.1, env.command_manager.get_command('velocity')[:, [0, 2]],
        env.action_manager.action), -1)


def fall(env):
    robot = env.scene['robot']
    fallen = (robot.data.root_pos_w.torch[:, 2] < .98) | (robot.data.projected_gravity_b.torch[:, 2] > -.6)
    env.green_last_fall = fallen.clone()
    if hasattr(env, 'green_audit'):
        env.green_audit.sample(fallen)
    return fallen


def timeout(env):
    expired = mdp.time_out(env)
    state = getattr(env, 'green_failures', None)
    return state.timeouts(expired) if state is not None else expired


def native_failure(env):
    state = getattr(env, 'green_failures', None)
    result = state.failed.clone() if state is not None else torch.zeros(env.num_envs, dtype=torch.bool, device=env.device)
    env.green_last_native_failure = result.clone()
    return result


def loaded(env):
    # Both sensors observe only their own wheel; runtime checks resolve view order.
    maps = getattr(env, 'green_contact_maps', [slice(None), slice(None)])
    return torch.stack([env.scene[side+'_contact'].data.net_forces_w.torch[mapping, 0, 2]
                        for side, mapping in zip(('left', 'right'), maps)], -1).sum(-1) > 20.


def reward(env, term):
    robot = env.scene['robot']
    values = reward_terms(robot.data.root_lin_vel_b.torch[:, 0], robot.data.root_ang_vel_b.torch[:, 2],
        env.command_manager.get_command('velocity')[:, [0, 2]], robot.data.projected_gravity_b.torch[:, 2],
        robot.data.root_pos_w.torch[:, 2], loaded(env))
    if term == 'upright' and env.green_balance_objective == 'lateral-v1':
        score, _ = recovery(env)
        values[term] = values[term]*score
    return values[term]


def recovery(env):
    robot = env.scene['robot']
    supported = loaded(env) & (robot.data.root_pos_w.torch[:, 2] >= .98) & (
        robot.data.projected_gravity_b.torch[:, 2] <= -.6)
    residual = (robot.data.joint_pos.torch-robot.data.default_joint_pos.torch)[:, env.green_balance_leg_ids]
    return balance_objective(robot.data.projected_gravity_b.torch[:, 1],
        robot.data.root_lin_vel_b.torch[:, 1], robot.data.root_ang_vel_b.torch[:, 0], residual, supported)


def reset(env, env_ids):
    """Only episode reset may write native states; manager handles actions and counters."""
    env.green_reset_active = True
    try:
        if hasattr(env, 'green_failures'):
            env.green_failures.reset(env_ids)
        mdp.reset_scene_to_default(env, env_ids, reset_joint_targets=True)
        robot = env.scene['robot']
        pose = robot.data.default_root_pose.torch[env_ids].clone()
        pose[:, :3] += env.scene.env_origins[env_ids]
        from isaaclab.utils.math import quat_from_euler_xyz
        angles = (torch.rand((pose.shape[0], 3), device=env.device)-.5)*.02
        pose[:, 3:] = quat_from_euler_xyz(*angles.unbind(-1))
        robot.write_root_pose_to_sim_index(root_pose=pose, env_ids=env_ids)
    finally:
        env.green_reset_active = False


@configclass
class SceneCfg(InteractiveSceneCfg):
    robot = None
    ground = AssetBaseCfg(prim_path='/World/Ground', collision_group=-1,
        spawn=sim.GroundPlaneCfg(usd_path=os.environ['ISAACSIM_ASSET_ROOT'] +
            '/Isaac/IsaacLab/Environments/Grid/default_ground_plane_checker_v1/default_ground_plane.usda',
            physics_material=None))
    light = AssetBaseCfg(prim_path='/World/Light', spawn=sim.DomeLightCfg(intensity=1000.))
    left_contact = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/left_wheel', update_period=0.)
    right_contact = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/right_wheel', update_period=0.)


@configclass
class Observations:
    @configclass
    class Policy(ObservationGroupCfg):
        state = ObservationTermCfg(func=observations)
        concatenate_terms = True
        enable_corruption = False
    policy = Policy()


@configclass
class Rewards:
    survive = RewardTermCfg(func=reward, weight=2., params={'term': 'survive'})
    upright = RewardTermCfg(func=reward, weight=2., params={'term': 'upright'})
    track = RewardTermCfg(func=reward, weight=2., params={'term': 'track'})
    yaw = RewardTermCfg(func=reward, weight=1., params={'term': 'yaw'})
    torque = RewardTermCfg(func=mdp.joint_torques_l2, weight=-.00001)
    smooth = RewardTermCfg(func=mdp.action_rate_l2, weight=-.02)
    failure = RewardTermCfg(func=native_failure, weight=-100.)
    limits = RewardTermCfg(func=mdp.joint_pos_limits, weight=-2.)


@configclass
class Events:
    reset = EventTermCfg(func=reset, mode='reset')


@configclass
class Terminations:
    timeout = TerminationTermCfg(func=timeout, time_out=True)
    fall = TerminationTermCfg(func=fall)
    native_failure = TerminationTermCfg(func=native_failure)


@configclass
class Commands:
    velocity = mdp.UniformVelocityCommandCfg(asset_name='robot', resampling_time_range=(3., 5.),
        rel_standing_envs=.25, rel_heading_envs=0., heading_command=False, debug_vis=False,
        ranges=mdp.UniformVelocityCommandCfg.Ranges(lin_vel_x=(0., 0.), lin_vel_y=(0., 0.), ang_vel_z=(0., 0.)))


@configclass
class WheelEnvCfg(ManagerBasedRLEnvCfg):
    scene = SceneCfg(num_envs=2, env_spacing=25., replicate_physics=False, clone_in_fabric=False)
    observations = Observations()
    actions = None
    events = Events()
    rewards = Rewards()
    terminations = Terminations()
    commands = Commands()
    episode_length_s = 5.
    decimation = 10
    sim = sim.SimulationCfg(dt=.001, render_interval=20, physics=PhysxCfg(), use_newton_actuators=False)


def make_env(num_envs, seed, stage='stand', native_video=False, safe_terminal=False, balance_objective='legacy', wheel_control='torque', support_critic=False, *, episode_seconds=5.):
    from green_arena.embodiment import GreenChallengeEmbodiment
    from .model import spawn_wheels
    from .motor import load_profile
    from .actuator import WheelMotorCfg
    profile = load_profile(os.environ['GREEN_WHEEL_PROFILE'])
    cfg = WheelEnvCfg()
    cfg.episode_length_s = episode_seconds
    if support_critic:
        from .support_critic import native_support
        cfg.observations.critic = Observations.Policy()
        cfg.observations.critic.support = ObservationTermCfg(func=native_support)
    cfg.seed = seed
    cfg.scene.num_envs = num_envs
    embodiment = GreenChallengeEmbodiment()
    cfg.scene.robot = embodiment.scene_config.robot
    robot = cfg.scene.robot
    robot.spawn.func = spawn_wheels
    robot.init_state.pos = (0., 0., profile['root_height_m'])
    robot.init_state.joint_pos.update(left_wheel_joint=0., right_wheel_joint=0.)
    # Exact accepted #28 drive profile; no inertial, gain or torque increase.
    for name, drive in robot.actuators.items():
        drive.effort_limit_sim, drive.velocity_limit_sim = 30., 6.
        if any(part in name for part in ('hip', 'knee', 'ankle')):
            drive.effort_limit_sim = 120. if 'ankle' not in name else 60.
            if drive.stiffness:
                drive.stiffness, drive.damping = 1000., 50.
    robot.actuators['wheel_motor'] = WheelMotorCfg(joint_names_expr=['.*wheel_joint'], stiffness=0., damping=0.,
        actuator_effort_limit=30., joint_effort_limit=30., actuator_velocity_limit=20., joint_velocity_limit=20.)
    cfg.actions = embodiment.action_config
    names = cfg.actions.joints.joint_names
    cfg.actions.joints.scale = {name: (.02 if any(part in name for part in
        ('thumb', 'index', 'middle', 'ring', 'pinky')) else .15) for name in names}
    cfg.actions.joints.clip = feasible_leader_limits(embodiment.source, names)
    # Passive mimic followers have no action channel. Physical limits still apply.
    cfg.actions.wheels = JointEffortActionCfg(asset_name='robot',
        joint_names=['left_wheel_joint', 'right_wheel_joint'], preserve_order=True, scale=30.)
    if wheel_control == 'velocity-v1':
        from .actuator import WheelVelocityMotorCfg
        from .velocity_action import WheelSpeedActionCfg
        robot.actuators['wheel_motor'] = WheelVelocityMotorCfg(joint_names_expr=['.*wheel_joint'],
            stiffness=0., damping=0., actuator_effort_limit=30., joint_effort_limit=30.,
            actuator_velocity_limit=20., joint_velocity_limit=20.)
        cfg.actions.wheels = WheelSpeedActionCfg(asset_name='robot',
            joint_names=['left_wheel_joint', 'right_wheel_joint'], preserve_order=True)
    elif wheel_control != 'torque':
        raise ValueError('Unknown wheel control interface')
    vx, yaw = command_ranges(stage)
    cfg.commands.velocity.ranges.lin_vel_x = vx
    cfg.commands.velocity.ranges.ang_vel_z = yaw
    if native_video:
        import json
        from pathlib import Path
        from green_presentation.profile import apply_profile
        video_profile = json.loads(Path(os.environ['GREEN_VIDEO_PROFILE']).read_text())
        video_profile['camera'].update(eye=[3., -4., 2.], lookat=[0., 0., .8], window_width=640, window_height=480)
        apply_profile(cfg, video_profile, Path('video').resolve(), include_background=False, light_name='light')
        cfg.video_recorders[0].frame_stride = 2
        cfg.video_recorders[0].output_filename_prefix = 'green-wheels-DIAGNOSTIC' if episode_seconds != 5. else 'green-wheels-RL-PILOT'
    env = ManagerBasedRLEnv(cfg=cfg)
    env.green_embodiment = embodiment
    env.green_wheel_control = wheel_control
    env.green_profile = profile
    actual = env.scene['robot']
    if balance_objective not in ('legacy', 'lateral-v1'):
        raise ValueError('Unknown balance objective')
    env.green_balance_objective = balance_objective
    env.green_balance_leg_ids = [actual.joint_names.index(name) for name in names
                                if any(part in name for part in ('hip_', 'knee_', 'ankle_'))]
    assert (actual.num_bodies, actual.num_joints, actual.is_fixed_base) == (110, 55, False)
    assert env.action_manager.total_action_dim == 43
    env.green_reset_active = False
    if safe_terminal:
        from .failures import install
        install(env)
    for name in dir(actual):
        if name.startswith(('write_root_', 'write_joint_state', 'write_joint_position', 'write_joint_velocity')):
            original = getattr(actual, name)
            def guarded(*args, _method=original, **kwargs):
                if not env.green_reset_active:
                    raise RuntimeError('State write outside episode reset')
                return _method(*args, **kwargs)
            setattr(actual, name, guarded)
    return env
