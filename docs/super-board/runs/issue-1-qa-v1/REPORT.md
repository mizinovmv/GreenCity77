# Независимая QA issue #1 / PR #9

Исходный проверенный product head: `f65aa3ef544f24f49cc705067619f536e65c44f2`.
Вердикт: **PASS, 4/4 literal AC**, передать Review. Изменений продукта нет;
QA добавляет CLI-тесты и текстовые свидетельства. Проверка относится только к
готовности runtime. GreenChallenge, ходьба, сбор предметов и 100 сред здесь не проверялись.

| Literal AC | Независимая проверка | Результат |
|---|---|---|
| Source revisions Lab/Arena и VERSION | SHA-256 всех трёх архивов; побайтовое сравнение 1488 Arena, 4553 Lab, 203 GR00T regular files с установленными исходниками; symlink targets; полный source manifest после QA | PASS; Lab root 3.0.0, distribution 28.0.0 |
| Sim из lock; Arena из нового checkout | Runtime Python 3.12.14, import path, metadata; исходный lock SHA; frozen offline dry-run | PASS; Sim 6.2.0.0 / Arena 0.3.0 / Torch 2.11.0+cu130; 421 packages, would make no changes |
| Короткий rollout exit 0; команда/версии/лог | Собственная remote tmux `green-qa1-independent`, original runner/zero_action/cube_goal_pose, GPU0, deadline; последовательные progress updates от 0/20 до 20/20 | PASS; 2026-11-13T23:34:43Z–23:34:55Z, exit 0 |
| Remote tmux, exit-status, защита от дубликатов | До запуска inspected tmux/PIDs/GPU/setup.latest и terminal builder exit; локальные lock/exit тесты; реальные проверенные архивы с временным HOME | PASS; existing-root exit73, occupied provision lock exit75; setup overlap exit75 без замены предыдущих evidence |

## Повторяемые команды

Локально (без GPU, сети и установки):

```bash
python3 -m unittest discover -s tests -p 'test_runtime*.py' -v
python3 docs/super-board/runs/issue-1-qa-v1/sensitivity.py
```

Результат: 9/9, включая 5 новых независимых негативных/CLI-тестов.
Пять мутаций только в temporary copies обнаружены: удаление source hash gate,
принятие неверной Lab version, замена frozen на locked, потеря failure exit,
удаление archive hash gate. Product scripts не мутировались.
`syntax.txt`: три launchers, QA launcher, Python и embedded blocks, read-only JSON.

На mlrig после обязательного просмотра jobs:

```bash
/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python \
  /home/mmv/isaac_lab_arena/issue1-scripts/qa1-audit.py
```

Exact launch script: `smoke-launcher.sh`, запускался через `tmux new-session -d
-s green-qa1-independent`, PID77163. Это smoke segment из setup launcher;
`uv sync` не выполнялся. Полный remote log и exit:
`/home/mmv/isaac_lab_arena/logs/qa1-independent-20261113.{log,exit}`.
После завершения PID отсутствует, tmux session автоматически закрылась;
exit проверен по артефакту, а не по SSH status. `runtime-evidence.txt` содержит
точный argv, versions, progress и terminal result. Симуляционные outputs и
полный importtime log остаются на rig.

## Исходники, dependency recovery и кэш

Original lock SHA: `f99faae8c47e4559e7d34947c30de3028cd5aaf4599a024128c026cfc826a7b2`.
Original GR00T dependency-metadata содержит только msgpack1.1.0, numpy2.3.1,
pyzmq27.0.1; это совпадает с lock. `gr00t-client` — отдельная optional group;
для zero_action она не нужна. Frozen recovery не исправляет metadata и не
обновляет lock. Независимый `uv sync --frozen --extra dev --no-group gr00t-client
--dry-run --offline` проверил installed environment без изменений. Исторический
freshness mismatch dev/tensorrt не воспроизводился новой установкой.
Scoped HTTP/1.1 сохраняет caller Git config; native CMake PATH меняет только
дочерний процесс. Никаких reinstall, driver, tunnel или global permission changes.

`source-cache-audit.txt`: все 29 cache files / 89268061 bytes совпадают с SHA,
размерами и official S3 URL mapping. Все authored asset paths и structural
references повторно прочитаны через Sdf и совпадают с manifest. URL closure
полная; bare MDL модули существуют в установленном Isaac Sim. Четыре original
USD composition открылись без composition errors, с meshes 2/1/22/2 и непустыми
bounds. Root table digest совпадает с закреплённым digest. Helper не переписывает
USD: относительная структура сохраняется, ISAACSIM_ASSET_ROOT меняется только
для smoke process. Остальные S3 bytes закреплены локальным provenance manifest,
а не immutable upstream revision; это cache для runtime smoke, не SimReady task.

Независимо просмотрен новый HTML report: 0 episodes, empty JSONL и
`No results recorded yet`. Empty/NaN episode metrics ожидаемы для 20 steps;
они не являются task success. Исходный policy_runner побайтово совпадает с
проверенным archive, zero_action сцена не подменялась.

## Security и test gaps

`pr-security-review: 0 findings`. Полный product diff к main просмотрен:
archive extraction ограничена SHA-256 проверенными известными источниками;
пользовательские CLI/env values считаются доверенными. Нет нового auth/network
service boundary, секретов, TLS bypass или подтверждённой injection/path traversal.
Security review выполнен самостоятельно согласно запрету пользователя на children.

Все AC имеют observable runtime/CLI witnesses; High gaps нет. Test gaps (not
written): medium — downloader retry/partial-file interruption и native MDL
renderer resolution не покрыты отдельными fault-injection tests; composition
и реальный штатный rollout прошли. Физические scoring/reset/isolation tests
относятся к robot/scene/control cards, которых этот PR не меняет.

Скриншоты не применимы: CLI/runtime-only AC, website/auth setup не выполнялись.
Readiness qa resolved; upstream pinned installation/setup-arena/author-environment
прочитаны с rig. Первая версия audit harness ошибочно читала archive symlink как
regular file; ошибка сохранена в `audit-harness-initial-error.txt`, затем harness
исправлен, все archive checks заново прошли. Это не product defect. Исторические
Builder logs с HTTP2/lock/CMake/asset timeout сохранены на mlrig без изменений.
