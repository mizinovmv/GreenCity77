# Independent QA — issue #2 / PR #16

Verdict: **PASS → Review**, tested product head `872927d58a1d9f999674f9ce037f0a22ed22cac1`.
QA adds tests and reproducible probes only; robot assets and product code are unchanged.
Readiness was hydrated for actual #2 / Codex QA and returned `ready=true` before writes.

| Literal AC | Independent evidence |
|---|---|
| Only robot assets, SHA256 and provenance | `check_lineage.py`, `lineage.txt`: 122 original source hashes, 103 copied meshes; 105 joint XML trees and 106 inertials identical. Visual/collision semantics identical after path normalization. Only empty world and its floating joint removed. All 105 conversion inputs and 10 outputs rehashed by real load_inputs. |
| Joints, axes, limits, mass/inertia; free base | Native 106 bodies / 53 DOFs, full body-name/inertial mapping, mass/COM/full rotated tensors and position/effort limits pass. Native joint frame rotations compared with URDF origin + axis-angle across all 53 DOFs: maximum matrix-entry error 0.000415921211 < .005. Source effort/velocity preserved, including 1e7 placeholders; these are not hardware ratings. |
| All visual/collision references resolve, errors visible | Immutable input/output hashes pass; actual USD composition and native spawn succeed; full unfiltered remote log retained. Missing-file and corruption negative tests pass. No missing/unresolved asset error lines found in log. |
| Separate Arena embodiment, build/reset/physics on mlrig | AssetRegistry green_challenge_joint → ArenaEnvBuilder.make_registered, two environments, free-base gravity/contact, finite joint/root/body state, selective reset all pass. `FREE_BASE_DROP [1.0908219814300537, 1.0908222198486328]`. `MIMIC_MAX_RESIDUAL_RAD 0.009898727759718895` < .05. `MIMIC_LEADER_MOVED_RAD [0.04997242987155914, 0.0499759241938591]`. |

## Fresh native run

Remote tmux `green-issue2-qa-independent-v1`; launcher pane PID109401, simulator PID109408 inspected terminal after completion. Remote root `/home/mmv/isaac_lab_arena/issue2/qa-independent-v1`; `native.exit=0`. `native.log` SHA256 `453bf5aae30187a634215415ea9f781887e2cccfd8741e207242668ae7bb45f1`. Raw simulation log remains remote, outside Git.
GPU0, PhysX, dt=.001, decimation/render_interval=33, solver32/4, renderer disabled, explicit EULA. Jobs and VRAM inspected before launch; >22GB free on GPU0. GPU1/shared runtime/source assets untouched.

Executed `source/green_arena/embodiment.py` SHA256 `d32cce0b30db15b7537379eb1c7bd60ea8072735829b2ec47d5987d91aa92954` and `inputs.py` `94589a92877c512e603310890862fa2db078807aad7fe4f6304d9d37d0956192` equal tested PR files and the previous immutable builder snapshot. Executed independent probe `888fe5725356f5d6727946519b3d54b1a0622add9b85b0bbfda7e066a4d1046d` equals adjacent `native_probe.py`. The original 195-step smoke is retained verbatim, followed by independent assertions.

Additional native probe: reset, drive all 10 mimic leaders by PD for 8 control steps, require positive measured motion >.005rad and zero contact. All 12 follower equations agree with URDF; maximum precontact residual 7.4505806e-09rad. Wrong gearing sign differs by at least 0.0893259495rad. For 8 nonzero-offset joints, wrong offset sign >.08rad, omitted offset >.04rad and extra rad→degree conversion >2rad. These witnesses use simulated DOFs, independent of the logging-only physx_mimic_coefficients helper. Body rotations independently test native axes/frames against URDF.

Reproduce on mlrig with a new scoped directory (never overwrite this snapshot): copy current green_arena plus adjacent native_probe.py into source/scripts, adapt adjacent launch.sh root, inspect jobs/VRAM, launch via remote tmux, inspect .log/.exit and process. Lineage: `ssh ml-rig python3 < docs/super-board/runs/issue-2-qa-v1/check_lineage.py`.

## Local and security

Local tests: `python3 -m unittest discover -s tests -p 'test_green_inputs*.py' -v` — 7/7 pass; see local-tests.txt. Three executable mutations rejected: bypass hashes, bypass audit sentinel, remove sorting for negative multiplier (compiled mutant). See mutation-witnesses.txt; mutations existed only in temporary copies. Shell syntax, Python compilation and git diff --check pass.

pr-security-review: **0 findings** across complete six-file product diff against fetched origin/main; trusted local CLI/env, no new network/auth/deserialization boundary. Per explicit no-children instruction, security and false-positive analysis performed in this QA worker.

Test gaps (not written): no hardware limit validation; no chained mimic fixture (actual robot has direct leader relations); native velocity cap buffer is not independently asserted (source XML equality and actuator configuration inspected). No UI changes, so screenshots intentionally omitted. No walking, factory collection, policy or 100-environment acceptance claim. Prior 240Hz failure and builder snapshots remain untouched.
