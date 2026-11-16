"""One bounded prospective velocity lineage; run inside dedicated remote tmux."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .evaluation import compare_frozen


PARENT_SHA = 'd9b6562b64752b92e083b5baf908994c742ac560ceffd96c9f122263c75c8714'


def main():
    repo, output, parent = map(Path, sys.argv[1:])
    output.mkdir(exist_ok=False)
    (output/'pid').write_text(str(os.getpid()))
    started = time.monotonic()
    record = dict(parent=str(parent), parent_sha256=PARENT_SHA, phases=[], stop=None,
                  maximum_new_updates=256, wall_budget_s=3600)
    status = 1
    process = None
    def save():
        record['wall_s'] = time.monotonic()-started
        (output/'progress.json').write_text(json.dumps(record, indent=2))
    try:
        assert hashlib.sha256(parent.read_bytes()).hexdigest() == PARENT_SHA
        baseline = None
        for completed, chunk in ((0, 0), (64, 64), (128, 64), (256, 128)):
            phases = [('train', chunk)] if chunk else []
            phases.append(('characterize', 0))
            for mode, updates in phases:
                remaining = int(3600-(time.monotonic()-started))
                if remaining < 90:
                    record['stop'] = 'wall budget before next phase'
                    return
                name = f'{mode}-{completed}'
                root = output/name
                command = ['bash', str(repo/'scripts/run_green_wheel_rl.sh'), '--mode', mode,
                           '--checkpoint', str(parent), '--matched_evaluation', '--wheel_control', 'velocity-v1',
                           '--safe_terminal', '--entropy_coef', '0', '--num_envs', '64',
                           '--iterations', str(updates or 1), '--trace_stride', '32', '--seed', '20261116',
                           '--visualizer', 'none', '--device', 'cuda:0', '--kit_args=--/renderer/activeGpu=0']
                entry = dict(name=name, command=command, wall_limit_s=min(2400, remaining-15))
                record['phases'].append(entry); save()
                environment = dict(os.environ, GREEN_RUN_ROOT=str(root),
                                   GREEN_WHEEL_WALL_SECONDS=str(entry['wall_limit_s']))
                with (output/(name+'.log')).open('w') as log:
                    process = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT,
                                               start_new_session=True)
                    entry['launcher_pid'] = process.pid; save()
                    next_check = 0.
                    while process.poll() is None:
                        if time.monotonic() >= next_check:
                            gpu = int(subprocess.check_output(['nvidia-smi', '--id=0', '--query-gpu=memory.used',
                                                              '--format=csv,noheader,nounits'], text=True).strip())
                            size = int(subprocess.check_output(['du', '-sb', str(output)], text=True).split()[0])
                            with (output/'resources.jsonl').open('a') as resource:
                                resource.write(json.dumps(dict(wall_s=time.monotonic()-started, gpu_mib=gpu,
                                                               output_bytes=size))+'\n')
                            if gpu >= 20480 or size >= 8*1024**3 or time.monotonic()-started >= 3590:
                                record['stop'] = 'resource/wall guard'
                                os.killpg(process.pid, signal.SIGTERM)
                                try:
                                    process.wait(timeout=10)
                                except subprocess.TimeoutExpired:
                                    os.killpg(process.pid, signal.SIGKILL); process.wait()
                                raise RuntimeError(record['stop'])
                            next_check = time.monotonic()+10
                        time.sleep(.5)
                    entry['exit'] = process.returncode
                process = None
                save()
                if entry['exit'] != 0:
                    record['stop'] = f'{name} failed; no restart'
                    return
                result = json.loads((root/'result.json').read_text())
                assert result['execution_error'] is None and result['reset_isolation'] is True
                if mode == 'train':
                    assert result['completed_updates'] == updates and result['checkpoint_compatibility']
                    parent = root/'checkpoint.pt'
                    entry['checkpoint_sha256'] = hashlib.sha256(parent.read_bytes()).hexdigest()
                    entry['updates'] = updates
                    entry['optimizer_steps'] = result['optimizer_steps']
                else:
                    report = json.loads((root/'characterization.json').read_text())
                    if baseline is None:
                        baseline = report
                    decision = compare_frozen(baseline, report)
                    entry['comparison'] = decision
                    if decision['stop']:
                        record['stop'] = 'prospective matched mean-policy regression resource gate'
                        status = 0
                        return
                save()
        record['stop'] = 'completed maximum new updates; #29 acceptance still open'
        status = 0
    except BaseException as error:
        record['error'] = repr(error)
        raise
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL); process.wait()
        save()
        (output/'exit.status').write_text(str(status)+'\n')


if __name__ == '__main__':
    main()
    raise SystemExit(int((Path(sys.argv[2])/'exit.status').read_text()))
