"""Run QA tests against temporary mutants; never edit the working product file."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


root = Path(__file__).resolve().parents[4]
original = (root / 'scripts/prepare_green_robot.py').read_text()
mutants = [
    ('corrupt_copy_not_checked', 'if sha(target) != before[name]:', 'if False:',
     'test_corrupt_copy_never_publishes'),
    ('post_write_validation_not_checked',
     'if semantic(ET.parse(output).getroot()) != semantic(expected):', 'if False:',
     'test_post_write_validation_failure_never_publishes'),
    ('nonidentity_origin_accepted', 'if origin is not None and any(', 'if False and any(',
     'test_nonidentity_or_physical_world_is_rejected'),
    ('ambiguous_mesh_accepted', 'if len(candidates) != 1:', 'if False:',
     'test_ambiguous_mesh_is_rejected'),
    ('partial_directory_published_on_copy_error',
     'shutil.copy2(source / name, target)',
     'try:\n                shutil.copy2(source / name, target)\n'
     '            except OSError:\n                publish(stage, destination)\n                raise',
     'test_late_copy_failure_cleans_populated_staging'),
    ('axis_changed_in_model_and_product_oracle',
     "tree.write(output, encoding='utf-8', xml_declaration=True)",
     "robot.find('joint/axis').set('xyz', '0 0 1')\n"
     "        expected.find('joint/axis').set('xyz', '0 0 1')\n"
     "        tree.write(output, encoding='utf-8', xml_declaration=True)",
     'test_cli_preserves_exact_model_and_provenance'),
    ('destination_inside_source_accepted',
     'if destination.resolve().is_relative_to(source):', 'if False:',
     'test_destination_inside_source_is_rejected_without_writes'),
]
results = []
for name, old, new, test in mutants:
    assert original.count(old) == 1, name
    changed = original.replace(old, new)
    with tempfile.TemporaryDirectory(prefix='green-qa-mutant-') as temp:
        work = Path(temp)
        (work / 'scripts').mkdir()
        (work / 'tests').mkdir()
        (work / 'scripts/prepare_green_robot.py').write_text(changed)
        shutil.copy2(root / 'tests/test_prepare_green_robot_qa.py', work / 'tests')
        result = subprocess.run([sys.executable, '-m', 'unittest',
                                 'discover', '-s', 'tests', '-p', '*_qa.py', '-k', test, '-v'],
                                cwd=work, capture_output=True, text=True)
        print(f'=== {name}: exit {result.returncode} ===')
        print('\n'.join(line.rstrip() for line in (result.stdout + result.stderr).splitlines()))
        assert result.returncode != 0 and 'FAIL:' in result.stderr, name
        results.append({'mutant': name, 'test': test, 'exit': result.returncode,
                        'result': 'KILLED by assertion'})
print(json.dumps(results, indent=2))
