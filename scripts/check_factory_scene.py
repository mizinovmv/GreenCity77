"""Structural diagnostic: final-frame every-link velocity only; full dwell/contact/retention require separate physics harness; no robot policy claim."""
import argparse
import sys
from pathlib import Path
from isaaclab.app import AppLauncher

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cache', required=True)
AppLauncher.add_app_launcher_args(parser)
args = parser.parse_args()
app = AppLauncher(args, multi_gpu=False).app
try:
    import torch
    import isaaclab.sim as sim
    from isaaclab_physx.physics import PhysxCfg
    from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scenes.green_factory import make_scene, builder_configuration, simulation_configuration
    description = make_scene(args.cache)
    simulation = sim.SimulationContext(simulation_configuration(args.device))
    cfg = InteractiveSceneCfg(num_envs=100, env_spacing=builder_configuration().env_spacing, replicate_physics=False)
    for name, asset in description.assets.items():
        setattr(cfg, name, asset.object_cfg)
    scene = InteractiveScene(cfg)
    simulation.reset()
    dt = simulation.cfg.dt
    scene.update(dt)
    initial = scene.get_state(is_relative=True)
    import json
    horizon = json.loads((Path(__file__).resolve().parents[1] / 'configs/green_factory_collect.json').read_text())['runtime'].get('scene_settle_duration_s', 12.)
    for _ in range(round(horizon / dt)):
        scene.write_data_to_sim()
        simulation.step()
        scene.update(dt)
    settled = scene.get_state(is_relative=True)
    for kind in ['rigid_object', 'articulation']:
        for name, state in settled[kind].items():
            assert torch.isfinite(state['root_pose']).all(), name
            assert (state['root_pose'][:, 2] > (-.02 if name in ['workbench', 'crate'] else .60)).all(), (name, 'lost support')
            assert (scene[name].data.body_vel_w.torch[..., :3].norm(dim=-1) < .01).all() and (scene[name].data.body_vel_w.torch[..., 3:].norm(dim=-1) < .05).all(), (name, 'not settled')
    # Reset only env0 using the native state API; every other environment must be unchanged.
    selected = {k: {n: {field: tensor[:1].clone() for field, tensor in state.items()}
                    for n, state in group.items()} for k, group in initial.items()}
    scene.reset_to(selected, env_ids=torch.tensor([0], device=args.device), is_relative=True)
    reset = scene.get_state(is_relative=True)
    for kind, group in settled.items():
        for name, state in group.items():
            for field, tensor in state.items():
                assert torch.equal(reset[kind][name][field][1:], tensor[1:]), (name, field, 'reset leaked')
                assert torch.allclose(reset[kind][name][field][:1], initial[kind][name][field][:1]), (name, field, 'not restored')
    print('BUILD_RESET_SUPPORT_ISOLATION_PASS num_envs=100; crate retention/contact still requires separate validation')
finally:
    app.close(exit_code=0 if sys.exc_info()[0] is None else 1)
