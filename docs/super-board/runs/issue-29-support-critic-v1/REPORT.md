# Builder #29 — support critic v1

WIP: 128 NEWupdates completed/saved, 1048576 PPO-used transitions. Actor166/action43 unchanged initially; critic169 uses three privileged support features. Full#29 AC remain open.

## Final frozen outcomes

| NEW updates | Median s | Survive 5s | First fall/native/timeout | All terminals | Censored tails s | Exposure env·s | Frozen state error |
|---:|---:|---:|---|---:|---:|---:|---:|
| 0 | 2.270 | 0/64 | 61/3/0 | 135 | 27.300 | 320.0 | 0.0 |
| 64 | 3.660 | 0/64 | 55/9/0 | 78 | 84.520 | 320.0 | 0.0 |
| 128 | 5.000 | 56/64 | 0/8/56 | 65 | 39.660 | 320.0 | 0.0 |

Same seed20261116/layout/rawinitialstate/500controls/320env-s/own frozen stats. Training-seed duration change is not reliable balance, heldout performance or a proved fall cause. All first outcomes, overlaps, terminals and tails remain external in analysis.json and raw files.

## Main learning and physical failures

| Phase | Saved NEW | Native Adam calls | Checkpoint iter / Adam step | Fall/native/timeout flags | Wheel peaks rad/s |
|---|---:|---:|---|---|---|
| train-64 | 64 | 1300 | 768 / [15380.0] | 324/278/602 | [19.864391326904297, 29.170978546142578] |
| train-128 | 64 | 1300 | 832 / [16660.0] | 30/490/733 | [21.266746520996094, 20.885072708129883] |

Main outcomes: 2457 terminals; flags {'fall': 354, 'native_failure': 768, 'timeout': 1335}; 2600 actual Adam calls include discarded replay calls. Native >20rad/s violations remain FAIL; previous56.669rad/s history is not resolved.

## Function preservation, features and source

Native1/2env feature/plane/gravity/mapping/reset gates PASS. Smoke8env2updates PASS and excluded from main. Initial actor/std/normalizer/critic/Adam errors0, Python/NumPy/CPU/CUDA RNG0, first stochastic action0, strict reload0, fixed-rollout native PPO replay0. Migrate only exact705parent velocity-v2->v4; subsequent resumes strictv4. No reward/controller/model/PPO/dependency change.

Runtime versions: {'torch': '2.11.0+cu130', 'rsl-rl-lib': '5.5.1', 'isaaclab': '28.0.0', 'isaacsim': '6.2.0.0'}. Lab rootVERSION3.0.0 / package28.0.0 distinguished.
Feature contract canonical SHA256 `5ca3df693ca770fb59549cd8a0fb85350aeddfa68cd1e2f5b88f8102878e5feb`.
Full contract canonical SHA256 `b8fcd7949b1fabc44fb0f76018635fb9993a4ba7fc66f2541b5f96bd43afb2fc`.
Native executable source d75ac8e, fullgitarchive SHA5cec409af527d1ee36975ee6273a56feeb8b1b5b06108702b2f0f116089046e7. Native phase snapshots match their archived source. Compared physical/controller/config files differ from705parent only in train/rl_task/rl_audit plumbing and new support_critic module. Full current-head source verification follows below.

## Complete artifact checkpoint index

Weights/optimizer/rollouts remain outside Git under `/home/mmv/isaac_lab_arena/issue29/support-critic-v1`. All artifacts below retained; no raw physics data deleted or rewritten. Compression policy was not needed.

