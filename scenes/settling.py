"""Scoring of raw peak speeds accumulated across every link and dwell sample."""
import math


def motion_window_pass(peak_linear_angular, samples, dt):
    """Require a complete one-second window and strict raw limits on every link.

    Callers accumulate component-norm maxima at each actual physics substep;
    final-frame speeds alone cannot satisfy this contract.
    """
    if not math.isfinite(dt) or dt <= 0 or samples != math.ceil(1 / dt):
        return False
    return bool(peak_linear_angular) and all(
        len(pair) == 2 and all(math.isfinite(v) and v >= 0 for v in pair)
        and pair[0] < .01 and pair[1] < .05 for pair in peak_linear_angular
    )
