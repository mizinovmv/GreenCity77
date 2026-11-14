# Независимая QA v2: #19 / PR #20 после R1

**PASS; передать в независимый Review.** Проверен production head
`2dd94358c4b934dab64a57a1380a7bda669a148b`, повторно прочитанный из GitHub.
Этот worker завершает отменённую QA: сообщения прежнего агента не считаются
доказательством. Ни одного нового simulator job, child agent или agent CLI не запускал.
Старый worktree и сохранённые артефакты оставлены на месте.
QA не выполняет merge, Done или независимый Reviewer approval.

## План и результаты по literal AC

| AC | Наблюдаемая проверка и результат |
|---|---|
| 1: полный freebase Green, mallet и articulated tool | PASS: пересчитаны raw contact impulses двух новых запусков на текущих production bytes. Контакт настоящих descendants руки совпадает с released=False. В обеих env 106 bodies, 53 DOF, 41 leader action, 12 mimics; finite/upright, гравитация, без фиксации базы. Robot/bench peak impulse=0. |
| 2: physical withdrawal/release ≥.5s | PASS: каждый control содержит ровно substeps 1..33, все 38 hand actors и 26 colliders на env учтены. При release проверены visual/native bounds всех links, gap>5mm, нет contact/known hold/gripper/forbidden motion. Native drive, armature и массы сверены. |
| 3: честный closed scope и отрицательные инъекции | PASS: source/controller/callback/extension/joint/native/actor/gripper inventory и manifest hashes сверены. Native writes отвергнуты; transient joint/attachment, stage pose, unknown callback и controller replacement инвалидируют boundary. Baseline восстановлен между инъекциями. Manifest остаётся self-audit-only, independent_review=False. |
| 4: selected reset и repeated queries | PASS: native env0 reset сохраняет env1 pose/report/clock; repeated report не меняется. Положительные synthetic temporal/contact regressions сохраняют соседнюю env, не добавляют dwell от чтений; 5 mutation checks красные по ожидаемым assertions, восстановленные 6 QA tests зелёные. |
| 5: воспроизводимость, capture и tests | PASS: terminal exit0, PID absence, launch/log/source/result hashes обоих запусков проверены заново; 24/24 feature tests PASS, R1 red/green, Python/JSON/shell syntax PASS. Native видео 640×480, 30fps, 106 декодированных кадров; contact/separation/dwell PNG просмотрены, hashes проверены. |

## Свежие артефакты и независимый пересчёт

Remote runs: `/home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-mallet`
и `/home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-pliers`.
Это существующие завершённые запуски на текущем R1 source, а не исторические r51/r52.
В обоих `run.exit=0`; launcher/timeout/simulator PID из файлов отсутствуют.
`SOURCE_SHA256SUMS` и `result.sha256`: все строки OK.

| Run | Controls / substeps | Raw peak hand/tool impulse env0 / env1, N s | Trailing release env0 / env1, s | Минимальный gap при release env0 / env1, mm |
|---|---|---|---|---|
| mallet | 54 / 1782 | .5611099706 / .01626753225 | .528 / .561 | 6.999850 / 5.016685 |
| articulated combination pliers | 146 / 4818 | .5488984278 / .02798462073 | .528 / .693 | 5.459666 / 5.448341 |

Mallet contact controls env0:14–24, env1:14–26.
Pliers env0:81–84,87–88; env1:78–84.
Каждое положительное событие пересчитано из actor pair и point impulse в
`substeps.jsonl`, а не из сводного passed-флага. Decode errors=0, Robot/bench
impulse=0, violations=[] на baseline всех controls обоих запусков.
Финальные result.errors содержат только намеренные post-rollout injections:
Controller entrypoint replaced и два Unreviewed runtime/callback/graph inventory.
Прямой palm contact не обязателен: засчитывается переданный импульс настоящего
finger descendant; proximity не считается touch или опорой.

`expected-source.json` независимо сверен с Git objects: 19 owned файлов
(11 production + 8 test modules) и 6 adapter файлов из PR18
`90b434d8cf40ed7580af764fab72937b0f1e3774`.
Runtime snapshots совпали с этими hashes; дополнительно совпали все 30/33
manifest sources mallet/pliers. Сам выполненный аудитор побайтно совпал с
прочитанным `issue-19-qa-v1/audit_native.py`, SHA256
`e522655c2a6f80b44ecd7586096f2ff07af242e5c4c74d00a565c643dfddeb97`.
Hashes остальных выполненных QA helper scripts также совпали с файлами этого каталога.

