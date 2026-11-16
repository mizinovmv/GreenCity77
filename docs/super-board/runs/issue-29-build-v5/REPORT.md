# #29 Builder continuation v5 — WIP-PARTIAL

256new PPO updates/524288transitions выполнены с198-update checkpoint;
final454effective checkpoint сохранён. All64final attempts fail; frozen median
1.395→2.525→2.270s показывает прогресс wave и регрессию второго chunk.
Все25runs terminal/PIDs absent. Stable stand/motion/heldout/video/QA/Review
не выполнены, PRdraft/Ready-unclaimed; полного PASS нет.

Продолжение PR33 head8f1c425ab4613d70188bf48a10021a9b3b5ffe92,
accepted #28 base4293aed. T3-prepared checkout переключён на точный detached head;
старое дерево read-only, push только в существующую t3/green-wheels-rl-training.
Дочерние агенты/agent CLI/worktrees не создавались. Actual host=codex/readiness
PASS, resolved implement/tdd/codebase-design/verification/code-review прочитаны;
применён только declared simplest-solution-first fallback. Review inline по двум
осям из-за запрета children, не независимый QA/Review.

Issue/all comments/PR threads и53author notes прочитаны. #29 Ready/unclaimed до
claim, #28 CLOSED. Mechanical preflight hold на закрытом#28 семантически неверен:
модель/стенд уже приняты, обучение#29 не выполнено. Root config auto/cap0 сохранён.
Все22old runs имеют terminal exits, все записанные native/timeout PIDs отсутствуют,
wheel tmux отсутствовали; чужие sessions/telemetry/tunnel не изменялись.
GPU0 282MiB used,115GiB disk free. [План](experiment-plan.md) объявлен до запусков.

## Три ранних отказа предыдущего пилота

Прочитаны полный physics/failure-substeps, mappings/native-model/config и сохранённый
model/Adam/normalizer checkpoint stand32-v15. Внешний детальный разбор:
`/home/mmv/isaac_lab_arena/issue29/v5-early-inspection.json`.
Checkpoint197 zero-based=198effective updates, SHA256
f9e404b44c906af325f7fd0d71320084be1edea06c254d3f2d38650175d2a7d5.
Все tensor values конечны. Normalizer count136320, mean range−.98523..+.39589,
std0...75727; installed EmpiricalNormalization делит на std+eps.01, поэтому
нулевая дисперсия постоянного observation не означает деление на0.
Installed MLP inference использует deterministic mean, без обновления normalizer;
PPO обновляет normalizer после optimizer epochs. Глобальные XY не входят в obs.

Reset code использует default q/dq и seeded ±.01rad root angles; state writes
разрешены только при episode reset. Оба frozen phases reseed перед reset.
Сохранённая trace начинается ПОСЛЕ первого control: exact initial raw pose для
этих трёх эпизодов не сохранена, её равенство нельзя подменять близкими post-step
координатами. Нет доказанного observation/order/offset/reset bug.

| env | baseline first wheel action | final first wheel action | baseline/final ankle-roll actions L,R | raw failure |
|---|---|---|---|---|
|12|+.03767,+.04056|+.24752,−.21604|.13974,.20330 / .46690,.48064|L ankle roll−21.139, pitch−18.949, wheel−31.834rad/s; knee/thumb excursions|
|15|+.03723,+.04078|+.24729,−.21591|.13783,.20384 / .46646,.48048|L ankle roll+11.477rad/s|
|31|+.03605,+.04198|+.24657,−.21524|.13444,.20387 / .46555,.47984|L ankle roll−6.06165rad/s|

Все первые действия конечны/не clipped (max abs≈.48); commands отличаются из-за
обученных весов/normalizer, action scale и native ordering прежние. Stock caps6,
wheel20rad/s, mimic_failure=false, age_before2controls, done в.03s. Baseline имеет
первую wheel support force на третьем control≈645..762N; final env15 имеет на
втором control left force z≈16313.6N. Это совпадение с ранним контактом, не точное
измерение solver impulse/order. Native body/sensor positions для всех трёх точно
совпадают, direct residual0m; left centres z=.18245/.18269/.18304m при radius.18m.
Контактный offset/velocity сохранены; модель/caps/inertia/материал не менялись.

