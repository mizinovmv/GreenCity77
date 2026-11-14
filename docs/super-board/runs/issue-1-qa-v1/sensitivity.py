"""Mutate only temporary copies; run the real CLI regression suite against each."""
import shutil, subprocess, tempfile
from pathlib import Path
source=Path.cwd()
mutations={
 'drop-manifest-check':('sha256sum --check --quiet SOURCE_SHA256SUMS', ':'),
 'accept-wrong-lab':("!= '3.0.0'", "== 'impossible-version'"),
 'unfreeze-sync':('uv sync --frozen --extra dev --no-group gr00t-client','uv sync --locked --extra dev --no-group gr00t-client'),
 'lose-exit-status':('printf "%s\\n" "$status" > "$exit_file"','printf "0\\n" > "$exit_file"'),
 'drop-archive-hashes':('sha256sum -c <<\'HASHES\'', 'cat <<\'HASHES\''),
}
for label,(before,after) in mutations.items():
 with tempfile.TemporaryDirectory() as td:
  root=Path(td)
  shutil.copytree(source/'scripts',root/'scripts')
  (root/'tests').mkdir()
  shutil.copy(source/'tests/test_runtime_qa.py',root/'tests/test_runtime_qa.py')
  script=root/'scripts'/('provision_mlrig_sources.sh' if label=='drop-archive-hashes' else 'setup_mlrig.sh')
  text=script.read_text()
  assert before in text, label
  script.write_text(text.replace(before,after))
  assert script.read_text()!=text
  result=subprocess.run(['python3','-m','unittest','discover','-s',str(root/'tests'),'-p','test_runtime_qa.py','-v'],capture_output=True,text=True)
  assert result.returncode!=0, 'SURVIVING MUTANT '+label
  print('KILLED',label)
  for line in (result.stdout+result.stderr).splitlines():
   if line.startswith(('FAIL:', 'ERROR:', 'FAILED (')): print(line)
print('SENSITIVITY_PASS: all five mutants rejected; product files unchanged')
