# Issue 5 independent QA v1 — PASS, hand off to Review

Tested Builder head: `8a69324f4f0a5fc1176e91823d6ad401697b40c1` (2026-11-14).
Stack retained: PR17 → PR21 (`t3/green-standing-curriculum`) → PR22
(`t3/green-original-wbc`). QA adds tests/evidence only. No merge or Done decision.

Read current issue 5 AC/raw diff before Builder's report. Original Green WBC reuse
is explicitly authorized by the user; the stale prohibition in this checkout's
AGENTS does not override that authorization. Other policies/scenes/runtime remain
excluded. Effective supervising config is the project-root config (auto, cap 0),
not this older checkout's cap 400. Codex QA skill-readiness passed; all resolved
instructions loaded. Security pass performed in this lane without children,
following the user's explicit no-child restriction. No exploitable findings.
Only an optional verifier template exists; no mapped project-verifier pass claimed.

## Per-AC result

| Current issue AC | Result and independently checked witness |
|---|---|
| Actual Green, authorized original WBC, no renamed G1 | PASS. Audited-v6 USD/URDF pins, frozen embodiment/source pins, native 106 bodies/53 DOFs/41 leaders/12 mimics. Original ONNX/config pins checked by loader. Fresh unmodified-source inference capture and all six WBC tests passed on pinned mlrig Python. Numerical port only in rollout; old Python loaded only in parity reference. |
| Dynamic free-base 10 m, no root writes/support/gravity disabling | PASS for seeds 17/43/91 using retained native r69/r70. Raw 20 ms traces checked end to end against their SHA256; no reset or discontinuity while walking or handoff. All `write_root_*` entrypoints guarded after initial resets. Source has no external-force/support/gravity-disabling path. Native free-base assertion, audited asset, contact/unload/landing and measured root movement support physical gait. Selected initial reset occurs after completed handoff, not to advance distance. |
| Time/displacement/foot contact/falls across multiple seeds | PASS. Raw contact forces, foot link poses and every recorded step independently cross-checked, not just result booleans or displacement. See below. No fallen/nonfinite episode; native gates true. Video hash/frame metadata inspected; full robot and feet visible in the 10 s frame. |
| Reproducible controller/version/config/command; remote job discipline | PASS. `artifacts.json` pins results/traces/source manifests/commands. Remote source manifests revalidated. r69 PIDs 400421/400422 absent, exit 1; r70 PIDs 406743/406744 absent, exit 0. Frozen model and source remain external. No training claimed or required. Existing issue19 QA process left untouched; no simulator job launched by this QA. |

## Native evidence and coverage across versions

All raw artifacts remain on mlrig under
`/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69` and `...-r70`.
Local inspection copies are in `/tmp/issue5-independent-qa`, outside Git.

| Seed/run | 10 m crossing s | Final displacement m | L/R landings | Alternations | Minimum clearance / unload |
|---|---:|---:|---|---:|---|
| 17/r69 | 22.68 | 10.08572197 | 35/35 | 69 | 15.975 mm / 100 ms |
| 43/r69 | 22.60 | 10.08181071 | 35/34 | 68 | 15.781 mm / 120 ms |
| 91/r70 | 22.64 | 10.12430000 | 35/35 | 69 | 15.524 mm / 100 ms |

First lift is 2.66 s; last landings 22.88/22.96/23.08 s. All recorded swing
intervals show unloaded foot forces ≤5 N, then landing >5 N. Independent
foot-pose ground reference confirms ≥15 mm rise. Maximum 20 ms root x change is
0.01161 m. Minimum trunk height ≥0.86441 m, maximum tilt ≤0.11746 rad.
Peak mimic residual r69/r70: 3.700e-7 / 3.640e-7 rad. No position-limit clips.
The seed43 final trace above is later than its completed-handoff snapshot
(10.08096743 m); both numbers have explicit distinct sampling times.

r69 remains a FAILED overall run (exit 1, walking_acceptance false), with no native
selected-reset result. Its old extra handoff oracle required positive movement.
At the actual seed17 handoff, shoulder delta is −0.03410302 rad toward the
issued WBC target (final tracking error −0.01287858); wrist delta +0.07460781,
error +0.00121346. Current gate accepts either motion direction plus <0.05 rad
tracking, rejects frozen joints/bad tracking; tests preserve that witness. This
establishes tracking, not proof that motion alone was caused by the new reference.

r70 is an actual native terminal PASS for seed91: 1207 controls/24.14 s,
1.5 s same-episode handoff, deltas 0.03673797/0.08204705 rad,
tracking errors −0.01802713/+0.00089532 rad. After completion, selected env0
reset to a NEW seed17 episode left env1 root pose/velocity/joint q/dq exactly
unchanged (all four maximum errors 0); controller commands/actions/last_obs/
last_target/direct buffers exactly unchanged. No rollout steps are taken in that
new episode and they are not included in the 10 m proof.

r70 matches ALL 19 current runtime/launcher files byte for byte. r69 matches
18/19; the sole difference is `probe_wbc.py`. Its diff adds seed selection,
corrected handoff scoring, optional unused visual callback and corresponding
completion/reset bookkeeping. The WBC, model, dynamics, full robot, contact sampler,
gait scorer, target driver and launcher are unchanged. Default seeds17/43 use
identical pre-handoff commands and physics. Thus fresh independent native-trace
and source-hash audit covers the current head; repeating unchanged heavy 10 m
physics was not necessary. This QA did not replace that evidence with a 7 s
smoke or CPU inference, and does not label the historical runs fresh QA rollouts.

## Native API/profile fidelity and provenance

