"""Apply lights, floor appearance and camera without changing physical settings."""
import json
from pathlib import Path


def load_profile(value):
    data = json.loads(Path(value).read_text()) if isinstance(value, (str, Path)) else value
    if set(data) != {'camera', 'lights', 'floor', 'name', 'background'}:
        raise ValueError('Only camera, lights, floor appearance, background and profile name are accepted')
    return data


def frame_physics_time(index, *, step_dt, stride):
    """Recorder captures after every Nth control; index is zero based."""
    if index < 0 or step_dt <= 0 or stride < 1:
        raise ValueError('Invalid native frame timing')
    return (index + 1) * stride * step_dt


def apply_profile(cfg, profile, output_dir, *, floor_name='ground', light_name='sky_light',
                  robot_name='robot', include_background=True):
    """Call after task configuration, before launch_simulation; preserves task physics."""
    from isaaclab.assets import AssetBaseCfg
    import isaaclab.sim as sim
    from isaaclab_visualizers.kit import KitVisualizerCfg
    from isaaclab.envs.utils.video_recorder_cfg import VideoRecorderCfg
    profile = load_profile(profile)
    # Existing floor geometry, collider and physics material remain untouched.
    floor = dict(profile['floor'])
    floor['diffuse_color'] = tuple(floor['diffuse_color'])
    getattr(cfg.scene, floor_name).spawn.visual_material = sim.PreviewSurfaceCfg(**floor)
    for index, light in enumerate(profile['lights']):
        kind = light['kind']
        if kind not in ('DomeLightCfg', 'DistantLightCfg'):
            raise ValueError('Only native dome/distant lights are supported')
        settings = dict(light['settings'])
        settings['color'] = tuple(settings['color'])
        asset = AssetBaseCfg(prim_path=f'/World/PresentationLight{index}',
            spawn=getattr(sim, kind)(**settings),
            init_state=AssetBaseCfg.InitialStateCfg(rot=tuple(light.get('rotation_xyzw', [0, 0, 0, 1]))))
        if index == 0:
            setattr(cfg.scene, light_name, asset)
        else:
            setattr(cfg.scene, f'presentation_light_{index}', asset)
    # Real SimReady benches are set dressing outside the walking corridor, never supports.
    import os
    from .background import spawn_visual_background
    cache = Path(os.environ.get('GREEN_SIMREADY_CACHE', '/home/mmv/isaac_lab_arena/asset-cache/simready-7879e0e'))
    for index, background in enumerate(profile['background'] if include_background else []):
        path = cache / background['usd']
        if not path.is_file():
            raise FileNotFoundError(path)
        asset = AssetBaseCfg(prim_path=f'{{ENV_REGEX_NS}}/PresentationBackground{index}',
            spawn=sim.UsdFileCfg(usd_path=str(path), func=spawn_visual_background,
                                 make_uninstanceable=True, variants={
                'PhysX': 'Disabled', 'Newton': 'Disabled', 'MuJoCo': 'Disabled'}),
            init_state=AssetBaseCfg.InitialStateCfg(pos=tuple(background['position']),
                                                   rot=(0., 0., 0.7071067811865475, 0.7071067811865476)))
        setattr(cfg.scene, f'presentation_background_{index}', asset)
    cfg.sim.visualizer_cfgs = [KitVisualizerCfg(headless=True, origin_type='asset',
        origin_env_index=0, origin_track_path=robot_name, **profile['camera'])]
    cfg.video_recorders = [VideoRecorderCfg(source='visualizer:kit', output_dir=str(output_dir),
        video_length=5000, frame_stride=2, output_filename_prefix='green-native-hero')]


def changed_paths(before, after, prefix=''):
    """Report changed configuration fields, treating sequences as a single setting."""
    if isinstance(before, dict) and isinstance(after, dict):
        result = []
        for key in sorted(before.keys() | after.keys()):
            path = f'{prefix}.{key}' if prefix else key
            if key not in before or key not in after:
                result.append(path)
            else:
                result.extend(changed_paths(before[key], after[key], path))
        return result
    return [] if before == after else [prefix]
