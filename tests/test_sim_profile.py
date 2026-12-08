from pathlib import Path
from types import SimpleNamespace
import json
import tempfile
import unittest

from green_locomotion.sim_profile import apply_sim_profile, delay_steps, load_sim_profile


class SimProfileTests(unittest.TestCase):
    def test_named_profiles_keep_the_20ms_control_period(self):
        self.assertEqual({name: load_sim_profile(name)['decimation'] for name in ('reference', 'balanced', 'fast')},
                         {'reference': 20, 'balanced': 10, 'fast': 4})

    def test_reference_matches_the_validated_physics(self):
        profile = load_sim_profile('reference')
        self.assertEqual((profile['dt'], profile['solver_position_iterations'], profile['solver_velocity_iterations']), (.001, 32, 4))

    def test_rejects_unknown_and_non_divisible_profiles(self):
        with self.assertRaises(ValueError):
            load_sim_profile('missing')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'p.json'
            path.write_text(json.dumps({'bad': {'dt': .003}}))
            with self.assertRaises(ValueError):
                load_sim_profile('bad', path)

    def test_apply_updates_physics_and_contact_history(self):
        cfg = SimpleNamespace(sim=SimpleNamespace(dt=.001, render_interval=20), decimation=20,
                              scene=SimpleNamespace(contact_forces=SimpleNamespace(history_length=20, update_period=.001)))
        apply_sim_profile(cfg, 'fast')
        self.assertEqual((cfg.sim.dt, cfg.decimation, cfg.sim.render_interval), (.005, 4, 4))
        self.assertEqual((cfg.scene.contact_forces.history_length, cfg.scene.contact_forces.update_period), (4, .005))
        self.assertEqual(cfg.green_solver_iterations, (8, 4))

    def test_delay_is_kept_in_physical_time(self):
        self.assertEqual([delay_steps(8, dt) for dt in (.001, .002, .005)], [8, 4, 2])
