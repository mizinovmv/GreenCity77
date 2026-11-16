"""Reserve final evaluation time; persist only complete native optimizer updates."""
import os
from pathlib import Path
import tempfile
import time


class SafeTrainingStop(Exception):
    """Raised only after a completed update was durably checkpointed."""


def atomic_save(path, write):
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=path.name+'.', suffix='.tmp', dir=path.parent)
    os.close(descriptor)
    try:
        write(temporary)
        with open(temporary, 'rb') as stream:
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        Path(temporary).unlink(missing_ok=True)


class UpdateBoundary:
    def __init__(self, deadline, reserve=40., clock=time.time):
        self.deadline, self.reserve, self.clock = deadline, reserve, clock
        self.last = clock()
        self.longest = 0.
        self.completed_updates = 0

    def completed(self, save):
        now = self.clock()
        self.longest = max(self.longest, now-self.last)
        self.last = now
        self.completed_updates += 1
        if now + 1.5*self.longest + self.reserve >= self.deadline:
            save()  # A write failure propagates as failure, never a graceful exit.
            raise SafeTrainingStop('complete update saved before next rollout')


def admitted_updates(remaining, seconds_per_update, target):
    # Startup/close allowance120s, final eval+serialization240s; measured rate safety1.5x.
    available = remaining-360.
    return next((n for n in (64, 32) if n <= target and n*seconds_per_update*1.5 <= available), 0)
