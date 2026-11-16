# Builder #29 — prospective velocity learning v2

WIP. Full #29 acceptance remains open. Historical v1 resource stops, native
failures, timeout attempts and all checkpoints remain evidence, never retroactive
PASS. The v1 report's phrase “both windows regressed” describes its resource
predicate; it does NOT establish policy regression: stochastic windows .15/.21s
have different sampling and denominators from mean first episodes1.065/1.140s.
Training duration p90 .47→.56s also does not demonstrate regression. No guarantee
that more data solves the physical instability is assumed.

## Protocol and implementation

[Prospective plan](experiment-plan.md) was committed and posted to issue29 before
launch. Parent is exact iter63/64update velocity checkpoint, SHA256
`d9b6562b64752b92e083b5baf908994c742ac560ceffd96c9f122263c75c8714`.
Full actor/critic/Adam/normalizer/RNG continuation, NEW seeded physical episodes.
No torque reinterpretation, partial transfer, fresh policy/std reset, PhysX-cache
restore, root force, q/dq clamp, runtime pose writes, fixtures or attachments.
All model/controller/reward/gains/caps/passive parameters unchanged.

Frozen mean evaluation runs in disposable processes.500controls×.01s×64env =
320env-seconds per checkpoint, regardless of first falls. Records all first
outcomes, every additional terminal and right-censored per-env tails. No
conditioning on survivors; failure/exploration flags stay true. Protocol refuses
unequal seed/layout/actual physical initial-state hash/normalization rule/contract,
population or exposure. Normalizers are each checkpoint's frozen learned stats;
actor/critic/Adam/normalizers must remain byte-exact across evaluation. Evaluations
cannot mutate another process's training RNG/rollout storage/environment state.
Training restarts at every declared chunk boundary with full checkpoint RNG.

Paired first-duration sign-test + engineering resource gate is predeclared in
plan. No shorter stochastic episode alone can stop on “mean-policy regression”.
Native invalid data, nonfinite KL/gradient/reward and1ms safety guards still stop.
The v1 numeric predicate remains only as a historical counterexample in tests;
the live incomparable stop has been removed. Expanded velocity learning (>=32
updates) now requires matched checkpoint admission, with no legacy fallback.
Old reports/results/source snapshots remain unchanged.

Six new behavioral tests: old .21s-vs1.065 false-comparability witness; genuine
matched regression; mismatched populations/denominators/provenance rejection;
additional episodes and censoring/exposure accounting; survivor handling;
unclassified terminals/native-failure timeout-bootstrap rejection; expanded
velocity admission cannot fall back to the old comparison.
RED missing interfaces, then GREEN; second RED admitted invalid terminal flags, then GREEN. Original156-test suite includes all original
152tests; no scoring/reset/isolation tests removed. Local156/33skips and pinned
156/8skips passed at executable source41a868f513440b63e67f7abba2c70f6da07d8df8.

## Access, provenance and resources

Read AGENTS, issue29AC/all issue and PR comments,133PR review threads (no
unresolved [builder] requests), prior notes and read-only old T3 v1 report.
Codex ROOT-resolved super-build/board readiness PASS before claim. Board #28Done,
#29Ready/unclaimed confirmed. mlrig resolved localhost2222/noProxyJump/BatchMode.
Before launch60old runs terminal/163recordedPIDs absent,74old checkpoint/history
files exact, GPU282/460MiB and111GiB free. No tunnel/service/dependency changes,
foreign job interruptions, children, agent CLIs or shell worktrees.

Pinned upstream Arena README and installed author-environment skill read.
Installed RSL5.5.1 OnPolicyRunner learn/load/save/get_inference_policy definitions
read: native zero-based iteration, complete load, eval_mode inference. Existing
Arena make_env composition reused. Runtime Python:
`/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`.
Arena12dd2bd73077ac3dd842202c74b152596a806014;
Labe3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4 rootVERSION3/package28;
Sim6.2.0.0/Torch2.11/RSL5.5.1. No dependency upgrade.