Практический вывод: mean-command startup изменился, плохое начальное управление
и чувствительность контакта остаются правдоподобными; solver/reset дефект не
доказан. Утверждать причину старого mimic3057rad нельзя. Positive learning signal
предыдущего bounded pilot позволяет продолжить данные с198updates, без
неограниченной solver-forensics, повышения caps или сброса policy на шум.

## Frozen64 gate и доступ

`gate64-v16`:0updates, seed20261116, max900s, native start01:25:55Z,
timeout1167776/native1167777, remote tmux green-wheel29-gate64-v16.
Exit0,234controls/2340disjoint substeps, selected reset isolation true,
mimic peak.000456054rad, motor dispatch error0, peak motoring power149.392W.
Direct mappings both0m/bijections64. Все31executable/config SHA равны final v4.
Все64первых эпизода FAIL:61falls,3native failures (env28=.02s,47/61=.03s),
q10/50/90=1.303/1.395/1.900s;0survive5s. Старые env12/15/31 теперь падают
в1.35/1.30/1.33s.64layout меняет world positions, это не same-layout A/B и не
доказательство исправления старых отказов. Никакой попытки не исключено.

SSH intermittent timeout после tmux-create сохранён на issue+PR с полным Block
шаблоном, карточка Blocked; повторного запуска не было. Доступ вернулся,
существующие PID/exit прочитаны, gate завершён, card Building. Reverse tunnel и
чужие jobs не менялись; timeout не выдавался за exit.

## Обучение и дальнейшая приёмка

Первый chunk `stand64-v17`:64env×128updates/262144transitions,
checkpoint198, seed20261116, contractv2, wall2400s. Native gate failures не
превращаются в запрет обучения. Общий training budget3600s, второй chunk
только после midpoint metrics/resource review. Terminal результаты приведены ниже. Frozen heldout17029/43029/91029 не запускались;
#30/#31/factory untouched,100env acceptance отсутствует.

API прочитаны из pinned runtime: Arena author-environment, RSL5.5.1 PPO/MLP/
EmpiricalNormalization, сохранение model/Adam/RNG. Нет новых dependency/SDK или
изменения training/physical contract. Official provenance links сохранены в
[recipe](../../../control/green-wheel-learning.md) и отчётахv1–v4.

Local existing suite129tests/21skips PASS, весь PR Python/shell/JSON syntax,
project verify commands и whitespace PASS. Первый remote test bundle был неполным
(не все scripts/docs):116tests/11failures/3errors/8skips, exit1 сохранён внешне
в issue29/v5-pinned-tests.log. Это ошибка упаковки проверки, не native physics;
для полного прогона передан git archive точного head. Новые behavioral tests ради
iteration budget не добавлялись; executable behavior не менялся.

Все5AC ещё требуют финальной проверки. Exit0/finite pipeline не равны balance,
limits compliance или motion10m PASS. Independent QA/Review остаются обязательны.

Дополнительный actual-host readiness с `--require ml-rig-ssh` PASS, resolved
`/root/.codex/skills/ml-rig-ssh/SKILL.md`. Root runtime pins прежние:
Arena12dd2bd73077ac3dd842202c74b152596a806014,
Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4,
root VERSION3.0.0/package28.0.0/Sim6.2.0.0/torch2.11.0+cu130/rsl5.5.1.

Полный pinned source suite exact head129tests/8skips PASS (v5-full-tests.exit0),
предыдущий packaging failure не переписан. Native source не менялся.
`v5-resume-and-frozen-prefix.json` подтверждает exact model/Adam/normalizer
checkpoint198→first-rollout algorithm state maxerror0; это не fresh optimizer.
Frozen64 gate/новый baseline имеют по234controls и точно равные q/dq/root/gravity/
actions/contact force/motor command/speed/applied. Сравнение выполнено по всем
64env, не только лучшему эпизоду; no mid-contact replay claim.

## Midpoint: первый64env chunk завершён

stand64-v17 exit0,01:28:39–01:57:27Z (1728s), PID1168954/1168955 absent.
128effective updates/262144new transitions,2580actual Adam calls =2560learning+20replay.
Global326effective updates; checkpoint SHA256
286f9bc09f0dfdbf30c502269ad2efad361b0fc8252eb55ddb65329fb2b37b5f.
Fixed-rollout replay error0, selected reset true, all31source matches.

| training window | episodes | median s | q90 s | native failures /32768transitions | falls | timeouts |
|---|---:|---:|---:|---:|---:|---:|
|first16updates|324|.850|1.667|242|82|0|
|last16updates|272|1.350|2.459|216|52|4|

