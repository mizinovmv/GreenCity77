# Issue 19: candidate physical contact diagnostic

This new bounded controller/probe is an implementation candidate, not an accepted
walking or collection policy. Mallet and articulated pliers have candidate native positive evidence;
same-step native capture is recorded, and independent QA/Review are pending. The full
objective remains a 10 m walk, collection of the actual rubber mallet, combination
pliers, Phillips screwdriver and adjustable wrench into the open crate, and 100
complete parallel episodes with all four released and settled.

Use the pinned Arena/Lab/Sim runtime and immutable PR16 `8ecb3f4`, PR8 `4e0a399`
and PR18 `90b434d` sources. Dataset revision is
`7879e0e50423290300ac20ecd6e727325f680b60`. No dependency files, shared asset cache,
body masses/inertias, original geometry or DOFs are changed. Green remains a
106-body, 53-DOF freebase articulation with 41 leader actions and 12 mimics;
PhysX dt=.001, decimation=33, solver32/4, seed19, two environments.

The existing real SimReady workbench supports tools naturally. Its translation,
tool placement and robot initial joint pose happen before physics and are labelled
diagnostic setup, never walking/pickup success. No robot support/fixation, root or
object pose/velocity writes during rollout, attachment, suction, proxy or old
policy is used. The successful front-desktop setup starts with neutral legs, root z=.905,
bent left arm and neutral right arm, held by real drives; existing bench translation
is (.45,0,.32). Tool yaw90, x=.27, y=.22, z=1.04 are prephysics placement only. Actual hand-base links have
colliders; convenience palm frames do not. Initial all-hand/tool AABB gap must
exceed 10 mm. Conservative bounds do not prove mesh penetration or native contact.

## Controller and evidence boundary

`SealedMLPPort` owns a frozen linear phase/balance map with tensor inputs only.
The additional **candidate** `SealedIKPort` owns pure numerical differential IK:
current joint state, preceding desired joints, world link pose, world goal and world link-origin Jacobian
are copied tensors; no simulator handles or callbacks enter the controller.
It uses pinned Lab DLS, λ=.05, bounded desired-joint increments .005 rad per .033 s tick, recursive feasible
leader bounds and ankle feedback .8×gravity-x + .15×body-angular-velocity-y.
Freebase Jacobian columns are native joint IDs +6; body indices are unchanged.
Both poses and Jacobian remain in WORLD coordinates. Rotating both together is
covered by a numerical regression. A load-triggered retreat reacts to a nonzero native hand/tool point impulse,
including an unplanned tool. Zero-force proximity still vetoes release but does
not establish positive physical touch. Native raycasts filtered to the selected
tool choose an occupied upward surface in WORLD coordinates; a global AABB top
need not be occupied above the handle. Target observations follow the actual
tool surface without writing its pose. Numerical tests are not physics
validation. Fingers remain physically driven and open in the palm branch.

`OwnedJointDriver` is the sole rollout controller port. Original PR18 guard and
contact implementation remain unchanged. Candidate manifest pins owned source,
controller fingerprint, callback/extension inventory, native body/DOF/action and
joint maps, hand descendants including empty frames, actual colliders, tools,
grippers and guard hooks. It explicitly says
`EXPLICIT_CANDIDATE_SELF_AUDIT_ONLY`, `independent_review=False`.
PR18's mandatory legacy `contact_reporting_reviewed=True` field records builder
self-audit only. Trust is pinned vendor solver and immutable files; arbitrary
plugins/new native handles outside the owned guard are unsupported. This is no
universal Python/C++ sandbox or complete SDK enumerator.

The diagnostic positive gate additionally requires a nonzero raw point-impulse
field (>1e-8) after the deliberate approach starts. Proximity-only reports still
conservatively prevent release. A hold or setup-induced collision cannot earn
positive contact acceptance. Every physics substep retains contacts including point, normal, impulse,
separation and joint velocities. Release requires complete 33-substep coverage,
all visual and native collider-envelope hand-descendant geometry gaps >5 mm, no known native hold and valid scope;
unknown evidence remains unknown. The offline diagnostic assessor requires prior
actual contact with released=False, finite/upright bodies, then continuous
released=True for ≥.5 s. It cannot score full collection. Repeated reports cannot
increase dwell; selected reset must preserve the neighboring environment.
Forbidden native root/rigid writes are denied before mutation; transient USD
attachment and an unknown callback invalidate the certificate.

