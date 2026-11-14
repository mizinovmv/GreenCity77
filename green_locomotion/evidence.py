"""First-episode evidence; simulation outputs stay outside Git."""
import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path


def verify_files(files):
    for name, digest in files.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Snapshot hash mismatch: {name}')


@dataclass
class Episode:
    start: tuple
    displacement: float = 0.
    elapsed: float = 0.
    contacts: list = field(default_factory=lambda: [0, 0])
    previous: tuple = (False, False)
    outcome: str = 'running'
    success: bool = False

    def step(self, position, contact, fallen, elapsed):
        if self.outcome != 'running':
            return
        self.elapsed = elapsed
        self.displacement = position[0] - self.start[0]
        for i in range(2):
            self.contacts[i] += int(contact[i] and not self.previous[i])
        self.previous = tuple(contact)
        if fallen or not all(math.isfinite(x) for x in position):
            self.outcome = 'fall'
        elif self.displacement >= 10. and min(self.contacts) >= 2:
            self.success = True
            self.outcome = 'success'


def write_report(output, checkpoint, handoff, results):
    checkpoint = Path(checkpoint).resolve()
    report = {'checkpoint': str(checkpoint), 'checkpoint_sha256': hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
              'physics_handoff': handoff, 'results': results}
    Path(output).write_text(json.dumps(report, indent=2))
    if len({r['seed'] for r in results}) < 3 or not all(r['success'] for r in results):
        raise RuntimeError('Multi-seed 10m acceptance failed; evidence retained')
