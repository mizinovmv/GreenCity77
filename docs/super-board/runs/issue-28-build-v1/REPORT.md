# Builder #28 — derived Green Wheels

The earlier partial handoff below is retained as history. The continuation
section records the contact fix and the final native evidence for QA.
Current Builder status: all five implementation ACs covered; QA/Review pending.

Base main: e72b62e. No factory/scene/WBC files changed. This is the separate
wheel model/motor diagnostic stage, not #29 RL or hardware validation.
Codex skills readiness PASS; implement/tdd/codebase-design/verification and
self-review helpers read; simplest-solution-first fallback applied. No child
agents or agent CLIs. User's supervising instruction overrides the legacy
400-line size cap with root auto/cap0 for this focused model ticket. Merge and
Done remain Reviewer-owned after independent QA on the exact head.

Local: `python3 -m unittest discover -s tests -v`:99 tests,9 skipped, PASS.
Four new behavioral tests cover the torque-speed envelope, signs/nonfinite
inputs, periodic angle observation, source ankle derivation, invalid mass and
rejection of the old wheel/sole overlap geometry.
Mutation replacing the speed-dependent clamp with a constant30 Nm clamp fails
at w10 rad/s (expected15, actual30). Restoring it passes. Python compilation,
`bash -n` for the new launcher and JSON parsing PASS; existing configured
verification commands also PASS. These are source checks, not physics proof.

Native artifacts are outside Git at
`/home/mmv/isaac_lab_arena/issue28/runs/`; each attempt has remote tmux,
command/PID/logs/source SHA256/exit.status. No install or dependency changes.
The runtime's SOURCE_SHA256SUMS check passes before execution. SSH banner
failures were intermittent; no tunnel or unrelated process was modified.

Retained attempts:

- v1 exit1: missing ankle path; audited geometry is nested. Fixed name+rigid-body
  lookup and added assembly to every spawned root.
- v2 exit1: full110-body/55-DOF model and original inertia audit passed; contact
  sensor omitted new bodies. Added contact reporting on the engineered bodies.
- v3 exit1: measured physical impulse .061699495 rad/s vs analytic .061728395;
  1159 substeps had matching command/envelope dispatch, then Kit tracking camera
  became degenerate during the untrained continuation. Recording and trace kept.
- v4 exit1: finite/reset isolation/native model/impulse/nonfinite rejection PASS,
  peak original mimic residual .00329543 rad. Height-loss stop at848 ms; loaded
  rolling samples env0[0,0],env1[184,106], so the combined gate correctly FAILED.
  Follow-up uses the accepted main Green scene's nonreplicated physics/cloning
  configuration and saves native initial body poses to diagnose the asymmetry.

The flags `qa_accepted` and `independent_review_accepted` remain false. Model
acceptance, downstream training permission and overall Green/factory success
cannot be inferred from this Builder report.

Final source attempts and remaining gate:

- v5 exit1 reproduced v4 despite nonreplicated physics; configuration alone was
  not the cause. v6 exit1 split contact sensors and reduced initial air gap.
- v7 exit1 moved hub z to-.25 and adapter length to.25 m, clearing the unchanged
  stock sole by25 mm; static original-joint targets now use scale1/no offset.
- v8 exit1 uses2 Nm then-1 Nm axle probes; native fixture additionally verifies
  positive speed saturation, negative physical reversal and150 W motoring cap.
- **v9,2 env,exit1:** final source. Native110 bodies/55 DOFs/freebase, all original
  masses/COM/inertias/limits, added wheel+adapter inertias, continuous hub limits,
  finite states, nonfinite input rejection, physical impulse, dispatched clamp,
  signed work, separate collider envelopes and selected reset isolation PASS.
  Contact view paths/transforms match the corresponding robot wheel at every
  step (identity map[0,1]); indexing was not the explanation. Peak mimic error
  .001964447 rad; stop749 ms for env0 height loss. Rolling samples env0[2,2],
  env1[131,153]; **strict per-environment drive gate FAIL**. No acceptance claim.
- **v10-single,1 env,exit0:** identical final source/profile. All native gates
  PASS, including loaded physical rolling samples[38,65], peak mimic error
  .001288482 rad,1236 substeps, root drop.30032855 m. The untrained robot then
  reaches the height-loss stop; this is transient diagnostic rolling, not balance
  or an RL policy. No reset/pose write occurred inside measurement.

Final runtime-owned sources match this checkout exactly (SHA256):

