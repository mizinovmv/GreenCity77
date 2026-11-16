# #29 Builder continuation v4 — bounded larger-batch learning

Final result: **WIP-PARTIAL**. The unchanged physical/task contract learned longer
training-seed episodes:32env×128updates/131072transitions,2580actual Adam steps
(including20extra replay steps), replay error0, selected reset isolation PASS.
Median first-episode age0.925→1.375s, but **all32post-policy attempts fail**:
29falls and3native-failure terminals at0.03s. Stable stand/motion/heldout/10m/video
and independent QA/Review remain missing. Both transient SSH blockers resolved;
all own runtime jobs terminal, no merge/Done/watch. Checkpoint198effective updates
is retained for future compatible training, without discarding learned state.

Continuation of PR33/head7bb320cebd0b9a4eaabdb23cc7a4e63ad7fdb87d, fixed
review base4293aed4318df3ab82e0c82e5dd1e05d507607ac. Task remains WIP until
actual whole-body balance/motion/heldout/video and independent QA/Review pass.
Reports v1/v2/v3 and failed jobs are retained. The earlier waves made concrete
contact/terminal/PPO progress; they did not deliver stable balance.

## Preconditions and evidence boundaries

Actual Codex readiness PASS; resolved implement/tdd/codebase-design/verification/
code-review and simplest-solution-first fallback loaded. User forbids children;
self-review uses both axes inline. Read AGENTS, issue29/all18 existing comments,
PR body/reviews/all40 review threads/author notes. No human replies were present;
40 unresolved author notes are not independent approval. #28 Done, #29 initially
Ready/unclaimed. Claimed mizinovmv and moved Building for this continuation.
Prepared checkout was old baseb4b2e70 on t3/rl-controller-learning; switched to the
existing PR branch. No shell worktree, new branch, child or agent CLI. Old local
checkout remained read-only. Authoritative ROOT board config used (auto/cap0).

SSH resolved localhost2222, no ProxyJump; BatchMode authenticated. Inspected all15
historical runs' exit artifacts and recorded PIDs: all terminal/PIDs absent.
No wheel tmux job; unrelated sessions/tunnel unchanged. GPU0 initially282MiB used,
23843MiB free; disk115GiB free. All long runs below use dedicated remote tmux,
immutable per-run source snapshots, runtime source verification, timeout PID,
native PID, log, start/end UTC and exit.status. No SSH timeout is exit evidence.

Accepted model remains110bodies/55DOFs/12physical mimics/full freebase, original
geometry/mass/inertia/self-collision/gains/caps and #28 GroundPlane. No fixture,
root force/velocity write, runtime attachment, disabled mimic or handcoded balance.
No reward/action/observation/physics/termination threshold changed; checkpoint
contractv2 remains compatible. No heldout seed17029/43029/91029, translation/turn,
#30/#31 or factory runtime was used.30Nm/20rad/s/150W remain simulation assumptions.

## Offline evidence before the experiment

Read pinned Arena author-environment and installed RSL5.5 PPO/MLP/storage plus
pinned Lab joint action definitions. Facts: native action processing performs
scale+default offset then URDF clipping; wrapper clamps raw action to±1 first.
`PPO.load` restores Adam and adaptive LR from saved optimizer groups; normalizers
update after each native PPO update. No dependency upgrade or replacement PPO.

External `/home/mmv/isaac_lab_arena/issue29/offline-v4.py` and `offline-v4.json`
inspect v8 raw samples, checkpoints0/16/63/final, finite model/Adam tensors,
nonzero saved moments, normalizer ranges and action distributions. Saved moments
are evidence of prior real optimization, not an exact reconstruction of the
unrecorded old advantages/KL/unclipped gradients. Those are measured on a new
real rollout before larger expansion. No invented historical gradient values.

v8:4096training transitions,203training terminations; ages q10/50/90
0.04/0.14/0.46s (range0.02..0.85),0timeouts. Applied action clip0.30035%, wheel
clip0.23193%; channel std≈0.314..0.349. Entropy first/last8updates9.3115/10.7196;
LR1e-5 at every update boundary. Normalizer count4096, means range−0.997..0.877,
std0..0.4815 (constant channels have zero variance). All saved tensors finite.
No demonstrated action ordering/radians/default-offset defect, missing tilt or
angular-velocity observation, or global action saturation. Gamma.99 at100Hz has
~1s discounted horizon; GAE lambda.95 adds a shorter credit horizon. These are
configuration hypotheses, not proven bugs or a reason for arbitrary PPO changes.

