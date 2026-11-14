"""Scoped negative diagnostic, no walking/collection policy or success certificate."""
import argparse
import json
import sys
from pathlib import Path
from isaaclab.app import AppLauncher
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cache', required=True)
parser.add_argument('--output', required=True)
AppLauncher.add_app_launcher_args(parser)
args = parser.parse_args()
from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
with SimulationAppContext(args):
    import torch
    from isaaclab.sim.utils import get_current_stage
    from isaaclab_arena.environments.isaaclab_arena_environment import IsaacLabArenaEnvironment
    from isaaclab_arena.environments.arena_env_builder import ArenaEnvBuilder
    from isaaclab_arena.environments.arena_env_builder_cfg import ArenaEnvBuilderCfg
    from green_arena.embodiment import GreenChallengeEmbodiment
    from scenes.green_factory import make_scene
    from green_task.observations import LiveGeometry, TOOL_PACKAGES
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests'))
    from green_task_runtime_cases import replay_cases, live_negative
    replay_cases()
    def configure(cfg):
        cfg.sim.dt, cfg.decimation = .001, 33
        cfg.sim.render_interval = cfg.decimation
        return cfg
    arena = IsaacLabArenaEnvironment('green_collection_negative', make_scene(args.cache),
        embodiment=GreenChallengeEmbodiment(), env_cfg_callback=configure)
    env = ArenaEnvBuilder(arena, ArenaEnvBuilderCfg(num_envs=2, env_spacing=20.,
        solve_relations=False, device=args.device)).make_registered().unwrapped
    env.reset()
    # Native body prim paths are matched by name below, never by assumed order.
    stage = get_current_stage()
    roots = {name: '/World/envs/env_0/' + name for name in TOOL_PACKAGES}
    geometry = LiveGeometry(env, stage, roots)
    rows = live_negative(env, geometry)
    Path(args.output).write_text(json.dumps(dict(kind='negative_only', step_dt=env.step_dt,
        num_envs=env.num_envs, rows=rows, remaining=['verified write/native grasp guard',
        'fallen/forbidden real negatives', 'Scene3 settling', 'physical pickup/release', '100-env AC']), indent=2))
    env.close()