| External relative path | Bytes | SHA256 |
|---|---:|---|
| run-v2/smoke-8/before-training.pt | 1030419 | 39dc9e619744bc3480e398219eab19240561256d3b286525132dc4912c045649 |
| run-v2/smoke-8/checkpoint.pt | 1023461 | a31494b8d7001f256aa0fa96b7b4d86c37c97d5c5c5cb35b0d5ba3dc6ed9ad55 |
| run-v2/smoke-8/checkpoints/model_706.pt | 1023329 | 5b238b9a3d307f9bbdadbfe596e3296f1cb3ac1963fe2aeac72066af36703664 |
| run-v2/smoke-8/first-rollout.pt | 1503266 | 6a9c31ece9c0cb59600b9da1be5dde6af17189b248aec23858a728e3a14dfe19 |
| run-v2/train-128/before-training.pt | 1362835 | b0bcae0f12fd5c7631658754c0c1af5babb52af0074e1c3eb6016b646e521f24 |
| run-v2/train-128/checkpoint.pt | 1022053 | 5fed1a5da266c72385b901f19b435257e93039f7c8ce761f50cbb8c0183bb852 |
| run-v2/train-128/checkpoints/model_784.pt | 1021921 | 6b0725186b5b0bc39d5bd3a1c5bbd85c59c5a4f2226886af77c5726e36194d1a |
| run-v2/train-128/checkpoints/model_800.pt | 1021921 | aafba72ce1050bc4e04f8d0deb469bc8a222527c778411c266d32a9915ccfbac |
| run-v2/train-128/checkpoints/model_816.pt | 1021921 | e80659b0a2c875f9bed3581c98c5fb0f4ac5d2ef8e6e7a5049b8d4e3ca6b8171 |
| run-v2/train-128/checkpoints/model_832.pt | 1021921 | 9896731e1713fbabefd98e4e94e3d591ea0a6fa22a2bf6498f595d173cddeba3 |
| run-v2/train-128/first-rollout.pt | 16399138 | 3c1e959779ace47e8f352510db8ca179529d00d2a3d8337ed61b0e8411c18055 |
| run-v2/train-64/before-training.pt | 1362835 | d3b18a5f5e1091e38981ea0514d3109a2057152eee259d03b4844d9cc6e7a8db |
| run-v2/train-64/checkpoint.pt | 1023461 | eb030684ba0140a4b962ca976767dbbfa5e431240118e624f5ddf802f99f9450 |
| run-v2/train-64/checkpoints/model_720.pt | 1023329 | 88314553ffcdf407a3f36105728297a9f17be1f6679bfb97bfbe7856ac02918c |
| run-v2/train-64/checkpoints/model_736.pt | 1023329 | 1c710a9eb25a20d7d3921ee79268ee80ab9990b3a75abd29c32927d18fe187c1 |
| run-v2/train-64/checkpoints/model_752.pt | 1023329 | 43f87c4a44e12a0cf01079dbd92b94d2c9e2c588a744472475d51c1438252327 |
| run-v2/train-64/checkpoints/model_768.pt | 1023329 | 5c8f9621b891b992bce705b6905f1b8194d232831358f4e1917311afa104be3b |
| run-v2/train-64/first-rollout.pt | 16399138 | f687b01da94da4b0f9a6f4e84403ca35bcd6540efd04b6ad57ffe95f16ea8619 |

## Pre-reset trace evidence

| Phase | Full retained frames | Terminal transitions | Exact terminal root/gravity | Raw physics SHA256 |
|---|---:|---:|---|---|
| run/features-1 | 0 | 0 | True | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| run-v2/features-1 | 30 | 0 | True | cce6fdd4839db536f4cd563933567b0752cdecb5e4dd4e0353c8fa56116c8a0a |
| run-v2/features-2 | 30 | 0 | True | a22f894dcf91b4fd474d8c54d7e8bfb8e97e732f5863b470ff976f2d212daaa5 |
| run-v2/smoke-8 | 3 | 1 | True | 672e96470138d330397619d726df4d825077604fa3fd76c803bfa7f56ecc676c |
| run-v2/characterize-0 | 500 | 135 | True | 337dee327ef9bf5273cf9725187f5c1e5f94e08f39eb1ccd35948603312bd5b9 |
| run-v2/train-64 | 796 | 1204 | True | fd7c2579038bace098474561e0e457e4a5ac2aa2a649dfe62bb422f33b33d83a |
| run-v2/characterize-64 | 500 | 78 | True | 06b14faf7303403616edcf576d2b3d2576901246287b2ec81189abe37edef505 |
| run-v2/train-128 | 695 | 1253 | True | 65196074abb74df06258cb7517aa103de774e95267f1b30949327b93e6b91949 |
| run-v2/characterize-128 | 500 | 65 | True | 84e0d8917703e1a45a6510e98e1396f09bc03ddc787e8095864a04caa6b87eda |