| File | SHA256 |
|---|---|
| actuator.py |54f96fc7c73dd67670f40850aa97e639b767b4b82447aea5197951d65e9d667f|
| model.py |2eba8141e3940739cf7900b6f9e7c00bef223820392a7f7821de1cb9822a1ae9|
| motor.py |8eaa41be38d5c5958b0af7666e4d459a1ce59b7f619f1c67fefbc93feaa1bf58|
| run.py |13d54ecf9421ff4b0298e35dc1093a68954a8754e1378636a8ea5eb987310d72|
| launcher |f5a59b92a2fb6c1a7da4d3b37ccceef549280ee059da5cb55700f7de494221cd|
| profile |04e648d19273243fc989353ba8e6dcc54b353317396a3d415b262307f96bf8f8|

Native video: `v9/video/green-wheels-DIAGNOSTIC-NOT-RL_0000.mp4`; all earlier
attempts remain intact. `native-model.json`, `native-bench.json`,
`joint-frames.json`, `colliders.json`, `contact-view-map.json`, `trace.jsonl`,
`source.sha256`, `command.txt`, `pid`, `run.log` and `exit.status` live alongside
it. No meshes, weights, video or raw trace is committed.

Self-review against fixed point e72b62e: Standards — source syntax/tests and
scope clean, no factory edits or dependency drift; Spec — strict2-env loaded
rolling remains incomplete. This is an intentional partial draft; issue28 must
stay open/Ready, #29 must not train on an accepted-model assumption. Next work
must diagnose/resolve this bounded physical diagnostic without weakening the
rolling gate, adding root support or claiming the old WBC is a wheel policy.
Independent QA and Review remain outstanding. No hardware data is requested
as a blocker; all proposed hub values are documented simulation assumptions.


## Continuation: matched world-position contact diagnosis

Scope remained #28; no children/agent CLIs, training, hardware commands,
factory/WBC changes, dependency changes or tunnel changes. Re-read issue28,
all issue/PR comments and author notes; actual Codex readiness and helpers PASS.
Ready was unclaimed and all previous jobs terminal before claiming Building.

Raw artifacts remain in `/home/mmv/isaac_lab_arena/issue28/runs/`:

- v11-plus: single env at initial world X=+12.5 m, exit1,749 steps,[2,2].
- v12-minus: single env at X=-12.5 m, exit0,898 steps,[151,188].
- Comparison against the corresponding v9 environment through all749 common
  steps gives **exactly zero difference** in wheel poses, joint angles, forces
  and wheel velocities. Initial q/dq/hold targets match exactly. Clone count,
  global stop and sensor indexing are not causes of env0’s contact failure.
- Initial full mass85.828138 kg; COM x relative to mean wheel centres -1.2384 mm,
  COM y relative to support centre -.3035 mm, wheel centres z=.1829154 m;
  both environments match after translation. Original sole remains25 mm above
  wheel top. Axles start aligned to world Y. Native wheel COM offsets are zero.
- Independent centred finite differences of wheel poses agree with native link
  velocities: median linear errors .00598/.00656 m/s and angular errors
  .00658/.01243 rad/s for v9 env0/env1. Pinned `base_articulation_data.py`
  explicitly defines body_link_vel_w at the actor frame in world coordinates.
  No COM correction or slip-threshold change was justified.
- On the200 m cuboid env0 first contact is step24, env1 step25. At step26 the
  env0 right wheel has lateral Fy=-826.0 N and Fz=607.5 N, followed by loss of
  support and large lateral motion. This is a contact-geometry counterexample;
  no claim about the internal PhysX numerical mechanism is made.
- v13-plane exit1: ineffective A/B due to modifying a configclass class default
  instead of the constructed config instance. Native collision inventory exposed
  that the cuboid was still used. Retained; not counted as plane evidence.
- v14-plane exit0: real native `Plane` collider, both environments [659,659],
 683 steps. Same wheel parameters, root height, original targets and torque
  probes. Native materials identical across envs (.5/.5/0 stock, .8/.8/0 wheels),
  rest offsets0. Only the actual floor collider changed. At step26 plane wheel
  normal loads are410–434 N, lateral forces about -7.4..3.8 N; support persists.
  The physical floor has a visible mesh; no root fixture or body lock was added.

The default now uses the maintained pinned `GroundPlaneCfg` with its existing
cached checker asset and inherited default physics material. `--ground box`
preserves the failing experiment. `--initial_x` is a bounded finite initial
configuration, never a runtime root write. New startup/contact snapshots record
q/dq/targets, native materials/offsets and collider paths. No robot/model/profile
change was required.

