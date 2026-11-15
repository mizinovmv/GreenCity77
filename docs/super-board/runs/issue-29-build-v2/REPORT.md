# #29 Builder continuation — WIP-PARTIAL

Продолжение PR33 от a86bc39b42749412c51bb87e5b844436a6b4ce98 в T3 prepared checkout.
Старое дерево read-only; новые ветки/worktrees/children/agent CLI не создавались.
Current checkout detached на точном head PR, push направляется в существующую ветку.
Actual Codex readiness PASS, resolved skills прочитаны; simplest-solution-first
fallback: stdlib offline triage + отдельный opt-in native diagnostic, без новой
зависимости или изменения training algorithm. Own self-review по Standards/Spec
выполняется inline, поскольку пользователь запретил children; это не независимый review.

## Preflight и доступ

Issue29, все comments, PR body/reviews/threads/author notes прочитаны через GitHub.
Assignee пуст до claim; после claim подтверждён mizinovmv. Preflight mechanical
hold ошибочно ссылается на закрытый #28 по похожему названию. Семантически #28 —
модель/стенд, #29 — обучение policy: dependency выполнена, RL не дублируется.
Базовый accepted #28 commit4293aed сохранён; cap0 authoritative config прочитан.

Два SSH banner timeout сменились успешным probe и полноценным reconciliation:
exit1/0/0/0 у pilot8-v1/pilot2-v2/resume2-v3/characterize2-v4, все восемь старых PID
отсутствуют, wheel tmux jobs отсутствуют. Ошибочная запись «три timeout» немедленно
исправлена отдельным комментарием. Первоначальный access Blocked снят после чтения
артефактов, карточка вернулась Building. Tunnel/unrelated workloads не изменялись.
GPU0 282MiB used,23843MiB free; disk115GiB free до native A/B.

## Старые terminal artifacts

Все четыре physics.jsonl/mappings/native-model/config/result/log/source.sha256
прочитаны с mlrig. Локальные ранее сохранённые pilot8/pilot2 копии проверены по
удалённым SHA. Полные traces/outputs вне Git: `/tmp/wheel29-native/` и remote
`/home/mmv/isaac_lab_arena/issue29/runs/`. Source report v1 не переписан.

- pilot8:635 controls,34 joint/env/control speed excursions; первый — control122,
  env6, left wheel−20.02208rad/s, age45, fall=false. Последний сохранённый634:
  все fall=false, ages63/29/34/93/46/40/52/59, mimic1.13882e−5rad. Состояние самого
  аварийного635 отсутствует: прежняя версия guard выбрасывала assertion до записи.
  Число4290 substeps в pilot2 относится к collision-envelope audit, не к q/dq trace.
- pilot2:429 controls; ровно2 sampled excursions, обе env0: control93/right ankle
  roll9.103796, age22; control284/left ankle roll−9.953772, age6. В обоих fall=false.
  Перед вторым событием env0 упал278 и получил новый episode age1 на279; env1
  продолжал возраст121→122. Это не batch-wide reset.
- resume2:248 controls, sampled speed excursions0; mimic peak7.43912e−5rad.
- characterize2:83 controls, sampled speed excursions0; mimic peak2.11345e−5rad.

`green_wheels.trace_diagnostic` воспроизводит event ordering, signed mimic error,
последние per-env samples и before/after контекст; отвергает nonfinite/shape errors.
Не выводит причину или physics PASS. Comparison limits можно брать из каждого
native-model.buffers.joint_vel_limits; CLI записывает SHA всех трёх input files.

## Один controlled A/B

Бюджет опубликован **до запуска**:2env×120controls/arm (1.2s),0 optimizer updates,
seed20261116, hard wall900s/arm. Input — первые120 `train` actions pilot2 (original
controls72..191), ограниченные штатным clip1. Единственная разница B: четыре ankle
position residual action channels умножены на0.1; остальные channels и вся физика
идентичны. Это recorded-input diagnostic, не policy/controller/learning result.

Запуск A: remote tmux green-wheel29-diag-v5a, timeout/native PID1128537/1128538,
run `/home/mmv/isaac_lab_arena/issue29/runs/diagnostic2-v5a`.
Запуск B: remote tmux green-wheel29-diag-v5b, timeout/native PID1129454/1129455,
run `/home/mmv/isaac_lab_arena/issue29/runs/diagnostic2-v5b`.
Каждый имеет frozen source/config, source.sha256, runtime source check, SOURCE_REVISIONS,
command.txt, pid/native.pid, start/end.utc, run.log/launcher.log, exit.status.
Entrypoint allowlist в launcher добавляет только green_wheels.diagnose; default train прежний.