Own spawn expands instance proxies because the current upstream geometry sampler
otherwise misses Green meshes; this is a targeted upstream traversal handoff,
not a geometry replacement. Native contact processing is explicitly enabled and
checked every substep. CUDA suppressed readback did not provide positive native
coverage in these runs, so current physical diagnostics use CPU PhysX. Inventory
profiling measured 39 calls/1.75 s versus 13 driver steps/12.56 s in r12; no cache
or weakened scope/contact checks were introduced.

## Declared drive assumptions

All values are simulation choices, **not hardware ratings**. Successful r38 uses
finger kd=.01 and rotor scale4, not the default baseline kd=.2/armature0. Original URDF
1e7 effort/velocity values are placeholders. Effort Nm / speed rad/s / kp / kd:

| Group | Values |
|---|---|
| Hip/knee | 120 / 6 / 1000 / 60 |
| Ankle | 60 / 6 / 1000 / 50 |
| Torso | 80 / 4 / 300 / 20 |
| Shoulder/elbow | 20 / 2 / 40 / 3 |
| Wrist | 2 / 2 / 20 / 1 |
| Finger leaders | .2 / 1 / 2 / .2 baseline |

Palm branch limits arm/wrist speed to .15. Passive mimic drives retain zero
stiffness/damping; follower speed caps follow absolute mimic multipliers. Actual
native gains, caps, armatures, public/backend ordering, actuator classes, USD
drive attributes and mass-matrix diagonal are recorded. Native velocity caps did
**not** bound the observed runaway; they are not presented as a stability proof.
All followers recursively narrow leader command bounds, including offsets and
negative multipliers; thumb pitch upper=.44554345162511977 and other finger
leaders upper=1.5088957602984991. Float32 bounds round inward. Native asset limits
are not rewritten. These bounds do not explain failures at small finger angles.

Isolation flags permit finger damping .01/.005 and speed4. r23 confirmed actual
native kd≈.01 but still failed; speed4 alone also failed. Optional rotor experiments
use `--finger-armature-scale 1` or `4` and `--drive-reference` pointing to immutable
r21 drive-audit JSON, SHA256
`4ae047fb6983c6857760874fa702f2d99d91c48e3babe2511e4859b404b74bff`.
Each finger joint receives scale×its measured native mass-matrix diagonal, with
native armature readback asserted in both environments. This is a declared new
actuator inertia assumption, not identified motor hardware, not a coupled mimic
inertia estimate and not a modification to immutable body inertia. It remains a
diagnostic hypothesis until sensitivity and real physical transitions pass.
`--passive-finger-leaders` instead sets only finger leader effort/kp/kd to zero
before physics, with native readback assertions. It retains every body, collider,
joint, limit and mimic relation and leaves fingers freely moving. This causal
diagnostic is neither an acceptance waiver nor a fixed/frozen-finger grasp.

## Runtime procedure and retained failures

Reproduce with a fresh immutable snapshot and the pinned dependency PYTHONPATH:

```sh
python scripts/probe_green_contact.py --candidate --mode palm --bench-clear-setup \
  --tool-y .22 --finger-damping .01 --finger-armature-scale 4 \
  --drive-reference /home/mmv/isaac_lab_arena/issue19/r21-drive-audit/output/drive-audit.json \
  --tool rubber_mallet --steps 200 --cache CACHE --output NEW_DIR \
  --visualizer none --device cpu --kit_args=--/renderer/multiGpu/enabled=false
```

The current code may stop once all actual physical dwell gates pass, before the
maximum200 steps. `--hold` isolates standing without planned approach and cannot
satisfy physical contact acceptance. Select combination_pliers for the articulated
tool case. No larger job/video is implied by this command. Each step is durably
appended to steps.jsonl; steps.json is a periodic/final complete snapshot. All
contact substeps remain in substeps.jsonl. No physics or dwell samples are skipped.

The separate no_robot_support physical gate rejects any Robot/bench raw impulse
above1e-8. Zero-impulse positive-gap bench reports remain telemetry. A known support
failure does not become an unknown callback/inventory/coverage error. Every hand/tool
report, including zero impulse, still conservatively prevents release.

Inspect exact previous PID/exit, tmux sessions and GPU memory before each launch.
One own two-env renderer-none diagnostic at a time, thread caps2, ≤585 s plus
15 s termination grace (≤600 s total), ≤200 control steps, ≤6 GB estimated VRAM, GPU0 used+estimate≤20 GB. GPU1 is
reserved for Scene3. Preserve source manifest, command/launcher, tests, log,
exit, JSON and JSONL hashes outside Git. Never retry a timeout without inspecting
the exact process. Never touch training, other jobs, packages or reverse tunnel.

