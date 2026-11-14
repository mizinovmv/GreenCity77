"""Declared simulation rotor assumption from a pinned native inertia audit."""
import hashlib
import json
from pathlib import Path

REFERENCE_SHA256 = '4ae047fb6983c6857760874fa702f2d99d91c48e3babe2511e4859b404b74bff'


def configure_rotors(drives, reference, scale):
    """Add 1x or 4x measured diagonal joint inertia, never modify body inertia.

    This pose-dependent diagonal is a dimensional reference, not identified motor
    hardware or a coupled mimic effective inertia. Followers retain zero PD gains.
    """
    assert scale in (1., 4.)
    path = Path(reference).resolve()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == REFERENCE_SHA256
    audit = json.loads(path.read_text())
    assert audit['public_joints'] == audit['backend_joints']
    assert audit['mass_matrix_shape'] == [2, 59, 59]
    values = {}
    for i, name in enumerate(audit['public_joints']):
        if any(f in name for f in ('thumb','index','middle','ring','pinky')):
            inertia = audit['mass_matrix_diagonal'][0][i+6]
            assert 0. < inertia < .001
            values[name] = scale * inertia
            drives[name].armature = values[name]
    assert len(values) == 24
    return values
