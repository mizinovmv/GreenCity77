# Builder #29 — safe velocity continuation v3

WIP; no reliable stand or full #29 acceptance claimed. Prospective protocol is in
[experiment-plan.md](experiment-plan.md), posted to issue29 before native launch.
Prior timeout124/outer-exit defect/all failures and all saved or lost updates remain
unchanged history. Parent is v2 model_288.pt, SHA256
52ca22822dec487f69822955d95f3e0061676b716ea047c071df46f4d078a5a9:
289 lifetime saved updates,225NEW in v2.14later completed updates were not saved.
This run starts from289, never from unsaved303 or an inferred239-update checkpoint.

## Change and validation

Native RSL5.5.1 runner has no stop callback: existing alg.update measurement wrapper
checks budget AFTER native PPO returns. On low budget it sets the exact native
zero-based completed iteration, atomically saves full actor/critic/Adam/normalizer/RNG
and raises only a specific SafeTrainingStop. No half-Adam signal snapshots. Normal
and cadence/final saves also use temp/fsync/rename; write errors remain failures.
Coordinator reserves240s final evaluation/serialization, adds120s phase allowance,
admits64/32updates using1.5x measured seconds/update (initial14s), and records
planned/completed/saved updates separately. Native save cadence16 unchanged.

Five behavioral tests: completed-update budget boundary, failed partial write preserves
prior checkpoint and cannot become safe exit, measured chunk admission preserves
reserve, actual coordinator CLI hash failure exits nonzero with retained artifact.
RED missing lifecycle, GREEN; initial162tests/33local skips,162/8pinned skips.
Self-review added a REAL CLI child-failure/early-return witness (no exception);
historical omitted-exit-propagation mutation produces exit0 and fails this test.
Final163tests/33local skips and163/8pinned skips, exit0. Final test source
d533f46, full gitarchive SHA2564044f7172adf8001e7d1e3edb4e0591ad9e5774600943ca8bb5e044930374b01.
Only test/log/docs changes after native20c5e5b; physical executable files unchanged.
Test suite retains scoring/reset/isolation checks. Source tests are not physics PASS.

Source20c5e5b600262401008f4f376afaea0000b650d0, complete gitarchive SHA256
7bea27a1a5d955d3c4681c4deab5e0eb092443e393f1da5309798509da665c5d.
Runtime /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python;
Arena12dd2bd73077ac3dd842202c74b152596a806014,
Labe3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4 rootVERSION3/package28,
Sim6.2.0.0/Torch2.11/RSL5.5.1 unchanged. Read upstream README/author-environment
and installed exact runner learn/save/load, native PPO construction and normalization
semantics before changes. No dependency upgrades.

## Preflight and provenance

Read AGENTS, issue29/all56comments, PR body/all comments/all138review threads;
no unresolved [builder] requests. ROOT actual-Codex readiness PASS, resolved implement,
tdd/codebase-design/verification/code-review and declared simplest-first fallback.
Worker does own implementation/review; no children, agentCLI or shell worktree.
#28Done/#29Ready/unclaimed checked before explicit claim; PRdraft, no merge/Done/QA.
SSH localhost2222/noProxyJump/BatchMode;66previous runs terminal,196recordedPIDs
absent,22v2weight/rollout artifacts SHA-identical. GPU282/446MiB,108GiBfree.
Foreign jobs/tunnel/services untouched. Existing old T3 checkout read-only.

External root /home/mmv/isaac_lab_arena/issue29/velocity-learning-v3.
Remote tmux green29-velocity-learning-v3, launch.sh/launcher.pid/log/exit,
run/progress.json/resources.jsonl/exit.status; every phase command/config/runtime/
source snapshots/PID/nativePID/log/exit and full terminal traces retained.
Auxiliary lifecycle read-only proof has its own gate.py/resume-proof.py/log/PID/exit/
SHA. Gate pauses ONLY identified own coordinator after smoke-resume launch, waits
for native smoke terminal artifact, proves full strict reload and first action RNG,
then resumes coordinator. No native optimizer process paused or state saved by signal.
All phase/gate gaps count toward4200s combined wall.

## Results

Fresh289-update frozen baseline: first64median1.535s,0/64survive5s;197total
terminals (186fall flags/11native flags),29.94s total censored tails;320env-s,
frozen algorithm-state error0. This measured result is not inferred from v2 curves.