Every terminal has a full native pre-reset frame. Every returned retained transition matches a physical frame and finite flag; native failure implies trueDone/no timeout bootstrap. Runtime finite checks run every control; servo/speed/mimic guards every1ms. Training nonterminal stride32 unchanged. Full exposure/censor accounting and transition-byte SHAs retained in external analysis.json.

## Remaining acceptance and handoff

Full#29 remains WIP: reliable balance and cap compliance,61s10mforward/back/turn/stop RMSE.2/.25 and stop<.1for1s,3heldout17029/43029/91029, nativevideo and independentQA/Review. Heldout/#30/#31/factory100env untouched. No task/sim-to-realPASS, merge,QA,Done or watch. After final source checks/terminal reconciliation release claim toReady as requested.

## Preserved evidence trail

The following sections preserve interim pending/access/failed-attempt states; final outcomes above supersede their interim status. No failed artifact was removed.

# Builder #29 — support critic v1, source WIP / access Blocked

Реализован opt-in critic-only support block и явная function-preserving migration.
Native RSL GREEN4/4 и full169tests/8skips подтверждены. Native physics1/2env,
8env2updates и256env128update pilot пока не подтверждены; run-v2 active после reconciled failures. SSH/SCP access failure блокирует native prerequisites.
Нельзя считать этот patch проверенным на физике или завершением#29.

## Contract and hypothesis

Основание: actor+critic используют одинаковые166proprio inputs; rootheight/support
не входят в них, хотя влияют на reward/fall. При одинаковыхq,dq,g,v,commands/actions
возможны другой rootheight и другая опора. Это state aliasing дляV, НЕ установленная
причина падений. Предыдущая stochastic median3s/50timeouts и frozen2.27vs2.38/0survive
не доказывают невозможность; ещё одна unchanged-hour wave не обоснована.

Actor166/action43/velocity-v1 прежние. Отдельная ObservationManager group `critic`
содержит старые166state затем3features в порядке:
1. root worldZ относительно физической worldZ0 плоскости,метры, h/(1+abs(h)).
2. positive left wheel WORLD Fz/(total110bodymass*9.81+positiveFz), безразмерно.
3. аналогично right wheel.

ИсходныеFz вN, мироваяZ; боковые силы/отрицательнаяFz не считаются опорой.
Нет threshold/done/reward input. Native sensor update_period0/latest1ms poststep;
нет собственной force history/cache. Lab sensor.reset обслуживает выбранные строки.
Direct subtraction/bijection1e-4m mapping; при native startup сравниваются независимо
построенные LearningAudit/support mappings. Probe проверяет physical Plane, worldZ0,
normalZ,env_originsZ0, сопоставляет native force/height/mass с169critic input и
actor-only inference; reset isolation snapshot включает все169critic inputs соседей.
Эти native assertions пока НЕ исполнены. Extra features не заявлены hardware available.

Rewardlegacyv2/entropy0/gamma.99/lam.95/horizon32/controller/physics не изменены.
Green110bodies55DOFs12mimics/freebase/gravity/geometry/mass/COM/inertia/anklegains/
legcaps120/120/60Nm6rad/s/.648Nm/(rad/s)1msservo/ref20/final30Nm20rad/s150W сохранены.
Нет rootforce/dqclip/posewrites внеepisode reset/attachments/fixtures/mimiclocks/
cap/threshold relaxation. Прежние actual56.669rad/s>20 остаютсяFAIL.

## Migration semantics: native RSL tests PASS, real705-parent proof pending

Exact parent705(iter704):
`/home/mmv/isaac_lab_arena/issue29/velocity-learning-v4/run/train-192/checkpoint.pt`,
SHA2564c3e3fea8359a1de9f5d0ce2493c74ab75f8d7944e0b5b1a965fa82e2f36520b.
SHA проверен наmlrig до outage. `--support_critic --migrate_support_critic` явные;
только исходный velocity-v2 -> newversion4/stand/.01 разрешён. Torque head/changed
reward/actor transfer/other stages не допускаются. Subsequent resume strictv4 only;
исходный validate_contract/load_compatible не ослаблен.

