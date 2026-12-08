"""Require the parent's immutable, executed physics handoff before simulator work."""
import json
import os
import sys
from pathlib import Path
from .evidence import verify_files


def load_handoff():
    path = Path(os.environ['GREEN_PHYSICS_HANDOFF']).resolve()
    h = json.loads(path.read_text())
    required = {'green_arena/embodiment.py', 'green_arena/inputs.py'}
    dependency = Path(h['dependency_root']).resolve()
    files = h['executed_sha256']
    pins = {'green_arena/embodiment.py': 'd32cce0b30db15b7537379eb1c7bd60ea8072735829b2ec47d5987d91aa92954',
            'green_arena/inputs.py': '94589a92877c512e603310890862fa2db078807aad7fe4f6304d9d37d0956192'}
    if any(files.get(str(dependency / p)) != sha for p, sha in pins.items()):
        raise ValueError('Dependency differs from validated PR16 head872927d')
    if not required.issubset({str(Path(p).relative_to(dependency)) for p in files if Path(p).is_relative_to(dependency)}):
        raise ValueError('Missing immutable dependency sources')
    verify_files(files)
    verify_files({h['physics_log']: h['physics_log_sha256']})
    log = Path(h['physics_log']).read_text()
    if (h['status'] != 'PHYSICS_PASS' or 'GREEN_ARENA_PHYSICS_PASS' not in log
            or Path(h['exit_file']).read_text().strip() != '0'
            or not 0 <= h['peak_mimic_rad'] < .05 or h['num_envs'] < 2
            or h['backend'] != 'isaacsim_physx' or not h['gpu0_released']):
        raise ValueError('Native physics / GPU ownership gate is not satisfied')
    if (h['dt'], h['solver_position_iterations'], h['solver_velocity_iterations']) != (.001, 32, 4):
        raise ValueError('Missing executed physics parameters or revision')
    sys.path.insert(0, str(dependency))
    return h