Lifecycle smoke-stop plan2/completed1/saved1/20actual Adam calls, iter289, exit0.
The checkpoint was written after a full update, before another rollout. Smoke-resume
plan1/completed1/saved1/40actual Adam calls including20discarded replay calls,
iter290, exit0. Both before-update actor/critic/Adam errors0, first stochastic action
RNG replay0, strict full native algorithm reload0. Read-only proof finished before
main training admission; own coordinator resumed after proof. Smoke's2retained
updates are discarded from main lineage and do not count toward256NEW main updates.

First main64chunk exit0:64NEWcompleted/saved updates,131072transitions,
1300actual Adam calls including20discarded fixed-rollout replay calls. Frozen64
exit0: median1.230s,0/64survive,60first falls/4first native failures;255allterminals
(238fall/17native flags),24.63s tails,320env-s. All flags/exposure retained.

This is a genuine measured mean deterioration versus fresh289 baseline, not
“improvement” or a stochastic-vs-mean comparison.47paired worse by>=.25s vs2better;
one-sided sign-test p2.177813485104707e-12. Median ratio.8013029 remains above
predeclared.75 engineering threshold; survival loss0 and early-native increase0.
Therefore the CONJUNCTIVE predeclared resource gate is FALSE. Inspection confirms
identical protocol/initial-state/layout/seed/exposure and frozen state error0;
no normalization/protocol fault. A further bounded64update chunk is admitted by
that published gate, never a declaration of policy improvement or stand PASS.
The deterioration and inspection-64.json remain evidence. No threshold changed
in response to results.

Second64chunk exit0: cumulative128NEWcompleted/saved, another131072transitions
and1300actual Adam calls including20discarded replay. Frozen128 exit0: first
median1.470s,0/64survive;8paired worse/4better, p.19384765625, early native count
change−2. Resource gate FALSE. Median recovers from1.230s but stays below fresh
baseline1.535s; no monotonic improvement claim. Next64chunk to192 admitted under
the same published budget. Chunks64+64+64+32 completed and saved224NEW updates;
maximum256, admitted224, completed224, saved224;32NEW updates were never launched.
No v3 completed updates lost. Main458752PPO-used transitions,4560actual Adam calls
including80discarded fixed-rollout replay calls. Smoke2retained updates/60calls
(including20discarded replay) remain outside main lineage. All10native phases,
coordinator and outer launcher exit0; no hard timeout. Main combined wall
3585.657352667011s<4200s includes startups/gaps/smoke/proof admission/evaluations.

Final frozen224 exit0: median2.380s vs fresh baseline1.535s,60paired improvements
>=.25s/3worsenings,0/64survive5s,130allterminals,320env-s. This supports partial
learning on the training seed after a nonmonotonic dip, not robust standing.
Final root checkpoint SHA2567dea7f5c2d0a252f13b081d16609b2ce6056c593e99439b02ddc9502364aa0ea,
224NEWsaved/513lifetime effective updates (native iter512). Native read-only strict
reload/RNG/source/terminal reconciliation follows below.

SSH banner timeout was recorded Blocked on issue/PR/board. Own stuck local SCP
PID2923353 only was cancelled after inspection; native training/foreign SSH/
tunnel/services untouched. After access returned, same coordinator1326384,
native1334583 and timeout1334582 verified live; training advanced to56/64 in the
same second chunk. No duplicate restart. Partially transferred test archive SHA
ab88b4d81d7350339fd8f484a622fb6274a6f6bcea4ff1b23cc6c1b05c8906ad retained as
verified-source.partial-first-transfer.tar. No test was launched from it. Verified
retry SHA4044f717... passed explicit SHA gate before unpack;163/8pinned suite exit0.
Card returned Ready under same claim after reconciliation. Access episode is not
mislabelled simulator failure or job exit.

## Acceptance limits

Original110bodies55DOFs12mimics/freebase model, geometry/mass/COM/inertia/body gains/
legcaps/.648servo/1ms/20rad/s references/final30Nm20rad/s150W/legacyreward/entropy0
unchanged. Actual native speed/mimic violations remain FAIL, never command-limit PASS.
No rootforce/dqclip/runtimeposewrite/fixtures/attachment/noisereset/hyperparameter grid.

5s stand is diagnostic, not full #29 acceptance. Reliable learned balance/physical
limits,61s forward/back/turn/stop10m,3heldout17029/43029/91029,RMSE.2/yaw.25/
stop.1for1s/native video/independent QAReview remain required. Heldout/#30/#31/
factory100env untouched. No sim-to-real or overall-task PASS.

## Commands and review

