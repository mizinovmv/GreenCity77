# Green Arena task — #4 WIP, no physical task success

`GreenCollectionTask` is the native Arena TaskBase adapter. Supply it to
`IsaacLabArenaEnvironment(..., task=task)` and call `task.configure(cfg)` **last**
in the builder's `env_cfg_callback`, after setting physics dt and decimation.
It binds the Arena temporal requirement to actual configuration; the runtime
checks against `env.step_dt`. A .5 s dwell requires 16 samples at .033 s or 25
at .02 s. Isaac Lab deep-copies callbacks, so duration is validated from the
actual environment configuration, never a mutable task-instance clock.

Arena's own ProgressTracker is the only native phase/dwell authority. One
sequence holds the walk milestone then the simultaneous collection predicate;
the transition receives zero dwell. Final truth is current, never latched tool
history. Task reset and guard reset receive the same selected env IDs as Arena.
Per-env sample markers prevent even termination queries immediately after a
partial reset from sampling again without another physical control step.
Recorder callbacks publish per-env phase, displacement, tools, termination reason
and temporal diagnostics, including terminal reports before automatic reset.
Dataset export is disabled for these diagnostics.

`CollectionRuntime` also supports an external diagnostic mode after native reset
on an environment without another tracker. Call `step()` once per physical step
before reset, then `reset(ids)` after resetting exactly those scene IDs.
`report()` does not advance state. Never combine this external mode with a native
task tracker. Replay fixtures are test data, never policies or completion evidence.

## Geometry and invalid evidence

Construct `LiveGeometry` before physics changes authored poses. It covers all
visual/collision boundable corners, all backend tool links, explicit native body
names, nested/inherited scale and stage units, then transforms through live body
poses into the live box frame. Only noncollision USD guide annotations are
excluded by effective purpose; visibility never excludes hidden colliders.
The interior `[-.28,-.22,0]..[.28,.22,.12]` m belongs to PR8's
`box_cardboard_open_a01`. Immutable uniform env clones are required.
Linear/angular maximum-norm vectors are selected independently across all links,
including moving wrench parts. Nonfinite/invalid pose or velocity evidence fails
its own env; structural mapping failures fail closed. Full source/physics
observation fidelity still needs independent QA, including live crate rotations.

`GeometricHandSeparation` uses every selected full hand-link bound versus full
tool geometry, with a conservative 5 mm gap. Build its advanced `LiveGeometry`
with `packages={'robot': 'hands', **TOOL_PACKAGES}` and `selected_bodies` containing
all hand descendants from the pinned URDF. Empty bodies contain no geometry but
remain in the native contact actor inventory. Near misses can conservatively
remain unreleased; no root-only or two-corner shortcut is used.

## Declared execution boundary and release

`RolloutGuard` intercepts high-level state writers and every existing native
tensor `set_`/`apply_` entrypoint; only robot joint targets/actuation and exact
zero-effort passive-tool flushes are allowed during rollout. Attempts fail before
mutation. USD notices retain transient attachments/pose/gravity/support edits.
Initialization/reset scopes admit exact env IDs; this trusted capability is never
passed to a policy. Existing hooks must remain installed for a certificate.

`SealedMLPPort` accepts a fixed pure Torch MLP, copied observations and finite
bounded robot joint targets. It rejects custom modules, extra capabilities,
instance/global hooks, changed weights/bounds and nonfinite/unbounded targets.
`OwnedJointDriver` alone retains env/native handles and translates joint targets
through the single Green joint-action term. This is an owned reviewed execution
boundary, **not a sandbox for arbitrary untrusted Python/C++ plugins**.

An explicit `ClosedScopeCertificate` manifest pins source hashes, configured
callbacks/settings, enabled extension IDs/versions, expected joint graph,
native body/DOF/action maps, hand/tool actors, grippers, guard hooks and the MLP
digest. The pinned vendor solver and immutable reviewed files are declared trust
assumptions. Unknown inventory/callbacks or edits invalidate the certificate.
No manifest is generated or approved implicitly. Production support for arbitrary
new native handles/plugins is outside this boundary, not an unavailable global
SDK-inventory requirement.