| Raw artifact | Mallet SHA256 | Pliers SHA256 |
|---|---|---|
| result.json | `5f01426e9478b92eb9207863ae5218d5d8c4d5cc73a08700975886b4ad0c23b2` | `ecefbf90c1da48ceb01428be41c6b7aa1c2a97134612b4ea614663a1a449e065` |
| steps.json | `d698e7e0075b210acafee1d8a80e53094daf260cdc7ba89ecd9e14623f14a689` | `663982e79a708c067512c9f48dbf2042d06bc2be929ee96a756f4b5e8b6948a7` |
| substeps.jsonl | `c255c584328eb949054bfff35c7566a2bf895f73e2e8c81214577a0a36ae49b1` | `2d06816588f3864c37a05edf23c8ef72384c61fc263f283b2f9fcc9579564852` |
| candidate.json | `6e3595e5171a983bc50e210e6b542dd9a2b5dd663f04937fe5185c2141c726cb` | `3679cbd3e9a2bba8e7696dfcec25002feae20784137cd94e2fe30c8a4f46d7fa` |
| injections.json | `7fb989096724cfc720fcf98a8bd2d409abc5018e712001a32e545a9f200a0627` | `0d9adecd62b67ab03ec1e63406214bae26d113fbe017a6677a6b46073007a212` |

Pliers capture находится в `output/` второго run:
`contact-step-0081-env0.png`, `separated-step-0130-env0.png`,
`dwell-step-0145-env0.png`; SHA256 соответственно
`732f6b7be865c7c8bd982e1ab7e24531b0df2c80101577cf4b3872ba29501b52`,
`4fcf0c9dbfad263852fb3f8ff356bac00ae41e41b08652c42dd58e8a1490548a`,
`a41d4266267d79e4927abd243dbd0316cac8bf178b84117263a74bc1657f35a0`.
`video/green_native_0000.mp4` SHA256
`fe887645fd0bb9ff941f9384851b6a74a48e7e22f55f085391887e5ac7b38fb5`.
ffprobe подтвердил 106 кадров; независимо пересчитаны 106×10 same-step poses:
max position error `1.6302289968677203e-14 m`, max rotation-matrix element error
`7.209868865265534e-7` (пороги 1e-4m / 1e-5).
Кадры показывают Green у верстака, затем отделение кисти; численную силу и gap
подтверждает ledger, не изображение. Media и raw simulation outputs вне Git
по прямому требованию пользователя; UI/browser screenshot table неприменима.

## R1: production call path, affine targets и regression sensitivity

Прочитан настоящий rollout call site и OwnedJointDriver.step frozen adapter.
Witness исполняет production call expressions по порядку с настоящими
ProfiledCertificate/OwnedJointDriver; только base certificate.valid подменён true,
а env.step заменён spy. Это component witness, не physics.

| Script SHA256 | Spy calls | env steps | Итог |
|---|---:|---:|---|
| old `14abadcfce62f896f3a9f0f3001b494714d233bfb3c59f55d17835d33a13943f` | 1 | 0 | expected red exit1 после certificate rejection |
| current `1748b6861201b762b3d595290f9224c7e37382a2a19ef6d67c427972afd74129` | 0 | 0 | green exit0, replacement не исполняется |

Old bytes независимо совпали с Git `3333366:scripts/probe_green_contact.py`.
step_with_targets вызывает checked driver один раз и берёт detached clone
term.processed_actions после этого вызова. 24-test suite включает разрешённый
однократный вызов, nonidentity scale/offset и отсутствие alias после изменения term.
В pinned Lab JointAction.process_actions выполняет raw*scale+offset/clip,
JointPositionAction.apply_actions передаёт processed_actions в joint target setter.
Offline recurrence также пересчитана: mallet53, pliers145 adjacent pairs,
max error обоих `7.450580596923828e-9 rad` при tolerance2e-7. Это не physics test.

Повторно выполнены 5 disposable mutations: neighbor temporal reset, duplicate dwell,
incomplete window, neighbor contact reset, partial-hand separation.
Каждая дала ожидаемый FAIL без import failure; clean restoration:6/6 PASS.
Initial sensitivity rerun с перепутанными CLI root/adapter завершился
FileNotFoundError до мутаций. После чтения фактического интерфейса команда исправлена;
frozen source не менялся. Старый broad-import harness failure описан в отменённой
QA; текущая feature snapshot содержит ровно8 hash-checked test modules,24tests.

## Ассеты, runtime, scope, gaps и security

