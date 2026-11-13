"""Scene-only composition of the six pinned SimReady assets; call after SimulationApp startup."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def make_scene(cache):
    import isaaclab.sim as sim
    from isaaclab_physx.sim.schemas import PhysxArticulationCfg, PhysxRigidBodyCfg
    from isaaclab_arena.assets.object import Object
    from isaaclab_arena.assets.object_type import ObjectType
    from isaaclab_arena.scene.scene import Scene
    from isaaclab_arena.utils.pose import Pose

    cache = Path(cache).resolve()
    audit = json.loads((ROOT / 'configs/factory_asset_sources.generated.json').read_text())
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
        addons = {'variants': {'PhysX': 'Enabled'}, 'make_uninstanceable': True,
                  'rigid_props': {'/.*': [PhysxRigidBodyCfg(enable_ccd=True)]}}
        if assembly:
            addons.update(articulation_props={'': [PhysxArticulationCfg(enabled_self_collisions=False)]},
                          fix_root_link=(name == 'workbench'))
        item = Object(name=name, usd_path=str(prepared),
                      object_type=ObjectType.ARTICULATION if assembly else ObjectType.RIGID,
                      spawn_cfg_addon=addons)
        low, high = item.get_bounding_box().get_axis_aligned_bounds()
        low, high = low[0].tolist(), high[0].tolist()
        if name == 'workbench':
            pose = Pose(position_xyz=(10.8, 0, -low[2]), rotation_xyzw=(0, 0, 1, 0))
        elif name == 'crate':
            # Rotate the 60 x 40 cm crate to fit the 53 cm deep ready-made workbench.
            pose = Pose(position_xyz=(10.76, .40, .673313 - low[2]),
                        rotation_xyzw=(0, 0, 2 ** -.5, 2 ** -.5))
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
    return ArenaEnvBuilderCfg(num_envs=100, env_spacing=20, solve_relations=False)
