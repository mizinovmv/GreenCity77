"""Check independently observed exit results, hashes, and success-artifact rules."""
import hashlib
import json
from pathlib import Path
import sys

q = Path(sys.argv[1])
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
expected = {'red-tests': 1, 'green-tests': 0, 'original-red': 1,
            'original-green': 0, 'edges': 0, 'fresh': 0,
            'old-fixed': 0, 'old-revolute': 0, 'new-fixed': 1, 'new-revolute': 1}
results = {}
for name, code in expected.items():
    actual = int((q / (name + '.exit')).read_text())
    assert actual == code, (name, actual, code)
    results[name] = dict(exit=actual, log_sha256=sha(q / (name + '.log')))
assert 'failures=2' in (q / 'red-tests.log').read_text()
for kind in ('fixed', 'revolute'):
    assert "case='disabled_" + kind + "_joint'" in (q / 'red-tests.log').read_text()
assert 'Ran 7 tests' in (q / 'green-tests.log').read_text()
assert 'GREEN_USD_TESTS_PASS' in (q / 'green-tests.log').read_text()
assert 'skipped=' not in (q / 'green-tests.log').read_text()
for name in ('fresh', 'old-fixed', 'old-revolute', 'new-fixed', 'new-revolute'):
    directory = q / name
    report, sentinel = directory / 'conversion.json', directory / 'audit.pass'
    if name.startswith('new-'):
        assert not report.exists() and not sentinel.exists(), name
        assert 'USD audit disabled joint:' in (q / (name + '.log')).read_text()
        results[name].update(conversion_json=False, audit_pass=False)
    else:
        data = json.loads(report.read_text())
        assert data['audit']['status'] == 'passed'
        assert sha(report) == sentinel.read_text().strip()
        assert all(sha(Path(p)) == h for p, h in data['input_sha256'].items())
        assert all(sha(directory / p) == h for p, h in data['output_sha256'].items())
        assert data['script_sha256'] == sha(q / ('prior.py' if name.startswith('old-') else 'fixed.py'))
        results[name].update(conversion_json=True, audit_pass=True, report_sha256=sha(report),
                             usd_sha256=sha(Path(data['usd'])), packages=data['packages'],
                             importer_version=data['importer_version'], options=data['options'])
    if name != 'fresh':
        witness = json.loads((q / (name + '.witness.json')).read_text())
        assert witness['enabled'] is False and witness['kind'] == name.split('-')[1]
        results[name]['witness'] = witness
output = dict(product_head='a3dfb568e44038ce548812de5d6b570e8db397bf',
              prior_head='8eb9ebfc5e6c34882a37ce31fbf559e8a9349700',
              source_sha256=sha(Path('/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf')),
              product_sha256=sha(q / 'fixed.py'), results=results)
(q / 'results.json').write_text(json.dumps(output, indent=2) + '\n')
print('INDEPENDENT_MANIFEST_PASS', json.dumps({k: v['exit'] for k, v in results.items()}))
