# #29 Builder continuation v6 — WIP-PARTIAL

Один128-update entropy-off experiment завершён; frozen all64:56falls,7native
failures,1survive5s. Надёжной стойки/motion/heldout/video acceptance нет.
Checkpoint сохранён, все32runs terminal/PIDs absent; Ready/unclaimed handoff.

Продолжение PR33 от d1e0669d31e0892acd910c3faf59ec613c116ab7.
Accepted #28/main4293aed неизменён. Prepared T3 checkout fast-forwarded к PR head;
новые ветки/worktrees/children/agent CLI не создавались. Старое дерево read-only.
Actual Codex readiness PASS, resolved skills прочитаны, simplest-solution-first
fallback применён. Root board config auto/cap0. Issue/all comments, PR threads,
59 author notes, reports v1–v5/recipe и installed upstream author-environment прочитаны.
#29 Ready/unclaimed до claim, #28 Done; карточка Building на время bounded работы.

## Гипотеза и объявленный диагностический бюджет

V5: frozen median1.395→2.525→2.270s, все64fail, entropy12.24→13.98→15.70.
Новый час неизменённого PPO не обоснован. Сначала сравнить326/454 на одинаковых
recorded observations, отделить weights/normalizer/std, разобрать saved returns,
critic error и ось падения. Затем один8env matched diagnostic, обе policies ×
mean/stochastic,0updates,500controls/arm, training seed20261116, wall600s total.
Все32 первых исхода и все дополнительные autoreset episodes сохраняются.
Raw backend q/dq/root/obs снимаются до первого control; frozen algorithm state
сравнивается целиком. Никакой настройки по heldout17029/43029/91029.
Диагностический offline wall180s; ресурсы GPU0<20GiB/новые outputs<8GiB.
План опубликован issuecomment-6905783351/PRcomment-6905783581 до запуска.

Перед claim/launch повторно прочитаны25 старых exit artifacts и проверены все
записанные timeout/native PIDs: terminal/absent. Wheel tmux отсутствовали,
GPU0=282MiB,disk114GiB. SSH-G localhost2222/noProxyJump, BatchMode; task-local
ControlPath `/tmp/green29-v6-ssh`. Tunnel и unrelated sessions не менялись.

## Offline matched observations:0updates

External `issue29/v6-offline.py`, `v6-offline.json/log/exit/pid`; dedicated remote
tmux `green-wheel29-offline-v6`, wall180s, exit0. Torch2.11/RSL5.5.1 exact installed
MLP/Gaussian/normalization/PPO definitions прочитаны. Две observation banks:
first-rollout.pt v17 (policy198) и v18 (policy326), по2048 одинаковых observations
для каждой пары weights; не выдавать их за rollout checkpoint454.

| bank | mean change RMS326→454 | norm-only shift RMS326 /454 | expected raw action outside±1,326 /454 |
|---|---:|---:|---:|
|v17|.149195|.035783 /.046323|1.8288% /2.6671%|
|v18|.153770|.035410 /.044194|1.8971% /2.6143%|

Средний learned std .335374→.349472; wheels std(.323674,.316331)→
(.309907,.312431). Рост entropy не означает рост std каждого wheel channel.
Normalizer contribution существует, но меньше полного mean change; load defect
не доказан. Все варианты здесь только read-only numerical counterfactuals.

В saved v18 rollout value mean3.08451, GAE return mean3.16290, advantage normalized
mean≈0/RMS.999756; value−GAE RMSE.661070, bias−.078392. На terminal transitions
value−terminal reward mean3.81583 (range3.47071..4.27073). Это local target error,
не unbiased Monte Carlo estimate будущего return. V17 analogous RMSE.770390,
terminal error3.20656. Никакие исторические final-rollout advantages не выдуманы.

На исходных recorded policies std gradient RMS entropy/PPO-surrogate=.1700/.1482;
entropy увеличивает std во всех channels, но не доминирует весь surrogate.
Для v18 доля channels с градиентом увеличения std46.51%→48.84% при добавлении
entropy. Ratio maxerrors5.7e−6/9.5e−6 подтверждают near-on-policy decomposition.
Гипотеза «одна entropy объясняет регрессию» этим не доказана.

