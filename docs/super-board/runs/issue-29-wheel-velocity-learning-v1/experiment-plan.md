# Velocity learning v1 — predeclared before training

Seed20261116 only; fresh velocity actor+critic+Adam, no torque checkpoint load,
no partial transfer, no automatic semantic reinterpretation. Existing checkpoints
remain immutable. New architecture lineage, not an exact parent Adam resume.
Hypothesis: speed-regulated actuation reduces RL burden; lateral roll may remain.
No causal convergence comparison to different-initialization torque policies.

Keep166observations/43actions,41body-position+2wheel-speed references. Controller
Kp=.648Nm/(rad/s),1ms feedback, references±20rad/s, unchanged30Nm/20rad/s/150W
motor envelope. Native loaded response can overshoot2rad/s references to11rad/s;
fixture tracking does not imply full-body tracking. No model/gain/passive change.
Legacy rewardv2, entropy0, gamma.99, lambda.95,32steps/update,5epochs/4batches,
128x128ELU actor+critic, existing observation normalization, Gaussian std.3.
At rest wheel-reference std6rad/s -> effort std3.888Nm;3sigma18rad/s ->11.664Nm,
within20rad/s/12.96Nm at rest. P(|a|>1)≈.00086 per scalar for zero-mean std.3;
learned means/native velocities can change this, so measure actual clipping,
reference/action distributions and native caps. Body exploration unchanged.
No std grid/history/critic/reward/discount simultaneous interventions.

Total TRAINING wall budget<3600s including startup, replay, smoke and readiness.
First2env8updates<=300s, test finite obs/reward/optimizer/dispatch, checkpoint
contract rejection/resume+RNG replay, guards/reset/isolation. Then8env4updates
<=180s and64env4updates<=180s. Each readiness run fresh same initialization,
retained separate lineage artifacts; no best-checkpoint selection. Main ONE64env
128update pilot<=2400s (262144transitions), fresh same seed/config. Intermediate
checkpoints every16updates, all attempts and failures retained. Resume test
2env2updates<=180s from smoke checkpoint, same contract/config, new episodes.

Predeclared midpoint stop: at update32 and64, median of last32updates' completed
training episode durations < half initial deterministic baseline median on BOTH
windows -> stop at64 after retaining checkpoint. Nonfinite data/gradients/KL,
root-write/cap/1ms mimic invariant failure stops immediately; native failures
are counted true terminals and never filtered. No reward-only success. Evaluate
all training-seed first episodes before/after each run,5s stand target. If main
pilot shows stable5s progress, continue only within remaining published budget;
translation requires stand eligibility and is next scope. No heldout tuning:
17029/43029/91029 untouched; frozen61s10m forward/back/turn/stop RMSE.2/.25,
stop|v|<.1for1s protocol unchanged. #30/#31/factory/100env untouched.

All-frame native state/caps/mimic/torque/servo1ms guards; trace_stride32 training
plus every terminal, full baseline/post trace. Original mass/COM/inertia/geometry,
110bodies55DOFs12mimics/freebase/gravity/legcaps120/120/60Nm6rad/s preserved.
Only authorized selected/epoch resets; no root force/dq clip/state replay/hidden
fixture/finger lock. Remote tmux, fresh external run dirs, source/runtime/config/
command/PID/nativePID/log/exit artifacts. Inspect before restart; SSH timeout is
not an exit. All jobs reconciled at handoff, weights/outputs outside Git.