Complete gitarchive source41a868f513440b63e67f7abba2c70f6da07d8df8, archiveSHA256
`da15b90d953844eac30be91c59e6e9630fd29c40c9800515edf56c641013685c`.
All raw artifacts/weights/curves outsideGit under
`/home/mmv/isaac_lab_arena/issue29/velocity-learning-v2`.
Remote tmux `green29-velocity-learning-v2`, launch.sh/launcher.log/launcher.pid/
launcher.exit; each phase has command/config/runtime/source snapshots/hashes,
PID/nativePID/start/end/exit/log/physics/transitions. Coordinator progress.json,
resources.jsonl and exit.status retain bounded budget decisions. No timeout
interpreted as proof of exit, no duplicate restart.

Intermediate source4015c90 passed157tests/8pinned skips. Final executable source
9c3c56a81e32e244938d5c48731aa8f39b1bf158 passes local158/33skips and pinned
158/8skips, exit0. Complete verified-source archiveSHA256
`1c32c810037acf8f9bec2b715250325ec6aeacc5f589fb55adf0781a30e151c5`.
Syntax across PR against4293aed:31Python/1shell/14JSON PASS, plus required setup
shell/import script/factory JSON and whitespace. Tests are source verification,
not physics acceptance. Self-review Standards/Spec inline, no children: corrected
phase/CLI-exit reporting; no model/physical/reward/optimizer changes introduced.

## First frozen baseline

Zero-update characterize-0 exit0: all64first outcomes retained,63falls/1native
failure/0full5s survivors, median1.140s/max1.710s. Exactly320env-seconds,
245completed episodes plus64censored tails. Full algorithm/Adam/normalizer state
error0, selected reset/neighbor isolation PASS. This independently reproduces
v1post first-outcome durations while retaining later episodes and fixed exposure.

Observation-only harness issues identified during this run: source41a868f skips
integrated baseline and therefore leaves training audit phase labelled `debug`.
No episodes were removed: every training terminal and physics control is saved;
config mode=train plus absence of any evaluation in that process identifies the
training population. Online phase-filtered duration quantiles are empty, not zero.
Offline early/late windows use ALL raw training-process episodes, retain original
labels, exclude left-censored durations from quantiles, and retain terminal counts
and right-censored overlap exposure. This is a reporting correction, not a policy
or physical-model change. Local fix explicitly sets phase=train before reset.
Also corrected coordinator CLI exit propagation for early returns; its recorded
exit.status remains authoritative for original executable source. Running source
snapshots are immutable; no live code edits or optimizer restarts for these fixes. One test-launcher SCP
transfer lost connection before the script existed remotely; inspected no test
PID/tmux before retransfer. Training was untouched; pinned tests then exit0.
This transient transfer failure was not a simulator outcome or persistent access
block. Later fail-closed admission removes only the unused legacy fallback: all
actual v2 phase configs already satisfy the new matched admission conditions.

## First continuation chunk and matched checkpoint

Train-64 exit0:64NEWupdates/131072transitions;1300actual Adam calls, including
20extra fixed-rollout replay calls. Replay state error0; retained Adam state advances
1280steps, not1300 (the first replay result is discarded and exactly reproduced).
All2366completed episodes retained:2094native-failure flags,275fall flags,
0timeouts; flags overlap in3episodes and are not disjoint categories.
Motor request/envelope error0, max positive power64.800003W<150W. Peak mimic
residual.288255rad exceeds original.05 threshold: real failures, no cap relaxation.

|Stochastic window|transitions|env-seconds|terminals|fully observed durations|native failures|duration p50/p90 s|
|---|---:|---:|---:|---:|---:|---|
|first32updates|65536|655.36|1336|1336|1226|.360/1.010|
|last32updates|65536|655.36|1030|966|868|.650/1.170|

All64left-censored episode durations in late window are excluded from quantiles,
not from terminal counts; right-censored tails and overlap exposure retained.
Counts/time exposures close exactly. This seeded stochastic sampling diagnostic
is not a frozen policy comparison or heldout inference.

Characterize-64 exit0, full320env-seconds: all64first outcomes63falls/1native
failure/0survivors; median1.315s/max2.390s;200totalcompleted episodes plus tails.
Same physical-state/layout/seed/normalization rule and frozen algorithm error0;
selected reset/neighbor isolation PASS. Relative to frozen0:17paired first
outcomes improve>=.25s,1worsens>=.25s, sign-test resource statistic.999996;
prospective regression gate FALSE. Continuing is permitted; this is not stand
acceptance.64environments on one seed are not64independent heldout seeds.