Все64first-episode terminal trajectories изучены без selection. Pitch dominates
roll лишь18.75% у326 и7.8125% у454. Median gravity_y=.50365/.46741;
median axle_z=−.55887/−.60270, median root height=.97372/.97629m.
В454 max-channel action reaches±1 в69.84% активных controls против.803% у326;
это доля controls с хотя бы одним clipped channel, не fraction всех actions.
На terminal454 left ankle pitch clipped81.25%, right wheel59.38%, left hip pitch
26.56%; mean left hip torque106.51Nm/max120 (native cap), ankle max60Nm.
Средний terminal positive roll сопровождается наклонёнными осями и падением
height; causal control-authority mechanism требует нового matched native read.

## Native matched diagnostic

`compare8-v19`: dedicated remote tmux `green-wheel29-compare-v6`, wall600s,
timeout1191471/native1191472. Immutable source/config/runtime snapshots, command,
source.sha256, PID, log, start/end/exit идут через штатный launcher.
Расширение `--mode compare` использует тот же166obs/43actions/contractv2,
wrapper clipping и physical path; optimizer не вызывается. Read-only COM uses
native link transforms/body-local inertial COM/mass. Targets−q и torque —
native drive telemetry, не independent solver impulse measurement.
Reward-manager weighted rates умножаются на10ms; суммы сверяются с wrapper reward.
Fixed horizon нужен для сопоставимой экспозиции; first episode каждого env
фиксируется один раз, последующие failures не исключаются из audit.

Приёмка остаётся прежней: stand5s diagnostic не заменяет frozen61s motion,
три heldout seeds,10m/RMSE/stop и видео/independent QA+Review. #30/#31/factory
и100env не запускались. Все предыдущие неудачи/reports/checkpoints сохранены.

Все4arms завершены:2000controls/20000substeps,exit0,reset isolation true;
all raw initial q/dq/root/obs maxerror0, full frozen algorithm maxerror0.
Все32first episodes FAIL. Total fixed-horizon outcomes ниже включают autoresets.

|arm|first ages env0..7,s|full episodes|falls|native failures|timeouts|
|---|---|---:|---:|---:|---:|
|compare-0 mean|2.43, 2.34, 2.55, 2.38, 2.78, 2.56, 2.06, 2.65|10|10|0|0|
|compare-1 stochastic|1.75, 2.12, 0.46, 0.53, 1.76, 1.65, 1.57, 1.63|32|7|25|0|
|compare-2 mean|2.68, 2.97, 2.33, 2.73, 3.04, 2.14, 3.05, 2.16|16|13|3|0|
|compare-3 stochastic|1.78, 0.76, 2.21, 2.57, 1.52, 2.89, 1.47, 1.83|23|2|21|0|

Matched mean/stochastic medians:326=2.49/1.64s,454=2.705/1.805s.
На8env mean454 лучше326; историческая64env регрессия не переписана и не
подменена этим layout. Stochastic native first failures5/8 и7/8; mean0/8.
Полные81episodes:32falls,49native failures,0timeouts.
Reward sum maxerror=1.3682924304703192e-07; это runtime readback, не reward-only PASS.

Raw clipped action fractions326mean/stoch=.0636%/2.0255%,454mean/stoch=1.8428%/3.2493%.
Wheel fractions0/1.7873%/.3318%/2.4285%.
Mean first-episode smoothness cost≈−5e−6(control mean) против−.00236/−.00256
у sampled arms. Yaw tracking падает≈.00755→.00382 и.00750→.00421/control.
У326mean COM_y relative mean axle q10/50/90=−.0925/−.0140/.2337m,
у454mean=−.0164/.0369/.3362m; stochastic changes trajectory/failure axis.
COM projection is native inertial average, not a static support feasibility certificate
for moving wheels. Foot/axle tilt and finite target/torque authority remain relevant.

External compare hashes:

