# Independent QA: issue 19 / PR20

Verdict: **PASS → Review**, 2026-11-14. Builder production head inspected and replayed:
`e2a63cbf8ac9ac4690d88b215eeec77de141142e`. This QA commit adds tests and evidence instructions only;
all 17 Builder Python files remain byte-identical. No merge or Done action by QA.

Issue: https://github.com/mizinovmv/isaac-lab-arena/issues/19
PR: https://github.com/mizinovmv/isaac-lab-arena/pull/20
Frozen runtime dependency: PR18 `90b434d8cf40ed7580af764fab72937b0f1e3774`, under
`/home/mmv/isaac_lab_arena/issue4/r12/{source,deps,cache}`. PR20's Git base is `main`;
its adapter/robot/scene stack is supplied externally through the explicit PYTHONPATH,
not assumed to exist in that base. Six adapter source files match PR18 bytes independently.
The robot is audited-v6 / PR16 and the scene wrappers remain the frozen PR8 dependency.

## Acceptance and observations

| Literal issue AC | Independent test and result |
|---|---|
| 1. Full freebase Green, two envs, actual rigid/articulated touch, no robot brace | PASS. Fresh owned mallet replay plus r51 pliers/r52 mallet audited from raw point impulses, actual actor maps and per-step reports. 106 bodies, 53 DOF, 41 actions, 12 source mimics; 2 envs, gravity and freebase retained. All rows finite/upright; raw Robot/bench peak impulse **0**. Zero-impulse proximity is retained as telemetry, never credited as touch or support. |
| 2. Physical withdraw/open hand, complete ledger, all-hand separation, no hold, ≥.5 s | PASS. Every window contains exactly substeps1..33; both visual and native bounds checked for every hand collider/descendant. All released windows have explicit scope/no-motion booleans and empty known-gripper inventories; >5 mm geometric separation. Table below gives independent dwell/force measurements. |
| 3. Actual closed controller boundary/inventories and injection negatives | PASS for the explicit candidate scope only. Independently read numerical port, owned driver, guard, native contacts, source manifest, controller entrypoint bytecode, configured callbacks, enabled extensions, joints, 106/53/41 native maps, actual actors and grippers. Source hashes match all deployed manifest files (33 capture /30 headless). Two native writes denied; transient attachment, stage edit, unknown configured callback and replaced numerical entrypoint invalidate scope; clean restoration baselines pass. Arbitrary native handles/plugins outside the reviewed boundary remain unsupported/unknown. |
| 4. Selected contact/temporal reset and repeated queries | PASS. Native replay asserts env1 pose/report/clock survives env0 reset. Added public contact-window regression preserves the surviving *positive* contact and substep clock. Added synthetic CollectionRuntime/Arena regression preserves positive neighbor temporal dwell across env0 reset, increments by one on the next fresh step and gains nothing from20 repeated reads. Two-env assessor tests cover duplicate/skipped windows, missing coverage, decode error, forbidden motion, nonfinite/fall/support/unknown evidence and neighbor isolation. These synthetic fixtures are not physics success claims. |
| 5. Reproducibility, native video, runtime/tests, scope limits | PASS. Independently owned native replay exit0; exact source/hash audit; native r51 contact/separation/dwell PNGs visually inspected. 22 tests pass in pinned runtime, five deliberate source mutations red then pristine green. Native frames/video remain outside Git as requested. Historical failures r1–r50 remain failures. No walking/pickup/crate/four-tool/100env success claimed. |

| Run / env | Controls | Actual hand/tool peak impulse, N s | Final consecutive release | Final-tail minimum gap |
|---|---:|---:|---:|---:|
| r51 pliers /0 | 146 | .2133821795 |16×.033=.528 s|5.550 mm|
| r51 pliers /1 | 146 | .0151498740 |21×.033=.693 s|5.473 mm|
| r52 mallet and fresh QA /0 |55|.3348238363|16×.033=.528 s|8.024 mm|
| r52 mallet and fresh QA /1 |55|.0143533576|18×.033=.594 s|5.893 mm|

