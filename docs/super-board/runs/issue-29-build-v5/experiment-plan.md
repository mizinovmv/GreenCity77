# Continuation v5 — declared before native launches

Continue PR33 head8f1c425 and contractv2 checkpoint198 effective updates:
`stand32-v15/checkpoint.pt`, SHA256
f9e404b44c906af325f7fd0d71320084be1edea06c254d3f2d38650175d2a7d5.
No fresh initialization, seed grid or simultaneous PPO/physical model changes.

Hypothesis: more on-policy data improves balance; prior first-episode median
improved48.65%, training median/q90 and failure frequency also improved.
This meets the prior >=25% expansion gate without demanding a stable policy
before learning. All32 prior final failures, including three at0.03s, remain.

First inspect those three raw events, baseline/post commands, reset semantics,
normalizer/caps and contact mapping/positions. Stop for a demonstrated integration
bug; do not turn an unproved impulse mechanism into unbounded solver forensics.
Read the exact installed pinned APIs. Keep geometry/caps/gains/reward/actions/
observations/failure contract unchanged. Fixed43action/166obs, default-offset
clipped position residuals and sin/cos wheel representation remain.

Native gate: one64env frozen characterization, training seed20261116,0updates,
wall900s. Require finite data, direct sensor mapping<1e-4m and bijection, native
model/readback and selected reset isolation. Physical failures are counted;
falling exploration or mean policy is not a pipeline launch veto.

Training:64env×256updates×32controls=524288new transitions, split into two128
update chunks to preserve the existing <=2400s/run launcher. Each chunk uses
model/Adam/RNG and NEW seeded episode semantics; second resumes the first's
checkpoint. Total training wall budget3600s (second cap min(2400, remaining
budget), never infer termination from SSH timeout). Native gate is separate.
Checkpoints every16updates, final update replay only:20 extra actual Adam calls
per completed chunk, never counted as effective learning updates. No data discard.
If measured64env resource/finite readiness fails, document failure and use32env
for the remaining bounded data budget only after inspecting saved state.

GPU0<20GiB used, new artifacts<8GiB, keep >=20GiB disk free. Inspect jobs/tmux/
PIDs/logs/exits/GPU/disk before every launch. Every long job remote tmux with
immutable snapshot/runtime verification, PID/native.pid/log/exit/start/end.
Do not interrupt unrelated workloads or change the reverse tunnel.

Monitor actual progress, gradients/KL/entropy/normalizer and all episode outcomes.
At128updates compare first/last16 training quantiles/failure frequencies and all64
frozen first episodes; if finite and continuing progress, finish the published
budget. If regression, diagnose without blind seed/hyperparameter grid.
Final all64 frozen first episodes on training seed,5s timeout diagnostic; retain
every0.03s failure. This is not heldout acceptance or100env certification.

If robust >=5s stand is reached, a separately declared bounded translate stage
may use remaining published budget with versioned stage/explicit weight transfer;
never mislabel incompatible stage transfer as Adam resume. Frozen final seeds
17029/43029/91029 and61s/10m/RMSE/stop protocol remain unused for training/tuning.
No #30/#31 launch, no overall completion, no merge/Done/watch. Independent QA/
Review required for all five AC. WIP returns Ready/unclaimed when jobs terminal;
actual access failure is Blocked with precise bounded job recovery instructions.
