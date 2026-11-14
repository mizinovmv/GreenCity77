# Issue 14 — independent Super QA v3: PASS → Review

Tested product `a3dfb568e44038ce548812de5d6b570e8db397bf`. This commit adds only
QA witnesses/evidence; product files and all prior witnesses are unchanged.
Actual hydrated card #14 was QA; own Codex lane readiness resolved before writes.
Parent readiness and runtime results were context only: all verdicts below were
independently reproduced in `/home/mmv/isaac_lab_arena/issue14/qa-v3-independent`.
No children/watchers/merge, installs, shared-source/package/asset changes, tunnel
changes or unrelated process interruption. Renderer disabled, CUDA_VISIBLE_DEVICES
empty. Existing remote tmux/jobs inspected before launch; issue2 session left alone.

## Red/green witnesses

| Check | Prior source | Product a3dfb568 |
|---|---|---|
| Updated actual-USD mutation test, fixed + revolute | exit1, exactly 2 failing subtests (ValueError not raised) | Full 7-test runtime suite exit0, no skips |
| Full real importer + disabled fixed `pelvis_fixed` | exit0, report/sentinel emitted | exit1, `USD audit disabled joint: pelvis_fixed`, neither success file exists |
| Full real importer + disabled revolute `left_hip_pitch_joint` | exit0, report/sentinel emitted | exit1, `USD audit disabled joint: left_hip_pitch_joint`, neither success file exists |
| Original unchanged 9-mutation QA probe | f5647a8: exit1; disabled collision, mimic multiplier, kg=1000 survive | exit0, all 9 rejected |
| Original unchanged shell gate probe | f5647a8: exit1; missing-both incorrectly accepted | exit0, all 7 cases correct |
| Unchanged expanded edge probe | Previous v2 finding retained in history | exit0, all 16 corruptions rejected |
| Fresh unmodified full conversion + independent numeric/hash inspection | n/a | conversion exit0; independent probe exit0; manifest exit0 |

The prior joint source is `8eb9ebfc5e6c34882a37ce31fbf559e8a9349700`.
The test seam was explicitly requested: public audit on actual USD and full converter
with a single output mutation immediately before its unchanged audit. Each full
probe saves and reopens the emitted USD, checks schema and effective enabled=false,
then invokes product audit. It never enables/repairs data to obtain a pass.
`full_converter_probe.py` handles both joint types. `manifest.py` asserts expected
exit status, diagnostic, absent failure artifacts, all input/output hashes, success
sentinel, exact source-script hashes and red/green test results. Raw logs and USD
remain remote; compact results/hashes are in results.json and independent probe JSON.

## Literal acceptance results

- **AC1 PASS:** validate_input checks pinned URDF, provenance and every referenced mesh.
  Independent probes and manifest recheck immutable inputs after jobs. URDF SHA256
  `f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2`.
  Pinned importer 3.11.12, Sim6.2.0.0, Lab package28.0.0/source3.0.0; no installs.
- **AC2 PASS:** actual v6 and newly imported USD independently inspected: 106 bodies,
  105 joints, 132 meshes, 58 enabled collisions, 12 authored mimics. Original audit
  still compares free dynamic root, full tensors/COM/mass, frames, axes, limits,
  effort/velocity, collision count/type/bounds including proxies, physical metadata
  and resolved dependencies. Numeric max errors: mass relative 4.60e-8, COM 6.11e-9 m,
  tensor relative to max component 5.74e-8. Both disabled joint types now fail before
  any success artifacts; pristine composition including default-enabled joints passes.
- **AC3 PASS:** fresh conversion exit0 and independent verification exit0, matching
  report/sentinel digest `195b1d4d84fc2609cd6a0351811b7d7e944122411cacd1ff42a7bfa153fa02e3`.
  Product script SHA256 `b9eb3b912965a7f9e8fb6649d3c409c787ec0b482e22f0b31dca1201a346bae5`.
  Full options/packages/interface hashes are in results.json. Own remote tmux
  `green-qa-v3-independent14` and `green-qa-v3-verify14` completed, separate logs and
  exit artifacts preserved. No timeout inference or duplicate launch.
- **AC4 PASS:** local 3 tests pass/4 explicitly skipped runtime tests; optimized-Python
  suite same. Actual pinned-runtime suite all7 pass without skips. Original and
  extended shell gates reject errors; syntax of every PR-added Python/shell/JSON,
  setup shell, prepare script/config and git diff checks pass. Disabled-joint main
  failures prove nonzero/no success files on actual importer output.

## Reproduce

Local tests: `python3 -m unittest discover -s tests -p test_import_green_robot.py`

Also run `PYTHONOPTIMIZE=1 python3 -m unittest discover -s tests -p test_import_green_robot.py`
and `python3 docs/super-board/runs/issue-14-qa-v1/gate_probe.py`.

Remote Python is `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`.
`run.sh` and `verify.sh` preserve exact command lines and log/exit paths. For a new run,
use a NEW external directory and substitute its path in both launchers; never rerun
conversions into existing outputs. Stage `git show a3dfb568:scripts/import_green_robot.py`
as fixed.py; `git show 8eb9ebfc:scripts/import_green_robot.py` as both prior.py and
scripts/import_green_robot.py; `git show f5647a8:scripts/import_green_robot.py` as original.py.
Copy current tests/test_import_green_robot.py, docs/green-usd-conversion.md into matching
subdirectories, unchanged qa-v1/probe.py and qa-v2/edge_probe.py, plus this directory's
full_converter_probe.py/manifest.py/run.sh/verify.sh. Inspect jobs, check bash syntax,
launch run.sh in own remote tmux and inspect done/exits before launching verify.sh.
The old shell result is produced by unchanged qa-v1/gate_probe.py with only its doc
path redirected to `git show f5647a8:docs/green-usd-conversion.md`; probe logic unchanged.

## Coverage, security and routing

Did: pr-security-review **0 retained findings** after direct full product diff review
against fetched origin/main; filtering performed personally per explicit no-children
instruction. CLI paths/arguments are trusted, fingerprinted local robot input; no new
network/auth surface, unsafe shell interpolation or executable deserialization found.
Standards: no new blocking violation; Spec: all four issue14 ACs verified. No product
changes by QA and no weakening/removal of previous regression criteria. No relevant
project verifier map exists (only generic templates); ordinary CLI/USD tests used.
Test gaps (not written): dynamic mimic behavior, Arena registration/reset, walking,
collection and 100env are outside issue14; they remain unverified, not implied by
these authored-USD checks. No UI ACs, so screenshots intentionally omitted.
PR exceeds 400 lines; retain all evidence, Review must apply its normal merge gate.
PASS routes QA → Review only; no approval of PR11/13, no merge or Done claim.