Reconstructed mean weighted control rewards from native v8 samples:

| term | mean/control | sum over4096 transitions |
|---|---:|---:|
| survival | +0.019253 | +78.86 |
| upright | +0.016598 | +67.986 |
| native failure | −0.048828 | −200 |
| smoothness | −0.001770 | −7.249 |
| torque squared | −0.000980 | −4.014 |

Failure costs−1 on a10ms transition, not−100; alive survival+.02, maximum loaded
survival+upright+track+yaw+.07/control. Smoothness does not dominate survival in
these samples. A premature failure loses future positive rewards and pays−1;
this is not proof that every possible reward exploit is excluded. TensorBoard
episode terms divide sums by5s max episode length, not observed short durations.
Early-failure frequency and all episode ages are assessed directly, not inferred
from the framework's command success_rate metric.

Static reset native dump: total mass85.8281kg; COM relative mean axle
(+.004683,−.007947,+1.074696)m. This is a tall inverted-pendulum configuration;
static COM and finite actuation do not establish dynamic controllability. Native
wheel torque path/sign is checked against the accepted signed motor envelope;
no causal sign defect was demonstrated. Source action order is the native verified
41leaders+2wheels; sin/cos represent continuous wheels.

## Change and predeclared experiment

See [experiment-plan.md](experiment-plan.md), posted before launch. Hypothesis:
batch64/minibatch16 and4096samples are too small to judge43D whole-body learning.
Change data volume, preserving the physical/task/PPO contract and accumulated
checkpoint. New permitted32/64env require safe-terminal; no new algorithm/gains.
First8env×4updates =1024transitions,wall900s, then one32env×128updates =131072
transitions,wall2400s, same seed20261116. Resources: GPU0<20GiB used/artifacts<8GiB.
32env expansion requires finite real gradients/obs/reward, no fatal numeric fault,
valid true failures/resets/isolation and measured resource/throughput fit.
Further64env or update expansion requires>=25% median/q90 age improvement; no
blind seed/grid or automatic stand→translation. Exploration failures remain
counted failures and do not prohibit collecting on-policy data.

Telemetry overhead is bounded: full training trace every32controls, full all-env
baseline/post-policy; all terminal transitions, all episode outcomes and full native
failure substep q/dq/caps/errors remain. Every substep failure/nonfinite/isolation
check and every control finite obs/reward/timeout/torque-path guard stays active.
Only motor telemetry serialization moves from every1ms to retained records.
Actual sampled actions/advantages/returns/observations, KL per native PPO minibatch,
clipped actor/critic gradient norms before Adam and normalizer summaries are stored
per update. One actual first rollout/model/Adam/RNG is saved externally before its
update; final-update replay retains its original semantics and extra-step count.
Sparse traces cannot certify the frozen final motion evaluation.

## 8env gate and native1/2 regression

`scale8-v11`: resume valid66-update state from v9 (its audit exit1 remains failed;
v10 validated that trained state). New seeded episode, model/Adam/RNG,4updates,
100actual Adam steps including20extra replay steps; actor changed, replay error0,
selected reset isolation true, execution_error null, exit0, both PIDs absent.
Training batch256/minibatch64. Four real advantages means≈0/std.99805, finite
actor clipped gradient norms0.386..1.0, critic0.412..1.0. KL starts0 each update,
rises to≈.03..05 as native adaptive schedule responds; no fabricated KL estimate.
The gate confirms a valid8env learning lifecycle, not successful balance.

All first-episode durations (same seed, no selection):

| env | baseline s | after4updates s | outcome |
|---|---:|---:|---|
|0|.98|.93|fall|
|1|.86|.91|fall|
|2|1.17|1.02|fall|
|3|.99|1.11|fall|
|4|.95|.97|fall|
|5|1.09|1.00|fall|
|6|.90|.96|fall|
|7|.84|.81|fall|

