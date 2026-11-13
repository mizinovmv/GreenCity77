"""Behavioral mutation/reproduction runner; runs disposable copies, never edits product."""
import ast
from dataclasses import replace
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types

ROOT = Path(__file__).resolve().parents[4]
SOURCE = (ROOT / 'green_factory/episode.py').read_text()


def ceiling(expression):
    tree = ast.parse(SOURCE)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == 'required_steps' for t in node.targets):
            node.value = ast.parse(expression, mode='eval').body
            return ast.unparse(ast.fix_missing_locations(tree))
    raise RuntimeError('required_steps assignment not found')


def run_tests(source):
    with tempfile.TemporaryDirectory(prefix='issue12-qa-') as temp:
        root = Path(temp)
        (root / 'green_factory').mkdir()
        (root / 'green_factory/episode.py').write_text(source)
        shutil.copytree(ROOT / 'tests', root / 'tests', ignore=shutil.ignore_patterns('__pycache__'))
        return subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests',
                               '-p', 'test_episode_qa.py', '-v'], cwd=root,
                              capture_output=True, text=True)


mutants = {
    'walk-too-early': SOURCE.replace('distance >= 10', 'distance >= 9'),
    'walk-too-late': SOURCE.replace('distance >= 10', 'distance > 10'),
    'ignore-fall': SOURCE.replace('or observation.fallen', 'or False'),
    'ignore-forbidden': SOURCE.replace('or observation.forbidden_motion', 'or False'),
    'ignore-release': SOURCE.replace('not tool.released', 'False'),
    'ignore-lower-bounds': SOURCE.replace('not all(c <= t for c, t in zip(self.crate_min_C, tool.min_C))', 'False'),
    'ignore-upper-bounds': SOURCE.replace('not all(t <= c for t, c in zip(tool.max_C, self.crate_max_C))', 'False'),
    'allow-speed-equality': SOURCE.replace('>= self.linear_limit', '> self.linear_limit').replace('>= self.angular_limit', '> self.angular_limit'),
    'floor-duration': ceiling('numerator // denominator'),
    'old-float-ceiling-R1': ceiling('__import__("math").ceil(self.dwell_s / observation.dt_s)'),
    'retain-interrupted-streak': SOURCE.replace('else 0)', 'else state.consecutive_steps)'),
    'ignore-dt-change': SOURCE.replace('(dt is not None and dt != observation.dt_s)', 'False'),
    'accept-nonfinite': SOURCE.replace('and isfinite(v)', ''),
    'reset-all-envs': SOURCE.replace('self._episodes[env_id] = (tuple(start_xy_E)', 'self._episodes.clear()\n        self._episodes[env_id] = (tuple(start_xy_E)'),
}
assert run_tests(SOURCE).returncode == 0, 'baseline failed'
for name, source in mutants.items():
    assert source != SOURCE, name
    result = run_tests(source)
    # Count only actual test failures/errors, never a parser/import setup failure.
    assert result.returncode != 0 and 'FAILED (' in result.stderr, (name, result.stderr)
    print(f'KILLED {name}: {result.stderr.strip().splitlines()[-1]}')
print(f'{len(mutants)}/{len(mutants)} behavioral mutants killed; baseline PASS')

old = subprocess.check_output(['git', 'show',
                              '540b716dfa88236d60572dc410aedc6499b8bb81:green_factory/episode.py'],
                             cwd=ROOT, text=True)
for label, source in [('old-540b716', old), ('current', SOURCE)]:
    module = types.ModuleType('qa_repro')
    sys.modules[module.__name__] = module
    exec(compile(source, '<qa-repro>', 'exec'), module.__dict__)
    for dwell, dt in [(5e-324, 2.0), (1, 5e-324)]:
        m = module.EpisodeMonitor(crate_min_C=(0, 0, 0), crate_max_C=(1, 1, 1),
                                  dwell_s=dwell, linear_limit=.02, angular_limit=.1)
        m.reset(0, (0, 0))
        t = module.ToolObservation((2, 2, 2), (3, 3, 3), False, (0, 0, 0), (0, 0, 0))
        o = module.Observation((10, 0), False, False, dt, {k: t for k in module.TOOL_IDS})
        m.update(0, o)
        try:
            state = m.update(0, o)
            print(label, dwell, dt, state)
            assert state.success == (label.startswith('old') and dt == 2.0)
        except OverflowError:
            assert label.startswith('old') and dt == 5e-324
            print(label, dwell, dt, 'OverflowError')
