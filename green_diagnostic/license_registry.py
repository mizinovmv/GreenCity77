"""Fail-closed admission of external assets, datasets, weights and software."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REGISTRY_PATH = REPO / 'configs' / 'license_registry.json'
REQUIRED = ('id', 'category', 'name', 'holder', 'source', 'version', 'sha256', 'license', 'terms_url',
            'commercial', 'scopes', 'checked_at', 'check_result')
CATEGORIES = {'asset', 'dataset', 'weights', 'software'}
BANNED = re.compile(r'(?<![a-z0-9])(amass|lafan1?|gta(?:[\s_-]*(?:v|vi|5|6))?|grand[\s_-]*theft[\s_-]*auto)(?![a-z0-9])')
SHA256 = re.compile(r'[0-9a-f]{64}')


def banned(*values):
    return any(BANNED.search(str(value).lower()) for value in values)


def _valid_date(value):
    try:
        date.fromisoformat(value)
    except (TypeError, ValueError):
        return False
    return True


def check_record(record_id, records, scope, measured=None, root=REPO, _path=()):
    """Return refusal reasons. An empty list is the only admission."""
    if record_id in _path:
        return ['derivation_cycle']
    record = records.get(record_id)
    if record is None:
        return ['no_record']
    reasons = [f'missing:{field}' for field in REQUIRED if record.get(field) in (None, '', [])]
    if banned(record.get('id'), record.get('name'), record.get('source')):
        reasons.append('banned_source')
    if record.get('category') not in CATEGORIES:
        reasons.append('bad_category')
    if record.get('sha256') and not SHA256.fullmatch(str(record['sha256'])):
        reasons.append('bad_hash')
    if not _valid_date(record.get('checked_at')):
        reasons.append('bad_check_date')
    if record.get('check_result') != 'pass':
        reasons.append('check_not_passed')
    if record.get('commercial') not in ('allowed', 'conditional'):
        reasons.append('commercial_not_permitted')
    if scope not in (record.get('scopes') or ()):
        reasons.append('scope_not_permitted')
    for duty in record.get('obligations') or ():
        evidence = duty.get('fulfilled_by')
        if scope in duty.get('scopes', ()) and not (evidence and (Path(root) / evidence).is_file()):
            reasons.append(f"unmet_obligation:{duty.get('type')}")
    if measured is not None:
        actual = measured.get(record_id)
        if actual is None:
            reasons.append('not_measured')
        else:
            if actual.get('sha256') != record.get('sha256'):
                reasons.append('hash_mismatch')
            if 'version' in actual and actual['version'] != record.get('version'):
                reasons.append('version_mismatch')
    for parent in record.get('derived_from') or ():
        if check_record(parent, records, scope, measured, root, (*_path, record_id)):
            reasons.append(f'derived_from_refused:{parent}')
    return reasons


def check_increment(registry, name, scope=None, measured=None, root=REPO):
    increment = registry.get('increments', {}).get(name)
    if increment is None or not increment.get('artifacts'):
        return {name: ['no_increment']}
    records = {row.get('id'): row for row in registry.get('records', ())}
    if len(records) != len(registry.get('records', ())):
        return {name: ['duplicate_record']}
    scope = scope or increment.get('scope')
    return {item: check_record(item, records, scope, measured, root) for item in increment['artifacts']}


def check_scene(scene, registry, scope, measured=None, root=REPO):
    """Map and visual materials must be original or admitted, and a person must review the look."""
    records = {row.get('id'): row for row in registry.get('records', ())}
    result = {}
    for item in scene.get('items', ()):
        reasons = ['banned_source'] if banned(item.get('id'), item.get('path'), item.get('source')) else []
        if item.get('origin') == 'original':
            reasons += [f'missing:{field}' for field in ('author', 'source') if not item.get(field)]
        elif item.get('origin') == 'registered':
            reasons += check_record(item.get('record'), records, scope, measured, root)
        else:
            reasons.append('unknown_origin')
        result[item.get('id')] = reasons
    review = scene.get('visual_review') or {}
    result['visual_review'] = [] if (review.get('result') == 'pass' and review.get('reviewer')
                                     and _valid_date(review.get('date'))) else ['visual_review_missing']
    if not scene.get('items'):
        result['items'] = ['empty_scene']
    return result


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def tree_sha256(root):
    """Digest of sorted '<sha256> <relative path>' lines; independent of file timestamps."""
    root = Path(root)
    files = sorted((path for path in root.rglob('*') if path.is_file()), key=lambda path: path.relative_to(root).as_posix())
    lines = ''.join(f'{file_sha256(path)} {path.relative_to(root).as_posix()}\n' for path in files)
    return hashlib.sha256(lines.encode()).hexdigest()


def measure(registry, runtime):
    site = next(Path(runtime, '.venv', 'lib').glob('python*/site-packages'), Path('/missing'))
    measured = {}
    for record in registry.get('records', ()):
        where = record.get('path')
        if not where:
            continue
        path = Path(where.format(runtime=runtime, site=site))
        if not path.exists():
            continue
        row = {'sha256': tree_sha256(path) if path.is_dir() else file_sha256(path)}
        if record.get('package'):
            try:
                row['version'] = importlib.metadata.version(record['package'])
            except importlib.metadata.PackageNotFoundError:
                row['version'] = None
        measured[record['id']] = row
    return measured


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', default=str(REGISTRY_PATH))
    parser.add_argument('--increment', default='green-walk-v1')
    parser.add_argument('--scope', help='Override the increment scope, for example distribution')
    parser.add_argument('--verify-files', action='store_true', help='Hash the real files on this machine')
    parser.add_argument('--runtime', default=os.environ.get('GREEN_RUNTIME', '/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main'))
    args = parser.parse_args(argv)
    registry = json.loads(Path(args.registry).read_text())
    measured = measure(registry, args.runtime) if args.verify_files else None
    result = check_increment(registry, args.increment, args.scope, measured)
    print(json.dumps({'increment': args.increment, 'verified_files': args.verify_files,
                      'admitted': not any(result.values()), 'refused': {k: v for k, v in result.items() if v},
                      'checked': len(result)}, ensure_ascii=False, indent=1))
    return 1 if any(result.values()) else 0


if __name__ == '__main__':
    sys.exit(main())
