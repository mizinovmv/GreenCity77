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
from .lifecycle import admitted_updates


PARENT_SHA = '52ca22822dec487f69822955d95f3e0061676b716ea047c071df46f4d078a5a9'


def main():
    repo, output, parent = map(Path, sys.argv[1:])
    output.mkdir(exist_ok=False)
    (output/'pid').write_text(str(os.getpid()))
    started = time.monotonic()
    record = dict(parent=str(parent), parent_sha256=PARENT_SHA, phases=[], stop=None,
                  maximum_new_updates=256, wall_budget_s=4200, final_reserve_s=240, completed_new_updates=0, saved_new_updates=0)
    status = 1
    process = None
    def save():
        record['wall_s'] = time.monotonic()-started
        (output/'progress.json').write_text(json.dumps(record, indent=2))
    try:
        assert hashlib.sha256(parent.read_bytes()).hexdigest() == PARENT_SHA
        baseline = None
        rate = 14.
        completed = 0
        def schedule():
            yield 0, 0
            while completed < 256 and not record.get('training_stopped'):
                chunk = admitted_updates(4200-(time.monotonic()-started), rate, min(64, 256-completed))
                if not chunk:
                    record['stop'] = 'remaining budget reserved for final frozen evaluation'
                    break
                yield completed+chunk, chunk
        for planned, chunk in schedule():
            phases = [('train', chunk)] if chunk else []
            if not chunk or planned in (64, 128, 256):
                phases.append(('characterize', 0))
            if not chunk:
                phases.extend([('smoke-stop', 2), ('smoke-resume', 1)])
            for mode, updates in phases:
                remaining = int(4200-(time.monotonic()-started))
                if remaining < 240:
                    record['stop'] = 'wall budget before next phase'
                    return
                name = f'{mode}-{planned}'
                root = output/name
                command = ['bash', str(repo/'scripts/run_green_wheel_rl.sh'), '--mode', 'train' if mode.startswith('smoke') else mode,
                           '--checkpoint', str(smoke_parent if mode == 'smoke-resume' else parent), '--matched_evaluation', '--wheel_control', 'velocity-v1',
                           '--safe_terminal', '--entropy_coef', '0', '--num_envs', '2' if mode.startswith('smoke') else '64',
                           '--iterations', str(updates or 1), '--trace_stride', '32', '--seed', '20261116',
                           '--visualizer', 'none', '--device', 'cuda:0', '--kit_args=--/renderer/activeGpu=0']
                if mode == 'smoke-stop':
                    command += ['--training_deadline_epoch', str(time.time()-1)]
                if mode == 'train':
                    command += ['--training_deadline_epoch', str(time.time()+remaining-240)]
                entry = dict(name=name, command=command, wall_limit_s=min(2400, remaining-15),
                             planned_updates=updates, started_wall_s=time.monotonic()-started)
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
                            if gpu >= 20480 or size >= 8*1024**3 or time.monotonic()-started >= 4190:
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
                if mode.startswith('smoke'):
                    assert result['completed_updates'] == result['saved_updates'] == 1
                    assert result['checkpoint_compatibility'] and result['safe_budget_stop'] == (mode == 'smoke-stop')
                    smoke_parent = root/'checkpoint.pt'
                    entry['updates'] = 1
                    entry['checkpoint_sha256'] = hashlib.sha256(smoke_parent.read_bytes()).hexdigest()
                elif mode == 'train':
                    assert 0 < result['completed_updates'] <= updates and result['checkpoint_compatibility']
                    assert result['saved_updates'] == result['completed_updates']
                    completed += result['completed_updates']
                    record['completed_new_updates'] = completed
                    record['saved_new_updates'] = completed
                    rate = max(rate, (time.monotonic()-started-entry['started_wall_s'])/result['completed_updates'])
                    parent = root/'checkpoint.pt'
                    entry['checkpoint_sha256'] = hashlib.sha256(parent.read_bytes()).hexdigest()
                    entry['updates'] = result['completed_updates']
                    entry['safe_budget_stop'] = result['safe_budget_stop']
                    entry['optimizer_steps'] = result['optimizer_steps']
                    if (result['safe_budget_stop'] or not admitted_updates(
                            4200-(time.monotonic()-started), rate, min(64, 256-completed))):
                        if len(phases) == 1:
                            phases.append(('characterize', 0))
                        record['training_stopped'] = True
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
        record['stop'] = record['stop'] or 'safe completed-update budget boundary; #29 acceptance still open'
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
