# Builder #29 — parallel velocity collection v4

WIP:192NEW main updates completed and saved; final frozen64median2.270s versus fresh
513-parent2.380s,0/64survive5s at every checkpoint. Larger collection is operational,
but this bounded wave does not demonstrate reliable balance or improved frozen mean.
Stochastic duration improves within equal windows; it is a different population from
frozen means. No impossibility, batch-only causal, physical-cap or full#29 PASS claim.

## Preserved model, source and experiment contract

Parent actual /home/mmv/isaac_lab_arena/issue29/velocity-learning-v3/run/train-224/checkpoint.pt
(root run/checkpoint.pt does not exist). Verified SHA256
7dea7f5c2d0a252f13b081d16609b2ce6056c593e99439b02ddc9502364aa0ea,
iter512/513lifetime saved updates/Adam10260. V3lost0; historical v2lost14 remain lost.
Full actor/critic/std/normalizers/Adam/adaptiveLR/RNG restored; no torque reinterpretation,
partial transfer or std reset. Fresh32x256RSLstorage, restored RNG bytes, new seeded
physical episodes; changed population/layout changes draws/trajectories, not PhysX
contact-cache continuation. Readiness2updates never enter main lineage.

Only training environment count changes.166obs/43actions, actor128x128, legacyrewardv2,
entropy0/gamma.99/lam.95/nativeRSL5.5.1 PPO unchanged. Green110bodies/55DOFs/12mimics/
freebase/gravity/plane/geometry/mass/COM/inertia/damping/body gains/leg caps unchanged;
.648velocity servo every1ms, bounded20rad/s reference, final30Nm/20rad/s/150W envelope.
No rootforce/dqclip/poseplayback/fixtures/attachments/fingerlocks/cap/threshold relaxation.
Actual speed failures remain failures; the10ms episode boundary is not a never-exceed
physical guarantee. No cylinder-cooking or mechanical fault cause is asserted.

Native source8419b5f, full gitarchive SHA256
8cdc1be1d7973fb33d705179d65745473185e3570504b5a122f6adb9d113ebca.
Compared40native executable/profile/launcher files with v3final: only train.py collector
admission differs. All9new native phase snapshots match the source40/40; final source
changes after8419 are report/receipts only. New128/256allowlist requires compatible
matched velocity train; frozen evaluation cannot expand. Two behavioral tests cover
invalid collector semantics and64vs128/256eval population mismatch; RED/GREEN retained.

Actual-Codex ROOT readiness PASS; resolved implement/tdd/codebase-design/verification/
code-review and declared simplest-first fallback loaded before claim. AGENTS, issue29/
all61prior comments, PRbody/all43prior comments/all147prior threads/author notes read;
no builder requests. #28Done/#29Ready/unclaimed before claim. Old T3tree read-only.
No children/agentCLI/shellworktree. Own Standards/Spec review fixedbase4293aed4318df3ab82e0c82e5dd1e05d507607ac,
focused588b4d3..current: source change stays at existing validator seam, no new dependency,
no hard Standards findings; full physical/motion Spec remains incomplete. Own explanations
are not independent approval. User nochildren instruction overrides parallel skill steps.

Pinned Arena README/author-environment skill and installed RSLrunner learn/save/load/
storage APIs read. Runtime /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python;
Arena12dd2bd73077ac3dd842202c74b152596a806014,
Labe3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4 rootVERSION3.0.0/package28.0.0,
Sim6.2.0.0/Torch2.11.0+cu130/RSL5.5.1 unchanged. No arbitrary upgrades.

Parameter/code hashes (SHA256; algorithm/actor JSON sorted with default json.dumps):
- Model profile configs/green_wheels.json: `04e648d19273243fc989353ba8e6dcc54b353317396a3d415b262307f96bf8f8`.
- Unchanged algorithm config: `04a301b94086accc08c9c3e553dc7902c7e7f98a4aa0baf6f666dfda14823e5b`.
- Unchanged actor config: `007b71652b8022a6193b87df9bbf91cca5f181ad62a1361403ae91133b01be4a`.
- green_wheels/rl_task.py: `b59163682db75b7e781c4a09adcac544f04c77489af6583e02db3795f9b2871a`.
- green_wheels/velocity.py: `be7bc4c726ebf36faa84cae69b31ad83fa65bce040ad02d8cd6b92660625295e`.
- green_wheels/model.py: `2eba8141e3940739cf7900b6f9e7c00bef223820392a7f7821de1cb9822a1ae9`.

## Prospective budget and native readiness

