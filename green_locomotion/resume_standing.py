"""Resume an explicitly recorded OWN full-Green checkpoint into standing curriculum."""
import argparse
import json
from pathlib import Path
import sys
from .evidence import verify_files


def owned_checkpoint(filename):
    manifest = json.loads(Path(filename).read_text())
    if (not manifest.get('origin_run', '').startswith('OWN fresh')
            or manifest.get('full_model') != [106, 53, 41]):
        raise ValueError('Expected explicit OWN fresh full-Green lineage')
    checkpoint = Path(manifest['own_checkpoint']).resolve()
    verify_files({str(checkpoint): manifest['checkpoint_sha256']})
    return checkpoint


def validate_environment_count(count):
    if not 1 <= count <= 256:
        raise ValueError('Outside the measured 1..256 environment resource plan')


def native_arguments(manifest, arguments):
    reserved = ('--checkpoint', '--task', '--external_callback')
    if any(a.startswith('--') and any(r.startswith(a.split('=')[0]) or a.split('=')[0].startswith(r)
                                      for r in reserved) for a in arguments):
        raise ValueError('Task and checkpoint come exclusively from the OWN manifest')
    for index, argument in enumerate(arguments):
        if argument == '--num_envs':
            validate_environment_count(int(arguments[index + 1]))
        if argument.startswith('--num_envs='):
            validate_environment_count(int(argument.split('=')[1]))
    checkpoint = owned_checkpoint(manifest)
    return arguments + ['--external_callback', 'green_locomotion.standing_task.register',
                        '--task', 'Green-Stand-Pilot-v0', '--checkpoint', str(checkpoint)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume_manifest', required=True)
    args, remaining = parser.parse_known_args()
    native = native_arguments(args.resume_manifest, remaining)
    from .handoff import load_handoff
    load_handoff()
    from isaaclab_rl.entrypoints import run_train_cli
    sys.argv = [sys.argv[0], *native]
    run_train_cli()


if __name__ == '__main__':
    main()