Runtime `SOURCE_REVISIONS`: Arena `12dd2bd73077ac3dd842202c74b152596a806014`,
Lab `e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4`; Lab root VERSION 3.0.0,
package metadata convention 28.0.0, locked Sim 6.2.0.0. Read installed Arena
README/author-environment skill and relevant current native actuator code.
Composition uses the frozen accepted Green embodiment with native joint actions,
contact sensor, PhysX/free base and explicit IdealPD actuator; no SDK inventory gate.

Frozen dependency source pins: embodiment
`d32cce0b30db15b7537379eb1c7bd60ea8072735829b2ec47d5987d91aa92954`,
inputs `94589a92877c512e603310890862fa2db078807aad7fe4f6304d9d37d0956192`.
USD `a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88`,
URDF `f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2`.
Native result contains all105 cooked joint frames; asset loader checks conversion,
input/output and geometry hashes. This is the accepted full robot foundation,
not an independent new certification of every mesh or hardware inertia.

Original ONNX `2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75`,
config `3f69ace3e5fe65b59499b579d12376229942a2d08388e97efe3fb0942a9bdfb7`.
25 body channels plus 16 direct wrist/finger leaders; knee_crank→knee_pitch
mapping occurs BEFORE gain lookup. Open q/dq/targets stay joint-space; commander
ankles retain M2J. Cadence .005×4 source → .001×20 native (20 ms); legacy wrapper
250 Hz is not treated as training certification. No new training claim.

Independently read original `robots/green/dependencies/cfgs/green_full.interface.json`,
SHA256 `f2dcea5cc3b6fa0bebb1b55b84bcb2de72d58ce4f2508360b2083db3de036568`.
All41 leader effort/speed/rotor entries agree with that numerical model and the
explicit open-ankle reflection (2u/2b effort, inverse speed, 2u²/2b² rotor),
u=.957,b=.826. Native buffers agree within 1e-5 float tolerance. Leader effort
8.5–380 Nm, speed25–175.545 rad/s, rotor .005–.32256. These are simulation
parameters, not thermal limits or certified motor ratings; no thermal model is
asserted. Passive zero-drive mimic followers are not commanded with URDF 1e7
placeholder effort. Independent open-joint caps do not certify a coupled motor
box. Source interface confirms wrist rotor .005 (different from MJCF .0402),
Coulomb/viscous constants, equal breakaway/Coulomb and breakaway velocity .2.
PD gains come from the pinned WBC config. Native diagnostic validates explicit
PD gains/rotor; original interface confirms direct wrist/finger gain defaults.

## Tests and rerun commands

Local tests: `python3 -m unittest discover -s tests -p 'test_*.py' -v`

Actual local result: 36 tests, 4 external-artifact skips, no failures (33 before
QA's three new boundary tests). Builder's prose said41; this report records the
actual count for the exact command above. New tests cover <66 ms unload,
<15 mm rise and pending-swing isolation across a new episode. Isolated source
mutations lowering each threshold were killed; no product mutation committed.
See `local-tests.log`, `mutations.log`.

Pinned-runtime external tests (from exact-head frozen QA source snapshot):

```bash
cd /home/mmv/isaac_lab_arena/issue5/qa-independent-8a69324/source
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
GREEN_WBC_FREEZE=/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114 \
GREEN_WBC_PARITY=/tmp/green-old-wbc-source-parity-fixture-v2.json \
/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python \
-m unittest discover -s tests -p test_old_wbc.py -v
```

All6 pass, no skips. Correct root v2 fixture SHA
`a84fc55239f9b4323e915ef80cb4952af179021c08e97d514bcf95bd4bbdb856`;
v1 was not used. Separately executed `scripts/green_wbc_parity.py` against the
frozen unmodified original Python, capturing actual model.run inputs; fresh
fixture `/home/mmv/isaac_lab_arena/issue5/qa-independent-8a69324/parity-fresh.json`
SHA `06e6a5f75f424bf34bb76dce33453aeb58645b4354413344bdcc7a4f3e8961e0`.
All6 tests pass again with GREEN_WBC_PARITY pointing there (8 sequential rows,
both conventions, FP32 atol2e-6; exact unreset mutable buffers). Logs retained.

Independent retained-trace/native-profile audit, including raw force/lift/landing,
same-episode handoff, model counts, all41 native effort/speed/rotor values,
source coverage and selected native reset:

```bash
python3 docs/super-board/runs/issue-5-qa-v1/audit_traces.py /tmp/issue5-independent-qa
```

External root contains r69/r70 pinned files plus original numeric
`green_full.interface.json`; all hashes enforced by the script. Actual PASS.
All PR-changed Python parsed, shell launchers `bash -n`, JSON decoded; PASS.
`git diff --check` PASS. No new dependency installation or version upgrade.

## Security, test gaps and scope limits

`pr-security-review: 0 findings` after full PR-base diff/data-flow inspection.
No exposed service/auth boundary is added. YAML uses safe_load, model is pinned,
freeze bundle paths are confined, launcher arguments quoted; CLI/env/file paths
are trusted operator inputs. No child agent or agent CLI used.

Test gaps (not written): multi-seed 100-physical-environment rollout, full factory
collection/release/settling and thermal hardware behavior are not covered by this
card. 100-row CPU inference is numerical isolation only. Manipulation integration
must retain full41-target ownership, 20 ms timing and physical contact/release
checks; issue19R1 and presentation issue23 remain separate. No new High test gap
requiring product changes found in issue5's scope.

Non-visual controller ACs: no screenshot table committed intentionally; raw videos
and extracted native frames remain outside Git per project instructions.
r70 video SHA `6d7fa1dcdfa1c0f6e66e99e6a95efc5228f8d7b87803c28521ef703c6151f27a`,
603 frames,640×480,25fps,24.12s; frame at10s inspected. Presentation is not certified.
QA PASS → Review only. Overall four-tool/100-environment goal remains OPEN.