Первый critic Linear166->169: old166columns copied + ZERO3columns, oldbias/прочие
weights copied. Oldnormalizer mean/var/std/count copied; newmean0,var/std1 с прежним
count — конечный prior для bounded features. Actor weights/std/normalizer unchanged.
NativeRSL5.5.1PPO Adam chains actor then critic; migration reconstructs exact oldcritic,
proves native parameter name/order/shape and matching moment shapes; expands only
firstcritic exp_avg/exp_avg_sq with ZERO3columns. Oldsteps/adaptiveLR/прочиеmoments
preserved. Все model/optimizer tensors finite-check до live load. No freshcritic/Adam.
Это declared contract migration, НЕ exact oldcontract resume.

Migration assertions: exact actor state0, inference requires policy166 alone, old/newV
on matched actor obs with actual/zero/one extras <=1e-5 floating GEMM tolerance;
construction/proofs restore RNG. Synthetic installedRSL migration tests PASS; real705-parent measured errors пока отсутствуют.
Before-training state saved before first rollout; first-rollout state/RNG/native last
update replay and strict reload mechanisms retained. Prepared external read-only
proof additionally compares migrated fullactor/critic/normalizers/Adam, parentRNG,
first stochastic action and finalstrictreload. Этот proof НЕ выполнен.

## Readiness, source and access evidence

ActualCodex ROOT readiness PASS, `/tmp/green-wheels-build29-cards.json`;
resolved implement/tdd/design/verification/review read, simplest-first fallback.
Применены super-build,super-board,ml-rig-ssh. Nochildren/agentCLI/shellworktree.
Existing T3 checkout был наb4b2e70, fast-forward до requiredunpublished e44eb80;
local T3branch сохранена, PRpush uses explicit HEAD:t3/green-wheels-rl-training.
Issue29AC/allcomments, PRbody/comments/all157threads/all157reviewcomments read;
нет `[builder]` change requests. Oldtree read-only, old reports untouched.

Installed exact sources read before integration: LabObservationManager snapshots/
term insertion order/prepare-time calls/reset, RSL5.5.1MLPModel TensorDict obs_groups/
normalizer/strictPPOload/Adamchain, empirical normalization buffers. PinnedFlamingo
b5a91c03... source separates policy/critic and uses height scans/contact observations;
это architecture reference, никакой robot/reward/runtime/policy reuse.
PinnedArena author-environment skill прочитан; существующий manager task reused,
small configuration extension, no fork/nestedruntime/dependency upgrades.
Runtime /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python;
Arena12dd2bd73077ac3dd842202c74b152596a806014,
Labe3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4 VERSION3/package28/Sim6.2/Torch2.11/RSL5.5.1.

`ssh -G ml-rig`: localhost2222,mmv,configuredIdentityFile,noProxyJump.
InitialBatchMode probe PASS; tmux/process/GPU/disk inspected. Prior85runs allterminal
(statuses0/1/2/124 retained), all262recordedPIDs absent, launch.exit0; parentSHA verified.
GPU282/446MiB,100GBfree. New read-only preflight inventoried173oldweight artifacts,
record `/home/mmv/isaac_lab_arena/issue29/support-critic-v1/preflight.json`.
Нет oldweight writes. Final unchanged-hash recheck заблокирован доступом; initial
inventory не подменяет final immutable proof.

NativeRED executed against immutable v4source: ModuleNotFoundError newmodule,exit1,
receipt `features-red.log`. Local suite169tests/36skips; newoption guard runs locally,
3Torch/RSL feature/migration tests skipped locally. InstalledRSL fullsuite169/8skips PASS
from sourcef2df559, targeted4/4PASS; this does not validate nativephysics.
Meaningful tests cover aliasing reward/fall states, lateral/negativeFz/NaN rejection,
actualRSLmigration function/statistics/moments/RNG, nativeAdamstep, strict resume,
invalidcontract/actorleak/NaN/moment-shape rejection before mutation.
Initial broad-base syntax:86Python/9shell/27JSON + required projectcommands/whitespacePASS;
includes priorunchangedreport scripts; static only.

First archive source42cf87f /tmp/support-source.tar SHA
6773b6650793d5a25a2856ea4b9e6ce4039f30274b6595860c110777cc777364,
SCP to external `support-critic-v1/source.tar` returned `lost connection`.
Archive may be incomplete; NEVER use without exactSHA. Later local patch differs;
that earlierarchive is not finalsource. Prepared testslaunch `/tmp/support-tests.sh`
transfer also returned `lost connection`, nextSSH returned
`Connection timed out during banner exchange`/exit255, no acknowledged tmux launch.
Subsequent read-only reconnection probes same banner timeout. Local sessionml-rig
absent. Never inferred remoteexit from timeout, never duplicated native launch.
Initial outage reconciliation was unavailable: inspect remote state
before retry, even though no successful launch was observed. No new training claim.
No foreignjob/tunnel/services/SDK changes.

