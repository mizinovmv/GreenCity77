# Builder #29 — wheel velocity learning v1

WIP: new velocity architecture lineage; reliable5s balance and all #29 motion
acceptance remain unproven. No heldout17029/43029/91029, #30/#31/factory/100env
runs. Previous torque checkpoints and v1 FAIL reports remain immutable.

## Contract and provenance

Started from PR33 head d660d84ba77d55f4cda19b414a5d8d2dfb470b17 in the supplied
T3 checkout; executable change commit80b4f867ed80e04da5482877b4e25fa8f43821bb.
No children, agent CLI, shell worktree, model/dependency/service/tunnel changes.
Read issue29AC/all comments, PR description/comments/122review threads and
existing author notes, installed super-build/board+ROOT Codex readiness PASS.
#28 Done, #29 Ready/unclaimed; only then claimed. Before launch all54old runs
terminal and143PIDs absent; GPU282/460MiB,112GiB free. No unrelated job stopped.

Pinned runtime /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python:
Arena12dd2bd73077ac3dd842202c74b152596a806014;
Labe3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4 rootVERSION3.0.0/package28.0.0;
Sim6.2.0.0/Torch2.11.0+cu130/RSL5.5.1 (actual package readback). Runtime SOURCE_SHA256SUMS verified by each launcher.
Upstream Arena README and installed author-environment skill read; existing
make_env composition already implements the task, so no new scene/runtime.
RSL native runner/PPO/MLP reused; no replacement optimizer.

Fresh actor+critic+Adam from seed20261116; old torque actor is NOT loaded even
though166obs/43actions match. Same-shaped heads have different output semantics,
and previous-wheel-action input also has different units. No partial transfer,
no learned wheel-head/exact-parent-resume claim. Every fresh run retains full
initial model/RNG/Adam in initial-state.pt and SHA in initialization.json and
checkpoint lineage. Separate env counts can consume different initialization RNG;
no causal convergence-speed comparison to torque or to other env counts.

Config and hypothesis fixed before launch in [experiment-plan](experiment-plan.md).
Legacy rewardv2, entropy0, gamma.99/lambda.95, existing128x128ELU actor/critic,
32steps/update,5epochs×4minibatches, adaptiveLR.0003/desiredKL.01, std.3.
Wheel std6rad/s -> initial rest effort std3.888Nm;3sigma18rad/s ->11.664Nm.
No std grid. Controller .648Nm/(rad/s),±20rad/s references/1ms feedback, unchanged
30Nm/20rad/s/150W positive-motoring limiter and signed braking. Loaded tracking
need not match fixture (old2rad/s reference yielded11rad/s). The hypothesis is
reduced RL actuation burden, not a guaranteed solution to lateral roll.

Original110bodies55DOFs12mimics/freebase/gravity, geometry/mass/COM/inertia,
limited ankles/body gains/leg caps120/120/60Nm6rad/s unchanged from #28main4293aed.
No root force, state clipping/playback, hidden fixture, finger locks, attachments,
cap/termination/threshold relaxation. Epoch/selected resets only; real exploration
failures are true native terminals, not discarded or timeout bootstrapped.
Cooked Cylinder type still unknown; no fault attribution.

## Native runs and evidence

All outputs/weights/curves/raw outside Git under
/home/mmv/isaac_lab_arena/issue29/runs/velocity-learning-v1-*.
Launchers, source provenance, offline scripts and evidence index under
/home/mmv/isaac_lab_arena/issue29/velocity-learning-*.
Each dedicated remote tmux launcher retains PID/nativePID, command.txt,
source.sha256+snapshot, runtime revisions/config.json, start/endUTC, run.log,
launcher.log and exit.status. No restart inferred from SSH timeout.

Initial smoke2:8updates/512transitions,180actual optimizer calls including20
extra replay calls. actor changed, checkpoint compatible, reset/isolation and
root-write guard PASS; baseline both fall.90/1.07s; post first episodes one
native failure.06s and one fall1.01s. Fixed-rollout model/Adam/RNG replay error0.
Smoke exposed preexisting trace omission:23of28terminal controls lacked the full
physics frame at stride32 (outcome/transitions still retained). Corrected before
resume/readiness; old smoke raw/snapshot immutable. New every-terminal predicate
and each1ms servo-request assertion are observation-only changes.

