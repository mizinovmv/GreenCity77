"""Resume OWN lineage into a bounded forward pilot using the pinned native trainer."""
import argparse
import sys
from .resume_standing import native_arguments as standing_arguments


def native_arguments(manifest, arguments):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--max_iterations', type=int)
    limits, _ = parser.parse_known_args(arguments)
    if limits.max_iterations is None or not 1 <= limits.max_iterations <= 30:
        raise ValueError('Forward pilots require explicit 1..30 updates')
    # Reuse the manifest/digest/resource/override guard; task selection stays internal.
    result = standing_arguments(manifest, arguments)
    result[result.index('green_locomotion.standing_task.register')] = 'green_locomotion.forward_task.register'
    result[result.index('Green-Stand-Pilot-v0')] = 'Green-Forward-Pilot-v0'
    return result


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