Mallet touch steps14–25/14–26; pliers touch81–85,87–88 /78–85.
Each touch coincides with `released=False` and starts after the commanded approach.
The fresh mallet result is identical to r52, including `palm_seen=[false,false]`:
actual finger-descendant contacts are valid. Contact does not require a palm-only collision.
Across *all* released mallet windows (including early, pre-touch windows), the minimum gaps
are7.095/5.017 mm; those differ from the final-tail minima above and all exceed5 mm.
All baseline decode/scope error counts are0. Final result error strings belong exclusively
to the deliberate **post-rollout** entrypoint/attachment/callback injections.

## Original assets and exact changed assumptions

Independently compared native masses of all106 bodies in both environments with
`issue14/audited-v6/green_arena/green_arena.usda`; all match. Rehashed105 original
conversion inputs and10 outputs; all match. Original geometry, body inertia, joint
limits/graph and12 physical mimics remain unchanged. Original robot importer verifies
those files before spawning. No old scene/policy/runtime is imported from the robot project.

The probe changes prephysics placement, initial joints and drive assumptions, then
uses joint position actuation only. Existing bench translation(.45,0,.32), selected
tool(.27,.22,1.04), yaw90 and robot root z=.905 are **diagnostic setup**. Mallet uses
flat hand; pliers uses `palm_low_near` and lowest native hand vertex. Other tools are
placed away before physics. This is neither walking to the bench nor physical pickup.

All53 configured drive tuples were independently compared with actual native readback
in public joint order (`drive-audit.json`):

| Group | Effort Nm / speed rad/s / kp / kd |
|---|---|
| Hip/knee |120 /6 /1000 /60|
| Ankle |60 /6 /1000 /50|
| Torso |80 /4 /300 /20|
| Shoulder/elbow |20 /.15 /40 /3|
| Wrist |2 /.15 /20 /1|
| Finger leaders |.2 /1 /2 /.01|
| Mimic followers |.2 /leader speed×absolute multiplier /0 /0|
| Neck |.2 /1 /2 /.2|

24 finger-joint rotor armatures equal4×the pinned r21 mass-matrix diagonal reference
(SHA `4ae047fb6983c6857760874fa702f2d99d91c48e3babe2511e4859b404b74bff`), verified by
native readback. These are simulation choices, **not hardware ratings**; original1e7
URDF effort/speed placeholders do not establish hardware capability. No hand material
experiment or passive-finger override is active. Native caps alone do not prove velocity
boundedness or physical stability. Physics uses seed19, dt.001, decimation33, solver32/4.

## Trust boundary and native visual evidence

The owned driver checks certificate validity before invoking numerical targets and
after env.step. The numerical port accepts tensor observations only, carries no scene
handles, uses WORLD link-origin Jacobian/poses, uniform .005rad slew bound and recursive
mimic-feasible commands. Native root/rigid setters and external writes are guarded;
USD notices retain transient edits. Source review found no rollout pose writes,
attachments, proxy geometry or robot support. Reset setup access is reachable only
through the reviewed owned reset path. Negative native writes deliberately request
an unchanged pose and are denied *before* reaching the original setter.

The manifest freezes exact sources, source hashes, controller tensors/bytecode,
callback configuration, extension versions, graph digest, actual native bodies/joints,
all38 hand actor paths and26 native colliders per env (12 empty frames remain actors),
all tool actors, no native grippers, writer hooks and render path. Candidate scope is
`EXPLICIT_CANDIDATE_SELF_AUDIT_ONLY`, `independent_review=false`; legacy
`contact_reporting_reviewed=true` is not treated as prior independent approval.
QA certifies only this closed, reviewed component boundary. It does not assert a
universal SDK sandbox or protection from arbitrary runtime monkeypatches/C++ plugins.
Unknown/changed/unreviewed state outside that boundary remains unknown. Independent
Review still must approve the source and this QA evidence at the final PR head.

