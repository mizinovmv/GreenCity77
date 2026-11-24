"""Native full Green WBC diagnostic; inherited current Lab scene/reset/contact support."""
import os
from isaaclab.utils import configclass
from isaaclab.envs.mdp.actions import JointPositionActionCfg
from .standing_task import GreenWalkCfg as StandingCfg
from .forward_task import sample_forward
from .handoff import load_handoff
from .old_wbc import GreenWBC, load_frozen, NATIVE_JOINT_MAP
from .wbc_dynamics import GreenFrictionPDCfg, parameters


def observe(env):
    import torch
    return torch.zeros_like(sample_forward(env))


@configclass
class GreenWBCCfg(StandingCfg):
    def __post_init__(self):
        super().__post_init__()
        self.sim.use_newton_actuators = False
        self.decimation = 20
        self.sim.render_interval = 20
        self.scene.contact_forces.history_length = 20
        self.terminations.fall.func = observe


def make_env(cfg, *, shared_world=False, controller_config=None):
    from isaaclab.envs import ManagerBasedRLEnv
    load_handoff()
    from green_arena.embodiment import GreenChallengeEmbodiment
    if shared_world and cfg.scene.filter_collisions:
        raise ValueError('Shared-world Green robots require inter-robot collisions')
    if not shared_world and cfg.scene.num_envs not in (1, 2, 100, 512, 1024, 2048):
        raise ValueError('WBC supports 1, 2, 100, 512, 1024 or 2048 environments')
    if controller_config is None:
        controller_config, _, _ = load_frozen(os.environ['GREEN_WBC_FREEZE'])
    controller = GreenWBC(controller_config, None, cfg.scene.num_envs)
    embodiment = GreenChallengeEmbodiment()
    robot = cfg.scene.robot = embodiment.scene_config.robot
    robot.init_state.pos = (0., 0., .905)
    if hasattr(cfg, 'green_solver_iterations'):
        props = robot.spawn.articulation_props
        props.solver_position_iteration_count, props.solver_velocity_iteration_count = cfg.green_solver_iterations
    leaders = embodiment.action_config.joints.joint_names
    source = embodiment.source
    profiles = {name: parameters(next((p for p, n in NATIVE_JOINT_MAP.items() if n == name), name), controller_config)
                for name in leaders}
    fields = next(iter(profiles.values())).keys()
    leader_drive = GreenFrictionPDCfg(joint_names_expr=leaders,
        **{field: {name: row[field] for name, row in profiles.items()} for field in fields})
    followers = {name: drive for name, drive in robot.actuators.items() if name not in leaders}
    for drive in followers.values():
        drive.armature = .005
    # One batched explicit drive avoids41 Python/GPU dispatches on each1ms substep.
    robot.actuators = {'green_wbc': leader_drive, **followers}
    robot.init_state.joint_pos.update(dict(zip([NATIVE_JOINT_MAP.get(n, n) for n in controller.joint_names], controller.reference()[0].tolist())))
    cfg.actions = embodiment.action_config
    limits = {j.get('name'): (float(j.find('limit').get('lower')), float(j.find('limit').get('upper')))
              for j in source.findall('joint') if j.get('name') in leaders}
    cfg.actions.joints = JointPositionActionCfg(asset_name='robot', joint_names=leaders,
        preserve_order=True, scale=1., offset=0., use_default_offset=False, clip=limits)
    env = ManagerBasedRLEnv(cfg=cfg)
    native = env.scene['robot']
    assert (native.num_bodies, native.num_joints, env.action_manager.total_action_dim) == (106, 53, 41)
    assert not native.is_fixed_base and env.step_dt == controller.period == .02 and cfg.sim.dt in (.001, .002, .005)
    return env
