"""Provisioning must reject untrusted input without changing an existing runtime."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/provision_mlrig_sources.sh'


class ProvisioningTests(unittest.TestCase):
    def test_corrupt_archive_cannot_create_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            archives = home / 'archives'
            archives.mkdir()
            (archives / 'IsaacLab-Arena-pinned.zip').write_bytes(b'interrupted transfer')
            result = subprocess.run(['bash', str(SCRIPT), str(archives)],
                                    env={**os.environ, 'HOME': directory}, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'FAILED', result.stdout + result.stderr)
            self.assertFalse((home / 'isaac_lab_arena/runtime/IsaacLab-Arena-main').exists())

    def test_installer_records_failure_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(['bash', str(SCRIPT.with_name('setup_mlrig.sh'))],
                                    env={**os.environ, 'HOME': directory}, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            log_dir = Path(directory) / 'isaac_lab_arena/logs'
            exits = list(log_dir.glob('setup-*.exit'))
            self.assertEqual(len(exits), 1)
            self.assertEqual(exits[0].read_text().strip(), str(result.returncode))
            self.assertTrue(Path((log_dir / 'setup.latest').read_text().strip()).is_file())

    def test_installer_does_not_overlap_or_replace_evidence(self):
        import fcntl
        with tempfile.TemporaryDirectory() as directory:
            log_dir = Path(directory) / 'isaac_lab_arena/logs'
            log_dir.mkdir(parents=True)
            (log_dir / 'setup.latest').write_text('previous-run.log')
            with (log_dir / 'setup.lock').open('w') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                result = subprocess.run(['bash', str(SCRIPT.with_name('setup_mlrig.sh'))],
                                        env={**os.environ, 'HOME': directory}, capture_output=True)
            self.assertEqual(result.returncode, 75)
            self.assertEqual((log_dir / 'setup.latest').read_text(), 'previous-run.log')
            self.assertEqual(list(log_dir.glob('setup-*.exit')), [])


    def test_git_transport_is_scoped_and_preserves_caller_config(self):
        import hashlib
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            root = home / 'isaac_lab_arena/runtime/IsaacLab-Arena-main'
            for name in ('pyproject.toml', 'uv.lock', 'submodules/IsaacLab/pyproject.toml',
                         'submodules/IsaacLab/VERSION', 'submodules/Isaac-GR00T/pyproject.toml'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('3.0.0\n')
            (root / 'SOURCE_REVISIONS').write_text('fixture\n')
            digest = hashlib.sha256((root / 'uv.lock').read_bytes()).hexdigest()
            (root / 'SOURCE_SHA256SUMS').write_text(digest + '  uv.lock\n')
            binary_dir = home / '.local/bin'
            binary_dir.mkdir(parents=True)
            uv = binary_dir / 'uv'
            uv.write_text('#!/bin/bash\nif [[ "$1" == --version ]]; then exit 0; fi\n'
                          'git config --get test.sentinel\ngit config --get http.version\nexit 42\n')
            uv.chmod(0o755)
            cmake = binary_dir / 'cmake'
            cmake.write_text('#!/bin/bash\necho cmake version 3.28.3\n')
            cmake.chmod(0o755)
            gpu = binary_dir / 'nvidia-smi'
            gpu.write_text('#!/bin/bash\nexit 0\n')
            gpu.chmod(0o755)
            global_config = home / 'caller.gitconfig'
            global_config.write_text('[test]\n  global = kept\n')
            env = {**os.environ, 'HOME': directory, 'GIT_CONFIG_COUNT': '1',
                   'GIT_CONFIG_KEY_0': 'test.sentinel', 'GIT_CONFIG_VALUE_0': 'retained',
                   'GIT_CONFIG_GLOBAL': str(global_config), 'GIT_CONFIG_NOSYSTEM': '1'}
            result = subprocess.run(['bash', str(SCRIPT.with_name('setup_mlrig.sh'))],
                                    env=env, capture_output=True)
            self.assertEqual(result.returncode, 42)
            self.assertIn(b'retained\nHTTP/1.1\n', result.stdout)
            self.assertFalse((home / '.gitconfig').exists())
            self.assertEqual(global_config.read_text(), '[test]\n  global = kept\n')


if __name__ == '__main__':
    unittest.main()