experiment-plan.md was posted before native training. ONE7200s maximum combined native
phases/startups/gaps/proofs/serialization; reserve>=240s for mandatory final frozen64.
GPU<20480MiB, artifacts<8GiB, singleGPU0; no foreignjobs/tunnel/services/SDK changes.
Target256NEWmainupdates*256env*32controls=2097152transitions, chunks<=64,32if conservative
admission declines64. Optional updates beyond256 not used.128fallback predeclared ONLY
for256resource failure;256passed so128fallback never launched. Positive learning/no falls
is not a readiness requirement. Legacy frozen64 protocol stayed unchanged, separate
processes at NEW0/64/128/resource-safe final192.

Preflight SSH-G localhost2222/noProxyJump/BatchMode:76oldruns terminal/228PIDs absent;
27v3weight/rollout artifacts SHA-identical, GPU282/446MiB,106GiBfree. Parent/source SHA
gates before unpack/launch. Root /home/mmv/isaac_lab_arena/issue29/velocity-learning-v4;
remote tmux green29-velocity-learning-v4, launch.sh/PID/log/exit, driver.py, per-phase
command/config/source/runtime/PID/nativePID/log/exit, run/progress.json/resources.jsonl.

Fresh frozen parent baseline measured2.380s, not inferred from old curves. Readiness256
exit0: planned/completed/saved2updates,16384PPO-used transitions,60actualAdam calls incl
20discarded replay. Checkpoint93b9df91eb31567e83f89bb6887c5ec8f9999cbd5cef32959ecab44a41617d25,
iter514/Adam10300, stored separately. Complete native reload/first stochastic action
RNG/before-update actor/critic/Adam errors0. Direct contact mapping bijective/error0,
256reset-neighbor errors0 across root/q/dq/actions/refs/clocks/observations/reward/failure
counters.34native-failure outcomes/0falls; all terminal frames/finite/trueDone proved.
Readiness measured17.090s/update,54.262s incl startup,76096682bytes. Admission after actual
inspection recorded atomically in main-admission.json before first main chunk.

Admission uses1.5x measured seconds/update plus startup/close120s, finalreserve>=240s
and extra cadence-evaluation allowance; artifact projection uses measured bytes/update
with1.5x safety plus512MiB finaleval/proof reserve. trace_stride32 nonterminals; EVERY
terminal control has full native pre-reset frames. No evidence deleted or thinned.
Completed-update native cadence16/temp/fsync/rename unchanged. No half-Adam signal
snapshot/normal-stop kill/hard timeout in this wave. Full planned chunks perform20extra
fixed-rollout replay Adam calls; those replay calls are discarded, not retained twice.

## Main lineage and all outcomes

Maximum256, admitted/completed/saved192NEWupdates, no completed update lost. Chunks
64+64+32+32,1572864PPO-used transitions,3920actualAdam calls incl80discarded replay.
Effective Adam advances3840 from10260 to14100; native iter704=705lifetime saved updates.
Readiness2updates/16384transitions/60calls incl20replay remain outside this main lineage.
All five resumed training phases have before-update actor/critic/Adam0, first-action
RNGreplay0 and full native strict reload0; full-checkpoint normalizers retained. The
native first-rollout proof accounts for training normalizer updates during collection.

|Main NEW target|Planned/completed/saved chunk|PPO transitions|Actual Adam calls|Episodes|Fall flags|Native flags|Timeout flags|
|---:|---|---:|---:|---:|---:|---:|---:|
|64|64/64/64|524288|1300|2627|1782|844|1|
|128|64/64/64|524288|1300|2158|1493|664|1|
|160|32/32/32|262144|660|894|652|223|19|
|192|32/32/32|262144|660|719|556|134|30|

All6398main terminal outcomes retained:4483fall flags/1865native flags/51timeout flags.
Flags are NOT forced disjoint: one fall+timeout overlap in train-192;0fall/native and
0native/timeout overlaps.50timeout outcomes have neither fall nor native failure; they
do not establish reliable frozen standing. Readiness adds34native failures separately.
All retained returned controls finite, native failures trueDone/no-timeout-bootstrap;
all6977terminal outcomes across main/readiness/frozen have native pre-reset full frames.
Root-write guard and selected-reset neighbor isolation pass in every training phase.

|Main NEW saved|Native iter|Lifetime saved|Checkpoint SHA256|
|---:|---:|---:|---|
|64|576|577|7ec585a815edfa3ba039b308a8a46808126a35631a7b9d33a29788b7ca41910c|
|128|640|641|ae5ac373475cfe99a4904767bd38872bff5b165066836e03cb2cc1cde8d01be9|
|160|672|673|675876722be8f0977c08371a6cdaca0a5933bcd025858409f046850279092d23|
|192|704|705|4c3e3fea8359a1de9f5d0ce2493c74ab75f8d7944e0b5b1a965fa82e2f36520b|