Actual r51 contact81, separated130 and dwell145 PNGs were copied to
`/tmp/issue19-qa-artifacts/` and visually inspected; the working hand visibly moves
away from the real pliers. Every recorded step40..145 contains10 native/Fabric body
pose comparisons (three hand links +seven actual tool bodies): independently recomputed
max position error1.813223661094441e-14 m; normalized-quaternion rotation formula gives
max matrix-element difference6.037688969895427e-7 (float32 normalization), below1e-5.
Required-frame position errors are also below.1 mm. The native vendor recorder mapping
was reviewed: frame index=control step−40. This proof belongs to **r51**, never r50/r48.
The r51 MP4 SHA is `8d7e139b878facb3253139d9c83788f9ff6c7676d89cd8c1ea7d15a78f6f0246`.
Desktop/mobile/browser screenshots do not apply to this native component; native PNGs,
video, logs and simulation outputs intentionally remain outside Git per the task.

## Commands, ownership and hashes

Owned run: `/home/mmv/isaac_lab_arena/issue19/qa-v1-e2a63cb-mallet`.
Existing jobs, tmux and resolved SSH settings inspected before launch. GPU0 initial
sample2760 MiB +6 GiB estimate <20 GiB; during run3093 MiB sampled (not a peak-memory
claim). GPU1 untouched. The original earlier281 MiB sample preceded another user's
GPU0 allocation, so the launch-time2760 MiB sample was used. One own CPUphysics2env
job, CUDA_VISIBLE_DEVICES0, caps2; timeout585s +15s grace, max200 controls. Launched:

```sh
ssh ml-rig 'tmux new-session -d -s issue19-independent-qa-v1 -c /home/mmv/isaac_lab_arena/issue19/qa-v1-e2a63cb-mallet "bash /home/mmv/isaac_lab_arena/issue19/qa-v1-e2a63cb-mallet/launch.sh"'
```

The exact launcher is `replay-launch.sh`; its recorded launcher/timeout/simulator PIDs
389492/389512/389513 are absent, run.exit0, own tmux session absent. Earlier375421/380385
also absent. No unrelated process or reverse tunnel changed. SSH timeout never used
as proof of simulator termination. Replay source is `git archive e2a63cb` of the17
changed Python files; `SOURCE_SHA256SUMS` SHA:
`1f13331110841d675143ebdb0ff45f8f83de9d27421c67918824a840ce0c09f0`.

Independent raw audit command (uses only Python stdlib):

```sh
ssh ml-rig 'd=/home/mmv/isaac_lab_arena/issue19/qa-v1-e2a63cb-mallet; python3 "$d/audit_native.py" "$d/expected-source.json" /home/mmv/isaac_lab_arena/issue19/r51-frame-pose-proof /home/mmv/isaac_lab_arena/issue19/r52-mallet-current "$d"'
```

`expected-source.json` was independently generated from Git objects at Builder head,
and PR18; it is not copied from Builder's proof. Both Builder `SOURCE_SHA256SUMS`
and `SEALED_SHA256SUMS` also pass independently (17+58 /17+49 checked entries).

| External artifact | SHA256 |
|---|---|
| r51/output/result.json |ecefbf90c1da48ceb01428be41c6b7aa1c2a97134612b4ea614663a1a449e065|
| r51/output/substeps.jsonl |7ddfb212d0f8c0cbc1e24e91e9deb6ab7bc4dcdf5e5b80044910088b41b474fc|
| r52 and QA/output/result.json |6410dced09e1c6c200f4c30401548b8c32516225a6fdcd644e30b89ad671736f|
| QA/independent-final-audit.json |e1db588f04692fd72ef018714237c93073d6d626f2761b09b041bebefe9506a2|
| QA/native-asset-audit.json |041d337f4fbb8127cee6edf2750c06038e89f48868ed7f9ab93e88f7a756a2d9|
| QA/all-tests.log |7ccfd8641e8093680ac092f814e09111f246f2b81c8ddb8b180017c4ada77a3b|
| QA/sensitivity-final.json |4e3718fd4b0aff6a172fb3bcd47f16c582be106521019985d00383694d9099a5|
| QA/launch.sh |9f02b2ea10213060844dd82514d9f798e409319a130e96659146af4734cc56db|