Native property queries cache local bounds for primitive, convex and SDF shapes;
convex vertices are retained for convex meshes. SDF meshes legitimately return
no convex hull representation. Bounds are conservative envelopes, not exact SDF
distance or proof of penetration. Read-only queries finish during paused setup,
then play/reset completes before the rollout guard. Initial combined gap must
exceed the robot/tool native contact-offset sum plus5 mm (and at least10 mm).
Raw baseline collision schemas, SDF settings, native offsets and support-surface
raycasts are retained. No alternate collider candidate is adopted.

All artifacts remain under `/home/mmv/isaac_lab_arena/issue19/`:

- r1–r5: geometry/API/setup and numerical failures; no positive proof.
- r6: 52 finite/upright frames, timeout124 at 1.716 simulated seconds; not PASS.
- r7/r8: small arm/finger isolation; r8 passed its negative checks, not physical AC.
- r9/r10: absent native coverage / timeout, respectively; not release evidence.
- r11: native CPU contacts worked, then a physical backward fall without hand contact.
- r12: real mallet contact in both env while finite/upright, then numerical failure.
- r13: GPU timing diagnostic; no accepted transition.
- r14: 90 finite/upright steps but no hand contact; initial tool/tool overlap confounded setup.
- r15/r16: separated tools, real contact followed by finger-chain runaway; no accepted transition.
- r17/r18: palm IK and frozen pre-shape hold both failed before intended approach.
- r19: softer arm hold failed; finger runaway preceded hand/tool and robot/bench contacts.
- r20: prephysics audit API failure; not a runtime PASS.
- r21: native audit succeeded for one frame; no physical contact transition.
- r22: speed4 alone failed; r23: damping .01 alone failed with native gains verified.
- r24/r25: rotor scales1/4 suppressed the first floor-support finger explosion,
  but both failed at step2; env1 in r25 encountered the mallet before arm runaway.
- r26: rotor4, tool y=.37 instead of .22, 20 finite/upright steps in both env.
  Raw ledger includes proximity reports, including zero-impulse hand-base/mallet
  points; these are conservatively contacts for release, not physical-force proof.
  Terminal exit1 at the unchanged positive-transition gate.
- r27: zero native finger-leader motor gains/effort, armature0; same early runaway.
  Motor PD effort is therefore not necessary for this failure, without establishing
  which articulation/constraint response causes it.
- r28: passive leaders plus rotor4 also failed; motor effort is not a sufficient
  explanation of the contact-associated failure either.
- r29/r30: retained prephysics audit failures (SDF has no convex hulls / Warp conversion).
- r31: native bounds audit succeeded, 39 colliders, initial mallet gap66 mm,
  robot contact offsets .16–5.2 mm versus tool2 mm; no positive physical transition.
- r32: 90 finite/upright steps in both env, terminal exit1. Initial mallet
  motion/contact preceded planned approach and caused retreat; no accepted transition.
  Support-surface placement audit follows before material tuning.

In r19 left index proximal speed grew 6.42→48.92→393.19→2957.56→20576.80 rad/s
on step1 substeps20–24. Foot/floor contacts preceded this; hand/tool contacts
appeared only after preceding-substep25, robot/bench after27. Callback ordering is
not exact pre/post-solve timing. r23 retained comparable growth. The uncoupled
critical-damping estimate from r21 (index I=1.42058e-5 kg m²) is a scale estimate,
not proof of an explicit integrator or a vendor defect. Input inertia realizability
checks passed but cannot establish native contact stability. No vendor patch,
body inertia fabrication, finite masking or acceptance-gate relaxation is used.

r38-surface-approach exited0 with110 finite/upright steps in both env. Actual
post-approach transmitted mallet contact was observed in env0 steps37–45 and env1
steps38–45. Final release tails were44/42 complete windows (1.452/1.386 s), minimum
combined gaps6.209/6.873 mm, no Robot/bench transmitted impulse. Control-sample
peak qdot≈1 rad/s and peak mimic residuals1.101e-6/6.184e-7 rad. Contact actors were
finger descendants: palm_seen=False is retained and no palm-only success is claimed.
Hand-contact material was unchanged. Result SHA256:
774ec2909314dc83d31b49312bf47869cf6bd02c6804a41ae84d2cdcbd81e796;
substep ledger SHA256:
4cbf7c7e3646057dd384598591d78d37b9ddff33c9cc1921daf1604807b5f0f0.
Full per-file/source hashes and positive-summary.json remain in the immutable run.
The result's inventory-error entries belong to deliberate negative injections;
all physical windows were covered. Later r43/r44 also passed stage-pose injection and clean independent
negative baselines; no injection is used during physical contact/release.