## Prospective next step and gates

[experiment-plan.md](experiment-plan.md) fixes one intervention/budget/protocol BEFORE
main. Native totalbudget5400s starts at external preflight.started_epoch, includes
accessgaps/startup/tests/smoke/proofs/eval; >=240s final reserve. No budget reset or
extension presumed. Previous6.5GiB/192updates gives conservative128raw projection
4.334GiB;1.5safety+.5GiB overhead=>7GiB<8GiB, then actualrate admission required.
GPU<20GiB. Losslesscompression AFTER terminal is permitted but raw untouched;
without deletingraw it does not save disk and cannot justify admission.

Resume order after access restoration:
- Inspect existing tmux/PID/log/exit/source archive integrity before any launch.
- Publish current fullgitarchive under a NEW name; proveSHA/sourceidentity, never use
  incomplete42cf87farchive or rewrite earlierfailed artifacts.
- NativeGREEN+negativecases;1/2env30controls feature/plane/reset/actor proofs.
-8env2updates nativeRSLfinite/Adam/V/RNG/last-update replay, excluded from mainparent.
- If all pass and original remainingbudget suffices: frozen64 baseline(parent705
  migration),256env128NEWupdates chunks64/64 or32, mandatorymid/final frozen64.
- Same seed20261116/layout/rawinitialstatehash/500controls/320env-s/frozen ownstats,
  compare physical provenance against oldv2 without relabeling oldcontract.
- Existing compare_frozen gate unchanged (engineering median<.75baseline OR loss8
  survival OR increase8early native; AND16worsepairs>=.25s/signp<=.01). Allterminals,
  overlaps/censoredtails/exposure count; no stochastic-vs-mean comparison.
- Native expired originalbudget => stop, no silent new5400s allowance.

External prepared local command/proof helpers `/tmp/support-driver.py`,
`/tmp/support-proof.py`, `/tmp/support-tests.sh` are unexecuted preparation, not evidence.
Driver calls existing scripts/run_green_wheel_rl.sh, exact pinned Python, remote tmux,
perphase nativePID/launcherPID/log/exit/config/sourcehash and atomic completed-update
checkpoint. Do not launch before new archive/tests and existing-job reconciliation.

## Self review and remaining AC

Standards/Spec self-review against e44eb80 (wholePRbase4293aed); nochildren overrides
skill's parallelreview step. Source-only checks cannot verify installedconfigclass
extension, live native force freshness, reset timing or migration numerics. Those
are mandatory remaining gates. PR remains draft/Blocked; noQA/Done/merge/watch.

Full#29 open: stable balance, physicalspeed/mimiccap compliance,61s10mforward/back/
turn/stop speedRMSE.2/yaw.25/stop<.1for1s,3heldout17029/43029/91029,continuous native
video and independentQAReview. Heldout/#30/#31/factory100env not launched;256train
is not100factoryacceptance. No task/physics/sim-to-real PASS.

Docs:
- https://github.com/leggedrobotics/rsl_rl/blob/v5.5.1/rsl_rl/models/mlp_model.py
- https://github.com/leggedrobotics/rsl_rl/blob/v5.5.1/rsl_rl/algorithms/ppo.py
- https://github.com/leggedrobotics/rsl_rl/blob/v5.5.1/rsl_rl/modules/normalization.py
- https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/skills/developer/author-environment/SKILL.md
- https://github.com/jaykorea/Isaac-RL-Two-wheel-Legged-Bot/blob/b5a91c03e6b2f0c59cacd5b27d8e4aa45411527b/lab/flamingo/tasks/manager_based/locomotion/velocity/flamingo_env/velocity_env_cfg.py


## Access recovery and retained second failure