|artifact|SHA256|
|---|---|
|compare8-v19/comparison.json|f98aada043b2791f75152943335aed90555fe392f7df6011c9e5211b695babfb|
|compare8-v19/physics-summary.json|5e2df81a30674b3852f10bdabf1456ddb7f223cc2e2dc3109e69a2c714dca7ad|
|compare8-v19/policy-diagnostic.jsonl|e2086617d6541704a8a40258d77a38c9b418e3338baf9bd79113e6b39a15e66a|
|compare8-v19/source.sha256|389429a0c1c5710233986ca1ca9ca25ab9da836a3405fa11f3c17ad0341b3fee|
|compare8-v19/SOURCE_REVISIONS|ed0bff14135142c79d4aa710818b0f9cd3e96e99de67bfddec4f85014694b97e|
|compare8-v19/config.json|8cb5c5bac5f4fc5892f2f337562a7fc255f13a3166a284953182e7760c9fe9bf|

## Единственное learning intervention

План опубликован до launch: issuecomment-6905969288/PRcomment-6905969478.
[experiment-plan.md](experiment-plan.md) задаёт128updates/64env/wall2400s.
Сравнение noise/mean и entropy gradient поддерживает один тест entropy.005→0;
это не доказательство, что entropy — единственная причина плохого mean controller.
Никакой одновременной смены reward/gamma/lambda/action scales/gains/model/threshold.
Historical v18 — baseline arm от326; новая arm также от326, checkpoint454 retained.

`--entropy_coef` default.005, opt-in0 разрешён только при checkpointed safe-terminal
training. Полная algorithm config + parent SHA + changed fields записываются в
resume-protocol.json/каждыйcheckpoint infos. Старые checkpoint configs читаются из
их исходного config.json. Undeclared changes fail closed; native Adam moments/
step/adaptive LR восстанавливаются. Contractv2 сохраняется, но objective изменён:
не называть этот опыт exact continuation прежнего алгоритма. Std остаётся learned.

Native final-source `debug1-v20` exit0,120controls, root-write guard/nonfinite motor
rejection/reset isolation true. `reset2-v21` exit0,244controls,0updates, оба первых
эпизода fail/fall2.40/2.44s, selected reset true. Оба wall180s, recorded PIDs absent
перед training; launcher exit0. Это регрессии pipeline, не balance acceptance.
Все32executable/config SHA совпадают у debug1/reset2/training snapshot.
Native64 readback v17→v22 mass/inertia/body-local COM/position limits/effort limits/
velocity limits exact (maxerrors0). Dynamic body poses не сравниваются как model
constant. Original geometry/freebase/110bodies/55DOFs/12physical mimics сохранены.

`entropy0-64-v22` launched once, dedicated remote tmux green-wheel29-entropy0-v6,
launcher1195474,timeout1195498/native1195499, wall2400s. Parent checkpoint326
SHA286f9bc09f0dfdbf30c502269ad2efad361b0fc8252eb55ddb65329fb2b37b5f.
GPU0≈2805MiB initially; no overlapping own native run/tunnel changes.
Runtime remains Arena12dd2bd73077ac3dd842202c74b152596a806014,
Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4,rootVERSION3/package28/Sim6.2,
torch2.11.0+cu130/RSL5.5.1. SOURCE_REVISIONS/runtime verification retained per run.

Source131tests/8skips pinned,131tests/23skips local PASS. Behavioral negative
fixed-horizon variant exits after3 instead of4controls and test fails; restored
variant preserves every first outcome and all4controls. Algorithm-change test
RED missing function, GREEN explicit entropy intervention/unchanged continuation/
missing provenance and silent gamma drift rejection. Logs in this report directory.
Full PR Python/shell/JSON syntax/project commands/whitespace pass. No test merely
asserts an entropy constant; tests protect resumed-training provenance and outcome
accounting. Native completion/results and final self-review follow below.

Первый реальный rollout v22 **точно** совпал с historical v18 до первого update:
все storage fields (obs/actions/rewards/dones/values/GAE returns/advantages/
logprob/distribution params), Python/NumPy/Torch/CUDA RNG, actor/critic/normalizer/
Adam — maxerror0. Parent326→first-rollout algorithm maxerror0. Frozen64 baseline
prefix419controls также exact q/dq/root/gravity/actions/forces/motor buffers.
External `v6-resume-and-matched-first-rollout.json`. Это valid matched starting
arm при изменённом objective, не утверждение об одинаковых дальнейших rollouts
или mid-contact PhysX restoration. Нет fresh optimizer/скрытого изменения action path.

