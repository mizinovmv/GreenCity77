"""Bounded native clone comparison; never scene acceptance or a policy rollout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys


def main():
    from isaaclab.app import AppLauncher
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-head', required=True)
    parser.add_argument('--num-envs', type=int, choices=(1, 2, 100), required=True)
    parser.add_argument('--only-wrench', action='store_true')
    AppLauncher.add_app_launcher_args(parser)
    args = parser.parse_args()
    args.multi_gpu = False
    Path(args.output + '.native.pid').write_text(str(os.getpid()))
    app = AppLauncher(args).app
    try:
        import torch
        import warp as wp
        import isaaclab.sim as sim
        from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
        from isaaclab.sensors import ContactSensorCfg
        from pxr import PhysxSchema, UsdPhysics
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from scenes.green_factory import make_scene, simulation_configuration
        project = Path(__file__).resolve().parents[1]
        config = json.loads((project / 'configs/green_factory_collect.json').read_text())
        audit = json.loads((project / 'configs/factory_asset_sources.generated.json').read_text())
        description = make_scene(args.cache)
        tools = ['adjustable_wrench'] if args.only_wrench else config['task']['objects']
        # Initial construction only: env0 matches the accepted 100-env grid's origin.
        shift = {1: (112.5, -112.5, 0), 2: (100, -112.5, 0), 100: (0, 0, 0)}[args.num_envs]
        cfg = InteractiveSceneCfg(num_envs=args.num_envs, env_spacing=25., replicate_physics=False)
        for name, item in description.assets.items():
            if name in config['task']['objects'] and name not in tools:
                continue
            if item.initial_pose is not None:
                item.set_initial_pose(item.initial_pose.translate(shift))
            setattr(cfg, name, item.object_cfg)
        target_body = next(iter(audit['assets']['workbench']['inspection']['rigid_bodies'])).removeprefix('/RootNode')
        sensors = {}
        for name in tools:
            sensors[name] = []
            for index, raw in enumerate(audit['assets'][name]['inspection']['rigid_bodies']):
                key = f'contact_{name}_{index}'
                sensors[name].append(key)
                setattr(cfg, key, ContactSensorCfg(
                    prim_path='{ENV_REGEX_NS}/' + name + raw.removeprefix('/RootNode'),
                    filter_prim_paths_expr=['{ENV_REGEX_NS}/workbench' + target_body],
                    update_period=0., track_contact_points=True, max_contact_data_count_per_prim=512))
        simulation = sim.SimulationContext(simulation_configuration(args.device))
        scene = InteractiveScene(cfg)
        stage = sim.get_current_stage()
        for prim in stage.Traverse():
            if prim.HasAPI(UsdPhysics.RigidBodyAPI) and any('/' + name + '/' in str(prim.GetPath()) for name in tools):
                PhysxSchema.PhysxContactReportAPI.Apply(prim).CreateThresholdAttr(0.)
        simulation.reset()
        dt = config['runtime']['physics_dt_s']
        scene.update(dt)
        initial_state = scene.get_state(is_relative=True)
        origin = scene.env_origins[0] + torch.tensor(shift, device=args.device)
        assert torch.equal(origin, torch.tensor([112.5, -112.5, 0.], device=args.device)), origin
        initial = {name: scene[name].data.body_pose_w.torch.clone() for name in tools}
        native = {}
        for name in tools:
            asset = scene[name]
            native[name] = {'body_names': asset.body_names,
                            'mass': asset.data.body_mass.torch.tolist(),
                            'inertia': asset.data.body_inertia.torch.tolist()}
            if hasattr(asset, 'joint_names'):
                native[name]['joint_names'] = asset.joint_names
                native[name]['joint_properties'] = {getter: getattr(asset.root_view, getter)().numpy().tolist() for getter in (
                    'get_dof_friction_properties', 'get_dof_limits', 'get_dof_stiffnesses', 'get_dof_dampings')}
        steps = round(4 / dt)
        start = steps - round(1 / dt)
        peaks = {name: torch.zeros((args.num_envs, len(scene[name].body_names), 2), device=args.device) for name in tools}
        pose_delta = {name: torch.zeros_like(peaks[name]) for name in tools}
        raw_difference = {name: 0. for name in tools if hasattr(scene[name], 'joint_names')}
        traces = []
        previous = {}
        for step in range(steps):
            simulation.step(render=False)
            scene.update(dt)
            for name in tools:
                asset = scene[name]
                for key in sensors[name]:
                    _ = scene[key].data.normal_force_matrix_w.torch
                velocity = asset.data.body_com_vel_w.torch.reshape(args.num_envs, -1, 6)
                pose = asset.data.body_com_pose_w.torch.reshape(args.num_envs, -1, 7).clone()
                assert torch.isfinite(velocity).all() and torch.isfinite(pose).all()
                if name in raw_difference:
                    direct = wp.to_torch(asset.root_view.get_link_velocities()).reshape_as(velocity)
                    raw_difference[name] = max(raw_difference[name], float((velocity - direct).abs().max()))
                if step >= start:
                    peaks[name] = torch.maximum(peaks[name], torch.stack((velocity[..., :3].norm(dim=-1), velocity[..., 3:].norm(dim=-1)), -1))
                    if name in previous:
                        old = previous[name]
                        # Quaternion chord: stable at small angles and invariant to q/-q.
                        chord = torch.minimum((pose[..., 3:] - old[..., 3:]).norm(dim=-1), (pose[..., 3:] + old[..., 3:]).norm(dim=-1))
                        angular = 4 * torch.asin((chord / 2).clamp(0, 1)) / dt
                        rates = torch.stack(((pose[..., :3] - old[..., :3]).norm(dim=-1) / dt, angular), -1)
                        pose_delta[name] = torch.maximum(pose_delta[name], rates)
                previous[name] = pose
            if (step + 1) % round(.5 / dt) == 0:
                traces.append({'step': step + 1, 'objects': {name: {
                    'env0_com_pose': previous[name][0].tolist(),
                    'env0_com_velocity': scene[name].data.body_com_vel_w.torch[0].tolist(),
                    'env0_joint_velocity': scene[name].data.joint_vel.torch[0].tolist() if name in raw_difference else None,
                    'env0_target_forces': [scene[key].data.normal_force_matrix_w.torch[0].tolist() for key in sensors[name]]}
                    for name in tools}})
                print('CLONE_DIAGNOSTIC_STEP', step + 1, flush=True)
        before = scene.get_state(is_relative=True)
        selected = {group: {name: {field: value[:1].clone() for field, value in fields.items()}
                           for name, fields in members.items()} for group, members in initial_state.items()}
        scene.reset_to(selected, env_ids=torch.tensor([0], device=args.device), is_relative=True)
        after = scene.get_state(is_relative=True)
        survivor_equal = {group: {name: {field: bool(torch.equal(value[1:], after[group][name][field][1:]))
                           for field, value in fields.items()} for name, fields in members.items()}
                           for group, members in before.items()}
        paths = ['scenes/green_factory.py', 'configs/green_factory_collect.json',
                 'configs/factory_asset_sources.generated.json', 'scripts/diagnose_factory_clones.py']
        result = {'kind': 'Four-second native clone counterexample; not scene acceptance',
                  'acceptance_pass': False, 'source_head': args.source_head,
                  'source_sha256': {path: hashlib.sha256((project / path).read_bytes()).hexdigest() for path in paths},
                  'num_envs': args.num_envs, 'only_wrench': args.only_wrench, 'dt': dt, 'steps': steps,
                  'env_origins': scene.env_origins.tolist(), 'initial_translation_m': shift,
                  'initial_poses': {name: value.tolist() for name, value in initial.items()},
                  'native_properties': native, 'native_vs_cached_velocity_max_error': raw_difference,
                  'last_second_link_speed_peaks': {name: value.tolist() for name, value in peaks.items()},
                  'last_second_pose_rate_peaks': {name: value.tolist() for name, value in pose_delta.items()},
                  'scene_attributes': {str(p.GetPath()): {a.GetName(): str(a.Get()) for a in p.GetAuthoredAttributes()}
                                       for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)},
                  'selected_reset_survivors_equal': survivor_equal, 'traces': traces}
        Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    finally:
        app.close(exit_code=0 if sys.exc_info()[0] is None else 1)


if __name__ == '__main__':
    main()