`NativeContactEvidence` consumes full native contact events and counts every
physics substep. Contact identity persists across substeps; opposing forces
cannot cancel contact evidence. Hand actors come from the pinned URDF descendant
graph and native body-name mapping. Known stage-backed surface grippers are
queried with `get_gripped_objects_batch`; an arbitrary empty-path query is never
proof. Release becomes a Boolean only with a valid closed-scope certificate,
complete contact window, full hand/tool geometric separation and no known native
hold. Any missing input stays unknown and fails the task. The Arena temporal
runner requires all tools to retain these conditions together for the dwell.

**Minimal remaining positive manipulation handoff:** in 2 native envs, under an
explicit candidate manifest, establish actual hand/tool contacts and demonstrate
`released=False`; then physically separate/open the hand, demonstrate zero
contact pairs through every substep, full geometry separation and no native hold,
and demonstrate `released=True` through the dwell. Exercise native/stage write or
attachment injection and unknown-callback inventory invalidation. Independently
review the declared boundary, full actor map/report coverage, expected constraints
and callback/controller hashes. The optional manifest/driver path is engineered
but has not passed this native positive probe or independent review. No such
manifest is supplied by this PR; default rollout evidence remains unknown.

Fallen uses live root height < .45 m or gravity tilt > 60 degrees. The sideways
negative probe passed; valid walking/nonfall thresholds still require Green's
actual locomotion handoff. Diagnostic root placement is setup, never walking.

## Pins and validation

- Arena `12dd2bd73077ac3dd842202c74b152596a806014`.
- Green PR16 `8ecb3f412aef953595d284d567f1756751c7d9e2`.
- Scene PR8 `4e0a399c26527364ef7d5dec65ec02d8d99d420b`.
- Evaluator PR13 `0a8f70d9b9ce5ba03144ad85551af8ae9afcc4a9`, test oracle only.

All dependency sources and selected assets were copied into immutable, separately
hashed `/home/mmv/isaac_lab_arena/issue4/r*/` snapshots. No shared Scene3 directory
or scene/config/provenance source was changed. No install/upgrade was performed.
`check_green_task.py --native --contacts --visualizer none` is a passive 2-env
negative diagnostic, not a walking or pickup policy.

Retained failures: r1 unmapped guide annotation; r3 hidden-collider regression;
r5 copied-task clock; r6 passive zero-effort flush; r11-old-regression combines
explicit pinned r10 library with r11 tests and fails because termination queries
after partial reset sampled without a native step. Read each `run.log/run.exit`
and source hash manifest; an absent result is not a pass. r4/r7/r9/r10 passed
scoped negatives. Current source snapshot and final result are recorded on PR18.

Open full-AC gates: independent closed-scope/release positive probe; corrected
Scene3 settling; live observation fidelity; real 10 m walking and physical pickup/
release; 100-env runtime/reset/isolation/per-env outcomes. Keep #4 out of QA/Done
until literal runtime AC pass. Source/replay/negative checks never replace them.

Final negative snapshot r12: exit 0; all 13 current Python source/test files match
its SHA256SUMS; 8/8 pinned-runtime CPU tests and seven real two-env negative cases
pass. The probe observed 33 physics callbacks/control step, 485 installed writer
hooks and no callback errors. Hook count is not complete-boundary proof. The fixed
post-reset query case passes; old-library reproduction fails for that exact reason.
Result SHA256: `f4685caeb62c590bd6062af7a1dc8b76a688e9b5f1e5d138858b0bfac8d52dcc`.
Log SHA256: `d8177e7f5752c3ab472f68e92cac690756ebda2b37238f5a8ef4a9f490821f53`.
The optional certificate/owned-driver positive path remains unverified in native
physics; empty gripper inventory and zero passive contacts are not release proof.
