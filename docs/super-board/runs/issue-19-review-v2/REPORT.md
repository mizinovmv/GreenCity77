<!-- super-review:report -->
[reviewer] [report] 🛑 blocked · round 2 · PR20 / issue19
Did: независимый AC/raw-diff-first review `ba03ccaa6871036b915280190995df915655abc2` против actual merge-base/main `b4b2e70a67877ffe739ef24b090d7a2b803eb54a`; повторные raw audits и 24/24 tests PASS.
✅ Done: R1 исправлен — `scripts/probe_green_contact.py:384`, `green_probe/profiling.py:21`, `tests/test_green_scope.py:14`; old witness 1 spy call/red, current 0 spy calls/0 env steps/green.
✅ Done: все пять literal AC подтверждены для объявленной композиции immutable dependency snapshots; оба native runs exit0, реальные impulses, полные33substeps, release ≥.5s, all-hand gap>5mm, reset/query isolation.
❌ Not done: R2 — dependency integration в main отсутствует; successful external-snapshot composition не доказывает работоспособность merged checkout. PR остаётся draft; merge/Done/close не выполняются.
Next: supervising session / Build — отдельно провести dependency source integration через её собственный gate, затем exact-head integrated QA/Review PR20.

| ID | Owner | Class | Where | Finding | Status |
|---|---|---|---|---|---|
| R1 | builder | Bug | `scripts/probe_green_contact.py:384`; `green_probe/profiling.py:21`; `tests/test_green_scope.py:14` | Прежний blocker: unreviewed targets выполнялся до certificate. Теперь один checked step возвращает detached clone actual processed targets; independently rerun old/new witness и allowed affine regression PASS. | ✅ fixed |
| R2 | builder | Gap | `scripts/probe_green_contact.py:46`; `green_probe/profiling.py:7`; `docs/super-board/runs/issue-19-qa-v2/replay-mallet.sh:8` | **Blocker merge integration:** `scenes` и `green_task` отсутствуют в HEAD и main. PR8 и PR18 OPEN; runtime/tests успешны с внешними dependency PYTHONPATH snapshots. Пользователь требует зависимости в main либо explicit gate. Не сливать зависимые PR автоматически и не выдавать scoped evidence за проверку самодостаточного merged checkout. | open · dependency gate |

Порядок независимой проверки: прочитаны issue19 literal AC и production/test raw diff,
затем зафиксированы гипотезы, затем Builder/QA summaries. Гипотезы: (1) R1 отвергает
подмену до исполнения; (2) release требует непрерывных полных окон после реального
импульса; (3) selected reset/repeated query сохраняют соседнюю env и dwell;
(4) current source/assets/runtime и integration воспроизводят измерения.
Первые три подтверждены; четвёртая подтверждена для pinned external composition,
но не для предлагаемой интеграции в main — R2.

Использованы AGENTS.md, весь Super Review, actual-host readiness ready=true,
resolved code-review/codebase-design, merge protocol, issue-tracker и author notes.
Ponytail отсутствует: применён разрешённый over-engineering-ladder. Standards и Spec
проверены отдельно этим worker. Code-grounding и history/blame выполнены лично:
прямой запрет пользователя на детей/agent CLI имеет приоритет над skill-шаблонами.
Делегированная truth-проверка и независимые scores не заявляются.

Literal AC, raw evidence и ограничения:

| AC | Независимо проверенное evidence |
|---|---|
| 1 | `audit_native.py` заново пересчитал actor-pair/point impulses из обоих substeps.jsonl. Mallet:54 controls/1782substeps; pliers:146/4818. Обе env:106 bodies/53DOF/41leaders, articulated pliers2bodies/1joint; finite/upright, изменяющиеся freebase poses, Robot/bench peak impulse0. Исходный graph сохраняет12mimics. Diagnostic prephysics placement явно отделён от rollout. |
| 2 | Полные substeps1..33 каждого control;38hand actors/26colliders на env; проверены все visual/native descendant bounds. Trailing release mallet .528/.561s, pliers .528/.693s. Минимальные released gaps mallet6.999850/5.016685mm, pliers5.459666/5.448341mm. Native drive readback и24rotor armatures сверены; rotor/damping/caps — simulation assumptions. |
| 3 | Manifest source/controller/callback/extensions/joint/native/actor/gripper inventories и unsupported trust boundary прочитаны; исходники guards frozen PR18 проверены. Baseline errors0; native writes denied, stage pose/transient joint/unknown callback/entrypoint negatives и clean baselines подтверждены. `independent_review=False`, self-audit-only сохранены в raw outputs. Universal SDK inventory/palm-only contact не требуются. |
| 4 | Runtime post-rollout env0 reset сохраняет env1 pose/report/last; повторные report без dwell. 6 QA tests с положительным synthetic temporal/contact state проходят. Самостоятельно повторены5disposable mutations: neighbor temporal reset, duplicate dwell, incomplete window, neighbor contact reset, partial-hand separation — все expected assertion FAIL, clean6/6 PASS. |
| 5 | Проверены terminal exit0, отсутствие launcher/timeout/simulator PIDs, launch scripts, SOURCE_SHA256SUMS, result.sha256, raw/source/media hashes. Pliers106frames и106×10same-step poses: max translation error1.6302289968677203e-14m, rotation element7.209868865265534e-7. Contact81/separated130 PNG независимо просмотрены. 24/24 component tests PASS; source syntax/diff PASS. Новая симуляция не запускалась. |