All training2255episodes:575falls,1676native failures,4survival timeouts.
Frozen all64: median1.395→2.525s (+81.0%),q90 1.900→3.501s;
all64FAIL (63falls+1native failure),0survive5s,max4.19s.
Positive learning/finite lifecycle supports the second predeclared128update
chunk; it does not permit claiming robust stand or moving to translation.

Actor clipped norm.9999992..1,critic.39758..1; KL0...035211,
entropy12.2387→13.9800,LR boundary1e-5. Full failures-retained verification true.
Native physics/model/caps/thresholds unchanged. Curves26TensorBoard scalar tags
exported externally as curves.json/png. New artifacts307.1MiB,GPU0 peak observed2845MiB.

Second stand64-v18 launched once from checkpoint326,timeout1178718/native1178719,
launcher1178692;1838s wall cap,deadline02:28:39Z+15s kill grace.
Remaining wall is computed from original v5-training-start.epoch, not reset
at the chunk boundary. The total published training cap remains3600s.

Second-chunk access loss: SSH banner timeout and unverified SCP transfers recorded
with full Block template on issue+PR, card Blocked. Last confirmed exact PID pair
alive; no restart, tunnel change or inference of job exit. Local report/source
work continues; native reconciliation and verified downloads remain required.

Доступ восстановлен task-local SSH client multiplex socket (не reverse tunnel).
Same stand64-v18 PID1178718/1178719 alive;7updates/14336transitions подтверждены,
finite gradients, deadline unchanged. Midpoint JSON и pinned source log скачаны
и распарсены; access blocker снят, card Building. Никакого job restart.

## Exact commands / external provenance

Remote cwd `/home/mmv/isaac_lab_arena/issue29/v5-source`, entrypoint/runtime Python:
`/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`.
Every run has command/config/source/runtime snapshots, pid/native.pid, logs,
start/end.utc and original exit.status. Launch scripts and launcher PID/exit
artifacts are external in issue29/build29-v5-*.sh and issue29/v5-*.launcher.*.