Resume2:2updates/128transitions,60actual optimizer calls including20replay calls,
exit0, guards/reset/isolation/compatibility PASS. Actual parent checkpoint
b3ff75af8e3c1e43fed36556bcb3197b88a329992f887b6386d0c1f36e8d96a0.
Independent first-rollout proof: actor trainable0/critic trainable0/Adam0 error
before resumed update; first stochastic action replay from saved RNG0 error.
Lineage unchanged; fixed-rollout update replay0. Physics starts new episodes,
not contact-cache continuation. Complete Adam restore applies ONLY to the same
velocity lineage; no old torque resume claimed. Native load boundary rejects
actual v22torque->velocity and newvelocity->torque before RSL load.
Resume all10terminal controls and ready8all63terminal controls have physics frames.

## Source verification and limits

RED missing fresh-initialization seam -> GREEN; second RED missing regression
window predicate -> GREEN. Unit tests constrain safe/legacy/stand/entropy0 fresh
admission and strict half-baseline duration threshold; existing semantic pre-load
rejection/RNG/reset/isolation/cap tests retained. Final local152tests/33skips,
pinned152tests/8skips PASS. First pinned bundle test attempt failed because the
unchanged docs/green-usd-conversion.md was omitted; log retained, document added,
then tests2 and final exact-source suite pass. This was a packaging defect,
not a PhysX failure. Python/shell/JSON/project syntax and whitespace checked.

Self-review Standards and Spec inline against fixedbase4293aed (no children,
per user): changes restricted to learning admission/provenance/measurement/stop;
physical task/reward/model remain unchanged. Source tests do not establish balance.
RSL Metrics/success_rate is a command statistic, not #29 task acceptance.

