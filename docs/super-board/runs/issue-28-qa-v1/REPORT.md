# Независимый QA #28 — PASS, передать в Review

Дата: 2026-11-15. Проверен product head
`291d5d149604c04772357c0e30d831e82ca965e4`, PR
https://github.com/mizinovmv/isaac-lab-arena/pull/32, база `origin/main=e72b62e`.
QA добавляет только тесты и этот воспроизводимый аудит. Исполняемые симулятором
файлы не изменены. Независимый Review ещё обязателен; merge/Done не выполнялись.
#29 не запускался. Factory-задача и 100-env результат остаются незавершёнными.

## Метод и readiness

Прочитаны AGENTS.md, все пять AC текущего issue28, PR body, все issue/PR
comments, 12 review threads (pagination complete, без человеческих запросов),
10 file author notes и 2 inline notes, docs/green-on-wheels.md и весь Builder
REPORT, включая continuation и сохранённый partial. Старый checkout
`t3-a123f9c7-2fe00d72cc6bc749` использован только для чтения REPORT.

Фактическая readiness этого Codex checkout:

```bash
python3 .claude/bin/super-board-skills-ready.py --root "$PWD" --host codex \
  --cards /tmp/green-wheels-qa28-cards.json --lane qa
python3 .claude/bin/super-board-verification-ready.py --config \
  /root/.t3/projects/isaac-lab-arena/.claude/super-board/configs/isaac-arena.json
```

Обе PASS. Загружены resolved SKILL.md: `.agents/skills/super-board`,
`.agents/skills/super-qa`, `.agents/skills/pr-security-review` этого checkout;
`/root/.codex/skills/{tdd,diagnosing-bugs,verification-before-completion,testing-strategy,code-review}/SKILL.md`.
Fallbacks отсутствуют; conditional ask-matt/vitest/playwright не применимы.
Дополнительно прочитан `/root/.codex/skills/ml-rig-ssh/SKILL.md`.
Security и обе оси code-review выполнены самостоятельно: явное указание
пользователя запрещает дочерних агентов и имеет приоритет над skill.
Точки тестирования заданы поручением: публичные motor/rolling predicates,
native readback/trace и selected-reset snapshots.

Project verification: прочитан `super-qa/references/project-verifier.md`;
реального project feature-map/verifier нет, найден только starter template.
Он не засчитан как пройденная проверка. Использованы AC-specific проверки ниже
и все три verify_commands из авторитетной root-конфигурации (auto/cap0).

## SSH и происхождение runtime

`ssh -G ml-rig`: localhost:2222, IdentitiesOnly=yes, без ProxyJump;
BatchMode probe PASS. До любой возможности запуска проверены tmux, ps,
nvidia-smi и df: GPU0 282 MiB/0%, GPU1 460 MiB/0%, свободно 115 GiB.
Процессы #28 отсутствовали; PID1092883 и1093572 терминальны. Чужие tmux,
процессы и tunnel не изменялись. Новая симуляция не потребовалась: сохранённые
полные native traces/readbacks покрывают AC, все 19 runtime-файлов совпадают.
QA выполнил новый независимый пересчёт, а не повторил Builder result flags.

Проверен текущий runtime SOURCE_SHA256SUMS: PASS. SOURCE_REVISIONS:
Arena `12dd2bd73077ac3dd842202c74b152596a806014`,
Lab `e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4`.
Lab root VERSION=3.0.0; installed metadata isaaclab=28.0.0,
isaacsim=6.2.0.0; lockfile Sim6.2.0.0. Dependencies не обновлялись.
Прочитаны pinned author-environment SKILL.md и spawn_ground_plane implementation.

Данные получены с `/home/mmv/isaac_lab_arena/issue28/runs/` через SSH:
v9, v11-plus, v12-minus, v13-plane, v14-plane, v15-final-two, v16-final-one.
Raw/meshes/videos остаются вне Git. Каждый final run содержит исходники,
source.sha256, command, PID, start/end, run.log, exit.status=0 и native video.
v15:21:57:03–21:57:45 UTC. Наличие exit artifact подтверждено независимо от SSH.
Оба видео960×720,34 frames; кадр v15 на .32 s просмотрен: полный Green,
видимые колёса и пол, без опоры корпуса. Это диагностическая запись, не RL.
UI screenshot matrix неприменима; симуляционные изображения в Git не добавлены.

## Все пять AC

