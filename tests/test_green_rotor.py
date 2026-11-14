"""Rotor-reference integrity fixtures; no claim of physical stability."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from green_probe.rotor import configure_rotors


class RotorTests(unittest.TestCase):
    def test_reference_tampering_denied_and_passive_gains_unchanged(self):
        names = ['left_index_'+str(i) for i in range(24)] + ['leg_'+str(i) for i in range(29)]
        drives = {n: SimpleNamespace(armature=None, stiffness=0., damping=0.) for n in names}
        audit = dict(public_joints=names, backend_joints=names, mass_matrix_shape=[2,59,59],
            mass_matrix_diagonal=[[1e-5]*59]*2)
        with TemporaryDirectory() as folder:
            path = Path(folder)/'audit.json'
            path.write_text(json.dumps(audit))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            with patch('green_probe.rotor.REFERENCE_SHA256', digest):
                values = configure_rotors(drives, path, 1.)
                self.assertEqual(len(values), 24)
                self.assertEqual(drives[names[0]].armature, 1e-5)
                self.assertEqual(drives[names[0]].stiffness, 0.)
                self.assertEqual(drives[names[0]].damping, 0.)
                self.assertIsNone(drives['leg_0'].armature)
                path.write_text(path.read_text()+' ')
                with self.assertRaises(AssertionError):
                    configure_rotors(drives, path, 1.)