Точные команды, cwd external `issue29/v6-source`, Python pinned Arena venv:

```bash
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/compare8-v19 \
 GREEN_WHEEL_WALL_SECONDS=600 bash scripts/run_green_wheel_rl.sh \
 --mode compare --num_envs 8 --stage stand --safe_terminal --trace_stride 32 \
 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/stand64-v17/checkpoint.pt \
 --comparison_checkpoint /home/mmv/isaac_lab_arena/issue29/runs/stand64-v18/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/entropy0-64-v22 \
 GREEN_WHEEL_WALL_SECONDS=2400 bash scripts/run_green_wheel_rl.sh \
 --mode train --num_envs 64 --iterations 128 --stage stand --safe_terminal \
 --trace_stride 32 --entropy_coef 0 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/stand64-v17/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

Compare ran earlier v6 source before entropy/provenance additions; its immutable
snapshot is authoritative. Policy-diagnostic implementation/physical source are
identical. Debug1/reset2/v22 include final entropy/provenance source32/32matches.
Never replay into these existing directories or infer exit from SSH timeout.
Native1 uses same launcher/seed/device flags, --mode debug --num_envs1,wall180;
native2 uses --mode characterize --num_envs2 --checkpoint326,wall180.

## Итог128updates: небольшой прогресс, надёжной стойки нет

V22 exit0,02:54:53–03:24:56Z,1803s=30m03s, within2400s. Новых128updates,
262144transitions,2580actual Adam calls (2560learning+20replay); replay maxerror0.
Checkpoint lineage326+128=454, saved Adam step9080. Historical baseline454
сохранён отдельно; это две альтернативные arms, не общий checkpoint582.
No fresh policy/optimizer, no further training after this bounded arm.

|training window|episodes|median s|q90 s|native failures /32768transitions|falls|timeouts|
|---|---:|---:|---:|---:|---:|---:|
|first16|208|1.390|2.546|158|50|0|
|last16|199|1.750|2.774|120|79|0|

All1758training episodes:446falls+1312native failures,0timeouts,median1.57/q902.76s.
Historical v18 training1925episodes/401falls/1524native failures/0timeouts;
less native failures here does not mean all failures improved or stable stand.
All1331native-failure transitions across baseline/train/post retained true-done,
no timeout bootstrap/reset age0. Every control finite obs/reward checked.

Frozen all64 first episodes: median2.525→2.570s (+1.78% vs parent326),
q903.501→3.677s (+5.03%). Against entropy.005 baseline454 median2.270→2.570
(+13.22%),q902.974→3.677 (+23.64%). **56falls+7native failures+1survive5s**.
Native first failures increase versus parent1 and baseline5; no omitted early
failures.1/64survival is not reliable stand and does not authorize motion/heldout.
No extra training/grid/seed was launched.

Saved std mean.335374(parent)→.328301(intervention), versus.349472(baseline454).
Matched observation bank expected clipping1.8971%→2.2589%, vs2.6143%baseline;
std lower than parent in34 of43channels. Mean can still move
closer to bounds despite lower std. Actual sampled clipping1.5841%..4.7863%.
Entropy13.98548→13.03306, actor clipped norm.9999992..1,critic.398927..1,
KL0...0351476. Adaptive LR1e−5..7.59375e−5 is native response to KL, no manual
second config change. All observed/saved tensors finite.

Native5015controls/50150substeps disjoint, motor error0, mimic peak.00232527rad,
peak motoring power150.000015W within unchanged150.001W float tolerance.
Readback compliance/finite pipeline does not erase measured speed failures.
Run artifacts397.08MiB; observed GPU0 peak2843MiB, below stated resources.
All26TensorBoard scalar tags exported externally to curves.json/png with hashes.

Causal limit: entropy bonus contributes to exploration and has measurable physical
cost in matched arms. Turning it off reduced std and improved some age quantiles,
but did not eliminate mean-policy failure/early native excursions. It is not a
complete explanation/fix of roll/posture/control-credit problems. No load/reset/
ordering defect or physical impossibility was demonstrated. Future work must use
this retained learned state/provenance and a new measured bounded hypothesis;
no unchanged-hour repeat or fresh-noise discard follows this report.

## Every frozen first outcome

S=5s survival,F=fall,N=native failure. Same training seed20261116/64env layout;
heldout seeds untouched. Parent and historical baseline are retained, all rows shown.

|env|parent326 s/type|baseline454 entropy.005 s/type|intervention454 entropy0 s/type|
|---|---|---|---|
|0|2.44/F|0.02/N|3.01/F|
|1|2.36/F|2.98/F|3.68/F|
|2|2.58/F|2.18/F|2.46/F|
|3|2.38/F|2.74/F|3.72/F|
|4|3.54/F|3.05/F|3.04/F|
|5|2.52/F|2.13/F|2.46/F|
|6|4.19/F|2.73/F|3.51/F|
|7|2.64/F|2.15/F|2.51/F|
|8|2.90/F|2.29/F|2.72/F|
|9|3.09/F|2.16/F|0.03/N|
|10|2.14/F|3.02/F|3.01/F|
|11|2.95/F|2.38/F|2.59/F|
|12|2.54/F|2.21/F|2.49/F|
|13|2.49/F|2.57/F|2.96/F|
|14|3.26/F|3.00/F|3.53/F|
|15|2.62/F|2.27/F|0.02/N|
|16|2.16/F|2.07/F|2.68/F|
|17|1.76/F|0.02/N|2.73/F|
|18|2.93/F|2.26/F|2.73/F|
|19|2.22/F|2.05/F|2.46/F|
|20|2.55/F|2.13/F|2.44/F|
|21|2.52/F|2.22/F|2.47/F|
|22|3.17/F|2.82/F|3.35/F|
|23|2.25/F|2.07/F|2.54/F|
|24|2.34/F|2.32/F|2.52/F|
|25|2.56/F|2.95/F|3.93/F|
|26|2.48/F|0.03/N|2.50/F|
|27|2.39/F|2.82/F|3.25/F|
|28|2.53/F|2.20/F|2.46/F|
|29|2.36/F|2.19/F|0.03/N|
|30|2.22/F|2.05/F|2.51/F|
|31|2.97/F|2.31/F|2.53/F|
|32|2.56/F|2.90/F|3.92/F|
|33|2.07/F|3.19/F|2.76/F|
|34|2.87/F|0.03/N|3.09/F|
|35|2.40/F|2.74/F|3.70/F|
|36|2.44/F|2.13/F|2.50/F|
|37|0.03/N|2.58/F|0.03/N|
|38|2.36/F|2.10/F|2.55/F|
|39|2.11/F|2.10/F|2.74/F|
|40|2.29/F|2.04/F|2.48/F|
|41|2.02/F|3.45/F|2.65/F|
|42|2.84/F|2.50/F|2.56/F|
|43|2.66/F|2.41/F|2.58/F|
|44|3.41/F|2.56/F|2.78/F|
|45|2.49/F|2.10/F|2.44/F|
|46|2.04/F|2.09/F|2.87/F|
|47|3.81/F|2.48/F|2.53/F|
|48|2.76/F|3.63/F|2.64/F|
|49|3.99/F|0.03/N|5.00/S|
|50|2.00/F|2.17/F|2.77/F|
|51|2.41/F|2.62/F|2.39/F|
|52|2.73/F|2.34/F|2.51/F|
|53|2.55/F|2.26/F|2.50/F|
|54|3.20/F|2.96/F|0.03/N|
|55|2.61/F|2.24/F|2.50/F|
|56|3.99/F|2.82/F|3.11/F|
|57|3.55/F|2.27/F|3.67/F|
|58|2.42/F|2.11/F|2.53/F|
|59|2.30/F|2.28/F|0.02/N|
|60|2.34/F|2.05/F|2.47/F|
|61|2.01/F|2.31/F|0.03/N|
|62|3.19/F|2.25/F|3.77/F|
|63|3.59/F|2.68/F|3.64/F|

## V22 external artifact hashes

Root `/home/mmv/isaac_lab_arena/issue29/runs/entropy0-64-v22/`.

|artifact|SHA256|
|---|---|
|checkpoint.pt|8b457c68e997f7d73780c5f952cb205cff074896977a56f444cf909866770cd2|
|source.sha256|0e11d094c74cb32a9d2204f3d32be324d6931bd8988b1b206ff5daaee61c4479|
|updates.jsonl|9a7614140c278f711c05892537a1fa108443e278d36ea9b83148494b4f4359f2|
|transitions.jsonl|3b5005dc9da0d872bc055eb955879ed078ed6d2f9f5121f08bc78cff8ba6f1a3|
|physics.jsonl|7e2441d426ab2d528e913177c8584acbed62bd0c437e78eabb189337a9602b82|
|config.json|46f88752b1ceb7ec2f4f865f4f759dba0e91abf737cc2cd871d573e1c28c3a40|
|result.json|81a730368e5ebfb158059de2dbb5768e62db0542a8bf0c1abddd1e5538337851|
|first-rollout.pt|29a25de6f6e7ccd715d4c9b4fc9ac8cc18c298df475d03aa8561da12fef5ec82|
|SOURCE_REVISIONS|ed0bff14135142c79d4aa710818b0f9cd3e96e99de67bfddec4f85014694b97e|
|curves.json|1fe7503263c7547035b0eed2882e72bca6ade7a1a12b9dc99214c5817b00118a|
|curves.png|fa7852c774060b902737944c9a4df59ec01639cc81530c0191384fc3455d9fb3|

## Исправление воспроизведённого timeout audit defect

Итоговая сверка обнаружила telemetry defect: audit оценивал timeout через
`age>=max_episode_length-1`, а exact installed Lab3 `mdp.time_out` использует
`age>=max_episode_length`. V22 env49 был записан в4.99s как timeout без trueDone,
затем в5.00s как настоящий timeout. First-episode outcomes выше корректны;
старый full after-pilot audit87rows/2timeouts содержит один phantom event.
Actual transitions подтверждают86completed episodes:71falls/14native failures/
1timeout. All true failures retained; nonterminal old audit row сохранён отдельно,
raw files/старый result/report не переписываются.

Historical v17 тоже содержит2nonterminal timeout rows: env59/control3907 и
env35/control4261. Старые4training audit timeouts — **2actual timeout transitions**,
не4. Actual v17 training2253episodes=575falls+1676native+2timeouts. V18 имеет0,
так что потеря редких тренировочных survival episodes остаётся реальной; масштаб
исправлен. Это не пересмотр frozen64 результатов или замена неудач успехом.
External `v6-timeout-reconciliation.json` хранит original/actual tables и оба
phantom records; все trueDone сверены с transitions.jsonl (all terminals retained).

Fix: `LearningAudit.record_outcomes` читает `termination_manager.get_term('timeout')`,
уже вычисленный текущим native manager перед fall/sample. Termination/reward/
physics/action/policy/Adam и contractv2 не меняются. Behavioral RED при age499 и
native timeout=false воспроизводит преждевременный event; GREEN ждёт настоящий
timeout в500 и записывает ровно один5s outcome, не трогая соседа.
Pinned source132tests/8skips PASS, local132tests/24skips PASS.

Новый zero-update final-source budget опубликован issuecomment-6906490645/
PRcomment-6906490854: native1debug/2frozen,max180s each, затем один64env gate
max360s от того же v22checkpoint, same seed/layout, all outcomes and500control
prefix equality. Dedicated tmux `green-wheel29-audit-final-v6`. Дополнительного
PPO/reward/entropy/grid intervention нет. Training snapshot v22 остаётся immutable
до audit correction; final code отличается только event accounting. Final source
identity и native regression результаты следуют после подтверждения exit artifacts.

## Final-source regression и terminal reconciliation

Debug1-v23/reset2-v24/gate64-v25 exit0, reset isolation true; все32executable/
config SHA совпадают с final source. Все их audit episode rows соответствуют
настоящим retained done transitions. Frozen64 gate имеет ровно86episodes:
71falls/14native failures/1timeout, исправляя прежние87rows/2timeout rows.
Все500controls q/dq/root/gravity/actions/contact forces/motor buffers exact vs
v22after-pilot (maxerrors0), все64first outcomes JSON exact. Это показывает,
что telemetry correction не изменила данную физическую trajectory/policy.
Extra training не запускался; new checkpoint/algorithm state не переписывались.

|final-source run|controls|completed episodes|falls|native failures|timeouts|
|---|---:|---:|---:|---:|---:|
|debug1-v23|120|3|1|2|0|
|reset2-v24|355|2|2|0|0|
|gate64-v25|500|86|71|14|1|

Все32historical/new native runs имеют original terminal exit artifacts;
все записанные timeout/native PIDs и8launcher/offline PIDs absent, wheel tmux
нет. GPU0=282MiB,GPU1=460MiB; unrelated workloads/tunnel unchanged.
Все7new run artifacts суммарно750.55MiB, ниже8GiB.

Additional external verification SHA256:

|artifact (issue29/)|SHA256|
|---|---|
|v6-resume-and-matched-first-rollout.json|2c9616adabf0646215eaef4b1761a39ad5334136318e36f14add7ad3817acebe|
|v6-final-native-check.json|bb0c1db0620d6bac0edbe3741220aab4233a53c1d5b0dd5cc6aacbe11765f118|
|v6-timeout-reconciliation.json|f8d544902beda76df0a6caf37cec5f551a84074a6020568bfb6a04f362701d4a|
|v6-intervention-comparison.json|a000944bfb4de692bb918bf06153de57b2ef68697d1f39508fae963e2c8e87d1|
|runs/entropy0-64-v22/resume-protocol.json|a1af49476c183d4ffe0f35e6430bed5c0890ae1210c9fd523d8e3c6bc92255c6|

## Two-axis self-review и AC handoff

Fixed point4293aed4318df3ab82e0c82e5dd1e05d507607ac; AGENTS/CLAUDE/writing-standard,
issue29 and user continuation define the contract. User forbids children, поэтому
обе оси прочитаны inline; это не независимые QA/Review и не approval.

Standards: reviewed full PR diff plus this continuation; no dependency, robot/
factory/eval-threshold change, no rollout root/joint state writes, root-force,
velocity clipping, fixture/attachment/mimic lock or cap increase. Installed exact
MLP/Gaussian/PPO/normalizer/reward-manager/termination APIs read before their final
integration. Timeout defect reproduced RED→GREEN and verified native with exact
trajectory equality. Explicit algorithm provenance fails closed on silent drift;
Adam/replay counts not hidden. Native training snapshot predates the audit-only
correction; final1/2/64 source regression/source identity proves this distinction.
Source132tests/8skips pinned,132tests/24skips local, all changed Python/shell/JSON,
required project checks and diff whitespace PASS. No remaining Standards finding.

Spec: requested matched analysis and exactly one learning intervention performed,
all failed attempts and326/454/new454 learned states retained. Final first-episode
1/64survival is insufficient for reliable stand; training timeouts0. No additional
unchanged PPO/grid, heldout or motion curriculum launched. Solver cause/old mimic
explosion and remaining roll/posture/credit/control-authority gap remain unproved;
this bounded experiment does not establish impossibility or sim-to-real readiness.

|AC|actual evidence / remaining gap|
|---|---|
|1 contracts/native limits|PARTIAL:166obs/43actions/contractv2, reset/finite/trueDone/timeout audit verified; stable limit-compliant policy missing|
|2 real RL/provenance/budget/resume|EVIDENCED:128new updates/262144transitions,2580actual Adam incl20replay, exact first real rollout/Adam/RNG vs baseline, new checkpoint/curves hashes; independent QA pending|
|3 frozen3heldout motion10m/RMSE/stop|NOT RUN:17029/43029/91029 untouched,61s protocol unchanged|
|4 physical balance/slip/saturation/no cheats|PARTIAL: native telemetry/guards/physical readbacks/isolation;56falls+7native failures+1survival, no robust stand|
|5 full sequence video/tests/QA/Review|PARTIAL: source/native regressions pass; continuous motion video,heldout and independent QA/Review missing|

PR remains draft; Ready/unclaimed WIP handoff, no QA/Done/merge/watch.
#30/#31/100env/factory are untouched and incomplete. GitHub check rollup empty;
owned COMMENTED author notes do not grant independent review approval.
root-cause-hash: 3e073ac668d0
