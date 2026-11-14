#!/usr/bin/env bash
# Host-only regression/syntax checks; native physics proof is audited separately.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../../.."
python3 -m unittest discover -s tests
python3 - <<'PY'
import json
import py_compile
from pathlib import Path
for folder in ('green_presentation',):
    for path in Path(folder).glob('*.py'):
        py_compile.compile(str(path), doraise=True)
for name in ('scripts/export_green_social.py', 'tests/test_presentation.py',
             'tests/test_presentation_usd.py', 'docs/super-board/runs/issue-23-qa-v1/audit_saved.py'):
    py_compile.compile(name, doraise=True)
json.loads(Path('configs/green_presentation.json').read_text())
print('Changed Python/JSON syntax PASS')
PY
bash -n scripts/run_green_presentation.sh
bash -n docs/super-board/runs/issue-23-qa-v1/verify.sh
git diff --check