Read-only SSH recovered: partialinitialarchive2195456bytes, no supporttmux/PID/log/
exit; initial tests did not start. Sameclaim returnedBuilding, original5400s clock
continues. New75eab8bfullgitarchive(source-v2.tar.gz) SHA
948173a7b124334fd5300becdcf2d63a45424d0b18ef593311bc193e0b4fb817 was verified BEFORE extraction.
First installedRSLattempt tests.exit.status1: feature/optionPASS,2migrationtestERRORs
`PPO.__init__() missing ... storage`. Fixed tests only: PPO(actor,critic,None), no
runtimecode/dependency/algorithm change. Failedlog and source snapshot retained.

Newf2df559fullgitarchive source-v3.tar.gz SHA
7511bd718074954008dee5753dc74cdfca82c13751036c15cd99d11f86e296e2 verified before extraction
into NEWsource-v3. tests-v3.exit.status0,4/4PASS. NativeRSL syntheticmigration verifies
function/statistics/std/Adam/RNG preservation + actualbackward/Adam on169inputs.
Fullsuite169tests/8skips PASS(2.083s). Negativeforce-norm and nonzero-newcolumns
mutants each expectedexit1; validation.exit.status0. Retained externalvalidation.json
records terminal PIDs1390009/1390162/1390164 with expected0/1/1; no discarded failure.
These are source/RSL tests, not physics acceptance or real705-parent proofs.

Added source d101633 explicit current selectedresetcritic row recompute and native
physics-scene gravity9.81/worlddown assertions before training. New fullarchive
source-v4.tar.gz SHA52da7ce2f46539c6710f9d34c8bc0464c78f538898e3502a6b4b110fcbdfb67b
transfer returned lostconnection; next nativeprepare/launch SSH failed bannerexchange.
No acknowledged simulator launch. Inspect source-v4 archive/SHA/run/tmux/PID before
retry. Latestcurrent-source assertions have syntax/local-suitePASS; physics pending.
No acceptance/budget reset/oldweight writes. Originaltime budget includes both outages.


## First native probe, real parent migration and launcher failure

Access recovered again: source-v4 complete despite lost SCP acknowledgement. Exact
SHA52da7ce2... verified, extracted into NEWsource-v4. Firstcoordinator launchPID1391682,
coordinator1391689,native1391714; allterminalexit1 and allPID absent verified before
retry. Nativefeatures-1 failed after10.049s: wrong stage accessor import
`ModuleNotFoundError: isaacsim.core.utils` in verify_native. No controls/training update.
Actual critic169 constructed. Real705-parent migration-proof records V errors
[0.,0.,0.],actorstate/leak0; Adam order proof begins actor.distribution.std_param.
This is initial functional preservation evidence, not contact/reset/physics PASS.

Fixed import to pinned project's `isaaclab.sim.utils.get_current_stage`, commitd75ac8e;
new fullarchive source-v5.tar.gz SHA
5cec409af527d1ee36975ee6273a56feeb8b1b5b06108702b2f0f116089046e7 verified before extraction.
Next outerlauncher exited1 BEFORE coordinator/native startup: checksum referenced
missing launch-v2.sh instead of uploaded launch-v5.sh. No run-v2 existed; launcherPID
absent verified. Both failed launch logs/exit artifacts retained. Repaired NEW
launch-v3.sh uses BASH_SOURCE[0] for its own checksum, never overwrites failedlogs;
retry targets NEWrun-v2 with SAMEpreflightstarted_epoch/budget and same parent.

Read installed PhysXContactSensor exact update/reset: PhysX buffers fetched EVERY
physics update to avoid stale lost-contact impulse, Warp computations lazy ondata;
reset kernel clears selected net_forces_w and histories using native env_mask.
RslRlVecEnvWrapper exact TensorDict constructor/reset/get_observations/step read.
No handwritten contacthistory/update/reset or nestedruntime added.


## Native feature prerequisites PASS

run-v2/features-1 and features-2 each exit0,30physicalcontrols from unchanged actor;
actualfloor /World/Ground/GroundPlane/CollisionPlane/worldZ0/downward9.81.
Nativefeatureerror0, actor-only inputerror0, dims166/169, contactmaps[0]/[0] and
[0,1]/[0,1]. Both resetisolationPASS; selectedcritic rows independently recomputed,
neighbor169rows retained byteexact. Source d75ac8e/source-v5 snapshots retained.
Smoke8env2updates then separate baseline/main phases use same parent705; smoke
checkpoint never becomes mainparent. No full balance/motion acceptance inferred.