Docs read:
- [RSL5.5.1 OnPolicyRunner](https://github.com/leggedrobotics/rsl_rl/blob/v5.5.1/rsl_rl/runners/on_policy_runner.py): native optimizer runner, zero-based saved iter and infos persistence.
- [Pinned RSL wrapper](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab_rl/isaaclab_rl/rsl_rl/vecenv_wrapper.py):43action clipping and TensorDict dispatch.
- Installed RSL MLPModel: explicit stochastic_output, output_entropy/output_std, normalization and strict state loading; verified resume action replay.

Full #29 acceptance remains open: reliable5sstand, forward/back/turn/stop10m,
heldout3seeds/RMSE.2/.25/stop.1for1s, continuous native motion video, independent
QA/Review. Builder does not merge, moveDone or claim factory completion.

### Readiness timeout and completed zero-update recovery

Ready8:4updates/1024transitions,100actual optimizer calls incl20replay, exit0.
All8baseline and post-first episodes fail; durations baseline.90–2.11s,
post.93–1.34s. No5sstand. All63terminal controls have full physical frames.
Ready64:4updates/8192transitions and replay0 completed; checkpoint
`e43d0095772a1ddad9613a2ab1f1151a688a552aab26c6e50845eb6ef3477739`
saved, then integrated job hit180s timeout during post-measurement (100post
controls retained). Exit124 is a timeout, not PASS. Recorded timeout/native
PIDs1281527/1281528 absent before subsequent launch. Source/config/curves and
intermediate/final checkpoints retained; no repeat of those optimizer updates.

Prospective adjustment recorded in experiment-plan before launch: separate
characterize64<=240s, zerooptimizer, exact saved velocity checkpoint/seed.
Exit0:64/64first episodes fall, no native first-episode failures, maximum2.07s;
64env selected-reset/neighbor-isolation PASS. Core4update finite/resource/replay
pipeline plus completed characterization admits main training; integrated
ready64 timeout remains a failed attempt. This characterization is conservatively
counted inside total3600s bound too. No requirement for untrained standing was
introduced to block learning, and no failed episodes were removed.

### Exact launch contract

The actual per-attempt arguments are retained in each command.txt. Main command:

```bash
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/velocity-learning-v1-pilot64 \
GREEN_WHEEL_WALL_SECONDS=2400 \
bash scripts/run_green_wheel_rl.sh --mode train --wheel_control velocity-v1 \
  --safe_terminal --entropy_coef 0 --num_envs 64 --iterations 128 \
  --trace_stride 32 --seed 20261116 --visualizer none --device cuda:0 \
  --kit_args=--/renderer/activeGpu=0
```

Execution used remote tmux `green29-velocity-learning-pilot` and bounded script
`/home/mmv/isaac_lab_arena/issue29/velocity-learning-pilot.sh`. Before launching,
its independent gate checked every earlier own PID/nativePID absent, original
finite4update+replay evidence, characterization64exit0/reset isolation, and actual
prior wall668s incl characterization. Worst-case total668+2400=3068<3600s.
Other exact launcher scripts: velocity-learning-smoke.sh (2env8updates/300s),
velocity-learning-resume.sh (2env2updates/180s + smoke checkpoint),
velocity-learning-readiness.sh (8then64env4updates/180s each),
velocity-learning-characterize64.sh (64env/240s, ZEROoptimizer, retained ready64
checkpoint). All use same seed/interface/reward/entropy/control settings.
Source tests have separate bounded tmux scripts and logs/exit artifacts; never
share an interactive pane or interrupt foreign workloads.

38/38executable/profile/launcher files match source80b4f86 for resume2/ready8/
ready64/characterize64/pilot64 and final pinned test-source. Original smoke36/38:
its immutable snapshot predates extraction of the tested midpoint predicate
(train.py) and every-terminal/1ms assertion fix (rl_audit.py). No model/controller/
reward/physical parameter differences. Expected hashes and differences retained
in velocity-learning-source-expected.json and velocity-learning-source-identity.json.

The midpoint rule compares stochastic training terminal durations to the initial
deterministic baseline. It is a predeclared resource/safety gate, not a causal
estimate of learning-induced regression. All attempts are retained even when
that comparison is unfavorable. No reward-only or selected-survivor PASS.

## Final pilot outcome — no balance acceptance

ONE fresh64env pilot stopped by its predeclared rule after64updates,
131072transitions and1280actual Adam steps (no extra replay update in this pilot).
Actor changed; final checkpoint strict native RSL5.5.1 CPU model/critic/Adam load
has full-state error0, checkpoint iter63, new-contract compatibility true.
Native fixed-rollout replay and first-stochastic-action resume proofs are from
smoke/resume, not falsely reported as another pilot update.

Both windows regressed: update32median.15s/3061episodes; update64median.21s/
2262episodes; initial deterministic baseline median1.065s, half-threshold.5325s.
No updates65–128 were run. This intentional stop is not task success.

|Training-seed first episodes|count|falls|native failures|5s survivors|median s|max s|
|---|---:|---:|---:|---:|---:|---:|
|baseline|64|63|1|0|1.065|2.150|
|after-pilot|64|63|1|0|1.140|1.710|

Training itself:5323completed episodes,79falls/5244native failures/0timeouts,
median duration.17s, maximum1.50s. Failure flags are not filtered; speed/mimic
violations remain true terminals with original limits. 1ms log has5248fresh
speed-only failures across all phases,0mimic-triggered failures. Most implicated
joint readings: left/right ankle roll2542/2049, right ankle pitch286; wheel speed
violations also occur (right195,left179fresh-event readings, overlapping joints
within an event allowed). This is an observation, not proof of collider/model
fault. No dq cap/threshold/finger lock changed to hide these outcomes.

Motor request/envelope/buffer checks stay finite; error0, maximum positive
motoring power64.799995W<=150W. 24344motor calls cover1ms servo assertions;
2434control samples cover finite observations/rewards and native outcomes.
Policy still physically exceeds speed thresholds: these are counted failures,
not a claim that learned motion obeys all caps. Actual wheel speed peaks are
41.277996/43.663765rad/s (left/right), retained as failures; no state clamp or
legal-initialization bypass. Peak mimic residual.002003rad<unchanged.05.
Earlier unchanged fixture signed
work/energy results remain in v2 report; sampled RL trace is not a full-body
energy closure proof. All1981terminal controls in this pilot have full physics
frames, stride32 otherwise; full baseline/post retained. Root-write guard and
64env reset/neighbor isolation PASS. No stand eligibility, translation extension,
heldout evaluation or motion video run; no successful trajectory exists to claim.

### Checkpoint learning curve (all updates retained externally)

|completed update|value loss|surrogate loss|entropy nats|mean KL|LR|training duration p50/p90 s|native failures, all phases|
|---|---:|---:|---:|---:|---:|---|---:|
|1|0.28855|-0.04786|9.24606|0.01315|8.88889e-05|0.100/0.220|98|
|16|0.29745|-0.06532|9.02500|0.01967|1e-05|0.140/0.450|1574|
|32|0.29736|-0.06151|8.95277|0.01501|1e-05|0.150/0.470|3039|
|48|0.37717|-0.05870|8.76579|0.01712|1.5e-05|0.160/0.510|4249|
|64|0.41711|-0.05343|8.61923|0.01420|1e-05|0.170/0.560|5246|

All measured clipped actor/critic gradient norms finite, range0.0468186–1.
Final actual Gaussian std mean0.295888, range0.248405–0.312749.
Final raw rollout wheel-action means[-0.028871050104498863, -0.01218052115291357],
stds[0.33168643712997437, 0.314588725566864]; references are clipped×20rad/s.
All43action clipping fraction0.00341797;
wheel input raw std corresponds to about6.63/6.29rad/s before clipping.
These are measured final-batch statistics, not assumed perfect loaded tracking.

Actual updates.jsonl, first-rollout.pt, TensorBoard events and every intermediate
checkpoint stay outside Git. Native save_interval16 uses zero-based indices:
model_0/16/32/48.pt correspond to completed updates1/17/33/49; explicit
midpoint-32/64.pt preserve exact gates. Final checkpoint.pt is update64/iter63.
Standalone plot+CSV: /home/mmv/isaac_lab_arena/issue29/velocity-learning-curves/
pilot-curves.png and pilot-updates.csv; local review copy under
/tmp/green29-velocity-learning-v1/. No simulation outputs/weights committed.

|Pilot checkpoint/artifact|SHA256|
|---|---|
|checkpoint.pt|d9b6562b64752b92e083b5baf908994c742ac560ceffd96c9f122263c75c8714|
|first-rollout.pt|b672027574c0bf6d9baff672b59a3a28ea6952f06a38c2d66bd7989819da13c0|
|midpoint-32.pt|43342af73d85d071d04f1132b1b24cf22bfb1ec727c124fef146e3f4238e8646|
|midpoint-64.pt|140efd497364ab156a77cbb35c11b3cec9b886d517e45154d2ff6006f12918cd|
|initial-state.pt|873a403616c42683de90ad8342fed84c5b6a86b11119231c6f5180760bb1125e|
|checkpoints/model_32.pt|06f7972876f2e5417d213ea527abfd04ebd1303012127add482c7e15fdc0ee31|
|checkpoints/model_48.pt|b4a93edf5900ba939630ae7bb707007d970b7b0cbfa915d70a35b4b00b2721de|
|checkpoints/model_16.pt|7f9f4032fd09d15bb8ffbd48d96ad0cc177ed4c1f744bde93528f61085474ef4|
|checkpoints/model_0.pt|04c8cb5733d7ee38561a3d2d0f8446d231638cdb6137fd78b084f754581b2fd6|

### Every native attempt and terminal reconciliation

|run suffix|UTC start–end 2026-11-16|wall s|exit|completed updates|
|---|---|---:|---:|---:|
|smoke2|06:49:09–06:51:36|147|0|8|
|resume2|06:52:01–06:53:37|96|0|2|
|ready8|06:54:43–06:57:17|154|0|4|
|ready64|06:57:18–07:00:18|180|124|4|
|characterize64|07:01:33–07:03:04|91|0|0|
|pilot64|07:03:25–07:19:18|953|0|64|

Total native wall1621s, conservatively including zero-update characterization,
within3600s; pilot953/2400s. No further training after the predeclared stop.
All60runs terminal,163recorded own PIDs absent, no own velocity-learning tmux;
GPU0/1 back282/460MiB and0%,111GiB free. All74oldcheckpoint/history tensors
byte-identical to their pre-pilot manifest. No foreign process/tunnel/service
changed. Reconciliation and hashes retained in velocity-learning-final-
reconciliation.json and velocity-learning-parent-checkpoints.json.

|Run source manifest|SHA256|
|---|---|
|velocity-learning-v1-characterize64/source.sha256|23fc68328ce00f70b95b11e77f46c373146ea05f44b77f771edec75fa78c330b|
|velocity-learning-v1-pilot64/source.sha256|fed8884d5cd166de132caaf619d9df2483edad1cbe27252fbbf5f71abb307ae2|
|velocity-learning-v1-ready64/source.sha256|669acc65c01d7c61f9df9ee31aba0c9c7480e7c58c9646eaa9a088ae8020db86|
|velocity-learning-v1-ready8/source.sha256|1f515a9c87346cd37ccbdc536ffeb2aee39af9ff6e3207e7d37c7785a9511ce8|
|velocity-learning-v1-resume2/source.sha256|1374925f975a7a0083ca75a9fed35466bd4f50e908d0f747946f525b80968a09|
|velocity-learning-v1-smoke2/source.sha256|d95ec835fa265a70198d8e55d25f4a1e0428f6118a554d7dbe8f779960d60771|

Main config.json SHA2560c1d8ebd2c288a8daf7a40fd38ca3b2bd5f5f381c35090c5cd9168e9b63d1e36.
Old74checkpoint manifest SHA256cb6a450c161201354ac18937724c39a3b51994d34c39a3203160cd095ab18caa.
Standalone curve SHA256de886e15881df9c95f1fc351eea682a8c2ec2612c1fdb827f50bcb81ed505c38.

Current-source verification:29Python/1shell/13JSON parse plus project-required
setup shell, import Python and factory JSON syntax/whitespace PASS. No claimed
physics acceptance from those checks. Independent QA/Review and GitHub CI still
separate from these source/native receipts and own author explanations.
