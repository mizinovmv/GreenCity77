"""OWN standing-survival curriculum pilot; not walking acceptance."""
from .handoff import load_handoff
from .forward_evidence import fallen_from_pose
from isaaclab.managers import RewardTermCfg
from isaaclab.envs.mdp.rewards import is_alive, is_terminated


def register():
    import gymnasium as gym
    gym.register(id='Green-Stand-Pilot-v0', entry_point='green_locomotion.standing_task:make_env',
                 disable_env_checker=True, kwargs={
                     'env_cfg_entry_point': 'green_locomotion.standing_task:GreenWalkCfg',
                     'rsl_rl_cfg_entry_point': 'green_locomotion.standing_task:GreenPPOCfg'})


# Loaded by the native task resolver, not by package import.
from isaaclab.utils import configclass
from isaaclab.managers import EventTermCfg, TerminationTermCfg, SceneEntityCfg
from isaaclab.assets import AssetBaseCfg
from isaaclab.sensors import ContactSensorCfg
import isaaclab.sim as sim
from isaaclab_physx.physics import PhysxCfg
from isaaclab_tasks.core.velocity.velocity_env_cfg import LocomotionVelocityRoughEnvCfg
from isaaclab_tasks.core.velocity import mdp
from isaaclab_rl.rsl_rl import RslRlMLPModelCfg, RslRlOnPolicyRunnerCfg, RslRlPpoAlgorithmCfg


def sample_fall(env):
    """Capture terminal physics before Lab automatically resets selected environments."""
    import torch
    robot = env.scene['robot']
    pos = robot.data.root_pos_w.torch
    fallen = fallen_from_pose(pos[:, 2], robot.data.projected_gravity_b.torch[:, 2])
    sensor = env.scene.sensors['contact_forces']
    feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
    force = sensor.data.net_normal_forces_w_history.torch[:, :, feet].norm(dim=-1).amax(dim=1)
    env.green_sample = (pos.clone(), force > 5., fallen.clone())
    return fallen


def reset_green(env, env_ids):
    import torch
    from isaaclab.utils.math import quat_from_euler_xyz
    mdp.reset_scene_to_default(env, env_ids, reset_joint_targets=True)
    robot = env.scene['robot']
    pose = robot.data.default_root_pose.torch[env_ids].clone()
    pose[:, :3] += env.scene.env_origins[env_ids]
    angles = (torch.rand((pose.shape[0], 3), device=env.device) - .5) * .02
    pose[:, 3:] = quat_from_euler_xyz(*angles.unbind(dim=1))
    robot.write_root_pose_to_sim_index(root_pose=pose, env_ids=env_ids)


@configclass
class GreenEvents:
    reset = EventTermCfg(func=reset_green, mode='reset')


@configclass
class GreenTerminations:
    timeout = TerminationTermCfg(func=mdp.time_out, time_out=True)
    fall = TerminationTermCfg(func=sample_fall)


@configclass
class GreenWalkCfg(LocomotionVelocityRoughEnvCfg):
    events = GreenEvents()
    terminations = GreenTerminations()

    def __post_init__(self):
        super().__post_init__()
        handoff = load_handoff()
        self.scene.robot = None
        self.scene.num_envs, self.scene.env_spacing = 100, 25.
        self.scene.replicate_physics = False
        self.scene.clone_in_fabric = False
        self.scene.height_scanner = None
        self.scene.sky_light = AssetBaseCfg(prim_path='/World/Light', spawn=sim.DomeLightCfg(intensity=700.))
        self.scene.terrain = None
        self.scene.ground = AssetBaseCfg(prim_path='/World/ground', collision_group=-1,
            spawn=sim.CuboidCfg(size=(1000., 1000., .1), collision_props=sim.CollisionPropertiesCfg()),
            init_state=AssetBaseCfg.InitialStateCfg(pos=(0., 0., -.05)))
        self.scene.contact_forces = ContactSensorCfg(
            prim_path='{ENV_REGEX_NS}/Robot/[^/]*', history_length=3, track_air_time=True,
            update_period=handoff['dt'])
        self.sim.physics = PhysxCfg()
        self.sim.dt = handoff['dt']
        self.decimation = 33
        self.sim.render_interval = self.decimation
        self.episode_length_s = 12.
        self.curriculum.terrain_levels = None
        self.observations.policy.height_scan = None
        self.commands.base_velocity.debug_vis = False
        self.commands.base_velocity.heading_command = False
        self.commands.base_velocity.rel_standing_envs = 0.
        self.commands.base_velocity.ranges.lin_vel_x = (0., 0.)
        self.commands.base_velocity.ranges.lin_vel_y = (0., 0.)
        self.commands.base_velocity.ranges.ang_vel_z = (0., 0.)
        self.rewards.feet_air_time.func = mdp.feet_air_time_positive_biped
        self.rewards.feet_air_time.params['sensor_cfg'] = SceneEntityCfg(
            'contact_forces', body_names=['left_ankle_roll_link', 'right_ankle_roll_link'])
        self.rewards.feet_air_time.params['threshold'] = .4
        self.rewards.feet_air_time.weight = .5
        self.rewards.undesired_contacts = None
        self.rewards.flat_orientation_l2.weight = -2.
        self.rewards.dof_pos_limits.weight = -1.
        self.rewards.alive = RewardTermCfg(func=is_alive, weight=1.)
        self.rewards.terminated = RewardTermCfg(func=is_terminated, weight=-200.)
        self.observations.policy.enable_corruption = False