Final checkpoint: run/train-192/checkpoint.pt. No readiness weights, old torque weights
or historical unsaved updates enter this lineage. Complete Adam/model/std/normalizer/
RNG state retained,23new weight/rollout artifacts SHA-manifested outsideGit.

## Frozen paired results and censoring

Same seed20261116,mean policy,500controls/320env-s,own frozen checkpoint stats, all64first
outcomes/additional episodes/tails at each point. Physical initial-state SHA256
956afce66fb9e10270352ae507cb3c47c126ca2a58c8db1c8564c30c55d6f49e,
layoutSHA256efb5092336ff2aaae8c718c75a7c0283f485e4e5ed6f0b58d8ee7b591094e99f.
All4protocols byte-identical, full frozen algorithm/normalizer error0 each time.

|NEW|First median/max s|First fall/native/survive|All terminals|All fall/native|Tail sum s|Exposure env-s|
|---:|---|---|---:|---|---:|---:|
|0|2.380/2.790|61/3/0|130|117/13|42.57|320|
|64|1.820/3.270|40/24/0|148|88/60|66.91|320|
|128|2.040/3.000|49/15/0|132|101/31|59.39|320|
|192|2.270/2.760|61/3/0|135|127/8|27.30|320|

All545frozen terminals/256first outcomes/256tails/1280env-s retained; first211fall/45native,
all433fall/112native/0overlap/0timeout; tail sum196.17s. No survivor selection/exclusion.
Real mean deterioration atNEW64:47paired worse>=.25s/6better,p2.902661e-9. Ratio.76470588
stays ABOVE predeclared.75 engineering threshold; survival loss0,early-native increase2.
Inspection64 confirms no protocol/normalization fault; conjunctive gateFALSE, not an
improvement claim. AtNEW12841worse/10better,p7.368858e-6,median2.040 still belowbaseline;
gateFALSE. Final20worse/11better,p.0748064,median2.270 belowbaseline; gateFALSE. Same
prospective predicate: worse>=16 AND sign-testp<=.01 AND (median<.75baseline OR survival
loss>=8 OR early-native increase>=8). No threshold changed to justify continuation.
Inspections64/128 retained; final resource stop is artifact admission, not this gate.

|Stochastic chunk/window|Transitions|Env-s|Terminals/fully observed|Left-censored count|Native/fall/timeout|Duration p50/p90 s|
|---|---:|---:|---|---:|---|---|
|train-64/early32|262144|2621.44|1314/1314|0|458/856/0|1.890/2.650|
|train-64/late32|262144|2621.44|1313/1058|255|386/926/1|1.990/2.830|
|train-128/early32|262144|2621.44|1098/1098|0|365/733/0|2.150/3.270|
|train-128/late32|262144|2621.44|1060/805|255|299/760/1|2.340/3.760|
|train-160/early32|262144|2621.44|894/894|0|223/652/19|2.450/3.930|
|train-192/early32|262144|2621.44|719/719|0|134/556/30|3.000/4.280|

All windows have262144transitions/2621.44env-s, retain terminal counts and right-censored
overlap exposure/tails. Only duration quantiles exclude left-censored episodes.32-update
chunks have ONE window; early/late names coincide, not independent replicates. This is
partial positive stochastic duration learning, not frozen-mean improvement or reliable
balance. No causal attribution to batch alone versus more samples/changed train layout.

## Physical limits and resource stop

|Chunk|Native control speed peaks L/R rad/s|Speed exceedance samples L/R|Peak mimic rad|Motor envelope error|Max positive power W|
|---|---|---|---:|---:|---:|
|train-64|27.430374/56.669147|8/9|0.001649352|0|64.800003|
|train-128|26.058208/26.997320|8/5|0.001690443|0|64.800003|
|train-160|20.978462/19.631063|2/0|0.001422677|0|64.800003|
|train-192|23.999523/24.223320|2/1|0.001391196|0|64.800003|

56.669rad/s exceeds unchanged20rad/s: real failed outcome, never command-limit PASS.
Per1ms servo/speed/mimic/native failure guards unchanged; finite/control/motor envelope
checks pass, but learned physical-cap compliance does not. All failed traces retained.

Next32 projected artifacts8712288161bytes>8589934592cap (pre-finaleval size6349096881,
conservative38048341bytes/update,1.5x safety+512MiB reserve), despite~2997s remaining.
Updates193–256 never launched. Final frozen64 mandatory and completed from saved192.
Core combined wall4403.005s; through current-head tests/final reconciliation4907.441s<7200.
Actual sampled GPUmax3037MiB<20480, final wave6550033816bytes<8GiB before small receipt
writes. GPUback282/446MiB,100GiBfree. Artifacts kept, no hidden compression/deletion.