Measurement fixes only strengthen acceptance: normal load is Fz instead of the
full force norm, and every wheel in every environment needs >10 rolling samples.
Slip/speed/tilt limits remain .5/.02/.1. Negative witnesses reject air spin,
sliding, lateral-only load, stationary wheels, tilt and borrowing another
wheel/environment’s counters. Restoring the old norm or sum gate fails those
witnesses. Reset uses the existing compare_neighbors audit and snapshots both
articulations’ root/q/v, actions/previous actions, counts, global clock, rolling
counters and both motor-work accumulators. Mutation of any neighbor field or
clock fails. The global fall stop is unchanged; per-env terminal/truncation
outcomes are explicit, with no discarded denominator.

### Final executed source

- v15-final-two: exit0,683 steps, rolling [[659,659],[659,659]], both untrained
  height stops, peak mimic residual .0000604811 rad. Motor impulse .061699495
  rad/s versus analytic .061728395. Full model/readback/clamp/nonfinite/finite/
  reset/isolation/power checks PASS. Video:34 real native frames, filename
  `video/green-wheels-DIAGNOSTIC-NOT-RL_0000.mp4`.
- v16-final-one: exit0,683 steps,[659,659], untrained height stop (.300108 m
  root drop), peak mimic .0000569423 rad. Same model/motor/finite/reset gates
  PASS;34 native video frames. Both final jobs terminal; no duplicate restart.
- Median loaded wheel centre speed1.059 m/s, normal load352 N, slip ratio
  .00058–.00084 in the controlled two-env plane run. Wheel q progresses from
  .019 to5.013 rad over loaded samples; translation without rotation cannot pass.
- v15 PID1092883; v16 PID1093572 (timeout wrappers, child Python terminal).
  Each directory preserves command.txt, start/end.utc, pid, logs, exit.status,
  source.sha256, native-model/bench.json, colliders/joint-frames.json, startup.json,
  contact-settings/view-map.json, selected-reset.json, trace.jsonl and video.
  selected-reset max neighbor errors are exactly0 in all13 fields.
- Existing cached ground USD SHA256:
  `8d86d2473acd68f6e4f3763c52347eee283b521303c56d29b8bd733c72811636`.
  Pinned Lab from_files_cfg.py/from_files.py establish the ground plane
  collider and default-material behavior; no upgrade or network asset fetch.
- Every final executed source/config/launcher SHA256 matches the checkout.
  `final-head-verification.json` in both final run directories binds the pushed
  PR head to these native results by every executed file hash (docs/tests do not
  participate in simulation).

Local final suite:102 tests,9 skipped,PASS. Python/shell/JSON syntax and diff
checks PASS. Self-review at fixed point e72b62e: Standards — focused wheel-only
changes and existing audit reuse; Spec — runtime results establish transient
loaded rolling, not trained balance. Independent QA/Review flags remain false.
The independent lanes must validate this exact source before accepting the model
or unlocking #29. Builder never merges or marks Done.

Current native source hashes (both final runs):

| File | SHA256 |
|---|---|
| green_wheels/actuator.py | 54f96fc7c73dd67670f40850aa97e639b767b4b82447aea5197951d65e9d667f |
| green_wheels/model.py | 2eba8141e3940739cf7900b6f9e7c00bef223820392a7f7821de1cb9822a1ae9 |
| green_wheels/motor.py | 8eaa41be38d5c5958b0af7666e4d459a1ce59b7f619f1c67fefbc93feaa1bf58 |
| green_wheels/run.py | 842cc7d561e5ae3a890a6528b8e624015f967ef580fe5cba65360a681de77c4e |
| green_wheels/diagnostic.py | 251f6d00aaa67a8758f6cbf2139ebd304fa853904c985ccb7f6b2a1c57087a13 |
| scripts/run_green_wheels.sh | f5a59b92a2fb6c1a7da4d3b37ccceef549280ee059da5cb55700f7de494221cd |
| configs/green_wheels.json | 04e648d19273243fc989353ba8e6dcc54b353317396a3d415b262307f96bf8f8 |


AC coverage for independent QA:1 matrix/source-axis audit/staged recipe;
2 native110 bodies/55 DOFs/full original inertias and limits/freebase/wheel
construction;3 physical impulse, signed speed reversal, finite torque-speed
and power/work/negative commands plus loaded rolling;4 native1/2-env
finite/reset/isolation/rolling;5 hashes/tmux/PID/log/exit/video,102 source tests
and syntax checks with factory/WBC untouched. These are Builder evidence, not
independent acceptance. QA and Review must both inspect the final head.