Native raw q/dq читаются после каждого1ms непосредственно из PhysX view, обходя
кэш ArticulationData. Backend→user permutation проверена по именам (здесь identity).
Targets и actuator torque telemetry снимаются до физического шага, normal/friction
wheel contact force и root transform — после. Fault-state и последняя строка
записываются до exception при nonfinite q/dq или mimic≥0.05; threshold не ослаблен.
Actual solver joint impulses не измерены; implicit applied_torque нельзя выдавать
за независимый датчик реального момента. Native collision separation проверяется
каждый substep прежним audit. Никаких rollout state writes или fixture.

A завершился exit0:120controls/1200substeps, оба env упали (0.95/0.86s),0timeouts.
Первый overspeed воспроизведён точно: substep219/control21/env0/right ankle roll
9.103796rad/s. На218 скорость−0.460509, normal contact force0; на219 скорость9.103796
и right wheel normal z9034.722656N. Target−0.01452414rad не менялся внутри этого
control; actuator telemetry перед219 равна−1.148697Nm. Это совпадение ударного
контакта со скоростным скачком, не доказательство ошибки solver или причины.
До первого autoreset исходного training prefix (controls0..85 диагностического A)
q/dq/root/contact/action/age совпадают с исходной trace точно. Torque telemetry
отличается до2.550922Nm из-за дополнительного чтения/момента оценивания; это не
основание заявлять actual-torque validation. После autoreset replay RNG consumption
отличается от PPO, поэтому exact trajectory continuation не заявляется.

A содержит60 joint/env/substep excursions, которые control-only audit частично
пропускает. Peak right wheel111.682365rad/s на1118/env0 после autoreset; mimic
peak0.00116790rad, без повторения старой3057rad divergence. Native mass/inertia/COM/
position limits/effort limits/velocity limits совпали с pilot2 readback (max error0).
Geometry/gains/material/plane/caps accepted #28 не менялись. Стабильность не достигнута,
новое PPO обучение и heldout/motion/100env не запускались.

## Официальные источники и пределы диагноза

Прочитан pinned upstream [author-environment](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/skills/developer/author-environment/SKILL.md):
reuse/inspection до extension; runtime не подменяется source checks.
Прочитан pinned [Lab actuator config](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/actuators/actuator_base_cfg.py):
velocity_limit_sim — alias joint_velocity_limit; actuator velocity и requested
solver limit различны, enforcement backend-dependent. Configured6rad/s нельзя
объяснять как только position-drive target cap. Прочитаны pinned raw-view ordering
[test](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab_physx/test/assets/test_newton_actuators_physx.py),
contact_sensor.py и [RL step/reset](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/envs/manager_based_rl_env.py).
Installed PhysxSchema110.4.4 generatedSchema подтверждает maxJointVelocity attribute,
но не объясняет порядок solver contact/velocity impulses. Общая SDK5.6.1 документация
была просмотрена; соответствие конкретному shipped solver не установлено, поэтому
её нельзя считать точным доказательством причин на Sim6.2. Не установлен новый SDK.

Первый A/B проверяет residual excitation, не меняет gains/solver. Даже уменьшение
sampled excursions без stand и без substep limit compliance не разрешает expansion.
Следующий шаг — разбор native substep force/constraint ordering на сохранённом
коротком воспроизведении, с точной идентификацией shipped PhysX и без повышения caps,
clipping dq, блокировки mimics или приписывания numeric explosion любому impact.

## Проверки

Source suite:122tests, local16skips; pinned runtime8skips. Первоначальный неполный
remote test snapshot содержал только4 packages и ошибочно запустил72tests с
11failures/12errors из-за отсутствующих repo files. Он сохранён вне Git; полный
`git archive` с новыми files даёт122tests/8skips PASS. Это source gates, не physics PASS.
TDD: первый trace test дал ModuleNotFoundError до implementation; затем4behavioral
contracts PASS (env-local reset ordering, signed gearing, invalid data, missing tail).
Python/shell/JSON syntax всего diff PR, required setup launcher/prepare_green_robot/
factory JSON и git diff --check PASS. Independent QA/Review отсутствуют.

Все5 AC по-прежнему не выполнены целиком; v1 learning evidence сохранено без
переписывания. Новых trained checkpoints нет. B и terminal confirmation добавляются
ниже после фактического чтения; никаких выводов из SSH timeout.

