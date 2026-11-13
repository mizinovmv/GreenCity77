# Issue 14 independent QA recheck: FAIL → Build

Tested product head `bb7438401485454179a385bbab4dc3c0f1c387a0`, 2026-11-13 UTC.
QA adds only tests/evidence. Original qa-v1 red witnesses and Builder evidence remain
unchanged. No children, installs, runtime/driver/global-permission/tunnel changes,
source asset writes, GPU stress or unrelated process interruption. Codex QA readiness
resolved; required skills read. Direct security review of complete product diff versus
origin/main: **0 retained security findings**, honoring explicit no-children scope.
No app verifier map; CLI/USD checks used. Screenshots intentionally omitted: no UI ACs.

## New finding: disabled joints receive a success report (High, AC2/4)

`scripts/import_green_robot.py:203` constructs Joint but never checks its effective
`physics:jointEnabled`. A copy with `left_thumb_intermediate_joint` disabled passes
all current mass/inertia/frame/axis/limit/mimic comparisons. This removes a physical
constraint from the robot; retaining its name and frames does not preserve the joint.
This is authored-data validation, independent of dynamic execution outside #14.

Independent edge probe: 15 of 16 corruptions rejected; **joint_disabled survives**.
Full command reproduction uses `disabled_joint.py`: after the real pinned importer
creates USD, set that joint's JointEnabledAttr to False, save, then call the unchanged
product audit. Result **exit 0**, `GREEN_USD_AUDIT_PASS`, conversion.json and matching
audit.pass. `witness_probe.py` separately reopens that retained USD, verifies every
input/output hash and sentinel, asserts effective jointEnabled is False, and observes
product audit.status=passed. Compact evidence: witness-summary.json and
conversion-results.json. Retained actual USD (outside Git):
`/home/mmv/isaac_lab_arena/issue14/qa-v2/disabled-joint/green_arena/green_arena.usda`.
Report SHA `3590fbc32a0b6d4787f72dc90bd85b6bdcddde7d93f63f6dafde00ea8f40db8a`.

Builder action: reject every effectively disabled source joint, including fixed joints;
add real-USD regressions for disabled fixed/revolute constraints. A corrupted conversion
must exit nonzero without report/sentinel. Do not repair this by enabling corrupt data
inside the audit. No product repair was made by QA.

## Prior defects independently reproduced and repaired

Original probe.py ran unchanged against old product f5647a8 + immutable v6: exit 1,
three survivors (disabled collision, mimic multiplier, kg=1000). Against current product
on both original v6 and Builder fresh USD: exit 0, all nine corruptions rejected.
Original shell probe with old documentation: exit 1, missing-both accepts. With current
documentation: exit 0, all seven cases correct. Retained gate-red/green.json and
red/green-v6/green-fresh-summary.json are fresh QA results, not copied Builder results.
The full seven-test suite ran in pinned runtime on QA's own fresh USD with no skips:
PASS, including proxy collisions/topology, schema/target/multiplier/offset errors and
0.5 rad versus 28.64788975654116 degrees. Optimized-Python local gate tests also pass.
Additional independent mutations reject kinematic root, disabled body, effort/velocity,
nonzero mimic offset and a wrong *existing* target, beyond the original nine cases.

## Literal AC results

- **AC1 PASS:** actual Green URDF SHA f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2;
  provenance/all mesh input hashes rechecked after runs. Pinned Sim6.2.0.0, importer
  3.11.12, Lab package28.0.0/source3.0.0. Heavy artifacts stay remote outside Git.
- **AC2 FAIL:** pristine v6, Builder fresh and QA fresh data pass independent inspection:
  106 bodies, 105 joints, 132 meshes, 58 enabled collisions including proxies, 12 exact
  authored mimics. Mass/COM/full-tensor maximum errors 4.60e-8 relative / 6.11e-9 m /
  5.74e-8 relative to largest tensor entry. Free dynamic root, units, all dependencies,
  collision bounds, frames/axes/limits and source mapping checked. New disabled-joint
  witness proves the audit can nevertheless certify a changed physical model.
- **AC3 PASS for normal conversion:** inspected Builder fresh digest 7e2d9339…a7949 and
  every manifest hash. QA fresh conversion exit0, report ffd9f7d9…b5d6c1, matching sentinel,
  interface USD a51a429f…b4c88. Exact hashes/options/packages in conversion-results.json.
  Own tmux/log/exit jobs below; immutable inputs unchanged. False success on disabled
  joint is the AC2/4 defect, not a digest mismatch.
- **AC4 FAIL:** existing input/settings/syntax checks pass, local suite 3 pass/4 explicit
  runtime skips, actual runtime suite all7 pass. Genuine mass corruption through main
  exits1 with no report or sentinel. However disabled-joint error is undetected.

## Reproduction and process record

Local tests: `python3 -m unittest discover -s tests -p test_import_green_robot.py` and
`python3 docs/super-board/runs/issue-14-qa-v1/gate_probe.py` (also PYTHONOPTIMIZE=1 suite).
Python compile, bash syntax of all added launchers/setup launcher, config JSON and
`git diff --check` pass. Original witnesses have no diff from tested head.

Remote root `/home/mmv/isaac_lab_arena/issue14/qa-v2/`; run.sh, convert.sh, verify.sh
capture each command's separate log and .exit. Existing jobs inspected first; three
owned sequential tmux sessions green-qa-v2-issue14, green-qa-v2-convert14,
green-qa-v2-verify14 completed; all exit results in conversion-results.json. Re-run in
new directories, using existing pinned runtime .venv, renderer-disabled importer and
CUDA_VISIBLE_DEVICES empty. run.sh invokes original probe on old/new products;
convert.sh runs fresh/mass-error/disabled-joint conversions; verify.sh runs seven
runtime tests and independent own-fresh/witness inspections. manifest.py rechecks all
hashes and missing failure artifacts. Raw logs and USD remain remote.

No claim of physics execution, Newton/PhysX mimic behavior, Arena embodiment/reset,
walking, collection or 100-environment validation; those remain #2/other cards.
PR exceeds the normal 400-line Review gate; no evidence removed, hidden or split to
bypass it. QA does not merge, mark Done, approve PR11/13, or watch PRs.

root-cause-hash: e9a1cd19671e (qa|test_assertion|; no stack frames: probe exits on JSON verdict)
