# Green Wheels RL pilot — #29

Separate whole-body **training** environment; the accepted #28 diagnostic and
factory/WBC files are unchanged. This is a research pilot, not a trained driving
controller or a Boston Dynamics recipe reproduction. Public Atlas material does
not supply a complete training recipe/checkpoint. No sim-to-real claim is made.

## Native model and ownership

`green_wheels.rl_task.make_env` uses the audited Green embodiment and the exact
#28 wheel spawner: 110 bodies, 55 DOFs, 41 original independent leaders, 12 passive
physical mimics and 2 new continuous wheel hubs. Original geometry, inertias,
limits, limited stock ankles, wheel material and cached GroundPlaneCfg remain.
The training scene has no fixed-axle bench. Native model readback reuses #28's
`audit_model`, including assertions against the original URDF mass/COM/inertia,
original joint limits and joint relations confined to the robot itself.

Accepted #28 simulation drive profile is retained: original joints 30 Nm/6 rad/s;
hip/knee 120 Nm, ankles 60 Nm; non-passive hip/knee/ankle stiffness/damping
1000/50, other original gains unchanged. Wheel motor is 30 Nm stall, 20 rad/s
no-load, signed speed-dependent torque envelope, peak motoring power 150 W.
Physical opposing torque provides braking. These are finite simulation assumptions;
real hardware motor/gearbox identification remains unknown.

The policy owns all 43 channels. Forty-one original leader channels request joint
position residuals (`0.15 rad × clipped action`, fingers0.02rad) about the accepted reset pose, clipped to compatible leader/follower URDF ranges;
two wheel channels request `30 Nm × clipped action`. Mimic followers receive no
action. Native position/speed/effort constraints and the unchanged wheel actuator
apply after targets. Original WBC mapping/provenance in
[green-original-wbc.md](green-original-wbc.md) informed separation of leaders and
followers; its walking checkpoint is **not** loaded or called a wheel policy.

## Task semantics

Physics dt is 0.001 s, policy decimation 10 (100 Hz), training episode limit 5 s.
Observation has 166 values: body-frame root linear/angular velocity, projected
gravity, 53 original joint position residuals, wheel sin/cos (four values), all
55 joint velocities scaled by 0.1, vx/yaw commands, and 43 previous/current action
values as supplied at observation time by the native action manager. Wheel turn
count and the raw continuous hub angle are not observation inputs.

Reward manager integrates rates using the native control dt:

- Survival +2/s, terminal fall rate −100/s on its terminal control.
- Upright +2/s with `exp(-10*abs(gravity_z+1))`.
- Forward/back speed tracking +2/s with `exp(-((vx-command_vx)/0.3)^2)`.
- Yaw tracking +1/s with `exp(-((yaw-command_yaw)/0.4)^2)`.
- Torque squared −1e−5, action change squared −0.02, joint limit violations −2.

Upright/tracking rewards require no fall and >20 N summed vertical wheel load;
fall/airborne tracking cannot earn reward. Falling terminates at root height
<0.98 m or projected gravity z>−0.6. These gates alone do not exclude every
reward exploit; native body state, forces, slip and every terminal episode must
be inspected before expansion. A wheel-spin reward is never used.

Episode reset uses native `reset_scene_to_default`, then a ±0.01 rad random root
orientation about the accepted initial pose. Only reset events permit state
writes; root and joint state write entry points throw during rollout. Action,
command, reward and episode memory reset through native managers. The explicit
selected-reset audit checks neighbor state/actions/previous actions/command/
command timer/reward sums/age and the global clock exactly, without stepping.
Native collision envelopes are checked every physics substep. No root force,
prescribed joint trajectory, fixture, attachment or rollout state write is used.

Curriculum is explicit and never advances automatically: `stand` gives zero
vx/yaw, `translate` samples vx∈[−0.5,0.5], `turn` adds yaw∈[−0.5,0.5]. Commands
resample every 3–5 s, with 25% standing commands; y velocity is always zero. This
native command generator supplies targets only; the learned policy supplies all
physical actions. Translation/turn stages require a separately reviewed balance
result first. No expansion or motion-stage learning is claimed by this slice.

