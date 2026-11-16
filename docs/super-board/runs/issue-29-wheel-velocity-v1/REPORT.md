# #29 wheel velocity v1 — WIP-PARTIAL, physical gate FAIL

Opt-in bounded wheel-speed references with an explicit1ms torque servo are
implemented. **No fullGreen1/2 rollout or PPO was launched after the fixture
gate failed.** This is not pilot-ready balance or completed #29. Prior reports,
old torque checkpoints and the supported-hip-v1 FAIL remain unchanged.

## Contract, provenance and accepted physical model

[Control contract and analytical gain](../../../control/green-wheel-speed-reference.md):
43actions, unchanged41 position channels; last2 mean±20rad/s references only
under `velocity-v1`. `tau_request=.648*(reference-native_dq)` Nm is computed on
every1ms explicit-actuator invocation. Gain chosen from accepted wheel axial
inertia.0324kg*m² and50ms isolated-wheel time constant; no integral/windup.
Reference/action/state/effort-bypass checks fail closed. WheelMotor remains final
authority30Nm/20rad/s/150W peak POSITIVE motoring power. Braking work is signed,
not limited to an invented150W regenerative rating. No velocity/root writes,
root forces, ideal velocity drive, attachment or gain/cap/model modification.

Torque actions stay default. New contract records controller identity/gain/
bound/feedback period, so same-shaped torque heads cannot load as speed policies.
RSL5.5.1 `load` mutates algorithm state, therefore validation now precedes it;
a behavioral test verifies incompatible state never reaches that method.
Reward-only old actor transfer rejects the changed interface. No checkpoint
transfer/load/PPO/update/optimizer call occurred here. Observations/history,
critic/reward/failure rules were not simultaneously changed.

Actual pinned Flamingo source read: develop b5a91c03e6b2f0c59cacd5b27d8e4aa45411527b,
velocity_env_cfg.py wheel JointVelocityAction scale40; its stand-drive config
selects flamingo_rev03_2_3.py with DelayedPD wheels stiffness0/damping.7,
effort36,velocity50,armature.01,delay0..4. These parameters were not copied.
Pinned README/GitHub metadata advertise MIT; inspected Python files separately
carry BSD-3-Clause/Isaac Lab copyright. Independent Green code uses only the
reference/torque architecture idea; no policy/model/nested runtime installation.
Exact primary-source URLs are in the control document. Pinned Lab3 explicit
IdealPD.compute emits only clipped effort; JointVelocityAction stores a target;
manager applies actions and articulation recomputes explicit actuators each
physics substep. Pinned Arena author-environment skill/README and installed RSL
load/contract APIs read before integration. Runtime unchanged: Arena12dd2bd73077ac3dd842202c74b152596a806014,
Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4, VERSION3.0.0/package28.0.0,
Sim6.2.0.0/Torch2.11/RSL5.5.1. Per-run SOURCE_SHA256SUMS verification passed.

No new native fullGreen model audit was executed. The opt-in path reuses the
accepted110bodies/55DOFs/12mimics/freebase assembly and unchanged original
geometry/mass/COM/inertia/leg120/120/60Nm at6rad/s. Historical evidence is not
presented as this wave's fresh1/2 evidence. Physical source/profile hashes:

- configs/green_wheels.json:04e648d19273243fc989353ba8e6dcc54b353317396a3d415b262307f96bf8f8
- green_wheels/model.py:2eba8141e3940739cf7900b6f9e7c00bef223820392a7f7821de1cb9822a1ae9

Both match unchanged parent and all four new run snapshots. All controller
modules match final source in all four runs; final staged executable/test/profile
identity26/26. Diagnostic harness changed for explicit API-only tests and to
check cumulative energy residual; the whole final harness was NOT replayed as a
new physics PASS. Immutable original snapshots and failed traces are retained.

## Predeclaration, native result and protocol errors

