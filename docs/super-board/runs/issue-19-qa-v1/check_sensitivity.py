"""Run isolated source mutations; no mutation touches the reviewed checkout."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[4]
adapter = Path(sys.argv[1]).resolve()
mutations = [
    ('neighbor-temporal-reset', 'green_task/task.py', 'self.tracker.reset(ids)', 'self.tracker.reset(torch.arange(self.env.num_envs, device=self.env.device))', None, None),
    ('duplicate-dwell', 'green_probe/assess.py', "unique = {row['step']: row for row in rows}", "unique = dict(enumerate(rows))", "and row['step'] == previous + 1", ''),
    ('incomplete-window', 'green_probe/assess.py', "diagnostic['substeps'] == 33", 'True', None, None),
    ('neighbor-contact-reset', 'green_task/contacts.py', 'self.active = {pair for pair in self.active if not pair & actors}', 'self.active = set()', None, None),
    ('partial-hand-separation', 'green_task/contacts.py', '(all(any(a > d + self.margin or c > b + self.margin', '(any(any(a > d + self.margin or c > b + self.margin', None, None),
]
results = []
for name, rel, old, new, old2, new2 in mutations:
    with tempfile.TemporaryDirectory(prefix='green-qa-mutation-') as temp:
        target = Path(temp)
        shutil.copytree(root / 'green_probe', target / 'green_probe')
        shutil.copytree(adapter / 'green_task', target / 'green_task')
        path = target / rel
        text = path.read_text()
        assert old in text, name
        text = text.replace(old, new, 1)
        if old2:
            assert old2 in text
            text = text.replace(old2, new2, 1)
        path.chmod(0o600)  # Only the disposable copy; frozen dependency remains read-only.
        path.write_text(text)
        env = dict(os.environ, PYTHONPATH=str(target) + ':' + str(root))
        command = [sys.executable, '-m', 'unittest', 'discover', '-s', str(root / 'tests'), '-p', 'test_green_*qa.py']
        result = subprocess.run(command, env=env, cwd=temp, text=True, capture_output=True)
        assert result.returncode != 0 and 'FAIL:' in result.stderr and 'ImportError' not in result.stderr, (name, result.stderr)
        results.append(dict(mutation=name, red=True, failures=[line for line in result.stderr.splitlines() if line.startswith(('FAIL:', 'FAILED ('))]))
# A pristine run after all mutations proves restoration.
env = dict(os.environ, PYTHONPATH=str(root) + ':' + str(adapter))
clean = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', str(root / 'tests'), '-p', 'test_green_*qa.py'], env=env, capture_output=True, text=True)
assert clean.returncode == 0, clean.stderr
print(json.dumps(dict(mutations=results, restored_green=True, clean_output=clean.stderr), indent=2))
