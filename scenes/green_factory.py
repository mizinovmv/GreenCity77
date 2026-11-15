"""Scene-only composition of the six pinned SimReady assets; call after SimulationApp startup."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def make_scene(cache, contact_model=None):
    import isaaclab.sim as sim
    from isaaclab.actuators import ImplicitActuatorCfg
    from isaaclab_physx.sim.schemas import PhysxArticulationCfg, PhysxCollisionCfg, PhysxRigidBodyCfg
    from isaaclab_arena.assets.object import Object
    from isaaclab_arena.assets.object_type import ObjectType
    from isaaclab_arena.scene.scene import Scene
    from isaaclab_arena.utils.pose import Pose

    cache = Path(cache).resolve()
    audit = json.loads((ROOT / 'configs/factory_asset_sources.generated.json').read_text())
    model = audit['contact_profile']
    runtime = json.loads((ROOT / 'configs/green_factory_collect.json').read_text())['runtime']
    contact_model = contact_model or runtime.get('support_contact_model', 'baseline')
    if contact_model not in ('baseline', 'support-min-candidate'):
        raise ValueError(f'Unknown support contact model: {contact_model}')
    sleep_energy = runtime.get('automatic_sleep_threshold_m2_s2')
    if hashlib.sha256((cache / 'arena/contact_profile.usda').read_bytes()).hexdigest() != model['usd_sha256']:
        raise ValueError('Contact profile hash mismatch')
    assets = [Object(name='floor', object_type=ObjectType.BASE,
                     spawner_cfg=sim.CuboidCfg(size=(16, 4, .1), collision_props=sim.CollisionPropertiesCfg()),
                     initial_pose=Pose(position_xyz=(6, 0, -.05))),
              Object(name='light', object_type=ObjectType.BASE,
                     spawner_cfg=sim.DomeLightCfg(intensity=2500))]
    for name, record in audit['assets'].items():
        prepared = cache / 'arena' / (name + '.usda')
        if hashlib.sha256(prepared.read_bytes()).hexdigest() != record['prepared_sha256']:
            raise ValueError(f'{name}: prepared reference layer hash mismatch')
        assembly = len(record['inspection']['rigid_bodies']) > 1
        addons = {'activate_contact_sensors': False, 'variants': {'PhysX': 'Enabled'}, 'make_uninstanceable': True, 'collision_props': [PhysxCollisionCfg(contact_offset=.002, rest_offset=.001)], 'rigid_props': [PhysxRigidBodyCfg(sleep_threshold=sleep_energy, solver_position_iteration_count=runtime['solver_position_iterations'], solver_velocity_iteration_count=runtime['solver_velocity_iterations'])]}
        if assembly:
            addons.update(articulation_props={('/Geometry/table_01_obj_00' if name == 'workbench' else ''): [PhysxArticulationCfg(sleep_threshold=sleep_energy, enabled_self_collisions=False, solver_position_iteration_count=runtime['solver_position_iterations'], solver_velocity_iteration_count=runtime['solver_velocity_iterations'])]},
                          fix_root_link=(name == 'workbench'))
        if contact_model == 'support-min-candidate' and name in ('workbench', 'crate'):
            from scenes.support_contact_model import spawn_min_support
            addons['func'] = spawn_min_support
        item = Object(name=name, usd_path=str(prepared),
                      object_type=ObjectType.ARTICULATION if assembly else ObjectType.RIGID,
                      spawn_cfg_addon=addons)
        if assembly:
            item.object_cfg.init_state.joint_pos = {n: j['position_si'] for n, j in record['inspection']['initial_joints'].items()}
        if name == 'adjustable_wrench':
            item.object_cfg.actuators = {'bearing': ImplicitActuatorCfg(joint_names_expr=['joint_knurl_01_joint_00'], stiffness=0, damping=0, friction=model['knurl']['static_friction_Nm'], dynamic_friction=model['knurl']['dynamic_friction_Nm'], viscous_friction=model['knurl']['viscous_friction_Nm_s_rad'])}
        low, high = item.get_bounding_box().get_axis_aligned_bounds()
        low, high = low[0].tolist(), high[0].tolist()
        if name == 'workbench':
            pose = Pose(position_xyz=(10.8, 0, -low[2]), rotation_xyzw=(0, 0, 1, 0))
        elif name == 'crate':
            # The unscaled ready box stands beside the bench, outside its footprint.
            pose = Pose(position_xyz=(10.76, 1.15, .005 - low[2]))
        else:
            y = {'rubber_mallet': -.65, 'combination_pliers': -.40,
                 'phillips_screwdriver': -.17, 'adjustable_wrench': .02}[name]
            pose = Pose(position_xyz=(10.76 - (low[0] + high[0]) / 2,
                                      y - (low[1] + high[1]) / 2, .673313 - low[2]))
        item.set_initial_pose(pose)
        assets.append(item)
    return Scene(assets)


def builder_configuration():
    from isaaclab_arena.environments.arena_env_builder_cfg import ArenaEnvBuilderCfg
    return ArenaEnvBuilderCfg(num_envs=100, env_spacing=json.loads((ROOT / 'configs/green_factory_collect.json').read_text())['runtime']['env_spacing_m'], solve_relations=False)


def simulation_configuration(device):
    """Create the selected scene's simulation settings after Kit startup."""
    import isaaclab.sim as sim
    from isaaclab_physx.physics import PhysxCfg
    runtime = json.loads((ROOT / 'configs/green_factory_collect.json').read_text())['runtime']
    return sim.SimulationCfg(dt=runtime['physics_dt_s'], device=device, physics=PhysxCfg(
        min_velocity_iteration_count=runtime.get('solver_min_velocity_iterations', 0),
        friction_correlation_distance=runtime['friction_correlation_distance_m'],
        gpu_collision_stack_size=runtime['gpu_collision_stack_size_bytes']))