Whole run43native-failure terminals,20falls,0timeouts, peak mimic.0007334rad;
all3560substeps disjoint. Mean-policy episodes still fall≈1s. Last cumulative
training age q10/50/90≈.03/.11/.36s; no learning success claimed from4updates.
GPU0≈2791MiB, native update collections≈9s/32controls; larger batch is permitted
by the finite lifecycle/resource gate, not an assertion of improved balance.

`debug1-v12` and `reset2-v12`: exit0, reset isolation true, identified PIDs absent.
1env analytic motor/root-write guard check.2env frozen66-update checkpoint,
0optimizer updates, first episodes1.00/.86s still fall. All100controls' q/dq/root/
actions/contact forces/motor telemetry exactly equal v10, demonstrating that the
lazy motor serialization does not change this native trajectory. Unchanged
per-substep guards are exercised; no physics success is inferred from exit0.

## 32env pilot

Started `stand32-v13` in `green-wheel29-stand32-v13`, timeout PID1152579/native
PID1152580,00:38:20Z, same snapshot and70-update checkpoint from v11. Budget and
hypothesis above. Terminal result, all outcomes, source identity and hashes follow
only after reconciliation; no duplicate launch or unattended unbounded work.

## Source verification and two-axis self-review

Behavioral red/green: new measurement seam rejects NaN gradient, reports analytic
norm5 for gradient[3,4], preserves eval and terminal transition retention under
sampling, rejects invalid stride. Existing scoring/reset/neighbor/failure/timeout/
checkpoint tests retained. Final local129tests/21skips; pinned129tests/8skips PASS.
Initial remote bundle failed because green_factory/green_locomotion were omitted,
then one referenced documentation file was missing; logs retained, corrected full
bundle passes. These are verification packaging errors, not native physics results.
Full changed Python/shell/JSON syntax and configured project checks PASS.

Standards axis versus4293aed: installed APIs read before use, no dependencies or
model/factory changes, finite guards retained, sampled provenance explicit, raw
weights/optimizer/native outputs outside Git, final replay only. Spec axis: true
PPO/data progress, but no stable stand, final3seed motion10m/metrics/video, no
independent QA/Review; issue29 and overall project remain incomplete. No merge/Done.

### Retained startup failure and contact mapping correction

`stand32-v13` exit1, both PIDs absent,0updates: existing `LearningAudit` sensor
mapping uses default `torch.cdist` then requires distance<1e-4m. For32points,
Torch changes to matrix multiplication; subtracting large squared coordinates
can corrupt small distances. Red behavioral test at32 widely spaced positions
shows old code can also accept a real1mm sensor displacement. Direct pairwise
subtraction/norm fixes that counterexample while retaining bijection and1e-4m
threshold; no cap, collision, position or failure threshold is changed.
`*-contact-position-check.json` now records raw body/sensor positions, matched IDs,
direct and old cdist residuals. Pending native evidence will distinguish this
specific numeric defect from an actual unmapped sensor.1/2env regression on the
new source is launched before reattempt; checkpoint70updates is retained because
v13 never reached baseline/PPO. Historical v13 exit1 is never rewritten.

Official references read for this continuation:

