"""Explicit timeout-only frozen stand diagnostic; never a training contract."""


def diagnostic_horizon(args):
    seconds = args.diagnostic_stand_seconds
    if seconds is None:
        return 5.
    if (seconds not in (5., 20.) or args.mode != 'characterize' or
            not args.matched_evaluation or not args.support_critic or
            args.migrate_support_critic or args.num_envs != 8 or args.stage != 'stand' or
            args.seed != 20261116 or not args.checkpoint):
        raise ValueError('Stand diagnostic requires frozen support-v4 parent, training seed and eight environments')
    return seconds
