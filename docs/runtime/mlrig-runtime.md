# Isaac Lab 3 runtime на mlrig — Build #1

Подтверждён **Arena `cube_goal_pose`, zero_action, 20/20 физических шагов,
exit 0** на GPU0. Это проверка runtime, не выполнение GreenChallenge/100 сред;
за 20 шагов не завершён ни один episode, поэтому zero/NaN episode metrics
не используются как свидетельство успеха задачи.

| Компонент | Подтверждённое значение |
|---|---|
| Arena source | `12dd2bd73077ac3dd842202c74b152596a806014` |
| Isaac Lab source | `e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4` |
| Isaac-GR00T source | `e29d8fc50b0e4745120ae3fb72447986fe638aa6` |
| Lab root VERSION / distribution | `3.0.0` / `28.0.0` |
| Isaac Sim / Python / uv | `6.2.0.0` / `3.12.14` / `0.12.21` |
| Original uv.lock SHA-256 | `f99faae8c47e4559e7d34947c30de3028cd5aaf4599a024128c026cfc826a7b2` |

Runtime: `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main`.
Interpreter: `.venv/bin/python` внутри runtime; Arena import разрешается в
`isaaclab_arena/__init__.py` этого checkout. Старый checkout и старый runtime
не использовались. Полные архивы проверены SHA-256 до распаковки;
`SOURCE_SHA256SUMS` проверяет все оригинальные файлы, `SOURCE_REVISIONS` — pins.
Оборванный 10 MB архив в родительском каталоге не используется.

## Воспроизведение и локальные ассеты

Все скрипты запускаются на mlrig; долгие задания — в отдельной remote tmux.
`bootstrap_mlrig_runtime.sh` получает commit archives по HTTPS на самом rig,
проверяет их и отказывается перезаписывать существующий runtime.
После подтверждённого terminal exit повторяют только `setup_mlrig.sh`.
`flock` отклоняет overlapping installer с exit 75, сохраняя предыдущий лог.

```bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
.venv/bin/python /path/to/repo/scripts/cache_arena_smoke_assets.py
ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets \
  bash /path/to/repo/scripts/setup_mlrig.sh
```

Cache helper копирует **те же** официальные Table, DexCube, Franka Legacy и
Stand из `https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.2/`,
рекурсивно сохраняя относительные references, textures и исходные bytes.
29 файлов, 86 MiB; SHA-256 и source URL каждого — в
`/home/mmv/isaac_lab_arena/runtime-smoke-assets/manifest.json`.
Все четыре USD composition открылись локально без ошибок, с геометрией и bounds.
Это полноценный cache исходных ассетов, не placeholder/rootfile без dependencies.
Root instanceable table SHA: `479ed8fd374d8eafdedf3ca3b9d0d5981ffc6d5c5016929347f748be93d5df17`.
Cache log/exit: `/home/mmv/isaac_lab_arena/logs/asset-cache-issue1.{log,exit}`, exit 0.
Cache/root environment задан только нашему процессу; другие jobs не менялись.

## Точная установка и smoke

`uv sync --frozen --extra dev --no-group gr00t-client` устанавливает 421 пакет
из исходных 445 lock entries. Lock не регенерировался, pins не обновлялись.
`--locked` требовал новую резолюцию из-за unused GR00T extras `{dev,tensorrt}`:
Arena dependency-metadata override содержит только три клиентских зависимости,
lock extras пусты. Это подтверждено с uv 0.12.9 (upstream CI/Docker) и 0.12.21.
Original override сверён с lock, frozen dry-run exit 0 сохранил SHA-256;
GR00T policy/training extras не устанавливаются. Offline cache miss
`nvidia-sphinx-theme` не трактовался как dependency incompatibility.

Launcher выбирает native `/usr/bin/cmake` 3.28.3: прежний `/usr/local/bin/cmake`
Python-entrypoint падал в isolated egl-probe build. Только task PATH изменён.
Git children используют HTTP/1.1 после реальных HTTP/2 CANCEL/early EOF;
caller Git config, `~/.gitconfig`, TLS, drivers, services и tunnel не менялись.

Smoke выполняет оригинальный policy_runner через runpy с unbuffered/importtime
и faulthandler (stack-only каждые 60 s), deadline 600 s + kill-after 15 s.
Аргументы: `--policy_type zero_action --num_steps 20 --device cuda:0`,
`--kit_args=--/renderer/multiGpu/enabled=false --/renderer/multiGpu/activeCudaGpus=0,`,
`cube_goal_pose`; `CUDA_VISIBLE_DEVICES=0`. Сцена и zero-action policy не заменены.
Actual argv/root и полный source/version record записаны в лог.

## Реальное evidence

- Tmux: `green-runtime-cached-smoke-issue1`, launcher PID63990,
  start `2026-11-13T23:14:39Z`.
- Log: `/home/mmv/isaac_lab_arena/logs/setup-20261113T231439Z-63990.log`.
- Exit: `/home/mmv/isaac_lab_arena/logs/setup-20261113T231439Z-63990.exit` = `0`.
- Лог содержит `Steps: 100% ... 20/20` и
  `RUNTIME_VALIDATED_UTC=2026-11-13T23:14:51Z`.
- Hardware: `compatibility-fixed-issue1.log` явно `System checking result: PASSED`,
  одноимённый `.exit=0`; driver580.178.04 и обе RTX3090 supported, Vulkan active.
  В checker добавлен ровно original locked `packaging==26.0`.
- Первый smoke PID36562 остановлен builder адресным SIGTERM (exit143) для
  диагностики. Следующий timeout exit124 локализовал ожидание remote table
  в `Usd.Stage.Open`; curl/root/dependency inspection подтвердили transport/cache
  проблему. После полного cache тот же Arena example прошёл 20 шагов.
- Старые checker exits137 — deliberate builder stops; не OOM/driver failure.

Перед любым повтором читать `logs/setup.latest`, соответствующий `.exit`,
remote tmux и PIDs. SSH timeout или faulthandler stack timeout не доказывает exit.
Simulation outputs, assets и caches остаются вне Git.

Повторная проверка полного source manifest после sync: `SOURCE_MANIFEST_UNCHANGED`.
SHA-256 реально выполненных файлов (совпадают с этим PR):
- setup: `8d3af7867ec55ead2a8ca8ab9257d765f8ea055bca8a058b226fff7eae2ef001`;
- cache helper: `fa251805bfcecba7dd239716c08ade7a9475dfc4e231159f8bbe4a52099b4472`;
- cache manifest: `f9848ebf43e53085f04b5613e750ccce280593d860c977390b6185db755a764c`.

Проверки source: bash syntax трёх launchers, Python syntax helper/tests/embedded
blocks, 4 behavioral tests; Git transport regression прошла red→green.
Docs: [pinned setup](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/skills/user/setup-arena/SKILL.md),
[native installation](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/docs/pages/quickstart/installation.rst),
[uv frozen](https://docs.astral.sh/uv/concepts/projects/sync/).
Guide упоминает Sim6.0.1; pinned AGENTS/lock определяют6.2.0.0.