## Native smoke and initial-state preservation PASS

run-v2/smoke-8 exit0,2updates/512transitions,60actualAdam calls incl20discarded replay.
Savediter706/707effective/Adam14140; checkpoint NOT used by main. Read-only proof
compares algorithm rebuilt from actual705parent with before-training snapshot:
actor/critic/optimizer(fullstats/std/moments) errors0; Python/NumPy/CPU/CUDARNG0;
actor/critic trainable and Adam error beforefirstupdate0; firststochastic action0;
strict native reload0. Last-update nativePPO fixed-rollout replay maxstateerror0,
losses identical. Frozen64baseline is a fresh process from original705 migration.
Fullmodel/actor physical path stays unchanged; no successfulstand/physicalcap claim.


## Prospective baseline and main admission

Frozen64baseline exit0: median2.270s,0/64survive5s,135allterminals,320env-s,
frozenalgorithmerror0. Physical/layout/seed/normalization hashes equal oldv4final;
newv4contract retained, oldv2contract not relabeled. Matches parent's actual frozen
behavior after function-preserving migration. First main64 admitted with4062.039s
remaining, rate16s/update, byte prior36350634.667/update, projected4245673616bytes
<8589934592. Main256 starts from original705parent, not smoke. Latest read-only
status reader hit IndexError on an existing-but-empty updates.jsonl before first
update; no nativejob failure/restart, monitoring query corrected to handleempty.


Intermittent access failed again during main64(read-only reset/status query banner
exchange timeout). Last successful main observation: wall2011.915s,39/64updates,
GPU3045MiB/artifacts889853414bytes; trainingprogress itself had no error. No restart,
no assumption of exit, original coordinator continues its bounded phases. Pending
read-only native selectedreset force-clear values require reconnection; neighbor/
selectedfeature recompute assertions had already passed in1/2env.

Access restored on next read-only query: same main64 at51updates/wall2223.3s,
no error/relaunch. Native selectedreset force-clear evidence read back:
1env critic selected before[.558108926,.406945974,.259056270],
2env before[.558047771,.398231715,.260956407]; both after[.561403513,0,0].
Neighbor maxerror0. Thus native reset actually clears L/Rforce/history here;
not merely a recompute of the same stale nonzero tensor. Main job uninterrupted.


## Main64 completed, midpoint pending

Main64NEW exit0/completed64/saved64,524288transitions;1300actualAdam incl20discarded
replay. Checkpoint eb030684ba0140a4b962ca976767dbbfa5e431240118e624f5ddf802f99f9450,
iter768/769lifetime/Adam15380. Before-training actor/critic/Adam/fullstats errors0;
Python/NumPy/CPU/CUDARNG0; actor/critictrainable/Adambeforefirstupdate0;
firststochasticaction0; strictreload0; nativePPO replaystate0 with identicallosses.
Actualwheelpeaks19.864391/29.170979rad/s: right exceeds20, physicalcapFAIL retained.
Midpointfrozen64 runs before next admission, no improvement claim fromstochastic.

A later read-only midpoint status query had a mismatched-bracket SyntaxError in its
inline Python; corrected query sent after recording it. No simulator/PPO command,
configuration or job restart resulted from this reader failure.


## Midpoint frozen64 and continuation

FrozenNEW64 exit0: median3.660s vs2.270baseline,55pairedbetter>=.25s/8worse;
0/64survive5s,78allterminals/320env-s/frozenalgorithmerror0. Exact protocol/layout/
rawinitialhash/ownfrozenstats matched. Earlynativeincrease6 reported, not excluded.
Unchanged regressiongateFALSE; its worsening-only sign-test p=.9999999999318164.
Measured training-seed mean-policy duration improvement, NOT stablebalance/heldout/
physicalcap acceptance or a proved fall cause. Second64chunk to128NEW admitted
within original5400s/20GiB/8GiB; strictv4resume from eb030684..., freshepisodes,
no architecture/reward/controller/algorithm/target change. Mandatory final64 remains.


## Main128 saved; final frozen pending