def make_env(cfg, **kwargs):
    from .resume_standing import validate_environment_count
    validate_environment_count(cfg.scene.num_envs)
    # Arena imports USD; construct the embodiment only after native Kit startup.
    from isaaclab.envs import ManagerBasedRLEnv
    handoff = load_handoff()
    from green_arena.embodiment import GreenChallengeEmbodiment
    embodiment = GreenChallengeEmbodiment()
    cfg.scene.robot = embodiment.scene_config.robot
    cfg.scene.robot.init_state.pos = (0., 0., .905)
    props = cfg.scene.robot.spawn.articulation_props
    props.solver_position_iteration_count = handoff['solver_position_iterations']
    props.solver_velocity_iteration_count = handoff['solver_velocity_iterations']
    for name, drive in cfg.scene.robot.actuators.items():
        # Conservative simulation assumptions; URDF's 1e7 caps are placeholders.
        if 'hip' in name or 'knee' in name:
            torque, speed, kp, kd = 120., 6., 1000., 60.
        elif 'ankle' in name:
            torque, speed, kp, kd = 60., 6., 1000., 50.
        elif 'waist' in name or 'torso' in name:
            torque, speed, kp, kd = 80., 4., 300., 20.
        elif 'shoulder' in name or 'elbow' in name:
            torque, speed, kp, kd = 35., 6., 20., 1.
        elif 'wrist' in name:
            torque, speed, kp, kd = 8., 6., 5., .3
        else:
            torque, speed, kp, kd = 3., 4., 20., 1.
        drive.effort_limit_sim = torque
        drive.velocity_limit_sim = speed
        if drive.stiffness != 0.:
            drive.stiffness, drive.damping = kp, kd
    cfg.actions = embodiment.action_config
    cfg.actions.joints.scale = {n: (.05 if any(group in n for group in ('hip', 'knee', 'ankle')) else 0.)
                               for n in cfg.actions.joints.joint_names}
    cfg.actions.joints.clip = {j.get('name'): (float(j.find('limit').get('lower')), float(j.find('limit').get('upper')))
                              for j in embodiment.source.findall('joint') if j.get('name') in cfg.actions.joints.joint_names}
    for joint in embodiment.source.findall('joint'):
        mimic = joint.find('mimic')
        if mimic is not None:
            cfg.scene.robot.actuators[joint.get('name')].velocity_limit_sim = (
                cfg.scene.robot.actuators[mimic.get('joint')].velocity_limit_sim * abs(float(mimic.get('multiplier', 1))))
    env = ManagerBasedRLEnv(cfg=cfg, **kwargs)
    robot = env.scene['robot']
    assert robot.num_bodies == 106 and robot.num_joints == 53 and not robot.is_fixed_base
    assert env.action_manager.total_action_dim == 41
    from .standing_audit import attach
    return attach(env, cfg)

@configclass
class GreenPPOCfg(RslRlOnPolicyRunnerCfg):
    num_steps_per_env = 32
    max_iterations = 5000
    save_interval = 5
    init_at_random_ep_len = False
    experiment_name = 'green_standing_pilot'
    clip_actions = 1.
    obs_groups = {'actor': ['policy'], 'critic': ['policy']}
    actor = RslRlMLPModelCfg(hidden_dims=[256, 128, 128], activation='elu', obs_normalization=True,
                           distribution_cfg=RslRlMLPModelCfg.GaussianDistributionCfg(init_std=.6))
    critic = RslRlMLPModelCfg(hidden_dims=[256, 128, 128], activation='elu', obs_normalization=True)
    algorithm = RslRlPpoAlgorithmCfg(value_loss_coef=1., use_clipped_value_loss=True, clip_param=.2,
        entropy_coef=.008, num_learning_epochs=5, num_mini_batches=4, learning_rate=.001,
        schedule='adaptive', gamma=.99, lam=.95, desired_kl=.01, max_grad_norm=1.)