Executed source archive: `git archive --format=tar 20c5e5b...`; complete test archive:
`git archive --format=tar d533f46...`. Both external tar SHA256 values above.
Remote preflight: `python3 /home/mmv/isaac_lab_arena/issue29/green29-v3-preflight.py`.
Main launch: `tmux new-session -d -s green29-velocity-learning-v3 -c
/home/mmv/isaac_lab_arena/issue29/velocity-learning-v3 'bash launch.sh'`.
Inside launch.sh: `PYTHONPATH=$root/source python3 -u -m green_wheels.continuation
$root/source $root/run /home/mmv/isaac_lab_arena/issue29/velocity-learning-v2/run/train-256/checkpoints/model_288.pt`.
Exact expanded phase commands are retained in each command.txt and progress.json:
velocity-v1/safe_terminal/entropy0/seed20261116/64env/matched_evaluation/trace_stride32,
plus training_deadline_epoch for main train. No omitted new reward/history/gain args.
Pinned source suite: runtime `.venv/bin/python -m unittest discover -s tests` inside
verified-source, wrapped by verified-tests-with-sha.sh/timeout120s/tmux. Source checks
and simulation physics are explicitly different evidence.

Self-review without children: fixed PR merge-base4293aed4318df3ab82e0c82e5dd1e05d507607ac,
focused new diff6c753be..HEAD. Standards: native runner's post-update iteration
assignment accounted for, stdlib atomic persistence, no replacement optimizer or
added dependency; missing early-return CLI coverage found and corrected with
negative mutation witness. Spec: safe lifecycle/reserve/provenance implemented;
full #29 physical-motion/stand/heldout/video/independent QAReview remain open.
No Builder merge/Done or independent approval claimed.

## Complete outcomes and final checkpoint proof

|Main chunk target NEW|Planned chunk updates|Completed|Saved|PPO transitions|Actual Adam calls|Episodes|Fall flags|Native flags|Overlap|Timeouts|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|64|64|64|64|131072|1300|849|459|390|0|0|
|128|64|64|64|131072|1300|797|495|302|0|0|
|192|64|64|64|131072|1300|694|450|244|0|0|
|224|32|32|32|65536|660|329|217|112|0|0|

All2669main training terminals retained:1621fall flags,1048native-failure flags,0timeouts.
Observed overlap0 in this wave; flags are not forced into disjoint categories.
Smoke contributes2native-failure terminals,0falls/0timeouts/0overlap, separately.
Original v2 mimic.288 outlier,overspeeds>40rad/s,6overlaps and timeout124 remain immutable.

|Frozen NEW|First median/max s|First fall/native/survive|All terminals|All fall/native/overlap|Censored tails sum s|Exposure env-s|
|---:|---|---|---:|---|---:|---:|
|0|1.535/1.870|60/4/0|197|186/11/0|29.94|320|
|64|1.230/1.340|60/4/0|255|238/17/0|24.63|320|
|128|1.470/1.690|62/2/0|206|192/14/0|35.76|320|
|224|2.380/2.790|61/3/0|130|117/13/0|42.57|320|

All788frozen terminals,256first outcomes and256tails retained; all256first outcomes
fail,243fall flags/13native flags. All-terminal733fall/55native/0overlap/0timeouts.
Total frozen exposure1280env-s; tails132.90s. All4protocols byte-identical,
own-checkpoint frozen normalization and algorithm state error0 in every evaluation.
Physical initial-state SHA256956afce66fb9e10270352ae507cb3c47c126ca2a58c8db1c8564c30c55d6f49e;
layout SHA256efb5092336ff2aaae8c718c75a7c0283f485e4e5ed6f0b58d8ee7b591094e99f.
No selection of survivors or comparison of stochastic windows against frozen means.

|Stochastic chunk/window|Transitions|Env-s|Terminals/fully observed|Excluded left-censored|Native/fall/overlap|Duration p50/p90 s|
|---|---:|---:|---|---:|---|---|
|train-64/early32|65536|655.36|450/450|0|263/187/0|1.550/2.170|
|train-64/late32|65536|655.36|399/335|64|127/272/0|1.780/2.360|
|train-128/early32|65536|655.36|393/393|0|157/236/0|1.690/2.290|
|train-128/late32|65536|655.36|404/341|63|145/259/0|1.810/2.560|
|train-192/early32|65536|655.36|340/340|0|143/197/0|1.880/2.790|
|train-192/late32|65536|655.36|354/291|63|101/253/0|1.940/2.620|
|train-224/early32|65536|655.36|329/329|0|112/217/0|1.950/2.610|

