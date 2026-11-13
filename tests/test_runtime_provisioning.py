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


if __name__ == '__main__':
    unittest.main()
