"""Run the frozen native WBC probe with a configuration-only presentation adapter."""
import hashlib
import json
import os
from pathlib import Path

from .profile import apply_profile, changed_paths, frame_physics_time, load_profile


def main():
    import isaaclab.app as app
    from green_locomotion import probe_wbc
    profile_path = Path(os.environ['GREEN_PRESENTATION_PROFILE']).resolve()
    profile = load_profile(profile_path)
    original = app.launch_simulation

    def launch(cfg, args):
        before = json.loads(json.dumps(cfg.to_dict(), default=str))
        apply_profile(cfg, profile, Path('video').resolve())
        after = json.loads(json.dumps(cfg.to_dict(), default=str))
        paths = changed_paths(before, after)
        allowed = ('scene.sky_light', 'scene.presentation_light_',
                   'scene.presentation_background_', 'scene.ground.spawn.visual_material', 'sim.visualizer_cfgs', 'video_recorders')
        if any(not path.startswith(allowed) for path in paths):
            raise RuntimeError(f'Presentation changed nonvisual configuration: {paths}')
        Path('configuration-audit.json').write_text(json.dumps({
            'changed_paths': paths, 'before': before, 'after': after,
        }, indent=2) + '\n')
        Path('presentation.json').write_text(json.dumps({
            'profile': profile, 'profile_sha256': hashlib.sha256(profile_path.read_bytes()).hexdigest(),
            'step_dt': cfg.sim.dt * cfg.decimation, 'stride': 2,
            'first_frame_physics_s': frame_physics_time(0, step_dt=cfg.sim.dt * cfg.decimation, stride=2),
            'native_fps': round(1 / (cfg.sim.dt * cfg.decimation * 2)),
            'scope': 'Continuous short physical walk; no factory collection or 100 env claim',
        }, indent=2) + '\n')
        return original(cfg, args)

    app.launch_simulation = launch
    try:
        probe_wbc.main()
    finally:
        app.launch_simulation = original


if __name__ == '__main__':
    main()
