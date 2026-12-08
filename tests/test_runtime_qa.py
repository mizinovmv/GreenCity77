"""Independent CLI witnesses: fail closed before dependency sync on bad sources."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


class RuntimeQATests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.root = self.home / 'isaac_lab_arena/runtime/IsaacLab-Arena-main'
        self.root.mkdir(parents=True)
        self.bin = self.home / '.local/bin'
        self.bin.mkdir(parents=True)
        self.env = {**os.environ, 'HOME': str(self.home)}
        # Stop at the sync boundary; no network, dependencies or simulator in fixtures.
        for name, body in {
            'uv': '[[ "$1" == --version ]] && exit 0\nprintf "%s\\n" "$*" > "$HOME/sync-called"\nexit 42',
            'cmake': 'exit 0', 'nvidia-smi': 'exit 0',
        }.items():
            p = self.bin / name
            p.write_text('#!/bin/bash\n' + body + '\n')
            p.chmod(0o755)
        for name, text in {
            'uv.lock': 'original pinned lock\n', 'pyproject.toml': 'fixture\n',
            'submodules/IsaacLab/pyproject.toml': 'fixture\n',
            'submodules/IsaacLab/VERSION': '3.0.0\n',
            'submodules/Isaac-GR00T/pyproject.toml': 'fixture\n',
            'SOURCE_REVISIONS': 'fixture\n',
        }.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        self.manifest()

    def manifest(self):
        lines = [hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + str(p.relative_to(self.root))
                 for p in sorted(self.root.rglob('*')) if p.is_file() and p.name != 'SOURCE_SHA256SUMS']
        (self.root / 'SOURCE_SHA256SUMS').write_text('\n'.join(lines) + '\n')

    def run_setup(self):
        result = subprocess.run(['bash', str(SCRIPTS / 'setup_mlrig.sh')], env=self.env,
                                capture_output=True, text=True, timeout=15)
        logs = self.home / 'isaac_lab_arena/logs'
        self.assertEqual(len(list(logs.glob('setup-*.exit'))), 1)
        self.assertEqual(next(logs.glob('setup-*.exit')).read_text().strip(), str(result.returncode))
        self.assertNotIn('RUNTIME_VALIDATED_UTC=', result.stdout)
        return result

    def test_tampered_lock_rejected_before_sync_without_overwrite(self):
        lock = self.root / 'uv.lock'
        lock.write_text('tampered\n')
        result = self.run_setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FAILED', result.stdout + result.stderr)
        self.assertFalse((self.home / 'sync-called').exists())
        self.assertEqual(lock.read_text(), 'tampered\n')

    def test_changed_policy_source_rejected_before_sync(self):
        policy = self.root / 'isaaclab_arena/evaluation/policy_runner.py'
        policy.parent.mkdir(parents=True)
        policy.write_text('original policy\n')
        self.manifest()
        policy.write_text('substituted policy\n')
        result = self.run_setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.home / 'sync-called').exists())

    def test_wrong_lab_version_rejected_even_with_valid_manifest(self):
        (self.root / 'submodules/IsaacLab/VERSION').write_text('2.3.0\n')
        self.manifest()
        result = self.run_setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Expected the pinned Isaac Lab 3.0.0', result.stdout)
        self.assertFalse((self.home / 'sync-called').exists())

    def test_original_lock_preserved_and_sync_failure_never_claims_validation(self):
        before = (self.root / 'uv.lock').read_bytes()
        result = self.run_setup()
        self.assertEqual(result.returncode, 42)
        self.assertEqual((self.home / 'sync-called').read_text(),
                         'sync --frozen --extra dev --no-group gr00t-client\n')
        self.assertEqual((self.root / 'uv.lock').read_bytes(), before)

    def test_corrupt_archives_preserve_existing_runtime(self):
        archives = self.home / 'archives'
        archives.mkdir()
        for name in ('IsaacLab-Arena-pinned.zip', 'IsaacLab-pinned.tar.gz', 'Isaac-GR00T-pinned.tar.gz'):
            (archives / name).write_bytes(b'bad archive')
        before = (self.root / 'uv.lock').read_bytes()
        result = subprocess.run(['bash', str(SCRIPTS / 'provision_mlrig_sources.sh'), str(archives)],
                                env=self.env, capture_output=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'FAILED', result.stdout)
        self.assertEqual((self.root / 'uv.lock').read_bytes(), before)
        self.assertFalse(list(self.root.parent.glob('.sources.*')))


if __name__ == '__main__':
    unittest.main()