r33 initially found no ray hits because scene-query support defaults off; r34
explicitly enabled it and measured table surface z=.988313 m. The prior mallet
native lower envelope was z≈.957825 m, so prior bench placement was confounded.
r35 uses the rotated, elevated prephysics placement:20 finite/upright steps with
no hand/tool contact. r36 retained90 finite/upright steps and physical left-hand
contact in both env, but real inactive right-finger/bench forces invalidated the
no-brace condition. r37 neutral-right-arm case had90 finite/upright steps and no
unknown windows/bench errors, but missed the occupied tool surface. All remain
retained failures, not deleted or promoted to success.

The optional hand-only implicit material experiment is not used in r38 and has
not received native validation. It preserves the original Green spawner/mimic
checks and offers500/1000 N/m, damping1 Ns/m, force spring on hand descendants
only. Do not treat this dormant candidate path as accepted material evidence.

The first synchronized visible capture is r50; same-step pose correlation passed
in r51. Independent review is pending.
The candidate IK boundary, native positive path and rotor assumption require independent review.

## Current positive headless evidence and capture limitation

r43-pliers-direction uses uniform infinity-norm scaling of DLS increments, keeping
its direction while bounding every increment to .005 rad. It exited0 after146
finite/upright rows in both environments, with no baseline errors or Robot/bench
impulse. Actual palm/pliers contact: env0 steps81–88 (peak .2133822 N s), env1
steps78–85 (peak .0151499 N s). Trailing certified release:16/21 complete windows,
.528/.693 s. The original articulated tool retains two bodies and one DOF.
Result SHA256: ecefbf90c1da48ceb01428be41c6b7aa1c2a97134612b4ea614663a1a449e065.
Substeps SHA256: e6bd9844dd19cb0bf4bebc309e366f0eb73d454b921b1b8a00944d8d80dc5833.
Use the command above with `--tool combination_pliers --lowest-hand-contact
--hand-preshape palm_low_near` for this labelled diagnostic setup.

r44-mallet-final exited0 after55 finite/upright rows, with actual transmitted
hand-descendant contact and certified transitions in both environments. Palm-only
contact is not required; palm_seen=False is retained. Result SHA256:
6410dced09e1c6c200f4c30401548b8c32516225a6fdcd644e30b89ad671736f.
Both cases passed native writer denial, transient stage pose/attachment and unknown
callback invalidation, controller replacement rejection before invocation, clean
baseline restoration, selected reset isolation and repeated-query checks. Their
final error journals contain intentional injection entries; baseline rows are clean.

r39/r40 failed the unchanged no-brace gate. r41 timed out with109 finite/upright
rows but no force. r42 timed out with107 finite/upright rows and actual pliers
force, before release; timeout is not numerical failure. These artifacts remain.

Capture r45/r46 stopped at the first scheduled frame because RenderProduct ecoMode
changed True→False, not because native contact decoding failed. Exact inventory
diffs are retained. Warming the identical recorder path after play flushes this
known renderer transition before scope freeze; no guard exemptions were added.
r47 failed a prephysics import assumption, retained without enabling extensions.
r48 exited0 and recorded106 frames, but native-vs-Fabric pose audit and the actual
contact frame show a stale neutral working arm. Those frames are NOT accepted
physical contact evidence. The pinned Lab PhysxManager already documents a
post-resume articulation/Fabric re-sync workaround; r49 checked its use before any positive video claim. Physical controller and acceptance gates
remain unchanged. No manual pose animation or renderer-driven physical writes.


The r49 post-resume re-sync alone still showed stale setup transforms, so the
worker stopped its own process deliberately (exit143); no physics failure or
positive capture is inferred. The pinned PhysX UI's `set_simulation_output`
requires separate Fabric enable/update switches. r50 applies its exact Fabric CPU
settings before scope freeze: fabricEnabled=True, fabricUseGPUInterop=False,
fabricUpdateTransformations=True, fabricUpdatePoints=True, updateToUsd=False.
These read-only render-output settings are part of the immutable inventory;
original guard/controller mutation checks remain active. No physics poses are
written for filming. Pinned PhysxManager's post-resume re-sync is applied before
freeze, and its source file is hashed with the renderer and recorder.

