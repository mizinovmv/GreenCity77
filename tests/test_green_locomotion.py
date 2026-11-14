import json
import tempfile
import unittest
from pathlib import Path
from green_locomotion.evidence import Episode, verify_files, write_report


class EvidenceTests(unittest.TestCase):
    def test_reset_cannot_accumulate_ten_metres(self):
        run = Episode((0., 0., .90))
        run.step((6., 0., .9), (True, False), False, 5.)
        run.step((0., 0., .3), (False, True), True, 6.)
        run.step((11., 0., .9), (True, True), False, 20.)
        self.assertFalse(run.success)
        self.assertEqual(run.displacement, 0.)
        self.assertEqual(run.outcome, 'fall')

    def test_isolation_and_contact_requirement(self):
        a, b = Episode((0., 0., .9)), Episode((20., 0., .9))
        for n in range(1, 5):
            a.step((n * 2.5, 0., .9), (n % 2 == 0, n % 2 == 1), False, n * 5.)
        b.step((30., 0., .9), (True, True), False, 20.)
        self.assertTrue(a.success)
        self.assertFalse(b.success)
        self.assertEqual(b.contacts, [1, 1])

    def test_tampered_snapshot_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'source.py'
            p.write_text('changed')
            with self.assertRaises(ValueError):
                verify_files({str(p): '0' * 64})

    def test_failed_rollouts_saved_before_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            checkpoint = Path(d) / 'model.pt'
            checkpoint.write_bytes(b'fixture')
            output = Path(d) / 'report.json'
            with self.assertRaises(RuntimeError):
                write_report(output, checkpoint, {}, [{'seed': s, 'success': False} for s in (17, 43, 91)])
            report = json.loads(output.read_text())
            self.assertEqual(len(report['results']), 3)
            self.assertEqual(report['checkpoint_sha256'], 'f16d05ec6b29248d2c61adb1e9263f78e4f7bace1b955014a2d17872cfe4064d')
