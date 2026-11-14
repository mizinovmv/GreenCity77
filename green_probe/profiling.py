"""Read-only timings around the unchanged adapter checks; no cached proof."""
from collections import defaultdict
from time import perf_counter
from green_task.scope import ClosedScopeCertificate

TIMINGS = defaultdict(lambda: dict(calls=0, seconds=0.))


def measured(name, function, *args, **kwargs):
    started = perf_counter()
    try:
        return function(*args, **kwargs)
    finally:
        TIMINGS[name]['calls'] += 1
        TIMINGS[name]['seconds'] += perf_counter() - started


class ProfiledCertificate(ClosedScopeCertificate):
    def inventory(self):
        return measured('certificate.inventory', super().inventory)

    def valid(self, env):
        return measured('certificate.valid', super().valid, env)