`audit_asset.py` independently rechecks original inputs/outputs/native mass values.
Pinned runtime: `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`.
Lab root VERSION3.0.0, metadata isaaclab28.0.0, isaacsim6.2.0.0, torch2.11.0+cu130;
no upgrades. Runtime is an extracted source tree without Git metadata, so `git rev-parse`
there cannot independently prove a revision; exact installed sources/asset hashes are
bound by the candidate manifest and prior frozen runtime provenance. Read native
upstream AGENTS and author-environment skill; explicit user-authorized pinned-host
workflow governs this replay instead of upstream's default Docker setup.

## Test gaps, security and retained harness failures

High gaps addressed with6 independent tests: selected positive temporal/contact reset,
per-env/duplicate/skipped dwell, incomplete/invalid evidence windows and one-near-link
geometry veto. Five isolated source mutations each fail the intended assertion:
neighbor temporal reset, duplicate dwell, incomplete coverage, neighbor contact reset,
partial-hand geometry. Restore gives6/6green; full scoped suite22/22green. Mutation copies
are disposable; frozen adapter/production files remain untouched. Optional material
and other unused diagnostic modes remain unvalidated, as Builder documents (Medium,
not acceptance for these paths). No optional project-owned feature map exists; the
installed verifier template is not claimed as executed coverage.

Retained QA harness observations: local system Python lacks torch, so the initial
Builder test invocation on that host fails import; full tests are run in pinned mlrig
Python instead, with no package installation. Initial sensitivity run could not write
a copied read-only adapter file (PermissionError); fixed **only the disposable copy's**
mode, reran all5mutations red and restored6green. Original permissions remain intact.
The original audit's normalized-quaternion comparison is reported honestly above,
not replaced by Builder's smaller unnormalized figure. No product failure was hidden.

Security pass: **pr-security-review: 0 findings**. Read full18-file diff versus
origin/main, focused on newly reachable input→write/code-execution paths, source hashing,
trusted CLI/reference paths and optional USD material code. No exposed server/auth
surface, unsafe deserialization, eval/exec, credential change or exploitable untrusted
input path found. User prohibition on child agents overrides skill delegation: this
was performed independently in this QA worker with false-positive criteria applied
in place. Runtime injections test evidence validity, not hostile systemwide API security.

Syntax: all changed Python compiled, launcher `bash -n`, changed JSON parsed,
`git diff --check` clean. Initial skill-readiness for actual Codex host passed; resolver
report committed. Security skill, board integration, readiness, test-gap guidance,
ml-rig-ssh and native authoring instructions were read. Browser/auth/bootstrap/crawl
requirements do not apply.

Effective supervising merge policy is
`/root/.t3/projects/isaac-lab-arena/.claude/super-board/configs/isaac-arena.json`:
`human_approves_merge=false`, `default=auto`, `auto_max_lines=0` per standing user
instruction. Stale checkout400-line configuration is not a size gate. QA does not
merge; root coordinates automatic merge after independent current-head Review and
all required gates. This component does not complete #4/#5/#6/#7 or Scene3 acceptance.

Local tests (Reviewer rerun; remote directory contains exact17Builder files +2QA tests):

```sh
ssh ml-rig 'cd /home/mmv/isaac_lab_arena/issue19/qa-v1-e2a63cb-mallet/validation && PYTHONPATH=.:/home/mmv/isaac_lab_arena/issue4/r12/source /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python -m unittest discover -s tests -v'
```
