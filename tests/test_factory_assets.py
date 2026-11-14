"""Package integrity tests independent of Isaac Sim and downloaded meshes."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from scripts.factory_assets import cache_package


class PackageIntegrityTests(unittest.TestCase):
    def fixture(self, relative='simready_usd/root.usda'):
        data = b'#usda 1.0\n'
        bom = json.dumps({'items': [{'relative_path': relative, 'hash': {'sha256': hashlib.sha256(data).hexdigest()}}]}).encode()
        package = json.dumps({'package_id': 'test', 'license': 'CC-BY-4.0', 'metadata': [
            {'name': 'com.nvidia.simready.packaging.bom.json', 'hash': {'sha256': hashlib.sha256(bom).hexdigest()}}]}).encode()
        return {'com.nvidia.simready.packaging.json': package,
                '.metadata/com.nvidia.simready.packaging.bom.json': bom,
                '.metadata/LICENSE.txt': b'license', '.metadata/com.nvidia.simready.root_usds.json': b'{}', relative: data}

    def test_modified_cached_payload_is_rejected(self):
        files = self.fixture()
        read = lambda url: files[url.split('/package/')[1]]
        with tempfile.TemporaryDirectory() as directory:
            cache_package('package', 'a' * 40, directory, read)
            (Path(directory) / 'package/simready_usd/root.usda').write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'SHA256 mismatch'):
                cache_package('package', 'a' * 40, directory, read)

    def test_bom_tampering_is_rejected_before_payload_download(self):
        files = self.fixture()
        files['.metadata/com.nvidia.simready.packaging.bom.json'] += b' '
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'SHA256 mismatch'):
                cache_package('package', 'a' * 40, directory, lambda url: files[url.split('/package/')[1]])
            self.assertFalse((Path(directory) / 'package/simready_usd/root.usda').exists())

    def test_bom_cannot_write_outside_package(self):
        files = self.fixture('../escape')
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'Unsafe package path'):
                cache_package('package', 'a' * 40, directory, lambda url: files[url.split('/package/')[1]])
            self.assertFalse((Path(directory) / 'escape').exists())


class TaskContractTests(unittest.TestCase):
    def test_executable_assets_match_user_spec_and_keep_physical_sequence(self):
        import re
        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / 'configs/green_factory_collect.json').read_text())
        pairs = set(re.findall(r'\|[^|\n]+\| `([^`]+)` \| `([^`]+)` \|', (root / 'docs/task-spec.md').read_text()))
        self.assertEqual(len(pairs), 6)
        self.assertEqual({(a['package'], a['root']) for a in config['asset_source']['assets'].values()}, pairs)
        audit = json.loads((root / 'configs/factory_asset_sources.generated.json').read_text())
        self.assertTrue(all((lo is None or lo < j['position_si']) and (hi is None or j['position_si'] < hi) for r in audit['assets'].values() for j in r['inspection']['initial_joints'].values() for lo, hi in [j['limits_si']]))
        profile = json.loads((root / 'configs/factory_contact_profile.generated.json').read_text())
        self.assertEqual(audit['contact_profile'], profile, 'Executable audit and documented contact profile must agree')
        self.assertEqual(config['runtime']['physics_dt_s'], profile['dt_s'])
        for key in ['solver_position_iterations', 'solver_velocity_iterations', 'solver_min_velocity_iterations',
                    'gpu_collision_stack_size_bytes', 'friction_correlation_distance_m',
                    'automatic_sleep_threshold_m2_s2', 'scene_settle_duration_s']:
            self.assertEqual(config['runtime'][key], profile[key], key)
        task = config['task']
        self.assertEqual(set(task['objects']), {'rubber_mallet', 'combination_pliers', 'phillips_screwdriver', 'adjustable_wrench'})
        self.assertEqual(task['destination'], 'crate')
        self.assertEqual((config['runtime']['num_envs'], config['runtime']['env_spacing_m']), (100, 25.0))
        boundary = json.loads((root / 'configs/container_boundary.generated.json').read_text())
        self.assertEqual(config['asset_source']['assets']['crate']['package'], boundary['package'])
        self.assertGreater(boundary['opening_xy_m'][0], .3941)
        self.assertGreater(boundary['containment_bounds_m'][1][2], .071)
        self.assertEqual(task['sequence'], ['walk_10m', 'collect_all_four_objects'])
        self.assertGreaterEqual(task['walk_distance_m'], 10)
        self.assertTrue(all(task['final_conditions'].values()))
        self.assertTrue(task['forbid_root_teleport_during_rollout'])
        self.assertTrue(task['forbid_object_teleport_during_rollout'])


if __name__ == '__main__':
    unittest.main()
