"""Freeze explicitly authorized old WBC only; run on mlrig, destination outside Git."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from datetime import datetime, timezone


def freeze(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination.exists():
        raise FileExistsError('Do not overwrite an existing frozen source bundle')
    weights = source / 'weights/no_dwell_walk_manip_data_vel_med_sigma_angmom_pen_symm'
    files = {'network.py': source / 'network.py', 'config.yaml': weights / 'config.yaml',
             'body_latest.onnx': weights / 'body_latest.onnx'}
    files.update({str(p.relative_to(source)): p for p in (source / 'rl_controller').rglob('*.py')})
    expected = {'body_latest.onnx': '2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75',
                'config.yaml': '3f69ace3e5fe65b59499b579d12376229942a2d08388e97efe3fb0942a9bdfb7'}
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()}
    for name, value in expected.items():
        if hashes[name] != value:
            raise ValueError(f'Original artifact hash mismatch: {name}')
    destination.mkdir(parents=True)
    for name, path in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        target.chmod(0o444)
    manifest = {'source': str(source), 'authorization': '2026-11-14 original Green WBC reuse only',
                'created_utc': datetime.now(timezone.utc).isoformat(), 'sha256': hashes,
                'runtime': 'Pinned new Lab3/Arena; frozen old Python is parity reference only, never imported by runtime'}
    (destination / 'provenance.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--destination', required=True)
    args = parser.parse_args()
    print(json.dumps(freeze(args.source, args.destination), indent=2))