## Second chunk and frozen128

Train-128 is the second64-update chunk (target cumulative128NEWupdates), exit0.
Another131072transitions/1300actual Adam calls including20replay; replay error0.
All1558completed episodes:1291native failure flags/269fall flags/0timeouts,
2overlapping native+fall flags. Max motor power64.799995W, envelope error0;
peak mimic.001874rad, original threshold unchanged.
Equal32-update windows: early852terminals/703native failures/fully observed p50
.820s,p901.330s; late706terminals/588native failures/643fully observed durations,
p501.050s,p901.500s. Late63left-censored durations excluded from quantiles; all
counts and655.36env-seconds per window remain accounted for.

Frozen128 exit0:320env-seconds, all64first outcomes61falls/3native failures/
0survivors, median1.810s/max2.820s. All143completed episodes plus tails retained.
59paired improvements>=.25s and3worsenings; early native count increases by2,
below engineering trigger8. Matched gate FALSE; no mean regression demonstrated.
Algorithm/normalizer state error0, selected reset/neighbor isolation PASS.

Final-source trace replay at this point: all returned controls and all terminal
frames of both train chunks and completed frozen evaluations present; all native
failures are true done with no timeout bootstrap. Stricter current-source
EpisodeExposure reconstructs first/additional/censored frozen outcomes exactly.
Actual configs satisfy final fail-closed matched admission. This is raw-trace
validation, not a second native physics run under the later reporting-only fixes.

All frozen evaluation populations (additional episodes included):

|NEW updates|first outcomes|all terminals|fall flags|native flags|timeouts|censored tail sum s|exposure env-s|
|---:|---:|---:|---:|---:|---:|---:|---:|
|0|64|245|241|4|0|37.17|320|
|64|64|200|188|12|0|46.06|320|
|128|64|143|135|8|0|67.99|320|

All588mean-policy terminals and192per-env tails retained, not mixed into the
stochastic training population or substituted for the paired first64comparison.

## Final bounded outcome — resource stop, not policy regression

239NEWcompleted updates/489472PPO-used transitions.111updates completed in the
last128-target chunk before unchanged wall timeout;239is not256. Actual Adam
calls4820 =1300+1300+2220, including40extra replay calls in the first two chunks.
Last chunk never reached its replay iteration. Partial raw trace proves next
update was not entered:23returned controls of the next32-control rollout.
Additional1472finite returned transitions were not used in a completed update;
one further complete physical frame has no returned transition and no fall,
native-failure or timeout-age flag. All3576last-chunk physical frames parse;
0malformed lines, all confirmed terminals have frames and trueDone/no-bootstrap.

Last chunk timeout exit124; coordinator exit.status1, outer original launcher
exit0 exposes the already-fixed CLI propagation defect. No attempt is relabelled
PASS. Total training/evaluation/startup/gaps wall3585.984505s<3600s. No restart,
no frozen256 result, no final mean inference for unmeasured later weights.
Five prior v2 phases exit0; the last phase is retained as failed timeout.

All5711confirmed training terminal episodes retained:4479native-failure flags,
1238fall flags,0timeouts. Flags overlap in6episodes; not disjoint categories.
Last chunk1787terminals/1094native/694fall/0timeouts. Its equal32-update windows
remain65536transitions/655.36env-seconds each: early587terminals/501native,
p50/p90=1.150/1.680s; late488terminals/281native,424fully observed durations,
p50/p90=1.510/2.020s.64left-censored late durations excluded from quantiles;
all terminal counts and right-censored tails retained. Stochastic diagnostics
never enter the frozen-mean regression gate.

Actual wheel joint control-sampled speed peaks: first chunk42.1251/35.2987rad/s,
second42.8634/33.5347, partial last25.1995/32.3682. These exceed unchanged20rad/s
and remain real failures. Bounded20rad/s references do not imply native speed
compliance. Last-chunk mimic peak.001394rad; the earlier.288255outlier is retained.
Per1ms guards remain active. Missing last-chunk aggregate motor summary is not
fabricated after timeout; raw terminal/control/substep traces remain available.

## Checkpoint and resume evidence

All22newcheckpoint/rollout files retained with SHA256 manifest externally.

