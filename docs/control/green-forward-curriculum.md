# Forward curriculum experiment — issue #5 remains open

This dependent stage starts at standing commit dee68970de86579cb407c84db1d41db66c5ce8a0
(PR21, based on PR17). The standing task and its OWN359 checkpoint remain the reference.
No old-project scene, policy or controller is used. Ten metres, manipulation and 100 full
factory episodes remain separate, unfulfilled acceptance criteria.

The first exploratory hypothesis changes command x to .20m/s, tracking std to .12 with
weight4, and positive biped air-time weight to1. A stationary robot earns only
exp(-.20²/.12²)=.06218 of the tracking maximum. The pinned air-time term's strict
command-norm>.1 gate is active. This avoids the weak incentive at command.1/std.5;
it does not establish that PPO will find a gait. The twelve leg residuals remain bounded
at .05rad; all29 upper leader targets stay neutral. Episode12s, alive+1, fall-200,
noise off, 106bodies/53DOF/41actions/12mimics, dt.001/dec33/solver32/4, all physical
joints, masses/inertias, free base, gravity and simulation actuator assumptions stay inherited.

Use `scripts/run_green_forward.sh` in an inspected remote tmux. Export GREEN_CODE_ROOT,
a fresh GREEN_RUN_ROOT, GREEN_PHYSICS_HANDOFF and GREEN_RESUME_MANIFEST. The OWN manifest
must have origin_run beginning `OWN fresh`, full_model=[106,53,41], own_checkpoint and
checkpoint_sha256. Training requires explicit `--max_iterations` in 1..30 and resolves at most256env.
Example training arguments:

```bash
--num_envs 256 --max_iterations 10 --seed 17 --visualizer none --device cuda:0 --rl_library rsl_rl --kit_args=--/renderer/multiGpu/enabled=false
```

The launcher copies source, launcher, lineage manifest and physics handoff, hashes them,
and records command/PID/log/start/end/exit. It uses physicalGPU0 and two CPU threads.
Never restart on SSH timeout: inspect that recorded PID, exit file and log first.
Weights and simulation artifacts stay on mlrig, outside Git.

Set GREEN_FORWARD_MODE=eval for deterministic OWN-checkpoint evaluation on seeds17/43/91;
pass `--seconds 5` (up to90) and the same visualizer/device/kit flags, without training flags.
Each seed resets only its selected environment before rollout. Native root pose/velocity
write entry points are guarded after initialization. Fall/timeout auto-resets are disabled
within the evaluation horizon; each diagnostic freezes at its first fall/nonfinite state.
Evaluation exit0 means the diagnostic ran, not walking acceptance; inspect evaluation.json.

Telemetry is sampled before training's automatic resets and never accumulates distance or
steps across episodes. A candidate step needs an unloaded ankle link to rise15mm from its
first control sample and then land with >5N normal force, using33 physics-sample contact
history. This is a conservative link-clearance diagnostic, not a sole-geometry proof.
The report includes root displacement, minimum height, maximum tilt, foot rise, landings,
contact alternations, finite body poses/velocities and joints, and falls. Reward or upstream
`Metrics/success_rate` cannot substitute for those measurements.

Optional `--step_reference` evaluates a NEW numerical joint-reference hypothesis with OWN
standing residuals: .5s onset delay, smooth2s ramp, 2s left/right swing cycle, knee .25rad
stance +.55rad swing, hip/ankle pitch compensation and .16rad lateral sway. Native PD
receives only joint position targets, clipped to original joint limits and slew-limited
at2rad/s. No root forces, pose/velocity writes, attachments or asset changes are introduced.
This controller is experimental and may fall; its result must be retained, never promoted
on source checks or the presence of a sinusoid. It is opt-in and does not change the
standing task or the first PPO hypothesis.

Upstream references read in the pinned installed source: Arena README and
skills/developer/author-environment/SKILL.md; Lab skills/user/create-environments,
skills/user/debug-rl-training; native train_rsl_rl backend, JointPositionAction processing,
and velocity/mdp/rewards.py. The gap is Green-specific gait acquisition and diagnostics;
the native trainer, manager terms, contact sensor, PD and frozen embodiment are reused.