## Access history, reconciliation and reproducibility

Episodic SSH banner timeouts during admission and main monitoring posted as Blocked.
Same coordinator1355297/outer1355289/main1359199 inspected before any transfer retry;
no duplicate launch, job restart, foreign interruption or tunnel/service change. Admission
first failed SCP left no confirmed file; successful SSH single-command transfer wrote
and checked admit.py atomically. Later access recovery confirmed same job33updates and
then160saved; interim finite-bound handoff text was not evidence of exit. Existing
client ControlMaster enabled monitoring; separate probes occasionally timed out while
existing client returned delayed state. No ML state saved/killed by client signals.

All85native runs terminal, all262recorded uniquePIDs absent; no own coordinator/native/
tests/analysis tmux remains. All123old artifacts immutable:74originalhistory+22v2+27v3.
All9new phase exits/coordinator/outer/source tests/read-only audits0.40/40source identity
each phase. No lost v4updates or unverified live jobs at handoff. Full raw results under
external root, analysis.json/checkpoint-manifest.json/final-reconciliation.json/proofs/
resource-stop-inspection.json/inspection64+128/configs/commands/source hashes/curves.

Reproduction uses complete source archive8419b5f (SHA above), unchanged pinned runtime,
external driver/proof sources SHA-manifested by final-reconciliation.json. Main launch:
`tmux new-session -d -s green29-velocity-learning-v4 -c <external-root> 'bash launch.sh'`;
launch.sh executes `PYTHONPATH=<root>/source python3 -u driver.py`. Do not rerun into an
existing root: launcher/driver refuse overwriting run directories. Phase commands are
retained verbatim in progress.json and each command.txt; training flags are velocity-v1/
safe_terminal/entropy0/legacy/stand/seed20261116/matched_evaluation/num_envs256/trace_stride32,
frozen mode num_envs64. Full driver/proof/analysis/admission source hashes below.
- driver.py: `4bac520cd6960d2df9876ab4d502fcae6b2197884c54d42d4122d52b31a0eb58`.
- analyze.py: `53ef2de5675388d665e653cfbaebc700c70582baa3c895681b2dd48342c01caa`.
- proof.py: `3a0af35dc6da2fe930f4e4149b16d2aa894ccab6389f8964b245cc43ea146a71`.
- reconcile.py: `798164efd01e09b01cf05c7cd320398a45b11ad055b3816b88e4248bc142fe34`.
- admit.py: `1b09aae0b0a0bb29873a4cc88074402038de35ebf999cbfb0beb366ad847d903`.
- analyze64.py: `0e6b0a9f6438cf8ffce14caf29ed107df15e03aff80b846d76a388a5adda9d4a`.

Source checks165tests/8pinned skips,165/33local skips,33Python/1shell/15JSON/projectsyntax/
whitespace PASS. Behavioral reset/scoring/isolation/lifecycle tests retained. Source test
trap's final cwd put its first exit artifact in source/tests.exit.status=0; testPID1355753
absent. Final fullgitarchive997dec6a8e798ad1cf01c063f7abfcba668f0804 SHA256
ce11ae12fe8767900a6372a332cc685bc813fbdaeb888590b03011e1dd562fb5
passed checksum gate BEFORE final pinned tests:165tests/8skips exit0. Current-head local
suite165/33skips plus33Python/1shell/15JSON/project/whitespace PASS. All40native executable/
profile files and30test files byte-identical to verified-final-source; later changes only
report/receipts. final-tests.sh uses absolute exit path, records shell/timeout/native PIDs;
all absent at second reconciliation. Prior pre-final-tests reconciliation/budget proof
retained separately. Static/source checks are not native physics acceptance.

## Remaining acceptance and handoff

Reliable learned stand/freebase balance/rolling-slip/learned cap compliance still fail.
5sstand is diagnostic only. #29still requires61s forward/back/turn/stop,straight10m,
speedRMSE<=.2,yawRMSE<=.25,stop|v|<.1for1s,3reservedheldout17029/43029/91029,native
continuous motion video and independent QA/Review. Heldout seeds and frozen61s protocol
untouched until stand eligible; #30/#31/factory100env never launched. Training256 is not
factory100env evidence. No sim-to-real or whole-goal PASS. #29Ready/releasedclaimWIP,
PRdraft; no QA/Done/merge/watch. CIrollup empty, independent reviews pending.
