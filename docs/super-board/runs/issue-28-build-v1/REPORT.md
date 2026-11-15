# Builder #28 — derived Green Wheels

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