| AC | Проверка и наблюдение | Вердикт |
|---|---|---|
| 1 | Матрица published/Green/assumption/unverified и staged recipe есть. Официальная статья Boston Dynamics проверена непосредственно. Пределы stock ankle_pitch Y[-1.221,.872], ankle_roll X[-.436,.436] подтверждены pinned URDF и native limits. Дополнительные continuous Y hubs явно обозначены модификацией; ratings — SIM assumptions. | PASS |
| 2 | Независимый audit.py сравнивает каждый исходный mass/COM/full inertia/limit с hash-pinned converted URDF и native buffers;110 bodies/55 DOFs/freebase, масса85.828138418 kg. Добавленные wheel2 kg/I=(.0168,.0324,.0168), adapter.5 kg/box inertia и COM=0 совпадают. Штатные106 bodies/53 DOFs сохранены. Native joints/коллайдеры и физическое качение подтверждены. | PASS |
| 3 | Из raw пересчитаны applied torque, power и signed mechanical work каждого substep обоих articulations. ±30 Nm,20 rad/s,150 W motoring envelope соблюдены; overspeed сохраняет ограниченное торможение. Импульс .061699495 против .061728395 rad/s (ошибка .047%), speed>18 к step149 и <-18 к step300. Native NaN rejection и табличные ±999 commands присутствуют в исполняемом source. Новые негативные unit witnesses и мутации ниже. | PASS |
| 4 | Полные1/2-env traces:683 substeps, finite, каждым колесом659 loaded-rolling samples, результат ниже. Независимый пересчёт всех13 reset-neighbor полей: нулевая разница; selected wheel q сбрасывается в0. Global fall stop не изменён, denominator не сокращён. Все три наблюдаемые среды завершились untrained_fall. | PASS |
| 5 | Все19 executed blobs и оба профиля сверены с Git и snapshot bytes, исходный URDF hash f7a8e1b4…1086f2 проверен. Launcher/runtime hashes, PID/log/exit/video есть; factory/WBC/assets/dependencies отсутствуют в diff.104 source tests/9 skip, syntax и configured verification PASS. Отчёт QA опубликован; Review остаётся обязательным следующим gate. | PASS для QA; Review pending |

Нативная freebase/gravity проверка опирается на native is_fixed_base=false,
неизменённый spawn исходного Green, отсутствие gravity-disable/root fixture,
свободное падение высоты на .300 m и физические скорости. В measurement
root-write methods заблокированы guard_root; снятие guard только перед
явным selected reset после trace. Нет внешних root forces, state playback,
runtime pose writes, random actions или fixture корпуса. BenchWorldFixture
принадлежит только отдельному Bench в4 m от Green; механические adapters
созданы до physics и не меняются в ходе drive.

## Независимый rolling/контактный пересчёт

`audit.py` не импортирует product predicates: из native xyzw quaternion заново
восстанавливает axle, нижнюю точку цилиндра, затем v+omega×r и горизонтальный
slip; проверяет Fz>5, speed>.02, slip<.5speed, |axle_z|<.1 для каждого wheel/env.
Сопоставлены torque/power/work и literal analytic impulse, native model и reset.

| Run/env | Samples L/R | Медиана speed L/R, m/s | Медиана Fz L/R, N | Медиана slip/speed L/R |
|---|---|---|---|---|
| v15/0 |659/659|1.05895/1.05906|351.884/351.837|.000672/.000585|
| v15/1 |659/659|1.05920/1.05897|352.336/352.423|.000837/.000576|
| v16/0 |659/659|1.05889/1.05906|350.588/351.342|.000751/.000501|

Loaded native q возрастает примерно .01913→5.013 rad. Максимальная ошибка
независимого восстановления slip <2.94e-7 m/s. Это реальное вращение/качение,
а не доказательство, выведенное только из переноса root. На683 ms во всех
средах потеря высоты>.300 m: это ожидаемая остановка необученного diagnostic,
не устойчивая езда и не policy success. Обучение/железо/Atlas exact code не заявлены.

v11-plus и v12-minus **точно** совпадают с соответствующими средами v9 на749
общих шагах по wheel poses, q, force norm и velocities. В v9 ещё нет force-vector
telemetry; равенство векторной силы с v9 не утверждается. Clone count не объясняет
разницу траекторий. v13 сохранён как FAIL: настоящий `/World/Ground/geometry/mesh`
имеет тип Cube. В v14/v15/v16 `/World/Ground/GroundPlane/CollisionPlane` имеет
тип Plane с PhysicsCollisionAPI и collisionEnabled=True. Cached ground USD
SHA256=`8d86d2473acd68f6e4f3763c52347eee283b521303c56d29b8bd733c72811636`
сверен на mlrig; есть отдельный видимый mesh на том же уровне, а не опора робота.

