# Issue 14 independent QA: FAIL → Build

Inspected product head `f5647a8b6840bd0645051a42dfbb266c9b687575` on 2026-11-13 UTC.
Only tests and evidence were added by QA. No product repair, installs, driver/runtime changes,
source-asset writes, unrelated process interruption or tunnel changes. No children.
Readiness: Codex QA required skills resolved. Security diff review against origin/main:
`pr-security-review: 0 findings`; performed directly under the explicit no-children instruction.
No app verifier map exists; ordinary CLI/USD checks used. Screenshots omitted: no UI ACs.

## Findings requiring Builder changes

1. **High, AC2/4:** `scripts/import_green_robot.py:105` counts CollisionAPI prims without
   checking effective collisionEnabled. On a copy of actual v6, set one non-proxy shape's
   `physics:collisionEnabled=false`: audit still returns passed. Existing test removes the
   prim instead. Require every source collision to map to an enabled, valid collision.
2. **High, AC2/4:** `scripts/import_green_robot.py:208` finishes joint comparison without
   auditing mimic relations, multiplier or offset. Setting actual
   `left_thumb_intermediate_joint.newton:mimicCoef1=0` passes. Compare all 12 authored
   mimic targets/coefficients with the URDF (offsets convert radians to degrees).
   This is authored-data validation; dynamic mimic behavior remains outside #14.
3. **High, AC2/4:** `scripts/import_green_robot.py:94` checks metres but omits mass units.
   Change stage kilogramsPerUnit from 1 to 1000: numeric masses/inertias still pass,
   although their physical meaning changes. Require correct mass units as well.
4. **High, AC3/4:** `docs/green-usd-conversion.md:15` accepts an existing empty output
   directory when both conversion.json and audit.pass are missing: both command
   substitutions return empty strings, test succeeds (exit 0). Require successful file
   reads and a nonempty valid digest; retain the missing-both regression. This recreates
   the documented v3 failure-artifact pattern, independently of the repaired Python exit.

## Actual evidence and acceptance

AC1 passes: actual pinned importer 3.11.12; script SHA matches PR; input/provenance/all
mesh hashes and output manifest verified, artifacts outside Git. Source URDF remains
`f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2`.
AC2 partial: v6 report digest matches the supplied `88c43e…d2e59` and audit.pass.
Independent inspection confirms 106 bodies, 105 joints, 132 meshes, 58 enabled collisions
and 12 correct authored mimic relations. Independent mass/COM/full-tensor checks have
maximum errors 4.60e-8 relative / 6.11e-9 m / 5.74e-8 relative to largest tensor component.
These are consistent with Float32; no physical parameters were rewritten.
The product audit executed on actual v6 checks frames/axes/limits/free root, all dependency
resolution and source collision mappings, including instance proxies. Mutations of mass,
COM, full tensor, axis, frame and limit are rejected; the three mutations above escape.
AC3 partial: own renderer-disabled tmux jobs/logs/exit artifacts under remote
`/home/mmv/isaac_lab_arena/issue14/qa-v1/`. Fresh conversion exit 0 with matching sentinel;
report digest in conversion-results.json. Genuine mass corruption immediately before
main's audit exits 1 with ValueError, no report/sentinel. Immutable inputs rechecked after.
AC4 fails: local existing suite 2 pass/2 runtime skips; independent real-runtime probe
exit 1 (three survivors). Shell probe exit 1 (missing-both survivor); other five invalid
gate cases reject. Python compile, launcher bash syntax, config JSON and diff checks pass.

## Reproduce

Local: `python3 -m unittest discover -s tests -p test_import_green_robot.py`.
Local failing witness: `python3 docs/super-board/runs/issue-14-qa-v1/gate_probe.py`.
Remote failing witness, in own tmux with logs/exit, using the pinned runtime venv:
`.venv/bin/python -u /absolute/checkout/docs/super-board/runs/issue-14-qa-v1/probe.py /absolute/checkout/scripts/import_green_robot.py /home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf /home/mmv/isaac_lab_arena/issue14/audited-v6/green_arena/green_arena.usda /new/summary.json`.
The probe verifies original hashes, inspects originals read-only and mutates temporary copies.
Captured commands for fresh conversion/failure propagation: convert.sh and failure.py;
use a new QA output directory on rerun. Raw logs/USD stay remote, compact results committed.
Product gaps above are retained red witnesses, not passing tests. Fresh full verification
is required after Builder repairs. PR size exceeds 400 lines with QA evidence; the normal
Review merge gate must handle that openly, without hiding tests or splitting evidence.

Dynamic physics, PhysX/Newton execution, embodiment/reset, walking, collection and 100
environments remain explicitly unverified (#2/other cards). PR11 is not merged by this QA.