Main target128NEW completed/saved=64+64,1048576PPO-used transitions. Secondchunk
exit0,64updates/1300actualAdam incl20discarded replay. Finalcheckpoint
5fed1a5da266c72385b901f19b435257e93039f7c8ce761f50cbb8c0183bb852,
iter832/833lifetime/Adam16660; native strictv4resume/initialstate/RNG/firstaction/
reload/replay proofPASS. Last frozen64 is mandatory and running; no target extension.

Final report formatting check initially found an extra blank line at EOF, exit2;
receipt whitespace-attempt1.log retained. No simulator/source executable changed.
The unpublished113ea62 report commit/archive77cb3885... was not sent to mlrig.
Corrected whitespace and reran full-PR diff/syntax gates before verified archive.

Learned critic diagnostics (synthetic extra0vs1 on fixed observations, no statewrites):
first-extra-column norm .174040079 at64/.181287244 at128; V difference
.286741734/.321983337, actor privileged-input error0 at both. New features are
learned by nativePPO; this model sensitivity is not physical acceptance.

WholePR whitespace check additionally reports inherited trailing whitespace in
issue-29-wheel-velocity-learning-v3/cli-exit-mutation.log:8 (`AssertionError: 0 != 1 : `).
The same failure exists at requiredparent e44eb80 against4293aed. Historical failed
receipt is preserved byte-for-byte. New-wave diff e44eb80->current has no whitespace
errors. FullPR Python/shell/JSON syntax gates pass; wholePR whitespace is not claimedPASS.

## Final current-source validation and terminal reconciliation

Verifiedfullgitarchive10087fa5a2120f551da2d23107ac853108660883 SHA
 e66d66ad9691c333a150edeef00971cecf459983f5cc6648b1c7fc0d490ea32b checked BEFORE
 extraction/tests.516source/testing inputs outside this run's report folder equal
 executednative source-v5,0differences. Native pinned fullsuite169tests/8skips,
0errors/0failures,exit0(2.103s), receipt pinned-final-tests.log. All later commits
change this run's report/receipts only; executable/test source remains identical.
35Python/1shell/16JSON/project syntaxPASS; new-wave whitespacePASS. Inherited
wholePR v3mutation-log whitespace remains disclosed, not silently rewritten.

Finalreconciliation exit0:173oldweight-artifacts SHA-identical,304unique recorded
PIDs(all262prior plus new) absent, no own tmux. All8successfulnativephases/coordinator/
outer/proofs/analysis/finaltests exit0; initial API probe/launcher/test-fixture
failures and expectednegativecontrol exit1 retained. GPUback282/446MiB;
sampledGPUmax3045MiB<20480, totalnewoutputs2819822879bytes<8589934592.
Core3937.021768s; through final sourcechecks/reconciliation4603.329888s<5400.
No rawphysics/weights deleted or rewritten; losslesscompression policy unused.
Remote evidence under /home/mmv/isaac_lab_arena/issue29/support-critic-v1:
analysis.json(fulloutcomes/flags/censor/exposure/source/checkpoint/bytehashes),
final-reconciliation.json,verified-final-source-identity.json,alllogs/exits/PIDs/
commands/configs/source snapshots and18checkpoint/rollout-state artifacts.

Final frozen128:56pairedbetter>=.25s/8worse vsbaseline, regressiongateFALSE;
median5.000s/56survivors,65allterminals(0fall/9native/56timeout),39.66censoredtailseconds.
Across3frozenpoints all278terminals/192firstoutcomes/151.48tailseconds/960env-s retained.
Main2457outcomes=354fall+768native+1335timeouts,0flagoverlaps. No fall/native or
native/timeout bootstrap ambiguity. Full#29/heldout/cap compliance remain open.

Standards/Spec selfreview complete against e44eb80; nochildren/agentCLI. Independent
QA/Review pending; own explanatory COMMENTED notes are not approval. Rootconfig
explicit auto_max_lines0 used. NoQA/Done/merge/watch. Ready/releaseclaim handoff follows
PR publication and author-note readback; no new training permitted by this pilot.

## PR author-note readback

PR publication0abeccc verified at currenthead;171/171changedfiles have native file
summaries,0missing/0fallback. Thiswave16newfile notes+3ownedupdates+1newcriticalinline;
2priorinlines retained(3total). Bodies/head read back after writes. Own COMMENTED
explanations are not independentQA/Review approval. Next report-only handoff commit
preserves all516execution/testing inputs checked in10087fa archive. No native rerun.