- [Pinned Lab joint action](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/envs/mdp/actions/joint_actions.py): scale+offset precedes target clipping; use_default_offset is native reset pose.
- [RSL PPO5.5 source](https://github.com/leggedrobotics/rsl_rl/blob/v5.5.0/rsl_rl/algorithms/ppo.py) and installed5.5.1 PPO/MLP/storage: per-minibatch KL/adaptive LR, normalizer update timing, saved Adam and LR load semantics. Exact installed files are authoritative for this pinned runtime.
- [PyTorch2.11 cdist](https://docs.pytorch.org/docs/2.11/generated/torch.cdist.html): default Euclidean path switches to matrix multiplication when either point count exceeds25. Native and behavioral measurements establish the actual cancellation here.
- [Pinned Arena author-environment](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/skills/developer/author-environment/SKILL.md): prefer composition before extension; existing separate native manager RL task is retained, no new scene/runtime.

Runtime exact metadata: Arena12dd2bd73077ac3dd842202c74b152596a806014,
Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4, root VERSION3.0.0/package28.0.0,
Sim6.2.0.0, torch2.11.0+cu130, rsl-rl-lib5.5.1. No versions changed.

Native cause confirmed on corrected32env source: body/sensor matched positions
are exactly equal (direct residual0m), but legacy default cdist reports up to
0.03125m. This reproduces the startup false failure without changing the sensor
or tolerance. New-source `reset2-v14`/`debug1-v14` exit0; both PID sets absent;
reset isolation and1env root-write guard pass. v14 frozen2env100controls exactly
match v10 q/dq/root/actions/contact/motor telemetry. All31 executable/config files
match current source SHA on v14 and v15. Test-script main entry was moved below
the new tests during self-review; final pinned129tests/8skips PASS.

Corrected `stand32-v15` started00:43:54Z, timeout PID1154582/native1154583,
remote tmux `green-wheel29-stand32-v15`. Same70-update checkpoint,128updates,
2400s wall budget. First32 baseline episodes all fall, median0.925s; native
failure0 in these first episodes. Training collection≈10.5s/1024transitions
(~98transitions/s), versus old2env≈6transitions/s; GPU0≈2815MiB. This is useful
sample throughput, not physical success. No data were discarded after a trained
run: v13 did0updates; v15 continues the saved v11 checkpoint.

Native sign/readback check (analytic debug probe, not learned balance): v14
control0 applies(+6,+6)Nm and wheels reach(+1.947,+1.947)rad/s; before support
root vx is−.00386m/s, so immediate root acceleration is not a simple motor-sign
test. During loaded controls9→19, positive effort corresponds to wheel dq
≈2.01→5.45rad/s, root vx+.0193→+.0804m/s, and pitch rate−.188→−.671rad/s.
At20, changing effort to(−6,−6)Nm initially reduces wheel dq to≈4.59rad/s.
At24 dq≈4.11 and root vx+.0835m/s; later coupled motion is not claimed monotonic.
This verifies the expected signed wheel response in a native physical interval,
not an independently stabilized balance controller or proof of controllability.
All exploratory reset/failure events in this probe remain failures; no scripted
probe is counted as RL learning or motion acceptance.

Access interruption at00:55:13Z: SSH banner timeout reading v15 progress; last
confirmed45updates/46080transitions, PID1154582/1154583 alive, checkpoint model_112.pt
saved. Access blocker recorded and card Blocked. No duplicate launch, no tunnel
change, no inference of job exit. Existing wall2400s bounds the native process
(deadline01:23:54Z plus15s kill grace); reconciliation is still required.
Access returned by00:57Z without tunnel changes: same PID pair alive,
68updates/69632transitions,0timeouts, cumulative q10/50/90=.04/.17/.62s,
GPU2815MiB/artifacts54MiB. Blocked resolved -> Building. No restart or duplicate;
original2400s deadline unchanged, final mean-policy results still pending.

Additional v8 native TensorBoard term magnitudes (mean first8/last8updates;
episode sums divided by5s maximum horizon, not a per-control reward):

| term | first8 | last8 |
|---|---:|---:|
|survive|0.0890859|0.0741719|
|upright|0.0755107|0.0617248|
|track|0.0713132|0.0569899|
|yaw|0.0201447|0.0163411|
|torque|-0.00483036|-0.00371077|
|smooth|-0.00712199|-0.0070081|
|failure|-0.183594|-0.2|
|limits|-1.87075e-08|-1.76229e-08|
Second access interruption near01:05Z was recorded as Blocked. Same job was
reconciled alive by01:07:48Z:127updates/130048transitions, no restart/duplicate,
finite gradients,0timeouts, cumulative q10/50/90=.04/.21/.92s. Access blocker
resolved -> Building; final update/replay/post-policy still pending then.
Launcher scope additionally saved externally in `v4-launch-scope.json`: native
1154583 -> timeout1154582 -> launcher1154562 -> tmux-shell1154557; script hash
28d4ecb94a36c8365f0a8a6283a5e95f09c58021fa294a6494f165c5e5c0058d.

## Final bounded pilot result and expansion decision

stand32-v15 exit0,00:43:54Z→01:07:51Z (1437s/23m57s, below2400s).
128effective updates/131072new transitions,2580actual Adam steps (2560accepted+
20replay), global checkpoint iteration197 =198effective updates since contractv2
training began. Actor changed. Fixed-rollout model/Adam/RNG replay max error0;
selected reset isolation true. All31 executable/config snapshot hashes equal
final source; runtime source verification unchanged. GPU peak observed2815MiB,
final282MiB; run artifacts≈113.81MiB, far below8GiB. Both native/timeout PIDs and
launcher shell PIDs absent; no wheel tmux sessions remain.

| training window | episodes | age median s | age q90 s | native failures | falls | timeouts |
|---|---:|---:|---:|---:|---:|---:|
|first16updates|764|0.130|0.480|729|35|0|
|last16updates|186|0.715|1.640|137|49|0|
|all128updates|3549|0.210|0.920|3016|533|0|

Each16-update window has16384training transitions. Native-failure frequency
falls from729/16384 (4.45%) to137/16384 (0.84%); no timeout/5s survival is reached.
The all-training3549 episodes include533falls and3016native failures; none are
excluded. This is useful measured learning progress on one training seed.
The experiment does not isolate batch-size alone from the larger sample/update
budget and does not establish convergence, heldout robustness or impossibility.

All32 first episodes, frozen mean policy before/after, same seed20261116:

| env | baseline s | after128 s | final outcome |
|---|---:|---:|---|
|0|0.87|1.92|fall|
|1|0.91|1.37|fall|
|2|1.02|1.33|fall|
|3|1.12|1.35|fall|
|4|0.96|1.69|fall|
|5|1.00|1.31|fall|
|6|0.96|1.73|fall|
|7|0.81|1.36|fall|
|8|0.83|1.37|fall|
|9|0.96|1.33|fall|
|10|0.92|1.39|fall|
|11|1.04|1.33|fall|
|12|1.05|0.03|native failure|
|13|0.93|1.74|fall|
|14|1.03|1.77|fall|
|15|1.27|0.03|native failure|
|16|1.12|1.60|fall|
|17|0.91|1.33|fall|
|18|0.86|1.37|fall|
|19|0.84|1.36|fall|
|20|1.10|1.29|fall|
|21|0.96|1.38|fall|
|22|0.85|2.01|fall|
|23|1.24|1.46|fall|
|24|0.81|1.69|fall|
|25|0.98|1.91|fall|
|26|0.84|1.58|fall|
|27|0.83|1.92|fall|
|28|0.90|1.51|fall|
|29|0.77|1.63|fall|
|30|0.90|1.35|fall|
|31|0.89|0.03|native failure|

Median0.925→1.375s (+48.65%), q90 1.118→1.896s. The three early0.03s native
failures are retained; no best-attempt selection or reward-only PASS. No new
64env job is launched: this wave's single predeclared32env pilot is complete,
all32attempts still fail and robust stand is missing. The sample-size hypothesis
has a positive learning signal; do not infer impossibility from non-convergence.
Next work must preserve the198-update compatible checkpoint, inspect the three
early failure records, and state a new bounded learning hypothesis/budget before
further collection. No blind seed grid, walking weight substitution or restart
from scratch. Motion stages and frozen heldout remain untouched.

Actual actor clipped gradient norms 0.999999..1.000000, critic 0.206024..1.000000; all finite. Minibatch KL0..0.043915, entropy10.9292→12.2298; sampled Gaussian actions beyond wrapper±1 range0.3611..1.1378% per batch. Adaptive LR stays1e-5 at recorded update boundaries.

2673retained transition records contain85536finite obs/reward env samples;
nonterminal sampling is explicit. Every control still executed the finite guard.
All3021native-failure env transitions across all phases are retained with
true done/no timeout bootstrap/reset age0; this exactly matches the full native
failure counter. All44240native substeps have disjoint conservative envelopes;
no nonfinite fatal guard. Peak mimic.0036984rad, motor dispatch error0,
peak motoring power150.000015W (float tolerance, unchanged150W envelope).
Control/end exit0 certifies pipeline completion, not physical balance.

## Exact commands, hashes and final gates

Remote cwd `/home/mmv/isaac_lab_arena/issue29/v4-source`; all source snapshots are
per-run immutable. Launcher scripts retained externally in issue29/v4-*.sh.

```bash
# Gate: scale8-v11,900s; checkpoint66effective updates
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/scale8-v11 \
 bash scripts/run_green_wheel_rl.sh --mode train --num_envs 8 --iterations 4 \
 --stage stand --safe_terminal --trace_stride 32 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/resume2-v9/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
# Corrected pilot: stand32-v15; v13 same command failed before training on old mapping
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/stand32-v15 \
 GREEN_WHEEL_WALL_SECONDS=2400 bash scripts/run_green_wheel_rl.sh \
 --mode train --num_envs 32 --iterations 128 --stage stand --safe_terminal \
 --trace_stride 32 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/scale8-v11/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
# Native regressions v12 before mapping correction; v14 on final source:
# debug1: --mode debug --num_envs 1 --safe_terminal --trace_stride 32
# reset2: --mode characterize --num_envs 2 --safe_terminal --trace_stride 32
# --checkpoint <resume2-v9/checkpoint.pt>; same seed/device/visualizer flags.
```

External v4-analysis.json/v4-inspection.json/v4-launch-scope.json and full source
snapshots preserve all counts, process IDs, runtime revisions and artifact hashes.
No raw native output, model, Adam state, plot, video or mesh is committed.

| run | exit | role |
|---|---:|---|
|scale8-v11|0|bounded training|
|debug1-v12|0|native reset/guard regression|
|reset2-v12|0|native reset/guard regression|
|stand32-v13|1|retained startup mapping failure,0updates|
|reset2-v14|0|native reset/guard regression|
|debug1-v14|0|native reset/guard regression|
|stand32-v15|0|bounded training|

SHA256 of external learned/checkpoint/curve artifacts:

| artifact | SHA256 |
|---|---|
|scale8-v11/source.sha256|58b75b0c05b07a308bf852bf0f4f1be24ae2800e76418bb382f6113949bc9e9a|
|scale8-v11/checkpoint.pt|97017b2c45794125c985658e8aaf8f1c238131a5fa2eefea7f55cc6a63c1ab18|
|scale8-v11/updates.jsonl|e4c40ef838a8e0191d3aad398a81ac649d841d229ba818a34bb4dd05147a7285|
|scale8-v11/curves.json|ac1ea232921fcdb60c378186d08bb606d8c506c8c591b997e26025a53431fdab|
|scale8-v11/curves.png|8698bd5a82d604b2476cedc4487d22364aa0137ff66fee1b54cad94610cc5bc2|
|stand32-v15/source.sha256|b35e02ed726b1bc45db8f7fff1dd14a4749515ca47e6a847e09cf0bd558a0f59|
|stand32-v15/checkpoint.pt|f9e404b44c906af325f7fd0d71320084be1edea06c254d3f2d38650175d2a7d5|
|stand32-v15/updates.jsonl|fff185ab0b9a7112641e5ef9acfa822bde6d53cfdcfffc9d6311fe2200c83860|
|stand32-v15/curves.json|65aba7b49f6df543a335c1a523177f1d062a5cb9cb7d84aeadbb2fcf0fe47f89|
|stand32-v15/curves.png|3325be2b60e490960800a609e6bac1c69105df1e2b4cf4633d2676d927772e7a|

Native SOURCE_REVISIONS SHA256 (v15):
ed0bff14135142c79d4aa710818b0f9cd3e96e99de67bfddec4f85014694b97e.
Pinned source129tests/8skips, local129tests/21skips, full PR Python/shell/JSON
syntax and diff whitespace PASS. Native1/2 final-source regressions and31/31
native source identity PASS. These checks do not satisfy missing physical AC.
Self-review Standards axis fixed test main ordering; Spec axis records learned
progress and all32failed outcomes, with no hidden threshold/model change.
Independent QA/Review remain pending. Ready/unclaimed bounded WIP handoff;
no merge/Done/watch. Historical failures and access blockers remain documented.

The three first post-policy native failures are actual speed excursions latched
at age_before2controls, followed by true termination at0.03s. env31:
left_ankle_roll−6.06165rad/s vs6cap; env15:left_ankle_roll+11.47731rad/s vs6cap.
env12 has simultaneous excursions including left_ankle_roll−21.13901rad/s vs6,
left_ankle_pitch−18.94897rad/s vs6 and left_wheel−31.83417rad/s vs20, plus
knee/thumb excursions retained in the full failure record. Mimic-failure flags
are false for these events. These are failed limit-compliance outcomes, not
clipped/sanitized states; no new exact impulse-cause conclusion is claimed.
