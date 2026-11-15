"""Physical rolling evidence predicates; accepts NumPy arrays or native Torch tensors."""


def rolling_mask(force_w, centre_speed, slip_speed, axle_z):
    """Loaded rolling on the horizontal floor; translation/air spin cannot pass."""
    normal_load = force_w[..., 2]
    return ((normal_load > 5.) & (centre_speed > .02) &
            (slip_speed < .5 * centre_speed) & (abs(axle_z) < .1))


def rolling_pass(samples):
    """Both hubs in every environment must independently exceed ten samples."""
    return bool(samples) and all(len(row) == 2 and all(n > 10 for n in row) for row in samples)