r50-fabric-output exited0 after146 finite/upright steps, recording106 native
640×480 frames. Active hand is visibly at the pliers on step81, separated on130,
with final dwell on145. MP4 SHA256:
8d7e139b878facb3253139d9c83788f9ff6c7676d89cd8c1ea7d15a78f6f0246.
Setup native/Fabric left-hand positions match, unlike r48/r49. Final source adds
per-recorded-step native/Fabric body-pose audit and refuses required video frames
with >.1 mm positional mismatch; r51 passed that exact source. This is a visual
publication check, not a new physics/SDK acceptance substitute. Unmeasured or
occluded frames never establish physical pickup.


## Final-source capture

r51-frame-pose-proof executes owned Python bytes from `2798024ddb87cd053abd39d295212030db495e06`.
It exited0,146 finite/upright/no-brace rows and4818 complete native substeps.
Env0 transmitted contact steps81–85,87–88, peak .2133821795 N s; env1 steps78–85,
peak .0151498740 N s. Certified final release tails16/21 windows (.528/.693 s),
minimum combined gaps5.5500/5.4728 mm. Both physical transitions pass. Per environment,
all38 hand-descendant actors (including12 empty frames) map to26 actual native
colliders; the full authored/native collision-map sets match.

All106 recorded frames carry same-step native/Fabric pose audit for10 bodies:
three Green hand links and all seven bodies of the four tools. Maximum position
error1.8133e-14 m; offline independent-formula matrix comparison gives maximum
rotation-matrix element error1.3323e-15. Contact81, separation130 and dwell145 PNGs
are actual frames; video SHA is the same as r50 because the rendering/physics
sequence is unchanged. The audit was executed in r51, **not** retroactively in r50.
Result SHA256: ecefbf90c1da48ceb01428be41c6b7aa1c2a97134612b4ea614663a1a449e065.
Substeps SHA256: 7ddfb212d0f8c0cbc1e24e91e9deb6ab7bc4dcdf5e5b80044910088b41b474fc.
Steps SHA256: 850104eca20dd911b3638b3d7c5ca3be5b55331da87f1e6fc1982906dd78b940.

For authorized capture, use the pliers command above with `HEADLESS=1`,
`CUDA_VISIBLE_DEVICES=0`, `--capture-video --visualizer kit` instead of
`--visualizer none`. Actual snapshot launch.sh supplies thread caps2, pinned
PYTHONPATH, timeout585s+15s grace, unit-test log and exit trap. Inspect jobs,
terminal/PID and GPU0 headroom first; no simultaneous own simulators. Camera is
640×480, env0; no physics poses/velocities are written for capture. Render switches,
camera/product attributes, extension and recorder/callback source inventory freeze
before rollout; unknown changes still invalidate the candidate. All artifacts,
including seal helper/source proof and videos, remain external to Git.


## Same-source rigid-tool parity and handoff

r52-mallet-current executes the **same17 owned Python files** as r51, with capture
disabled, flat prephysics hand setup and `--tool rubber_mallet`. It exited0 after55
finite/upright/no-brace rows and1815 complete substeps. Env0 transmitted contact
steps14–25, peak .3348238363 N s; env1 steps14–26, peak .0143533576 N s. Final
release tails16/18 windows (.528/.594 s), minimum gaps8.0240/5.8930 mm. Both
transitions pass; palm_seen=False is compatible with actual audited finger contacts.
Result SHA256: 6410dced09e1c6c200f4c30401548b8c32516225a6fdcd644e30b89ad671736f.
Substeps SHA256: adf64b069e1a1071cf22cf903bd48a40cf6fe2be6f197eca17cad69bef3434f0.
The same complete38-actor/26-collider map and all negative injections pass.

Both final snapshots passed16 behavioral tests. All changed Python compiles;
launch.sh syntax and Git whitespace checks pass. No GitHub CI checks are configured
on PR20. `SOURCE_SHA256SUMS` matches the final Git-owned Python byte hashes, with
external `issue19-git-source.json`, per-run `sealed-summary.json` and full
`SEALED_SHA256SUMS`; final documentation-only commits do not change executed code.
Runtime captures and outputs are excluded from Git. Prior failed/timeout/stale
snapshots r1–r50 remain intact; none is relabelled as a positive physical transition.

Build evidence is complete for the issue19 scoped diagnostic and is handed to
fresh independent QA. Candidate remains independently unapproved. No physical
pickup/carry, crate collection,10m walk, four-tool completion,100 episodes or final
Scene3 fidelity is established here; those original requirements remain in #4/#6
and their dependencies. No upstream PR is merged or closed by this worker.
