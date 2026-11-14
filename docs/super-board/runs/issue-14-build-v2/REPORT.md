# Issue 14 Build rebuild: four QA findings repaired

Base: QA head `2345b4f376a8ba2616a0f4d0a068b54f794d8df6`. Original QA source/evidence is unchanged, including its FAIL verdict. No children, package/driver/tunnel/permission changes or unrelated process interruption. All remote jobs use the existing pinned venv and minimal renderer-disabled importer, serialized in owned tmux sessions.

## Product changes

1. Count only valid, active/defined/loaded, effectively enabled CollisionAPI geometry. Reject disabled shapes, including instance proxies, invalid mesh topology/points and orphan colliders; retain strict source count/type/bounds mapping.
2. Compare every source joint's mimic presence/schema, exact target, multiplier and offset; reject unexpected relations/coefficients. Audit all 12 authored relations. Omitted zero offset uses the schema's zero default; blocked offsets and missing multipliers reject. Revolute offsets convert URDF radians to USD degrees. No dynamics claim.
3. Require authored physical stage metadata, kg=1, metres=1 and Z-up, before numeric mass/inertia comparisons.
4. Documented shell gate requires successful nonempty file reads, a 64-character lowercase hexadecimal digest, its match to actual report bytes, valid JSON and `audit.status=passed`. Python assertions are not used, so optimization cannot disable the gate. Missing-both regression retained.

## Red before repair, green after

Remote root: `/home/mmv/isaac_lab_arena/issue14/rebuild-v2/`.
Run commands are retained there in `red14.sh`, `red-tests14.sh`, `run14v2.sh`, `tests14v2-final.sh`; copied code in `red-code/` and `code/`. Raw logs and heavy USD stay remote.

| Unchanged independent QA probe mutation | Red rejected | Green rejected |
|---|---|---|
| mass / COM / tensor / limit / axis / frame | yes (all six) | yes (all six) |
| mimic multiplier | no | yes |
| collisionEnabled=false | no | yes |
| kilogramsPerUnit=1000 | no | yes |

`red.exit=1`, `green.exit=0`; full results: [red-summary.json](red-summary.json), [green-summary.json](green-summary.json). Both execute the original QA `probe.py`, whose contents are unchanged.
Local original QA shell probe: exit 1 before, exit 0 after. Missing-both returned 0 before and 1 after; all other six original gate cases retain correct behavior. Results: [gate-red.json](gate-red.json), [gate-green.json](gate-green.json).
Expanded tests also retain empty files, matching digest for failed-status/invalid-JSON reports, disabled proxy geometry, invalid mesh topology, missing units, changed up-axis, missing/extra/changed mimic targets and coefficients. A copied in-memory source expectation with 0.5 rad offset accepts 28.64788975654116 degrees and rejects 0.5 degrees; immutable source files are never edited.
The expanded suite ran red before product repair (`red-tests.exit=1`, 15 failures plus one error because the old report lacked the new `mimics` mapping), then green (`tests-current.exit=0`, **7 tests**, no skips, `GREEN_USD_TESTS_PASS`). Logs remain remote.

## Fresh conversion and failure propagation

`fresh/green_arena/green_arena.usda` is a newly created actual USD, not an overwrite of v6 or QA artifacts. Own tmux: `green-import-green-rebuild14`; `fresh.log`, `fresh.exit=0`. Final tests use `green-import-tests-current-rebuild14`, `tests-current.log` / `.exit`.
Complete `fresh/conversion.json` + matching `fresh/audit.pass`: SHA256 **7e2d933957d70264bd1ff818d6c0ce69435502b2ee17b176e02e84d4326a7949**.
Interface USD SHA256: **a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88**.
106 links, 105 joints, 132 mesh prims, 58 enabled collisions, 12 authored mimics; all dependencies resolve. Independent numeric maxima: mass relative 4.60e-8, COM absolute 6.11e-9 m, tensor relative to largest component 5.74e-8. Mass units are 1 kg per stage unit.
The report records all input/output hashes, options, versions and per-collision/per-mimic mappings. Its script SHA256 is **f1d78991d689b5f1b458cfe7a9761f3ea2c5cb1594d6c6fe15d4bac634124c62**, matching this source and the remote script. Tests SHA256 **924933d0ef9ea1b9450761ad171e66c1c695660707fda2fe9ff5c2dd2ff4c161** also matches remote.
`failure14v2.py` is the original QA mass-corruption harness with only its converter path changed. It creates a separate `failure/` output: **failure.exit=1**, logged `ValueError: USD audit pelvis_link:mass: 42.0 != 11.0382`, no conversion.json or audit.pass. All original input hashes were rechecked after these runs and still match the approved provenance.

## Source verification and limits

Python compilation, local unittest (3 pass, 4 explicit runtime skips), original QA gate probe, optimized-Python gate regression, changed JSON parsing, documented/actual shell launcher syntax and `git diff --check` pass. Remote final suite passes all 7 tests. Manual Standards/Spec self-review follows the no-children instruction. Current-head independent QA/review must still run.
The PR exceeds 400 lines with retained QA evidence and these repairs. No evidence was removed, hidden, excluded or split to evade the Review merge gate; its size decision remains outstanding. Builder does not merge.
Authored USD validation only: dynamic mimic/PhysX/Newton execution, embodiment/reset, locomotion, collection and 100 environments remain outside #14 and unverified. PR11/13 approvals are not granted by this work.