Integration constraint from `/tmp/green-phase-profile-handoff.md`: r43 hand/pliers contact
used different shoulder/wrist/finger gains, limits and finger rotor settings. Its proof
cannot validate the current upper-neutral gait profile. Before expensive integrated
training, validate one fixed full-episode profile with a cheap standing/gait and contact
probe, or independently verify a narrowly owned drive transition without resets/root or
object writes. The robot must reach the hand approach posture through joint actuation.
Current bounded gait diagnostics preserve their original profile to terminal.

Executed bounded results (diagnostics, not acceptance):

- r48 native smoke:2env/32controls/1update, exit0, finite, upper neutral, zero falls/steps.
- r49 OWN359→OWN368 pilot:256env/10updates/320controls, native exit0 and PID328840 absent.
  All256active +1completed episode finite. Completed env225 fell at6.93s while moving
  backward−.733978m. Total steps0/alternations0. Active mean dx.054091m (range.016713–.092407m).
  PPO `Metrics/success_rate=1` is unrelated to ten-metre success.
- r50 deterministic OWN359, command.20, seeds17/43/91:5.016s, zero falls/steps,
  dx.062235/.071226/.068572m, max tilt.070115/.074811/.074114rad, exit0.
- r51 OWN359 with new phase reference: all three seeds fell at2.904/2.772/2.871s,
  dx.658608/.588801/.645226m; legacy counter reported one right-foot landing per seed, zero alternations.
  Max right ankle rises.091214/.067939/.085559m include the fall transient.
  Earlier2.112s samples showed15.7–20.9mm right-link rise while still upright.
  The old r51 row lists alias final counters/clearances: row timing is ambiguous.
  Keep that immutable evidence; do not infer a stable completed step from its counter.
  Forward displacement ending in a fall is not gait proof. Native exit0 means the
  evaluation executed; walking_acceptance=false. Reward does not establish a reason to extend this zero-step PPO run.

External immutable evidence roots: `/home/mmv/isaac_lab_arena/issue5/runs/`
`forward-smoke-r48`, `forward-pilot-r49`, `forward-baseline-r50`, `forward-reference-r51`.
OWN368 is `forward-pilot-r49/logs/rsl_rl/green_forward_pilot/2026-11-14_09-11-50_forward020_std012_scale005/model_368.pt`,
SHA256 `1af4004eb5d4fc21dd481105601c3839d6cf83bf525722eeea7d29892e715363`;
CPU audit:76finite tensors. r49 forward-runtime SHA256
`bbf9adb6dfbbdae0ab6bf30b37a98daa912ad3f1c9d57d2f207de5281a1f2cdc`.
The first pilot snapshot predates the later CLI update bound and body-velocity telemetry;
its own source.sha256, manifest and command remain authoritative and unchanged.

The next single-variable ablation is `--step_reference --reference_stride 0`:
remove the .08rad fore/aft swing term, retain knee lift and lateral reference. It tests
whether foot alternation can become stable before reinstating forward stride. Evaluation
traces additionally retain native root/foot poses, contact force, joint positions and targets.

The current event counter additionally requires at least66ms flight after the observed15mm
clearance threshold, with height>=.8m and tilt<=.35rad throughout the unloaded interval.
An unstable interval invalidates that swing until contact; events retain lift_s/landing_s.
Rows copy list values so future samples cannot rewrite old counters. Raw native poses,
forces and joint states supplement the counter. No event alone establishes ten-metre gait.

r52 stride0/2s phase failed finite-state audit at control114 (3.762s), exit1, upper neutral.
The last periodic forward diagnostic at control96 is a prefix, not a terminal result;
standing-runtime.json and run.log retain the actual rejection. New code persists every
fall/nonfinite diagnostic immediately and writes evaluation.json before rethrowing an error.
r53 OWN368 replay passed execution at5.016s, all seeds finite/no falls/zero steps;
dx.061267/.067820/.066695m, max tilt.133921/.159593/.140542rad. It is not an improved gait.

`--slow_transfer` is an exploratory support/cadence ablation:4s cycle and.24rad lateral
reference, with `--reference_stride 0`; other reference terms, native caps and standing
residuals stay fixed. Its8s pilot tests stable alternation before adding forward stride.