## Итог B и ограниченный вывод

B завершился exit0,120controls/1200substeps. Initial-state JSON A/B идентичны;
нормализованные source manifests идентичны (absolute run prefixes различаются).
B:4 joint/env/substep excursions, peak22.841572rad/s у left wheel/env1 на523;
первое ankle excursion−6.329755rad/s на632/env0. Mimic peak0.000994731rad.
Оба env снова упали: env0 на0.81s, env1 на0.86s; timeout-survival0.
Таким образом, уменьшение ankle residuals снизило число выбросов, но **не устранило**
их и ухудшило длительность первого env. Это не fix и не основание для training
expansion. Default training residuals0.15rad/fingers0.02rad не изменены.

Все raw substep numeric fields A/B finite. Их конечность не равна физической
устойчивости. Numeric mimic explosion старого8-env pilot не воспроизведена в этом
маленьком2-env эксперименте и остаётся необъяснённой. Native contact-pair identity
(plane vs self), joint constraint impulses, exact shipped solver enforcement/order
и fault635 state остаются недостающими данными. Общий reset/cache defect или
неверный mimic sign не доказаны. Нельзя объявить любой overspeed ожидаемым external
impact и снять с него acceptance gate; нельзя «исправлять» его повышением caps или
перезаписью dq. Новый stand pilot/PPO не запускался, потому что его предварительные
physics gates не выполнены. Это ограниченный causal step, затем WIP-PARTIAL.

### Внешние hashes и точные команды

- Input actions SHA256:bf7691c1193949fa852ccdc55bb1b99e8df43c0d179ea188d603933c6746c74d.
- Native-tested diagnose.py SHA256:7022dcaaba35059823314c96cef7923f34b6836a6b4486926ea4191d1f0a2234.
- A/source.sha256:ef2a09e78bdc05ccd3740f0e9078d67cf05eae806237696b7d3d1275eef710df.
- B/source.sha256:2e624748303c67cce2097e55b13c4a45728edabd729790dcf6ba7f559dc7be08.
- A/substeps.jsonl:258b1e6b999f0a45664ab3e3dd311d65494c3e5dcbe21a1299f0ecf1669c72db.
- B/substeps.jsonl:e751f5692c55ce743b6a1d3914a46c3c2456bc3f4b1e16c7298f8f0db7c3ba48.

В remote tmux cwd `/home/mmv/isaac_lab_arena/issue29/diagnostic-v5-source`:

```bash
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/<fresh-name> \
GREEN_WHEEL_ENTRYPOINT=green_wheels.diagnose \
bash scripts/run_green_wheel_rl.sh \
  --actions /home/mmv/isaac_lab_arena/issue29/actions.json \
  --ankle_factor 1 --visualizer none --device cuda:0 \
  --kit_args=--/renderer/activeGpu=0
```

Для B единственная замена аргумента `--ankle_factor 0.1`. Не перезапускать старые
run dirs. Pinned Arena12dd2bd/Lab e3f7d9ff/rootVERSION3/package28/Sim6.2 сохранены;
SOURCE_REVISIONS/runtime source verification находятся в каждом run. Все веса,
raw traces, action input и native outputs вне Git. Политики/factory/#30/#31 не менялись.

Self-review Standards: изменения ограничены offline triage, opt-in diagnostic,
allowlist launcher и provenance docs/tests; native actions/reset использует прежний
make_env, физические параметры не тронуты. Spec: полный29 не закрыт; causal test
сохраняет неудачи и не запускает heldout до readiness. Independent QA/Review нужны
после дальнейшей реализации, собственные author notes их не заменяют.

## Terminal confirmation

A start/end23:29:53Z/23:30:38Z, B23:31:02Z/23:31:47Z (45s/arm).
Оба exit.status0 прочитаны повторно; timeout/native PID1128537/1128538/1129454/
1129455 отсутствуют, wheel29 tmux sessions отсутствуют. Ни один job не оставлен.
Initial-state SHA общий4ac754223ef5d9bec1f54b548bec5681b07d5b2b3e2bdcbbe1e4a6ffb75e936c.
Финальный pinned source suite повторён:122tests/8skips PASS; diagnose.py в обоих
native snapshots и final test checkout имеет одинаковый SHA7022dca…2234.
Весь executable snapshot A проверен по per-file SHA против финального local кода.
Карточка возвращается Ready без claim, PR остаётся draft, без merge/Done/watch.
Доступ восстановлен; оставшаяся physics failure не помечается human blocker.
