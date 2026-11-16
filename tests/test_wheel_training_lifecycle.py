"""Budget and persistence behavior at the completed native update seam."""
import tempfile
import unittest
from pathlib import Path


class LifecycleTests(unittest.TestCase):
    def test_boundary_preserves_final_reserve_and_completed_state(self):
        from green_wheels.lifecycle import UpdateBoundary, SafeTrainingStop
        now = [0.]
        saved = []
        guard = UpdateBoundary(deadline=100., reserve=40., clock=lambda: now[0])
        now[0] = 20.
        guard.completed(lambda: saved.append('first'))
        self.assertEqual(saved, [])
        now[0] = 40.
        with self.assertRaises(SafeTrainingStop):
            guard.completed(lambda: saved.append('full Adam update'))
        self.assertEqual(saved, ['full Adam update'])
        self.assertEqual(guard.completed_updates, 2)
        self.assertEqual(now[0], 40.)

    def test_partial_save_failure_never_replaces_previous_or_reports_safe_stop(self):
        from green_wheels.lifecycle import atomic_save, UpdateBoundary
        with tempfile.TemporaryDirectory() as root:
            checkpoint = Path(root)/'checkpoint.pt'
            checkpoint.write_bytes(b'previous complete Adam and RNG')
            def broken(path):
                Path(path).write_bytes(b'half optimizer')
                raise OSError('disk full')
            guard = UpdateBoundary(deadline=0., reserve=40., clock=lambda: 0.)
            with self.assertRaises(OSError):
                guard.completed(lambda: atomic_save(checkpoint, broken))
            self.assertEqual(checkpoint.read_bytes(), b'previous complete Adam and RNG')
            self.assertEqual(list(Path(root).iterdir()), [checkpoint])
            atomic_save(checkpoint, lambda path: Path(path).write_bytes(b'complete Adam and RNG'))
            self.assertEqual(checkpoint.read_bytes(), b'complete Adam and RNG')

    def test_chunk_admission_uses_measured_wall_and_evaluation_reserve(self):
        from green_wheels.lifecycle import admitted_updates
        self.assertEqual(admitted_updates(remaining=1000, seconds_per_update=10, target=64), 32)
        self.assertEqual(admitted_updates(remaining=400, seconds_per_update=10, target=64), 0)
        self.assertEqual(admitted_updates(remaining=1600, seconds_per_update=10, target=64), 64)

    def test_coordinator_cli_failure_is_nonzero_and_keeps_failure_artifact(self):
        import json
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            parent = root/'bad.pt'
            parent.write_bytes(b'wrong checkpoint lineage')
            output = root/'run'
            run = subprocess.run([sys.executable, '-m', 'green_wheels.continuation',
                                  str(root), str(output), str(parent)], capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual((output/'exit.status').read_text(), '1\n')
            self.assertIn('AssertionError', json.loads((output/'progress.json').read_text())['error'])
            self.assertFalse((output/'checkpoint.pt').exists())

    def test_phase_failure_return_still_exits_cli_nonzero_without_exception(self):
        import json
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            parent = root/'parent.pt';parent.write_bytes(b'lineage checked separately')
            output = root/'run'
            code = '''
import runpy,sys
from unittest.mock import patch
class FailedLaunch:
    returncode=7
    pid=123
    def __init__(self,*args,**kwargs): pass
    def poll(self): return self.returncode
sys.argv=['green_wheels.continuation',*sys.argv[1:]]
with patch('hashlib.sha256') as digest, patch('subprocess.Popen',FailedLaunch):
    digest.return_value.hexdigest.return_value='52ca22822dec487f69822955d95f3e0061676b716ea047c071df46f4d078a5a9'
    runpy.run_module('green_wheels.continuation',run_name='__main__')
'''
            run = subprocess.run([sys.executable, '-c', code, str(root), str(output), str(parent)],
                                 capture_output=True)
            self.assertEqual(run.returncode, 1, run.stderr.decode())
            self.assertNotIn(b'Traceback', run.stderr)
            self.assertEqual((output/'exit.status').read_text(), '1\n')
            result = json.loads((output/'progress.json').read_text())
            self.assertEqual(result['phases'][0]['exit'], 7)
            self.assertEqual(result['stop'], 'characterize-0 failed; no restart')
