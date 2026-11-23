"""Show the state of a unified training run and its readiness for physical tasks in the city scene.

Usage on mlrig: python3 -m green_train.monitor <GREEN_RUN_ROOT> [--json]
Only the standard library is used, so the system python works while training is running.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

STALE_SECONDS = 600
ITERATION = re.compile(r'Learning iteration\s+(\d+)/(\d+)')


def process_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def run_state(root):
    """Return the run status from the launcher files; a missing exit file alone never means success."""
    root = Path(root)
    state = {'root': str(root), 'exit': None, 'pid': None, 'alive': False, 'iteration': None, 'iterations': None}
    exit_file, pid_file, log = root / 'exit.status', root / 'pid', root / 'train.log'
    if exit_file.exists():
        state['exit'] = int(exit_file.read_text().strip() or -1)
    if pid_file.exists():
        state['pid'] = int(pid_file.read_text().strip())
        state['alive'] = process_alive(state['pid'])
    if log.exists():
        with log.open('rb') as handle:
            handle.seek(max(0, log.stat().st_size - 200_000))
            matches = ITERATION.findall(handle.read().decode(errors='replace'))
        if matches:
            state['iteration'], state['iterations'] = (int(value) for value in matches[-1])
    if state['exit'] is not None:
        state['status'] = 'finished' if state['exit'] == 0 else f'failed ({state["exit"]})'
    elif state['alive']:
        state['status'] = 'running'
    elif state['pid'] is not None:
        state['status'] = 'stopped without exit.status'
    else:
        state['status'] = 'not started'
    return state


def load_metrics(root):
    path = Path(root) / 'model' / 'metrics.json'
    if not path.exists():
        return None
    report = json.loads(path.read_text())
    report['age_s'] = time.time() - report.get('updated_unix', 0.)
    return report


def format_value(value):
    if value is None:
        return '—'
    return f'{value:.0f}' if abs(value) >= 100 else f'{value:.3f}'


def render(state, report):
    lines = [f"Запуск: {state['root']}", f"Состояние: {state['status']}"
             + (f", итерация {state['iteration']}/{state['iterations']}" if state['iteration'] is not None else '')]
    if report is None:
        lines.append('Метрик пока нет: model/metrics.json появляется после первых 240 шагов управления.')
        return '\n'.join(lines)
    stale = ' (давно не обновлялись)' if report['age_s'] > STALE_SECONDS and state['status'] == 'running' else ''
    lines.append(f"Готовность к задачам города: {report['ready']} из {report['total']} проверок{stale}")
    episodes = report.get('episodes', {})
    lines.append('Эпизоды по навыкам: ' + ', '.join(f'{name} {count}' for name, count in episodes.items()))
    marks = {'pass': 'OK', 'fail': 'НЕТ', 'pending': '…'}
    lines.append(f"{'навык':<11} {'метрика':<15} {'значение':>9} {'цель':>11}  итог")
    for check in report['checks']:
        target = f"{check['op']} {format_value(check['threshold'])}"
        lines.append(f"{check['skill']:<11} {check['metric']:<15} {format_value(check['value']):>9} {target:>11}  {marks[check['status']]}")
    failing = [check for check in report['checks'] if check['status'] == 'fail']
    if failing:
        lines.append('Не выполнено: ' + '; '.join(f"{c['skill']} {c['metric']} ({c['source']})" for c in failing[:8]))
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('run_root')
    parser.add_argument('--json', action='store_true', help='print one machine-readable object')
    args = parser.parse_args(argv)
    state, report = run_state(args.run_root), load_metrics(args.run_root)
    if args.json:
        print(json.dumps({'state': state, 'metrics': report}, ensure_ascii=False))
    else:
        print(render(state, report))
    return 0 if not state['status'].startswith('failed') else 1


if __name__ == '__main__':
    sys.exit(main())
