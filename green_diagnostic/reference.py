"""Explicit GR1 reference load/reset smoke, never a Green control claim."""
import json
import os
from pathlib import Path


def main():
    from isaaclab_arena.cli.isaaclab_arena_cli import get_isaaclab_arena_cli_parser
    from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
    from isaaclab_arena_environments.cli import get_arena_builder_from_cli, get_isaaclab_arena_environments_cli_parser
    parser = get_isaaclab_arena_environments_cli_parser(get_isaaclab_arena_cli_parser())
    args = parser.parse_args()
    Path('native.pid').write_text(str(os.getpid()))
    with SimulationAppContext(args):
        import torch
        from .run import save
        from isaaclab.sensors import ContactSensorCfg
        builder = get_arena_builder_from_cli(args)
        cfg, kwargs = builder.build_env_cfg()
        cfg.scene.dex_cube.spawn.activate_contact_sensors = True
        cfg.scene.reference_object_contacts = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/dex_cube', history_length=1)
        cfg.scene.reference_contacts = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/.*', history_length=1)
        wrapped = builder.make_registered(env_cfg=cfg, env_kwargs=kwargs)
        env = wrapped.unwrapped
        sensor = env.scene.sensors['reference_contacts']
        contact_samples, object_contact_samples = [], []
        result = {'scope': 'GR1 reference zero-action load smoke only', 'green_success': False}
        try:
            wrapped.reset(seed=17)
            result['build'] = True
            result['placement_diagnostics'] = str(builder.placement_diagnostics)
            action = torch.zeros((env.num_envs, env.action_manager.total_action_dim), device=env.device)
            with Path('reference-trace.jsonl').open('w') as trace:
                for step in range(20):
                    wrapped.step(action)
                    contact_samples.append(sensor.data.net_normal_forces_w.torch.norm(dim=-1).cpu().tolist())
                    object_contact_samples.append(env.scene.sensors['reference_object_contacts'].data.net_normal_forces_w.torch.norm(dim=-1).cpu().tolist())
                    trace.write(json.dumps({'control': step + 1,
                        'rigid_poses': {n: a.data.root_pose_w.torch.cpu().tolist() for n, a in env.scene.rigid_objects.items()},
                        'robot_pose': env.scene['robot'].data.root_pose_w.torch.cpu().tolist(),
                        'net_normal_N': sensor.data.net_normal_forces_w.torch.norm(dim=-1).cpu().tolist()}) + '\n')
            env.reset(env_ids=torch.tensor([0], device=env.device), seed=43)
            result['selected_reset'] = True
            result['net_normal_contact_samples_N'] = contact_samples
            result['object_net_normal_contact_samples_N'] = object_contact_samples
            from isaaclab.sim.utils import get_current_stage
            import hashlib
            files = [Path(layer.realPath) for layer in get_current_stage().GetUsedLayers() if layer.realPath]
            result['asset_sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}
            if any(str(p).startswith(('http:', 'https:', 'omniverse:')) for p in files):
                raise RuntimeError('Reference assets must be cached for hash verification')
        finally:
            save('reference-result.json', result)
            wrapped.close()


if __name__ == '__main__':
    main()