Every stochastic window has equal65536transitions/655.36env-s and keeps terminal
counts plus right-censored overlap exposure/tails. Late duration quantiles exclude
left-censored episodes only; no terminals removed. The32-update final chunk has
ONE32-update window: early/late names coincide, not independent replicates.

|Main NEW saved|Native iter|Checkpoint SHA256|
|---:|---:|---|
|64|352|5e1d3472b1fbd21533eddbb7f6f8eb06db0137bb7e258df07337b8c335f4fe49|
|128|416|c9485c1e7fffc16ee97c2b2b425dc2eb045e03e40a82d23d1028b7181608becf|
|192|480|e8315b81f39e17ede49ae9660a2935f13a2d6c41f078ee6d975e48482cd9f378|
|224|512|7dea7f5c2d0a252f13b081d16609b2ce6056c593e99439b02ddc9502364aa0ea|

Full actor/critic/Adam/normalizer strict native reload error0 at all4main boundaries;
before-update actor/critic/Adam error0 and first stochastic action RNG replay0.
Both smoke boundaries also error0. Fixed-rollout native PPO replay passes each
completed planned main chunk; actual extra Adam calls disclosed, not retained twice.
Final effective Adam state advances4480steps from parent5780 to10260; iter512 =
513lifetime effective saved updates. No PhysX contact-cache replay or v2lost14update recovery.
27newweight/rollout artifacts retained with SHA manifest outsideGit.

|Main chunk|Actual wheel speed peaks rad/s L/R|Control speed exceedance samples L/R|Peak mimic rad|Max positive power W|
|---|---|---|---:|---:|
|train-64|31.43653/27.40219|6/2|0.000845553|64.799988|
|train-128|21.51665/30.55455|2/6|0.000646528|64.799988|
|train-192|26.27238/38.46123|5/3|0.001015608|64.799995|
|train-224|21.48649/18.76151|2/0|0.002150495|64.800003|

Actual speed peaks up to38.46123rad/s exceed unchanged20rad/s: real failed
outcomes, not learned cap-compliance PASS. All motor-envelope/servo/buffer errors0;
finite data,1ms guards,selected reset/neighbor isolation and root-write guard pass
in native training. Max mimic.00215050rad this wave; no threshold/gain/model change.
All retained returned/terminal controls have native pre-reset physics frames;
all native failures true done with no timeout bootstrap. This is actual trace proof,
not static physics validation. Complete per-env arrays and control masks remain in analysis.json.

## Final reconciliation and artifacts

76native runs terminal,228recordedPIDs absent; no own main/gate/tests/analysis tmux.
Old74checkpoint/history files and22v2artifacts SHA-identical.40/40executable/profile/
launcher files match all10native snapshots and final verified test source; no final
executable differences from native20c5e5b. Final source test163/8pinned,163/33local;
33Python/1shell/14JSON plus project commands/auxiliary Python/shell syntax/whitespace PASS.
GPU sampled max2841MiB<20480MiB; main sampled outputs1675418606bytes, full wave
1702926597bytes<8GiB after curves/proofs. GPU returned282/446MiB,106GiBfree.
No foreign process/tunnel/service/dependency changes.

External files relative to /home/mmv/isaac_lab_arena/issue29/velocity-learning-v3:
analysis.json (all counts/exposure/masks),checkpoint-manifest.json,main-resume-proof.json,
smoke-resume-proof.json,inspection-64.json,final-reconciliation.json,curves/updates.csv,
curves/updates.png,run/*/{config.json,command.txt,physics.jsonl,transitions.jsonl,
reset-isolation.json,physics-summary.json,result.json,source.sha256},run/progress.json.
Raw weights/Adam/RNG/TensorBoard/traces/plots/robot assets remain outsideGit.
Final CPU checkpoint read confirms iter512/all Adam steps10260; combined wall through
final read-only validation3978.819216489792s<4200s (final-adam-proof.json).
Offline analysis/proof exit0,0optimizer/physics steps; analysis.sh/log/PIDs/exit and
analysis-source.sha256 retained. Builder own author notes explain changes, not approval.

Reliable stand/physical cap compliance and all full motion/heldout/video/independent
QAReview acceptance remain unfulfilled. #29 stays Ready/released claim WIP, PRdraft;
no QA/Done/merge/watch, no whole-goal PASS or #30/#31/factory100env launch.