v13→v14 startup q/dq/targets/root-state побитово равны. Robot native materials,
contact offsets и rest offsets побитово равны; wheel native .8/.8/0 отдельно
подтверждены v15. Stock material .5/.5/0; floor без explicit material binding,
physics_material=None сохраняет runtime default. Native material getter для
статического пола отдельно не записан: вывод о нём основан на USD bindings и
pinned spawner/default, а не на выдуманном readback. Профиль во всех четырёх
запусках имеет SHA25604e648d1…f8f8. Run-source diff: ground selection,
initial-only translation option, дополнительная telemetry/reset audit и более
строгий gate; dt, solver, joints, drive probes и fall stop не изменены.
Корректно говорить «тот же robot/control/solver/profile, другой реальный floor
collider». Буквальная «неизменная физика контакта» неверна: Cube→Plane является
контролируемым изменением геометрии. Внутренний механизм ошибки PhysX не установлен.

## Тесты, test-gap flow и security

Unit ledger: AC1 `SourceTests:92`, AC2 profile/axis tests:92/106;
AC3 `MotorTests:7/20/36`; AC4 `RollingTests:44/55/61/78`; AC5 syntax/hash audit.
Native/integration для AC1–4: `green_wheels/run.py` audit_model:311, motor:180–246,
trace:250, reset:270–298; независимый replay `audit.py`. Для AC5 source binding
и unchanged diff. Browser/component/e2e web: n/a, приложение — native simulator.
Unit fixtures не засчитаны как доказательство реального Green: для этого
использован URDF SHA и native readback. Непокрытых High AC нет.

QA добавил exact-boundary rolling test (Fz=5, speed=.02, slip=.5speed,
|axle_z|=.1 должны отказать) и literal150 W/negative overspeed/invalid rating test.
Проверена red/green чувствительность, без коммита мутаций:

- Fz `>`→`>=`: FAIL нового strict-threshold test.
- Fz→force norm: FAIL lateral-load witness.
- per-wheel count→sum: FAIL counter-borrowing witness.
- positive torque envelope→constant30: FAIL envelope и нового150 W witness.
- После восстановления всех исходников9 wheel tests PASS; полный suite104
  tests,9 skipped,PASS (95 выполнены). Skip — native-dependent suites без Kit
  на локальном host; они не подменяют использованные реальные remote traces.

Test gaps (not written): Medium — не весь Cartesian product параметров профиля;
нет hardware motor/thermal/battery модели, terrain robustness и долгого balance
test. Последние пункты явно вне #28 и не превращены в acceptance этого PR.
Reset unit witness использует обобщённые массивы, а реальные13 полей проверены
replay; продолжение после selected reset не заявляется как новый episode rollout.

`pr-security-review: 0 findings`. Просмотрен полный diff origin/main...HEAD,
потоки CLI/env→paths/subprocess, JSON/XML inputs, source snapshot/launcher,
USD construction. CLI/env доверены владельцу rig; нет нового сетевого endpoint,
auth/tenant boundary, eval/pickle, привилегированного shell или credentials.
После самостоятельного false-positive filter нет конкретного exploit path с
confidence≥.8. Standards: focused wheel-only diff, установленный cap0 соблюдён;
Spec: все пять AC имеют проверяемые доказательства, hardware/RL claims отсутствуют.

## Команды для Reviewer

```bash
python3 -m unittest discover -s tests -v
bash -n scripts/run_green_wheels.sh
bash -n scripts/setup_mlrig.sh
python3 -m py_compile green_wheels/*.py scripts/prepare_green_robot.py \
  tests/test_green_wheels.py docs/super-board/runs/issue-28-qa-v1/audit.py
python3 -m json.tool configs/green_wheels.json > /dev/null
python3 -m json.tool configs/green_factory_collect.json > /dev/null
git diff --check origin/main...HEAD
```

Raw replay (assets/outputs только scratch; каталог RAW должен содержать named runs):

```bash
ssh ml-rig 'tar -czf - -C /home/mmv/isaac_lab_arena/issue28/runs v9 v11-plus v12-minus v13-plane v14-plane v15-final-two v16-final-one' > /tmp/qa28-native.tar.gz
mkdir -p /tmp/qa28-native
tar -xzf /tmp/qa28-native.tar.gz -C /tmp/qa28-native
scp ml-rig:/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf /tmp/qa28-green.urdf
python3 docs/super-board/runs/issue-28-qa-v1/audit.py /tmp/qa28-native "$PWD" /tmp/qa28-green.urdf
```

Новый native run при необходимости — в remote tmux, после повторной проверки
jobs/GPU/disk, с новым GREEN_RUN_ROOT, команда Builder REPORT для1/2 env.
QA replay уже проверил terminal native evidence обеих размерностей; static
suite не объявлен physics validation. После QA commit оба remote
final-head-verification.json перепривязываются к QA head только при совпадении
всех19 executed source hashes; Builder binding сохраняется отдельно.