|NEW updates checkpointed|native iter|Adam state step|checkpoint SHA256|
|---:|---:|---:|---|
|64|127|2560|e5479efb96a7999618e9412aa68bac979d6901f62337fda543a0a496cd370f54|
|128|191|3840|42e4f8d517c7ab8bbcf16643b4a01129ae65ea68f325c7f096b230ab4935c0e6|
|225|288|5780|52ca22822dec487f69822955d95f3e0061676b716ea047c071df46f4d078a5a9|

Latest resumable weights:
`run/train-256/checkpoints/model_288.pt`.225NEW/289lifetime effective updates.
14subsequent completed updates have curves/raw outcomes but were not checkpointed
before timeout; do not claim a239-update checkpoint or exact resume from239.
All checkpoint infos retain full actor/critic/Adam/normalizer/RNG/parent lineage.
Installed native RSL5.5.1 strict CPU full-state reload error0 for every table row.
All three process boundaries: trainable actor0/critic0/Adam0 error before resumed
update; exact first stochastic action replay error0 using parent's saved RNG.
This is model/optimizer replay with NEW physical episodes, never PhysX cache replay.

Offline validation attempts A/B exit1 were harness device errors, not simulation
or training failures: CPU-map-loaded TensorDict rollout metadata led to mixed
CPU/CUDA tensors; moving only the model did not repair the observation mapping.
Both scripts, hashes/logs/PIDs/exits retained. After reading pinned normalization/
MLP definitions, C loads parent/rollout directly to their original CUDA device,
matching previous verified replay protocol. C exit0: all3resume proofs error0,
strict CPU checkpoint loads error0 and curves generated.0optimizer/physics steps
in all offline attempts. No original weights or failure records overwritten.

Raw update JSONL/TensorBoard/CSV/PNG and validity masks remain outsideGit:
`curves/continuation.png`, `curves/updates.csv`, `training-exposure.json`,
`partial-recovery.json`, `trace-proof.json`, `resume-proof.json`,
`checkpoint-load-proof.json`, `final-reconciliation.json`. All paths relative to
`/home/mmv/isaac_lab_arena/issue29/velocity-learning-v2`.

## Final source identity, cleanup and interpretation

39/39executable/profile/launcher files match source41a868f in every one of the
6native snapshots. Final source9c3c56a differs only in train/evaluation/continuation
reporting/admission fixes and their tests. Robot/controller/physics/reward/reset/
action/resume/PPO config components are byte-identical. Actual phase configs
already satisfy final admission. Frozen evaluation function unchanged; stricter
collector replays all completed frozen traces exactly. Do not call this a second
native physics run of later source: actual native snapshot identity is explicit.

Final66native runs terminal,196recordedPIDs absent, no own wheel tmux.74/74old
checkpoint/history files SHA-identical. GPU0back282MiB; GPU1foreign workload446MiB,
108GiB free. Sampled training maxGPU2841MiB<20GiB, sampled run output max3395504458bytes; full wave directory after offline
artifacts3423864077bytes (<8GiB). Offline bounds/logs/exits retained; no tunnel/services/dependencies or
foreign jobs changed.31Python/1shell/14JSON/project syntax and whitespace PASS.
Final executable source158tests/8pinned skips,158/33local skips PASS. Own author
explanations are not independent QA/Review; Builder never merges/Done/watches.

New hypothesis supported only on the training seed: more data under unchanged
stochastic sampling rules and velocity control can increase duration and improve
matched mean first outcomes (1.140→1.315→1.810s), while native speed failures and
lack of any5sfirst survivor persist. This is consistent with partial learning, not robust
standing or a claim of physics/model fault. No reward/critic/history/rate/gain
search was used. A next controlled budget would need an explicit prospective
protocol and latest225-update checkpoint provenance; translation is not eligible.

## Acceptance limits

Training-seed5s timeouts are not #29 acceptance. Reliable stand, rolling/physical
cap compliance, frozen61s forward/back/turn/stop10m,3heldout17029/43029/91029,
speedRMSE.2/yaw.25/stop.1for1s, native continuous video and independent QA/Review
remain required. Heldout seeds/#30/#31/factory/100env untouched. No merge/Done/QA,
no overall completion. All v1 torque and velocity failures stay failures.