```bash
# frozen gate,900s; no optimizer calls
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/gate64-v16 \
 GREEN_WHEEL_WALL_SECONDS=900 bash scripts/run_green_wheel_rl.sh \
 --mode characterize --num_envs 64 --stage stand --safe_terminal \
 --trace_stride 32 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/stand32-v15/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
# first chunk,2400s;128updates
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/stand64-v17 \
 GREEN_WHEEL_WALL_SECONDS=2400 bash scripts/run_green_wheel_rl.sh \
 --mode train --num_envs 64 --iterations 128 --stage stand --safe_terminal \
 --trace_stride 32 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/stand32-v15/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
# second chunk,1838s remaining at launch;128updates
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/stand64-v18 \
 GREEN_WHEEL_WALL_SECONDS=1838 bash scripts/run_green_wheel_rl.sh \
 --mode train --num_envs 64 --iterations 128 --stage stand --safe_terminal \
 --trace_stride 32 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/stand64-v17/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

Нельзя повторять эти команды в существующий run directory или запускать копию
после SSH timeout. Фактические сохранённые command.txt/config.json authoritative.
Перерыв между chunks означает fresh seeded episodes с model/Adam/RNG resume,
не восстановление PhysX contact caches. Исходные веса198updates не отбрасывались.

Second-chunk `v5-second-resume-and-frozen-prefix.json`: checkpoint326→first-rollout
model/Adam/normalizer maxerror0. Frozen v17after-pilot/v18baseline have419controls
and exact q/dq/root/gravity/actions/contact/motor equality across all64env.
Thus both process resumptions retain the learned state and reproduce the frozen
new-episode prefix; this remains distinct from mid-contact simulator restoration.

Midpoint полный phase accounting (включает дополнительные эпизоды уже
завершившихся env, пока harness ждёт последний первый эпизод):

|phase|episodes|falls|native failures|timeouts|
|---|---:|---:|---:|---:|
|after-pilot|69|64|5|0|
|baseline|69|64|5|0|
|train|2255|575|1676|4|

Все1686native-failure transitions across phases retained, done=true,
timeout=false, reset age0; это не только64first-episode diagnostic rows.
Native4749controls/47490substeps disjoint, motor_error0, mimic peak.00157441rad,
peak motoring power150.000015W within unchanged150.001W float tolerance.

## Final bounded continuation / regression diagnosis

stand64-v18 exit0,01:58:01–02:27:13Z (1752s),PID1178718/1178719 absent.
All25old/new runs terminal, all recorded native/timeout PIDs and3v5launcher
PIDs absent; no wheel tmux sessions, GPU0 back282MiB,disk114GiB free.
Both transient access blockers resolved without tunnel/service changes.

This wave:256effective updates,524288new transitions,5160actual Adam calls
(5120accepted learning+40extra final replay). Global198→454effective updates.
Two job walls1728+1752=3480s; elapsed including chunk gap3514s=58m34s,
within3600s published cap. No extra learning/seed/grid/model/threshold changes.
Final compatible checkpoint SHA256:
24e0ccdee3c9283e288a8213e1dec5158c33f896bcb966a273c740ae509d92c5.
Both checkpoints retained; no rollback or best-attempt replacement.

| v18 training window | episodes | median s | q90 s | native failures /32768transitions | falls | timeouts |
|---|---:|---:|---:|---:|---:|---:|
|early16updates|235|0.910|2.366|185|50|0|
|last16updates|217|1.590|2.874|158|59|0|

V18 all training1925episodes:401falls,1524native failures,0timeouts,
age q10/50/90=.04/1.43/2.50s. V17 had4training timeouts; v18 has0,
so the learning signal is not monotonic across every metric.
Across both chunks4180training episodes:976falls,3200native failures,4timeouts.

| v18 full phase | episodes | falls | native failures | timeouts |
|---|---:|---:|---:|---:|
|after-pilot|75|64|11|0|
|baseline|69|64|5|0|
|train|1925|401|1524|0|

Frozen first episodes of all64: final median2.270s vs midpoint2.525s
(−10.10%),q90 2.974 vs3.501s (−15.05%). Versus initial64env median1.395s,
final is+62.72%, but **all64final attempts FAIL:59falls+5native failures;
0survive5s,max3.63s**. No stand/motion acceptance. All failures retained.

Offline final regression read (0new simulator/optimizer steps):
`issue29/v5-final-regression-diagnosis.json`. Same zero stand commands;
initial mean wheel action(.382,−.635)→(.703,−.773),left ankle roll.649→.877,
right ankle roll.507→.651; max absolute action.653→.880,0first-control clipping.
The five first native failures are env0/17 at.02s,env26/34/49 at.03s,
all mimic_failure=false. Representative raw excursions:env0 right ankle pitch
−8.0287/right wheel−22.8837,env17 left wheel+21.6363,env26 left ankle pitch
−6.0302,env34 left wheel+20.4749,env49 right ankle pitch−6.2372rad/s.
Unchanged caps remain6stock/20wheel; no sanitized state or relaxed threshold.

Both model/Adam/normalizer resumptions and frozen prefixes match exactly,
all saved tensors finite, source31/31 unchanged. This disfavors a demonstrated
load/reset/ordering defect. Changed mean startup actuation accompanies regression;
it does not isolate a causal contact mechanism or normalizer effect. Training
window ages improve while deterministic first-episode ages regress in chunk2;
that discrepancy remains a measured controller/learning question, not a solver
bug conclusion. No blind hyperparameter/seed grid was run. Preserve both326/454
checkpoints for a separately bounded matched-state stochastic/mean-action
hypothesis before any new budget; never discard accumulated data or infer
impossibility from these454updates. Full stable stand still required for motion.

Actual v18 actor clipped gradient range0.9999991..1,
critic0.356045..1, KL0..0.03678448,
entropy13.99237→15.70202.
Adaptive LR boundary1e-5..1.5e-5 changed by unchanged native KL schedule,
not manually. Sampled Gaussian action fraction outside wrapper±1 range
1.6647%..4.2787%.
All1540v18 native-failure transitions retained true-done/no-bootstrap/reset-age0,
3226across both chunks including baseline/post phases. V18 native4878controls/
48780disjoint substeps, motor dispatch error0, mimic peak.00310711rad,
peak motoring power150.000015W within unchanged float tolerance. No fatal
nonfinite guard. Selected reset isolation true, final fixed-rollout replay0.
No cause claim for the old3057rad mimic failure.

Artifacts: gate89.48MiB,v17≈307.12MiB,v18≈350.89MiB,total≈747.49MiB,
well below8GiB; GPU0 peak observed2845MiB below20GiB. Raw weights/Adam/RNG/
rollouts/physics/contact data/curves/video/meshes remain outside Git.

## Every frozen first episode

F=physical fall,N=native failure; no successful/omitted attempt.
Same training seed20261116,64env layout; this is not heldout acceptance.

|env|initial198 s/outcome|midpoint326 s/outcome|final454 s/outcome|
|---|---|---|---|
|0|1.91/F|2.44/F|0.02/N|
|1|1.39/F|2.36/F|2.98/F|
|2|1.34/F|2.58/F|2.18/F|
|3|1.34/F|2.38/F|2.74/F|
|4|1.71/F|3.54/F|3.05/F|
|5|1.31/F|2.52/F|2.13/F|
|6|1.80/F|4.19/F|2.73/F|
|7|1.39/F|2.64/F|2.15/F|
|8|1.36/F|2.90/F|2.29/F|
|9|1.33/F|3.09/F|2.16/F|
|10|1.41/F|2.14/F|3.02/F|
|11|1.34/F|2.95/F|2.38/F|
|12|1.35/F|2.54/F|2.21/F|
|13|1.73/F|2.49/F|2.57/F|
|14|1.77/F|3.26/F|3.00/F|
|15|1.30/F|2.62/F|2.27/F|
|16|1.64/F|2.16/F|2.07/F|
|17|1.29/F|1.76/F|0.02/N|
|18|1.35/F|2.93/F|2.26/F|
|19|1.38/F|2.22/F|2.05/F|
|20|1.30/F|2.55/F|2.13/F|
|21|1.39/F|2.52/F|2.22/F|
|22|1.90/F|3.17/F|2.82/F|
|23|1.43/F|2.25/F|2.07/F|
|24|1.75/F|2.34/F|2.32/F|
|25|1.91/F|2.56/F|2.95/F|
|26|1.62/F|2.48/F|0.03/N|
|27|1.90/F|2.39/F|2.82/F|
|28|0.02/N|2.53/F|2.20/F|
|29|1.62/F|2.36/F|2.19/F|
|30|1.36/F|2.22/F|2.05/F|
|31|1.33/F|2.97/F|2.31/F|
|32|1.87/F|2.56/F|2.90/F|
|33|1.37/F|2.07/F|3.19/F|
|34|1.68/F|2.87/F|0.03/N|
|35|1.32/F|2.40/F|2.74/F|
|36|1.56/F|2.44/F|2.13/F|
|37|1.49/F|0.03/N|2.58/F|
|38|1.71/F|2.36/F|2.10/F|
|39|1.71/F|2.11/F|2.10/F|
|40|1.35/F|2.29/F|2.04/F|
|41|1.40/F|2.02/F|3.45/F|
|42|1.32/F|2.84/F|2.50/F|
|43|1.31/F|2.66/F|2.41/F|
|44|1.35/F|3.41/F|2.56/F|
|45|1.37/F|2.49/F|2.10/F|
|46|1.65/F|2.04/F|2.09/F|
|47|0.03/N|3.81/F|2.48/F|
|48|1.75/F|2.76/F|3.63/F|
|49|2.21/F|3.99/F|0.03/N|
|50|1.66/F|2.00/F|2.17/F|
|51|1.93/F|2.41/F|2.62/F|
|52|1.32/F|2.73/F|2.34/F|
|53|1.36/F|2.55/F|2.26/F|
|54|1.79/F|3.20/F|2.96/F|
|55|1.30/F|2.61/F|2.24/F|
|56|1.38/F|3.99/F|2.82/F|
|57|1.45/F|3.55/F|2.27/F|
|58|2.23/F|2.42/F|2.11/F|
|59|1.76/F|2.30/F|2.28/F|
|60|1.34/F|2.34/F|2.05/F|
|61|0.03/N|2.01/F|2.31/F|
|62|2.34/F|3.19/F|2.25/F|
|63|1.46/F|3.59/F|2.68/F|

## External artifact SHA256

Root `/home/mmv/isaac_lab_arena/issue29/runs/`.
All26native TensorBoard scalar tags exported per chunk; plots label cumulative
training ages and native reward logs, not task success.

|artifact|SHA256|
|---|---|
|stand64-v17/checkpoint.pt|286f9bc09f0dfdbf30c502269ad2efad361b0fc8252eb55ddb65329fb2b37b5f|
|stand64-v17/source.sha256|9fb141398506d7314686a4c121fd3505a92fd0720efde8c90401cb58ba2607bc|
|stand64-v17/updates.jsonl|9d4dc0fc7e40e26356b795effa6677e026f42fdcf7c3a8fc38aadb718e4e4e53|
|stand64-v17/curves.json|464d3f7dfa46eaa5159a847d4ff082a6cf1d36bc8494b0699b8f9edac2243abe|
|stand64-v17/curves.png|2deff41f71a5364edad9e8f50dc742a65a162ebc14d09b7af56502b5f38db2cd|
|stand64-v17/SOURCE_REVISIONS|ed0bff14135142c79d4aa710818b0f9cd3e96e99de67bfddec4f85014694b97e|
|stand64-v18/checkpoint.pt|24e0ccdee3c9283e288a8213e1dec5158c33f896bcb966a273c740ae509d92c5|
|stand64-v18/source.sha256|b10752708cd4f6bfb8c4bef9cbb5d73ecfee37a15fb57efd430730583846ca6d|
|stand64-v18/updates.jsonl|2e65d96ec805d432dd60873c06e2f3dc18459cea225f9761ce831339cccc520a|
|stand64-v18/curves.json|d698918a999b50b4206e6df762a9c00cf8727fe85ce31241f8fd29335815a59e|
|stand64-v18/curves.png|8b0083f409df5a0eb9504110283e914999db18b83ce6a201c5a8fd609ae73d48|
|stand64-v18/SOURCE_REVISIONS|ed0bff14135142c79d4aa710818b0f9cd3e96e99de67bfddec4f85014694b97e|

Full hashes/source matches/phase counts/normalizer/gradients/replay/
transition retention are in external stand64-v17-analysis.json and
stand64-v18-analysis.json; v5-final-reconciliation.json lists all25runs/PIDs.

## Source gates, two-axis self-review and handoff

Standards axis against fixed base4293aed,AGENTS/CLAUDE/writing-standard: no
new executable behavior, dependencies or robot/factory changes in v5; source31
identity verified on both runs. Existing129tests/8skips pinned,129tests/21skips
local PASS; full PR Python/shell/JSON syntax, required project commands and
whitespace PASS. External shell/Python launch/analysis scripts syntax checked.
Packaging exit1 and access failures retained rather than rewritten. No new tests
that merely mirror iteration budget. No Standards defect found in v5 doc diff.

Spec axis: the requested continuation/diagnosis/checkpoint/count/curves work is
real and bounded. Complete issue29 still lacks physical/video acceptance;
no full-delivery marker, QA/Review approval, Done or merge. Independent QA/Review
remain mandatory; own two-axis review uses no children per user instruction.

|AC|actual status|
|---|---|
|1 contracts/limits|PARTIAL: tested semantics/native dispatch/reset; all64policy attempts fail, limits excursions retained|
|2 real RL/provenance/bounded/resume|EVIDENCED:256new updates/524288transitions,454effective checkpoint,2exact resumes/replay0; independent QA pending|
|3 heldout forward/back/turn/stop10m|NOT RUN: seeds17029/43029/91029 untouched, frozen protocol unchanged|
|4 physical balance/slip/saturation/no cheats|PARTIAL: native freebase/guards/telemetry/isolation; robust stand missing|
|5 native full sequence/tests/QA/Review|PARTIAL: tests/native pipeline pass; continuous motion video/heldout/independent QA+Review missing|

Final handoff: Ready/unclaimed WIP, draft PR33, no merge/Done/watch. #30/#31/
100env/factory remain untouched and incomplete. Both transient access blockers
resolved. No running task is handed back.

Saved checkpoint Adam step counters are6520(v17)/9080(v18), while
normalizer counts are398464/660608. These exclude replay calls restored away
from optimizer state, unlike5160actual Adam executions in this wave.
Gate full phase also retained69episodes (64falls,5native failures,0timeouts),
including additional episodes while waiting for all64first outcomes.
Gate source/result/characterization SHA256:
fc391b226a5503f9a223c5457faa34a9e6751ee5816287189212fea9f0eb6668 /
26c0e974907db1c33119e9c883a76405415398748510a8ced15ed4c29906d97f /
0770412685a66d22bcc46babbbb2f4ba208303bfa434af27fd1ae1904b8be773.