[Original fixed plan](experiment-plan.md) published before launch:
[issue](https://github.com/mizinovmv/isaac-lab-arena/issues/29#issuecomment-6908487010),
[PR](https://github.com/mizinovmv/isaac-lab-arena/pull/33#issuecomment-6908487311).
Cumulative budget600s, actual four native jobs39s. Existing #28 fixed-axle fixture
is ONLY an actuator unit bench, never hidden support for Green balance.
No learned checkpoint or heldout seeds were used. No thresholds/gains/waveforms
were retuned after outcomes. Every failure is retained:

|run suffix under issue29/runs|UTC start/end|wall|exit|outcome|
|---|---|---:|---:|---|
|velocity-v1-fixture2|05:50:41–05:50:45|4s|1|nested class `sim` name error, before physics|
|velocity-v1b-fixture2|05:51:27–05:51:34|7s|1|native initialization rejects21rad/s over unchanged20 limit|
|velocity-v1c-fixture2|05:53:00–05:53:21|21s|1|all9×350substeps completed; physical saturation gate FAIL|
|velocity-v1-interface-unit2|05:55:53–05:56:00|7s|0|API-only native fixture checks, ZERO rollout steps|

Native rejection of initial21 was not bypassed by a state write or raised cap.
The legal initialization20 was explicitly disclosed; it does NOT satisfy the
original physical overspeed proposal. Both±21 braking signs were checked only
with synthetic inputs to the real native actuator.compute. No physical
overspeed impulse proof is claimed.

All2fixture environments identical outcomes;3150steps each,1ms dt. References
0,+2,−2,+8,−8,0,+20,−20,0, each350ms. Native q/dq/request/applied torque,
signed power/work, kinetic change and impulse residual retained every substep.

|reference rad/s|final speed rad/s|absolute error rad/s|max trajectory error vs ideal scalar recurrence rad/s|
|---:|---:|---:|---:|
|0 from20|.0166882|.0166882|.0184784|
|+2|1.9933636|.0066364|.0049517|
|−2|−1.9916831|.0083169|.0049249|
|+8|7.9717321|.0282679|.0197821|
|−8|−7.9667368|.0332632|.0196962|
|0 from−8|−.0066475|.0066475|.0073931|
|+20|19.9334316|.0665684|.0495701|
|−20|−19.9167595|.0832405|.0493183|
|0 from−20|−.0166186|.0166186|.0185013|

E-fold crossing50ms for all±2/±8, consistent with analytical50ms. Endpoints
are finite-horizon errors, not identified steady-state error. Ideal P load
error remains load_torque/.648rad/s; fullGreen loaded inertia/slip unmeasured.
Native effort-buffer vs emitted torque error0; unchanged scalar envelope error0.
Maximum torque25.8768654Nm; max post-step speed19.9334316rad/s (initial20).
Max positive power64.7965012W; minimum signed braking power−515.8146973W.
All states/commands/power/work finite. Max physical `I*delta_dq/dt-torque`
residual.0332412Nm after first substep<.05Nm predeclared local gate. Per-step
kinetic/work residual.000661987J<.02J. Per-env integrated positive work15.4387595J,
negative−21.4872291J, net−6.04846963J vs kinetic delta−6.47999568J.

**Overall physical gate FAIL, not PASS:**

1. Saturated substeps0. The plan incorrectly demanded saturation on bounded
   reference±20 with Kp=.648. Analytically opposite-bound request≤25.92Nm,
   while same-direction acceleration slope.648 is below envelope slope1.5.
   Native no-saturation is expected for these legal states, not evidence of a
   broken final limiter. Gain was not raised and gate was not relaxed.
2. Offline integration of retained samples also finds cumulative kinetic/work
   residual−.43086938J after excluding first substep, exceeding the original
   .02J integral criterion. Per-step residual PASS must not be called total
   energy closure. Passive/native dissipation is not identified; no motor,
   contact or PhysX fault inferred. Harness now explicitly accumulates this
   residual so a future run cannot silently substitute per-step for integral
   acceptance. This gate change enforces the existing plan; no new rollout.
3. Physical±21 overspeed experiment was rejected at initialization; synthetic
   native compute checks are insufficient to replace it.

Automatic fullGreen1/2 stages did not start. No loaded rolling/slip, true reset
neighbor isolation/root-write guard of the new fullGreen path, learned stand or
motion acceptance is claimed. The fullGreen diagnostic source exists but is
UNVERIFIED against runtime. Next independent protocol must distinguish command
limiter unit saturation from reachable closed-loop saturation and include all
passive energy terms before launch; no automatic retry/new gain/PPO here.

## Native API unit checks and cylinder lead

[Separate unit declaration](https://github.com/mizinovmv/isaac-lab-arena/pull/33#issuecomment-6908616274):
2fixture env, ZERO rollout steps, original physical gate remains FAIL. Actual
WheelSpeedAction process/apply/reset clears row0 raw/processed/native velocity
TARGET, preserves row1 target/reference8rad/s exactly. NaN action, NaN reference,
nonfinite state, >20reference and nonzero effort bypass rejected. Compute output
contains effort only, both position/velocity outputs None. Native final limiter
synthetic999Nm request at10rad/s gives15Nm; signed±21 speed braking checked.
This is API-unit evidence, not fullGreen isolation/physical saturation proof.

Shipped6.2 binding omni.physx110.4.4 exposes
SETTING_COLLISION_APPROXIMATE_CYLINDERS=/physics/collisionApproximateCylinders;
actual value=false and `/defaults/...`=false, read BEFORE stepping in v1c.
Both fixture wheel collision prims are authoredCylinder (anchorsCube). Public
binding geometry/shape name search exposes only a vehicle-ground-shape constant;
public articulation tensors provide no cooked geometry-type query here. This is
not a direct cooked-analytic-cylinder readback. FullGreen collider settings
were not freshly audited because its stage was not launched. No setting,
collider or profile change; no dangerous geometry defect causally established,
no combined geometry/controller A/B and no claim of a PhysX bug.

## Tests, source verification, lifecycle and remaining AC

Actual Codex readiness from authoritative ROOT config PASS; resolved skill files
loaded and simplest-first fallback used. No children/agentCLI/shellworktree.
Started in T3 checkout, detached to required unpublished head dcbeb5e0;
oldtree read-only. PR33 is continued on its existing remote branch.
#28Done/#29Ready/unclaimed checked before claim. All42old exits/106PIDs checked
terminal/absent. Final46runs terminal/121recorded PIDs absent, no wheel tmux;
GPU0/1 back282/460MiB, disk112GiB. Tunnel/services/foreign jobs unchanged.
Remote launcher/native PID/start/end/log/command/source/config/exit retained for
every run. Source tests use separate dedicated tmux and exit/PID artifacts.

RED missing controller module then GREEN. First test invocation had an incorrect
unittest module path; retained separately. Initial full pinned suite146/8skips
had one missing test-read document in staging; failed log/exit retained externally,
document restored. Final147tests/8skips pinned PASS; local147/33skips PASS.
Three independent mutations (wrong controller sign, unbounded reference,
nonfinite acceptance) fail meaningful assertions, not import errors. Tests also
cover zero-reference stop/reversal/overspeed/no accumulated state and strict
old-contract/changed-gain rejection before RSL load. Native bypass/saturation/
selected-action-reset tests described above. Shell/Python/JSON/project syntax
and whitespace checked separately; these do not certify physics.

Self-review against fixedbase4293aed4318df3ab82e0c82e5dd1e05d507607ac:
Standards—no open source finding in this slice; runtime diagnostic retains
known gate failure. Spec—architecture implemented, runtime/fullGreen criteria
NOT met. Review performed inline because user prohibited children. Independent
QA/Review pending; own author notes are COMMENTED explanations, no approval.

All full #29 AC stay open: reliable balance/stand, learned forward/back/turn/
stop10m with heldout RMSE/stop criteria, continuous native video and independent
QA/Review. NoPPO/transfer/weights produced; old checkpoints immutable. No heldout
17029/43029/91029, #30/#31/factory/100env work. Ready/unclaimed WIP; no merge,
Done/watch or overall goal PASS. This is not an access Blocked condition.

root-cause-hash: 2bd3632a9e15

## Reproduction and external artifacts

Existing pinned Python:
`/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`.
Cwd `/home/mmv/isaac_lab_arena/issue29/wheel-velocity-v1/source`.
Immutable commands/config/source copied by existing launcher. No rerun may
reuse these run directories. General command used for each table row:

```bash
GREEN_WHEEL_ENTRYPOINT=green_wheels.velocity_bench GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/<fresh-name> GREEN_WHEEL_WALL_SECONDS=<remaining-budget> bash scripts/run_green_wheel_rl.sh --scope fixture --num_envs 2 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

API-only job substitutes `--scope interface-unit`,90s timeout. Wrapper commands
`launch.sh`, `launch-b.sh`, `launch-c.sh`, `unit.sh`, logs/PIDs/exits/identity and
source suites/negative variants live in `issue29/wheel-velocity-v1/` outsideGit.
Native total4+7+21+7=39s<600s, no unknown-running run restarted. v1c3150steps
were not repeated after FAIL. All raw native outputs/plots/assets stay outsideGit.

|artifact (relative to issue29/runs/)|SHA256|
|---|---|
|velocity-v1c-fixture2/fixture-model.json|d235cb90b5d954d86000b05ae08f4e1f9c89733f76908e04930c874b75a3bc35|
|velocity-v1c-fixture2/fixture-result.json|72d7a484c587312b9ebc33c847ae98593ee693e5a88c2c653c3295e5d73ce177|
|velocity-v1c-fixture2/cylinder-settings.json|60c007c65e9ce5b98ca2d2b07a351a3d270552b75ddeca29d00a7fe9fba56e4b|
|velocity-v1c-fixture2/command.txt|8600f4ee9fe27a65d5c084caea4d9769ee66a3b23cb2214ef72ac2448b080845|
|velocity-v1c-fixture2/source.sha256|1c791435a6bd4313dca34d156b34825046f7df826f151ed9a1b90467d494ddd8|
|velocity-v1c-fixture2/fixture-native.jsonl|94c9fd358393effccf3b71acbe293e748e11b03a7d7c5e70d3debbaa7864809e|
|velocity-v1-interface-unit2/fixture-model.json|d235cb90b5d954d86000b05ae08f4e1f9c89733f76908e04930c874b75a3bc35|
|velocity-v1-interface-unit2/cylinder-settings.json|60c007c65e9ce5b98ca2d2b07a351a3d270552b75ddeca29d00a7fe9fba56e4b|
|velocity-v1-interface-unit2/command.txt|38dc28fc91725f1809e00f1d5600239af5c364acfe2df453b1417b1490fc29be|
|velocity-v1-interface-unit2/source.sha256|953b0963a59bcf404c9f0360ce2fd60ca5f6daae876abea0753e9bac5598132b|
|velocity-v1-interface-unit2/interface-unit-result.json|ea1dc1da4d044be9a059262caa0a07f1a291d27186e35afd220060ef5dc4570f|
|velocity-v1-interface-unit2/fixture-native.jsonl|e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855|

Final syntax gate covered26Python/1shell/11JSON files in the complete PR plus
required project commands;147tests/8skips pinned and147/33local repeated on final
code. Cumulative-energy assertion is enforced in source; original native trace
was analyzed read-only, not rerun or rewritten. Native API-unit and physics
snapshots share exact final controller/model/profile modules; differing harness
hashes remain recorded above.