## Bounded execution and recovery

Use the pinned Arena venv and installed RSL-RL 5.5 `OnPolicyRunner`, PPO, Adam and
Lab wrapper, with no dependency changes or replacement PPO implementation. Actor
and critic each have [128,128] ELU hidden layers; separate normalization, actor
Gaussian std0.3, clip actions1, 32 controls/update, 5 epochs×4 minibatches,
adaptive LR0.0003, KL0.01, clip0.2, gamma0.99, lambda0.95, entropy0.005.

Initial budget: native debug1/2, then 8 env ×64 updates, training seed20261116,
900 s maximum walltime/run. Scale only after finite physics/data, verified torque
and reset paths **and** improved first-episode balance. Do not repeat blind seeds
if balance does not improve. Eight training environments do not satisfy #31. The first8-env pilot stopped after17 updates at a physical divergence; a constrained2-env pilot completed8 updates, then a real2-update restart was checked. All balance attempts still failed; no expansion is approved by those results.

Before every launch inspect `ssh -G ml-rig`, local/remote tmux, existing PIDs/logs,
GPU memory and disk. Use a fresh external directory and a dedicated remote tmux:

```bash
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/<fresh-name> \
  bash scripts/run_green_wheel_rl.sh --mode train --num_envs 8 \
  --iterations 64 --stage stand --seed 20261116 --visualizer none \
  --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

The launcher snapshots code/config, writes source.sha256, checks pinned runtime
SOURCE_SHA256SUMS, records SOURCE_REVISIONS/command/pid/native.pid/log/start/end/
exit.status. Artifacts and weights stay outside Git. Training writes TensorBoard
reward curves, updates.jsonl, baseline.json, after-pilot.json, checkpoint.pt and
checkpoint SHA. Baseline/after-pilot take the first episode of **every** environment
using the same training seed; all pre-reset outcomes remain in physics.jsonl.
This is training diagnostics, not heldout evaluation.

Checkpoint save hooks add RNG and actual update/optimizer-step counts even to
periodic checkpoints. `--checkpoint <external-path>` restores model/Adam, advances
upstream's zero-based iteration, starts a new seeded episode, then restores the
saved RNG before learning. It does not claim a deterministic continuation of
PhysX contact caches. The last update also runs twice from identical serialized
model/Adam/RNG/rollout storage and compares complete saved tensor state (≤1e−6).
That verification executes an extra set of optimizer steps; raw step count must
report them separately from accepted training iterations. This check and a real
restart are still runtime gates until their artifacts have been inspected.

## Frozen motion evaluation

`configs/green_wheel_eval.json` was committed in3acd106 before any final evaluation.
Reserved heldout seeds17029/43029/91029 differ from training20261116. One continuous
first episode/seed: stand2s; forward24s at0.5m/s; backward24s at−0.5m/s; left/right
4s each at vx0.2m/s and yaw±0.5rad/s; stop3s. No resets between segments or best
attempt selection. The future evaluation runner must extend the training horizon
to61s without changing physics/policy and feed only those vx/yaw targets.

Each straight segment must make at least10m signed displacement along its initial
heading, planar velocity tracking RMSE≤0.2m/s (including lateral slip) and yaw RMSE≤0.25rad/s. Stop requires planar speed<0.1m/s
throughout a full final1s; sparse/nonfinite/nonmonotonic traces, invalid speed norms and any fall fail.
`evaluation.score_segment` supplies source-tested outcome gates. Full native
evaluation wiring, all three attempts and continuous forward/back/turn/stop policy video are outstanding. `--mode characterize --checkpoint <path>` only records first balance episodes with frozen weights and no optimizer updates; a failed prefix is not motion acceptance. `--native_video` selects Kit explicitly and fails if no mp4 is produced.
No heldout result is inferred from training reward or a diagnostic video.

## Official pinned references read before integration

- [Arena author-environment](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/skills/developer/author-environment/SKILL.md): discover/composition before extension; YAML cannot express this custom RL observation/reward/optimizer task. Reuse audited embodiment/spawner; train with Lab's native manager environment, as existing Green locomotion tasks do.
- [Lab native RL environment](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/envs/manager_based_rl_env.py): termination/reward are computed before same-step autoreset; pre-reset sampling is necessary.
- [Lab RSL wrapper](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab_rl/isaaclab_rl/rsl_rl/vecenv_wrapper.py): wrapper resets on construction, clips actions, returns TensorDict and timeout data.
- [RSL-RL5.5 runner](https://github.com/leggedrobotics/rsl_rl/blob/v5.5.0/rsl_rl/runners/on_policy_runner.py): use native rollout/PPO updates and save/load; checkpoint iteration is zero-based. Installed PPO `save/load` includes actor/critic/Adam, but not simulator/RNG, so those semantics must be explicit.

Installed exact source for these APIs and rl_cfg.py/events.py/video_recorder.py was read on mlrig. Native command logging success_rate is not task success; all actual falls are reported independently. Native joint speed caps can have observed excursions (ankle-roll9.95rad/s at configured6 in pilot2-v2); those are unresolved, not a limits PASS. Reset draws use the framework shared RNG; instantaneous neighbor-memory isolation is checked, independent future per-env RNG streams are not claimed.
Arena revision12dd2bd; Lab e3f7d9ff; root VERSION3.0.0, package28.0.0, Sim6.2.0.0.

## Substep diagnostic continuation

[Builder v2](../super-board/runs/issue-29-build-v2/REPORT.md) records the finite-budget
recorded-input A/B after reading all four historical terminal runs.
`GREEN_WHEEL_ENTRYPOINT=green_wheels.diagnose` selects a separate opt-in diagnostic
through the same snapshot/tmux launcher; default training is unchanged. It accepts
`--actions <external JSON [controls,2,43]> --ankle_factor 1` (or0.1), at most120
controls, fixed training seed20261116 and no optimizer. Raw q/dq, requested targets,
actuator torque telemetry and normal/friction wheel contact forces are recorded
every1ms with checked backend-to-user ordering. Fault state is written before
nonfinite/mimic guard exceptions. Recorded actions are experimental inputs; no
playback counts as a learned controller or physical task acceptance.

`python -m green_wheels.trace_diagnostic --trace <physics.jsonl> --mapping
<mappings.json> --limits <JSON joint-order list>` performs read-only control-sample
triage and reports input SHA256. Use native-model readback limits, not a fitted
threshold. Outputs belong outside Git. Control samples cannot resolve substep
event order; absence of control-sampled excursions does not prove speed compliance.

Continuation v3 adds `--contact_pairs` to the diagnostic: exact native rigid-body
filters report contact points, normals, separation and normal impulse (`dt=1`, N s).
Readback mapping is verified against installed tensor API paths. This is diagnostic
instrumentation and cannot establish solver impulse ordering.

`--safe_terminal` is an opt-in training/diagnostic contract (checkpoint version 2).
Raw mapped q/dq are checked after every 1ms physics step. A speed excursion beyond
the unchanged native limit +0.001rad/s, or physical mimic residual >=0.05rad,
latches an episode failure. The manager terminates at the next ordinary 10ms control
boundary (0..9 remaining substeps); those substeps retain normal physics and commands.
No rollout state/action writes, velocity clipping or mid-control resets are added.
Nonfinite native state remains a fatal error. Failure penalty is -100/s, integrated
by the normal reward manager (-1 for a 10ms transition); true termination prevents
timeout bootstrapping. Only selected episode resets clear the latch. Native failures
are reported separately from physical falls and survival timeouts, never as success.
Old checkpoints are rejected for this changed reward/termination contract. Stable
balance and the frozen heldout motion acceptance remain outstanding.
