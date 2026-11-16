# Builder #29 — support critic v1, source WIP / access Blocked

Реализован opt-in critic-only support block и явная function-preserving migration.
Native GREEN,1/2env,8env2updates и256env128update pilot НЕ подтверждены и не запущены
как принятый main experiment. SSH/SCP access failure блокирует native prerequisites.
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

## Migration semantics, not yet native validated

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
construction/proofs restore RNG. Native measured errors пока отсутствуют — неPASS.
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
3Torch/RSL feature/migration tests skipped. No nativeGREEN claim.
Meaningful tests cover aliasing reward/fall states, lateral/negativeFz/NaN rejection,
actualRSLmigration function/statistics/moments/RNG, nativeAdamstep, strict resume,
invalidcontract/actorleak/NaN/moment-shape rejection before mutation.
WholePR syntax:86Python/9shell/27JSON + required projectcommands/whitespacePASS;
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
Runtime test/PID/tmux/exit reconciliation remains unavailable: inspect remote state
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
