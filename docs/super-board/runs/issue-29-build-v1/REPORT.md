# #29 Builder — WIP-PARTIAL

Политика пока не удерживает баланс. Реальные PPO updates, checkpoint/restart,
fixed-rollout update replay и native policy-prefix выполнены; движение на10м,
back/turn/stop, heldout acceptance и QA/Review **не выполнены**. Карточка должна
остаться Ready без claim, PR — draft. Factory и #31 не завершены; #30 не запускался.

## Контракт и исходники

Основа: актуальный origin/main4293aed4318df3ab82e0c82e5dd1e05d507607ac (#28/PR32).
Прочитаны issue29/все comments, AGENTS, super-build/super-board, worker preamble,
decision-policy/readiness, ml-rig-ssh и pinned upstream author-environment. Actual
host=codex; readiness PASS, все resolved skills прочитаны; использован только
объявленный simplest-solution-first fallback. Children/agent CLI не запускались.
Root config: default=auto, auto_max_lines=0; size-only approval не применяется.

[Recipe и официальные API references](../../../control/green-wheel-learning.md)
описывают наблюдение166, actions43, reward/reset/termination/curriculum и команды.
[Eval protocol](../../../../configs/green_wheel_eval.json) зафиксирован коммитом
3acd106 до любого итогового eval: seeds17029/43029/91029 зарезервированы отдельно
от training20261116. Heldout seeds пока вообще не запускались.

Исходные модель/инерции/materials/GroundPlane/finite caps #28 сохранены. Native
model audit повторно сравнивает URDF/readback; никаких root force, rollout state
writes, невидимой опоры или scripted attachment. Passive12 mimics не получают
policy actions. Старый walking checkpoint не загружается как wheel policy.
Алгоритм — установленный RSL-RL5.5 PPO/Adam, не новый PPO. Зависимости не менялись.

Runtime: `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`.
Arena12dd2bd73077ac3dd842202c74b152596a806014, Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4,
root VERSION3.0.0/package28.0.0/Sim6.2.0.0. Launcher проверял runtime SOURCE_SHA256SUMS;
SOURCE_REVISIONS копируется в каждый run. Real hardware ratings неизвестны.

## Все попытки и бюджет

Внешний каталог: `/home/mmv/isaac_lab_arena/issue29/runs/`.
Все physics/training jobs запускались в отдельных remote tmux с wall cap900s,
source/config snapshot, source.sha256, command.txt, pid/native.pid, run.log,
launcher.log, start/end.utc, exit.status. Перед запуском проверялись старые jobs,
GPU memory и disk; чужие процессы/сессии/tunnel не менялись.

| Run | Exit | Результат |
|---|---:|---|
| debug1-v1 | 2 | CLI Lab3 отверг `--headless`, physics не начиналась |
| debug1-v2 | 1 | Native reset передал slice; исправлен размер pose batch |
| debug1-v3 | 0 | 1env,120controls,2falls; native motor/reset/root guard проверены |
| debug2-v1 | 0 | 2env,120controls,3falls; selected reset +1200 disjoint physics substeps |
| pilot8-v1 | 1 | 17PPO updates/340Adam steps;8 baseline falls+49 train falls; physics divergence на control635 |
| pilot2-v2 | 0 | 8updates,180 фактических Adam calls;2 baseline+4 train+2 after-pilot falls |
| resume2-v3 | 0 | Реальный restart, ещё2updates/60Adam calls;2 baseline+2 after-pilot falls; видео отсутствовало |
| characterize2-v4 | 0 | Frozen checkpoint,0updates,2falls,83controls, native mp4, reset isolation PASS |

Первый бюджет был debug1/2, затем8env×64updates. Он остановился по physics guard,
не по успеху. Проверяющая гипотеза после сбоя: ограничить position targets
пересечением original leader/follower URDF limits и уменьшить finger residuals
до0.02rad (остальные0.15); caps/masses/gains не увеличивались. Затем проведён
малый2env×8updates и2-update restart. Новых длинных seeds/масштабирования нет.

Mimic error в pilot8-v1 резко вырос с порядка1e-5 до3057rad; точная причина
numerical divergence **не установлена**. Guard остановил job; его checkpoint
не считать надёжным контроллером. Текущий код сохраняет physics-fault.json до
исключения. На bounded2-env runs ошибка не повторилась, что не доказывает причину
или устранение проблемы на8/100env.

SSH несколько раз терял доступ; временный access Blocked с recovery-командами
записан в issue. После восстановления проверены существующие PID/exit/log, а не
создана копия пилота. Ошибочное раннее сообщение «до первого update» исправлено
в issue: полный updates.jsonl доказал17updates. Все перечисленные jobs завершены;
последние PID1116808/1116809 отсутствуют при финальной проверке; exit.status0 прочитан, own tmux job sessions отсутствуют.

## Обучение, resume, численные данные

Training-seed первые эпизоды **всех**2env:

| Policy | env0 duration/fall | env1 duration/fall |
|---|---|---|
| fresh baseline pilot2-v2 | 0.72s / yes | 0.67s / yes |
| после8updates | 1.01s / yes | 0.81s / yes |
| после restart+2updates | 0.74s / yes | 0.83s / yes |

Небольшое улучшение первого пилота не закрепилось. Ни одного успешного stand
эпизода, timeout-survival или driving результата нет. Все attempts/falls остаются
в physics.jsonl/physics-summary.json/result.json; незавершённый аварийный rollout
pilot8-v1 не превращается в successful episode.

В pilot2-v2/resume2-v3 последний native PPO update дважды выполнен из одинаковых
model/Adam/RNG/rollout-storage: max state error0.0, одинаковые losses и Torch/CUDA
RNG. 180 calls =160 учебных+20 повторных;60 calls =40 учебных+20 повторных.
Сериализованный Adam step160 после8updates и200 после10 cumulatively; upstream
iteration7 и9 соответственно. Это подтверждено чтением checkpoint через pinned
Torch. Модельные параметры менялись, weights проверялись на finite; записанные PPO losses конечны.

Process resume восстанавливает model/Adam, исправляет zero-based iteration,
создаёт новый seeded episode и восстанавливает saved RNG перед learning. Это
не bitwise continuation PhysX contact caches. Selected reset проверяет neighbor
state/actions/previous actions/command/time/counter/reward sums/observation/age и
неизменный общий clock. Framework RNG остаётся shared; независимые будущие
per-env RNG streams не заявляются.

Native wheel torque dispatch error0, peak motoring power≤150W. Pilot2-v2:
429controls/4290 disjoint substeps, mimic peak0.000722761rad; resume2-v3:
248controls/2480 disjoint substeps, mimic peak0.0000743913rad, no sampled speed
exceedances. Но pilot2-v2 содержал ankle-roll9.95377/9.10380rad/s при readback cap6;
pilot8-v1 prefix — wheel49.8931rad/s и stock29.5073rad/s. Это **не** speed-limits
PASS. Необходимо изучить native implicit-drive/contact/reset semantics, сохраняя
accepted caps/inertias. Raw q/dq/torque, motor pre-speed/command/applied, force,
wheel velocity/axle/contact-offset/slip, action/command/age/falls сохраняются.
Loaded rolling prefix samples есть; они не доказывают устойчивый контроллер.

Нативный `Metrics/success_rate` выводил1 одновременно с fall1. Он не используется
как task success. Curves содержат native episode reward logs, чувствительные к
explicit diagnostic resets/коротким prefixes; не выбирать checkpoint по этому
полю. Для трёх training runs экспортированы все TensorBoard scalar tags в
`curves.json` и графики `curves.png` вне Git; missing episode-duration tag у
короткого resume не заполнялся искусственными значениями.

## Внешние артефакты и SHA256

Каждый путь ниже относителен к внешнему runs directory. Оригинальные assets,
weights, raw traces, native video и PNG curves не входят в Git.

| Artifact | SHA256 |
|---|---|
| pilot8-v1/checkpoints/model_16.pt | 562329067949c70972c0bef58f2f410a3e23fe3204876a00071ebc68fdb672a5 |
| pilot2-v2/checkpoint.pt | c8761516752d8f2115d4b7a7587ff7ea5ad95136a7dc127ee6291294d12d0f08 |
| resume2-v3/checkpoint.pt | a25a64222e267c0a0188074bae03500ca6e6b2e4ec48feb04f8329e5e22f2924 |
| pilot2-v2/source.sha256 | 5b8b31213cd45b805160a745410f926e9184e7170dd57f2f5559520865b90dab |
| resume2-v3/source.sha256 | ee68d78fd9924d2784e64798ba3a425494d2da42cd898532c3e672525a9ccb68 |
| characterize2-v4/source.sha256 | e580af52fa7a82509f1fc4465542baf2ab1460f6b4d766e6f2e1dfd6e5085514 |
| pilot2-v2/curves.json | 1f770dbba2350462f7a0ea0890ba7cf417f480a8b92007bc4dc61ebf918f7edd |
| pilot2-v2/curves.png | 24e42e05745b2334a0742f8e1d855115e96a9d62758d4cbf4994c7d5d856f119 |
| characterize2-v4/video/green-wheels-RL-PILOT_0000.mp4 | 6bc94355f411bfbd51b38f2e9f39bb49a42570abfb3278e24c6930208c2c57ab |

Mp4:41frames,640×480,50fps,0.82s. Кадр физического Green с колёсами визуально
проверен. Это короткий failed balance-prefix с terminal/autoreset boundary,
не непрерывная последовательность forward/back/turn/stop. В resume2-v3 видео
не появилось из-за active visualizer none; ошибка сохранена. Исправленный
`--native_video` принудительно выбирает Kit и fail-closed проверяет mp4 после close.

## Проверки и приёмка

- Native pinned source suite118tests,8 ожидаемых skips (external WBC/native fixtures),PASS;7 новых tensor contracts выполнены. Локальный host118tests,16skips,PASS (Torch отсутствует; это не native PASS).
- Mutation witnesses: raw wheel angle, global memory reset и airborne/fallen tracking reward дают assertion failures; исправленный tensor suite проходит. Новое negative-gearing test фиксирует совместимые follower limits.
- Все новые Python py_compile, shell bash-n, eval JSON parser, git diff --check PASS. Required setup launcher/prepare_green_robot/factory JSON checks также PASS.
- Latest characterization использовал текущие training/audit source; optimizer loop отдельно проверен bounded pilot+process restart. Native1/2 reset/isolation — реальные PhysX checks, не вывод из static tests.
- Self-review исправил false-positive scorer на lateral slip/negative speed и replay comparator на NaN/Inf optimizer state: retained red witnesses, затем green tests. Эти последние изменения — только source gates; training/physics не менялись. Native snapshot identity26/26 проверен для6abd706; после guard fixes повторяется source suite и finite-check сохранённых native model/Adam states, live PPO повторно не запускался.
- Self-review inline по двум осям (children запрещены): fixed merge-base4293aed…; Standards — caps/provenance/write guards/artifacts/CLI failure handling проверены; Spec — partial явно обозначен, factory/WBC/model не менялись, нет обхода runtime gates.

| AC | Статус |
|---|---|
| 1 observation/action/reward/reset/curriculum/continuous angles/limits | PARTIAL: source+native dispatch/reset проверены, speed excursions остаются |
| 2 real RL/config/hash/count/curves/checkpoint/bounded pilot/resume | PASS для bounded training evidence; устойчивость не подразумевается |
| 3 heldout forward/back/turn/stop,10m/RMSE/stop | NOT RUN: policy ещё падает; никаких selected successes |
| 4 freebase balance/rolling/slip/saturation/no cheats | PARTIAL: trace/guards есть; balance fails, divergence и excursions требуют диагноза |
| 5 native full sequence/baseline+heldout/independent QA+Review | PARTIAL: baseline+failed prefix есть; heldout/full video/QA/Review отсутствуют |

Продолжение: сначала прочитать все существующие terminal artifacts и проверить PID.
Диагностировать резкую divergence и ankle speed excursions по native per-substep
limits/contact/reset данным; не поднимать caps/mass и не повторять длинные seeds
вслепую. После конечного стабильного малого run — новый заранее ограниченный stand
pilot с сопоставимыми first-episode metrics. Только после устойчивого stand
расширять translate/turn/stop, реализовать frozen61s eval runner и выполнить все
три reserved seeds/видео без cherry-pick.100env robustness принадлежит #31.

## Точные native CLI

Исторические `command.txt` и `config.json` являются authoritative. Ниже аргументы
после pinned Python `-u -m green_wheels.train`; cwd — соответствующий external run,
PYTHONPATH — его frozen source плюс pinned Arena. Default seed во всех них20261116.
Перед повтором прочитать старые pid/native.pid/exit.status и source.sha256.

```text
pilot2-v2:
--mode train --num_envs 2 --iterations 8 --stage stand --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
resume2-v3:
--mode train --num_envs 2 --iterations 2 --stage stand --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/pilot2-v2/checkpoint.pt --native_video --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
characterize2-v4:
--mode characterize --num_envs 2 --stage stand --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/resume2-v3/checkpoint.pt --native_video --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

Для воспроизводимого нового run вызывать `source/scripts/run_green_wheel_rl.sh`
из нужного frozen snapshot в **новой** remote tmux session с fresh GREEN_RUN_ROOT;
не использовать меняющийся test-source как provenance старого запуска. Final
source suite повторён после последних guard fixes:118tests/8skips PASS. Новая
finite-проверка прочитанных native checkpoint model/Adam states даёт error0.0
для pilot2-v2 и resume2-v3. Финальный head содержит только эти source gate fixes
поверх native-tested physics/training snapshot, не повторённый полный training run.
