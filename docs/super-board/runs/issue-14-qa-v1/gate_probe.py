"""Exercise the documented shell gate, including a masked Kit failure (no artifacts)."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

doc = Path(__file__).resolve().parents[3] / 'green-usd-conversion.md'
line = next(line for line in doc.read_text().splitlines() if '(cd "$out" && test ' in line)
gate = line.strip().removesuffix(' || status=1')
results = []
for case in ('valid', 'missing_report', 'missing_pass', 'corrupt_pass', 'stale_pass',
             'invalidated_report', 'both_report_and_pass_missing'):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        report, sentinel = root / 'conversion.json', root / 'audit.pass'
        report.write_text('{"audit":{"status":"passed"}}\n')
        sentinel.write_text(hashlib.sha256(report.read_bytes()).hexdigest() + '\n')
        if case in ('missing_report', 'both_report_and_pass_missing'):
            report.unlink()
        if case in ('missing_pass', 'both_report_and_pass_missing'):
            sentinel.unlink()
        if case == 'corrupt_pass':
            sentinel.write_text('broken\n')
        if case == 'stale_pass':
            sentinel.write_text('0' * 64 + '\n')
        if case == 'invalidated_report':
            report.write_text('{}\n')
        result = subprocess.run(['bash', '-c', 'out="$1"; ' + gate, 'gate', directory],
                                capture_output=True, text=True)
        results.append(dict(case=case, exit=result.returncode))
print(json.dumps(results, indent=2))
assert all((r['exit'] == 0) == (r['case'] == 'valid') for r in results), results
