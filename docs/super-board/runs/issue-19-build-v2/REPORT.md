# R1 — check the controller entrypoint before any target evaluation

The palm rollout evaluated `port.targets(observation)` before calling the checked
`OwnedJointDriver.step`. A replaced callable therefore ran once before rejection.
The rollout now calls the checked driver once, then copies the joint-position
term's actual `processed_actions` for the following IK observation. No controller
call occurs before certificate validation, and no second inference is needed.
The pinned Lab joint-position term exposes these processed physical targets.

Validation on pinned mlrig Python, without starting a simulator:

- The new regression executes the actual production call expressions. Against the
  old r52 script it fails with exactly one `unreviewed` call; against this script
  it passes with zero replacement calls and zero environment steps.
- Three scope tests PASS, including one allowed evaluation, actual processed
  targets, and detached-copy isolation.
- All 22 prior QA tests PASS against the changed modules. There are 24 unique
  tests including the two additions; the existing scope test appears in both runs.
- Python compilation and `git diff --check` PASS.

Commands and red/green snapshots are under
`/home/mmv/isaac_lab_arena/issue19/r1-fix-cpu`. The prior 22-test command is unchanged
except that its PYTHONPATH starts with that directory's `source`; the new scope
command is:

```sh
cd /home/mmv/isaac_lab_arena/issue19/r1-fix-cpu/source
PYTHONPATH=.:/home/mmv/isaac_lab_arena/issue4/r12/source OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python -m unittest discover -s tests -p test_green_scope.py -v
```

This changes production bytes. Historical native positives remain evidence for
their executed snapshots; they do not prove this new exact head. Independent QA
must replay the fixed path before independent Review and automatic merge.
No pickup, walking, four-tool collection or100-env completion is asserted here.