Raw runs: `/home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-mallet`
и `/home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-pliers`.
Result SHA256: mallet `5f01426e9478b92eb9207863ae5218d5d8c4d5cc73a08700975886b4ad0c23b2`,
pliers `ecefbf90c1da48ceb01428be41c6b7aa1c2a97134612b4ea614663a1a449e065`.
Нативный аудитор SHA256 `e522655c2a6f80b44ecd7586096f2ff07af242e5c4c74d00a565c643dfddeb97`
совпал с прочитанным repo helper. Также совпали asset/recurrence/entrypoint helpers
и expected-source.json. Все19owned hashes самостоятельно сверены с текущими Git
bytes,6adapter hashes — с Git objects PR18 `90b434d8cf40ed7580af764fab72937b0f1e3774`.
30/33manifest sources совпали с remote bytes. Между tested `2dd9435` и `ba03cca`
изменились только8QA docs/helper files; production и8feature test modules неизменны.
Asset audit повторно подтвердил106native масс×2env и105inputs/10outputs audited-v6.
Оригинальные URDF/meshes/joints/inertias не заменялись.

R1 witness выполнен на pinned mlrig Python с настоящими ProfiledCertificate и
OwnedJointDriver; base certificate.valid stub=true изолирует добавленный guard,
env.step — spy, simulator не запускается. Старый script SHA256
`14abadcfce62f896f3a9f0f3001b494714d233bfb3c59f55d17835d33a13943f`
даёт1replacement call/0steps/rejected и expected exit1; current script
`1748b6861201b762b3d595290f9224c7e37382a2a19ef6d67c427972afd74129`
даёт0calls/0steps/rejected и exit0. Allowed test проверяет один targets evaluation,
один env.step, nonidentity scale/offset и detached-copy isolation.
Offline recurrence53/145adjacent pairs: max error7.450580596923828e-9rad, PASS.
Это component evidence, отдельно от реальной физики выше.

R2 воспроизводится без simulator:

```sh
git cat-file -e ba03ccaa6871036b915280190995df915655abc2:green_task  # exit128
git cat-file -e ba03ccaa6871036b915280190995df915655abc2:scenes      # exit128
git cat-file -e b4b2e70a67877ffe739ef24b090d7a2b803eb54a:green_task # exit128
git cat-file -e b4b2e70a67877ffe739ef24b090d7a2b803eb54a:scenes     # exit128
gh pr view 18 --json state,headRefOid,mergeCommit # OPEN,90b434d,null
gh pr view 8 --json state,headRefOid,mergeCommit  # OPEN,bc5b4fc,null
```

`git merge-base --is-ancestor 90b434d origin/main` также exit1. Не требуется закрыть
полные #4/#3 до #19: #4 уже зависит от #19, обратная issue dependency создала бы цикл.
Нужен отдельный source-integration handoff: сохранить проверенные interfaces/bytes
в main через собственный Review/gate либо явно подготовить проверяемую стратегию
dependency integration. Изменённые dependency bytes потребуют соответствующей QA.
Review не сливает PR18/PR8 в обход их AC и не меняет scope этих карточек.

GitHub baseRefOid `89a636a69438e2b14e1db5878b22fe8179a42f18` отличается от фактически
fetched main/merge-base `b4b2e70`. HEAD уже содержит этот actual main ancestor.
Это stale metadata, а не доказательство необходимости повторного merge/rebase.
Gate не запускался с известным dependency blocker; нельзя обходить его stale-base
проверку или обещать успех после слепого update retry.
Effective supervising config прочитан: default=auto,auto_max_lines=0,
human_approves_merge=false. Size/per-PR human approval не запрашивается.
GitHub required checks list пуст, reviewDecision пуст; это не замена QA/Review.

Source checks:25Python AST parse,5JSON parse,3launchers bash-n,
`git diff --check origin/main...HEAD` PASS. Все introduced files — code/docs/tests;
meshes/weights/raw simulation outputs/media в Git не добавлены. Scope/security
paths inspected: конкретных дополнительных exploitable findings не найдено.
Over-engineering/deletion pass не выявил обязательных упрощений: collider envelopes,
source guard и actual capture audits отвечают AC; unused optional diagnostics
остаются unvalidated и не объявляются certified. Small checked-step helper хранит
processed-target semantics в одном module seam, повторного inference нет.

SSH settings localhost:2222/no ProxyJump и remote jobs/tmux проверены; чужие jobs,
reverse tunnel, пакеты и кеши не менялись. Локальной tmux session не было; read-only
SSH использован напрямую. Ошибочный первый SOURCE_SHA256SUMS вызов из source/
исправлен на run-root, после чего все19строк обоих runs OK. Первичная попытка
сравнения adapter с main обнаружила отсутствующий path — это R2, не hash mismatch.
Pinned upstream Arena/Lab AGENTS и author-environment прочитаны; используется
разрешённый existing .venv Lab root VERSION3/pkg28/Sim6.2, без reinstall.

Команды raw audit, tests, R1 и recurrence — в
`docs/super-board/runs/issue-19-qa-v2/REPORT.md`; они выполнены заново, а не приняты
по QA PASS. Mutation command: pinned Python `RUN/check_sensitivity.py`
`/home/mmv/isaac_lab_arena/issue4/r12/source RUN/source`.
Все новые review изменения — только этот отчёт. Финальный pushed report SHA
фиксируется в PR/issue comment; production evidence остаётся тем же.

Нет утверждения о pickup/carry/crate/all4/10m/100env или завершении общего задания.
