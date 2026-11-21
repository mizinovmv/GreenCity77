"""Named physics settings. Acceptance stays on the reference profile."""
import json
from pathlib import Path

PROFILE_PATH = Path(__file__).resolve().parents[1] / 'configs' / 'green_sim_profiles.json'
CONTROL_PERIOD_S = .02


def load_sim_profile(name, path=PROFILE_PATH):
    profiles = json.loads(Path(path).read_text())
    if name not in profiles:
        raise ValueError(f'Unknown simulation profile: {name}')
    profile = dict(profiles[name])
    ratio = CONTROL_PERIOD_S / profile['dt']
    if abs(ratio - round(ratio)) > 1e-9:
        raise ValueError('Physics step must divide the 20 ms control period')
    profile['decimation'] = round(ratio)
    return profile


def apply_sim_profile(cfg, name):
    profile = load_sim_profile(name)
    cfg.sim.dt = profile['dt']
    cfg.decimation = cfg.sim.render_interval = profile['decimation']
    cfg.scene.contact_forces.history_length = profile['decimation']
    cfg.scene.contact_forces.update_period = profile['dt']
    cfg.green_solver_iterations = (profile['solver_position_iterations'], profile['solver_velocity_iterations'])
    return profile


def delay_steps(delay_at_1ms, dt):
    """Keep the physical action delay when the physics step changes."""
    return max(0, round(delay_at_1ms * .001 / dt))