Оригинальные Green assets: `/home/mmv/isaac_lab_arena/issue14/audited-v6/`.
Для обоих runs 106 native масс×2env совпали с audited USD; 105 conversion inputs
и10 outputs повторно rehashed без изменений. Геометрия, inertia, joint graph,
limits и mimic relations исходного robot не переписываются. Native drive readback
и24 rotor armatures проверены. Finger damping .01, rotor scale4, effort/speed caps
остаются simulation assumptions, не hardware ratings.
Prephysics placement/preshape и верстак — diagnostic setup; в rollout нет
root/object teleportation, attachment, scripted grasp или старой policy/runtime.

Прочитаны AGENTS.md, upstream Arena/Lab AGENTS, author-environment и текущие
production/test sources; actual Codex lane readiness ready=true, все resolved
helper skills загружены. Пользователь разрешил существующий native runtime:
Lab root VERSION3.0.0, package28.0.0, Sim6.2.0.0, torch2.11.0+cu130.
Ничего не установлено/обновлено. Runtime source manifest проверен; extraction
без Git metadata не выдаётся за live Git revision readback.
SSH resolve localhost:2222 без proxy, BatchMode access PASS. Проверены tmux,
PIDs и ресурсы: GPU0 282MiB/GPU1 431MiB на момент проверки, jobs #19 отсутствуют.
Чужие sessions и reverse tunnel не изменены. Завершённые симуляции не перезапущены.

Test-gap check: AC покрыты native checks и component tests выше. High gaps не найдены.
Необязательные material/passive диагностические режимы не сертифицированы
положительным native replay (Medium). Исполняемый project feature-map отсутствует;
шаблон verify-app не считается проверкой. Использована ordinary issue-scoped QA.
Arbitrary monkeypatch/C++ plugins/new native handles вне declared owned scope
остаются unsupported/unknown. Никакого обещания универсального SDK sandbox.

**pr-security-review: 0 retained findings.** Прочитан полный introduced production
и test diff от actual merge-base origin/main; проверены input-to-write/execution
paths, CLI/cache/reference inputs, callback/source manifests и material path.
Новых эксплуатируемых untrusted-input/auth/code-execution/data-exposure путей
не найдено. Finding и false-positive passes выполнены этим worker: прямой запрет
пользователя на детей имеет приоритет над шаблоном skill.

Source checks: 25 Python compile,5 JSON parse,3 shell bash -n; git diff --check PASS.
Это syntax checks, не physics evidence. GitHub stale baseRefOid89a636a отличается
от actual main/merge-base b4b2e70; используется настоящий Git introduced diff29files.
REST files включает inherited changes; они не выдаются за новые изменения PR.

## Handoff и команды воспроизведения

Этот QA commit добавляет только docs/audit helpers. Production и8 feature test
modules побайтно совпадают с tested SHA2dd9435; final SHA — в QA PR/issue comments.
Независимый Reviewer должен проверить окончательный head и R1.
Standing supervising policy: auto merge, max_lines0 по явному handoff пользователя;
старая checkout config400 не является новым approval gate. QA merge не выполняет.
Полные10м, pickup/carry/crate, all4 и100env этим компонентом не доказаны.

Local tests:

```sh
ssh ml-rig 'cd /home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-mallet/source && PYTHONPATH=.:/home/mmv/isaac_lab_arena/issue4/r12/source /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python -m unittest discover -s tests -v'
```

Raw audit (пересчитан заново этим worker):

```sh
ssh ml-rig 'd=/home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-mallet; python3 "$d/audit_native.py" "$d/expected-source.json" "$d" /home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-pliers'
```

R1: old-script.py должен завершиться1; source/scripts/probe_green_contact.py —0:

```sh
ssh ml-rig 'd=/home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-mallet; PYTHONPATH="$d/source:/home/mmv/isaac_lab_arena/issue4/r12/source" /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python "$d/recheck_entrypoint.py" "$d/source/scripts/probe_green_contact.py"'
```

Asset/recurrence audit: запустить audit_asset.py/audit_recurrence.py этого каталога
в pinned Python с аргументом remote run directory (и source/adapter PYTHONPATH).
Mutation rerun: remote mallet/check_sensitivity.py ADAPTER_SOURCE RUN/source;
его root CLI отличается от repo qa-v1 helper, который вычисляет root от своего пути.
Replay launchers здесь документируют выполненные команды; не запускать их поверх
существующих output dirs. Сначала проверить jobs; новые launches только в isolated
remote tmux/log/exit, если действительно нужен новый physics witness.
