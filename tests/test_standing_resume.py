import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from green_locomotion.resume_standing import native_arguments, owned_checkpoint, validate_environment_count


class StandingResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.checkpoint = self.root / 'own.pt'
        self.checkpoint.write_bytes(b'unit fixture; not simulator evidence')
        self.manifest = self.root / 'manifest.json'
        self.data = {'origin_run': 'OWN fresh Green test lineage', 'full_model': [106, 53, 41],
                     'own_checkpoint': str(self.checkpoint),
                     'checkpoint_sha256': hashlib.sha256(self.checkpoint.read_bytes()).hexdigest()}
        self.save()

    def save(self):
        self.manifest.write_text(json.dumps(self.data))

    def test_matching_owned_checkpoint(self):
        self.assertEqual(owned_checkpoint(self.manifest), self.checkpoint)
        args = native_arguments(self.manifest, ['--num_envs', '256'])
        self.assertIn('Green-Stand-Pilot-v0', args)
        self.assertEqual(args[-1], str(self.checkpoint))

    def test_tamper_rejected(self):
        self.checkpoint.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            owned_checkpoint(self.manifest)

    def test_old_or_other_model_rejected(self):
        for key, value in [('origin_run', 'old project policy'), ('full_model', [29, 29, 29])]:
            original = self.data[key]
            self.data[key] = value
            self.save()
            with self.assertRaises(ValueError):
                owned_checkpoint(self.manifest)
            self.data[key] = original

    def test_cli_override_rejected(self):
        for argument in ['--checkpoint=/old/policy.pt', '--task', '--external_callback=other.register', '--checkp', '--extern']:
            with self.assertRaises(ValueError):
                native_arguments(self.manifest, [argument])

    def test_unmeasured_large_allocation_rejected(self):
        for arguments in [['--num_envs', '4096'], ['--num_envs=512'], ['--num_envs=0']]:
            with self.assertRaises(ValueError):
                native_arguments(self.manifest, arguments)

    def test_resolved_environment_count_guard(self):
        for count in [1, 256]:
            validate_environment_count(count)
        with self.assertRaises(ValueError):
            validate_environment_count(4096)

    def test_bad_runtime_persisted_before_failure(self):
        from green_locomotion.standing_audit import record
        path = self.root / 'runtime.json'
        for bad in ['finite_state', 'upper_neutral_verified']:
            report = {'finite_state': True, 'upper_neutral_verified': True}
            report[bad] = False
            with self.assertRaises(RuntimeError):
                record(path, report)
            self.assertFalse(json.loads(path.read_text())[bad])

    def test_standing_record_never_claims_walking(self):
        from green_locomotion.standing_audit import record
        path = self.root / 'runtime.json'
        record(path, {'finite_state': True, 'upper_neutral_verified': True})
        self.assertFalse(json.loads(path.read_text())['walking_acceptance'])
