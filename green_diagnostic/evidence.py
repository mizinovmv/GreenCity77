"""Audit native snapshots and retain the full batch denominator."""
import re
import numpy as np


def compare_neighbors(before, after, selected):
    errors = {}
    for name, value in before.items():
        value, actual = np.asarray(value), np.asarray(after[name])
        if value.shape != actual.shape:
            errors[name] = 'shape changed'
            continue
        if value.ndim:
            value, actual = np.delete(value, selected, axis=0), np.delete(actual, selected, axis=0)
        errors[name] = float(np.max(np.abs(value - actual), initial=0))
    return {'pass': all(v == 0 for v in errors.values()), 'max_errors': errors}


def contact_envs(actor0, actor1):
    return sorted({int(m.group(1)) for path in (actor0, actor1)
                   if (m := re.search(r'/envs/env_(\d+)/', path))})


def batch_result(rows, expected):
    if len(rows) != expected:
        raise ValueError('Missing native environment outcomes')
    successes = sum(bool(r['walking_success']) for r in rows)
    return {'num_envs': expected, 'successes': successes, 'success_rate': successes / expected,
            'all_walked_10m': successes == expected, 'outcomes': rows}


def separated_envelopes(lower, upper):
    """Conservative collision envelopes must have a strictly positive axis gap."""
    lower, upper = np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)
    if not np.isfinite(lower).all() or not np.isfinite(upper).all() or np.any(lower > upper):
        return False
    gap = np.maximum(lower[:, None] - upper[None, :], lower[None, :] - upper[:, None]).max(-1)
    np.fill_diagonal(gap, np.inf)
    return bool((gap > 0).all())
