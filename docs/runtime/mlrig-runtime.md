# Закреплённый runtime на mlrig — issue #1

Цель этой проверки — установка новой Arena и короткий upstream zero-action
rollout. Это не проверка GreenChallenge, ходьбы, сбора предметов или 100 сред.

## Источники и версии

| Компонент | Закрепление |
|---|---|
| Arena | `12dd2bd73077ac3dd842202c74b152596a806014` |
| Isaac Lab | `e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4` |
| Isaac-GR00T | `e29d8fc50b0e4745120ae3fb72447986fe638aa6` |
| Lab root VERSION | `3.0.0` |
| Lab Python distribution | `28.0.0` |
| Isaac Sim в uv.lock | `6.2.0.0` |
| uv.lock SHA-256 | `f99faae8c47e4559e7d34947c30de3028cd5aaf4599a024128c026cfc826a7b2` |

Полные архивы проверены локально SHA-256, `unzip -t` / `gzip -t` и полной
распаковкой. Скрипт provisioning содержит ожидаемые SHA-256 трёх архивов;
после распаковки создаёт `SOURCE_REVISIONS` и `SOURCE_SHA256SUMS`.
ZIP с commit URL имеет другой корневой каталог, чем исходный main.zip;
содержимое всех 1499 файлов побайтово совпало с исходным ZIP, чей comment
содержит закреплённый Arena commit. Используется только commit URL.

## Запуск и повторное подключение

Исходники: `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main`.
Интерпретатор после успешного sync: `.venv/bin/python` в этом каталоге.
Скрипты: `/home/mmv/isaac_lab_arena/issue1-scripts/`.
Старый checkout `/home/mmv/isaac_lab_arena/IsaacLab-Arena` не изменяется.
Оборванный 10 MB архив в родительском каталоге не используется.

Перед запуском проверены remote tmux и процессы: найдена только посторонняя
сессия `voice-vad-gpu`; установщиков не было. `uv 0.12.21`, две RTX 3090
24576 MiB, driver `580.178.04`, свободно 83 GiB. Системные драйверы,
посторонние процессы и reverse tunnel не менялись.

Команда в отдельной remote tmux-сессии `green-runtime-issue1`:

```bash
bash /home/mmv/isaac_lab_arena/issue1-scripts/bootstrap_mlrig_runtime.sh
```

Bootstrap скачивает архивы непосредственно по HTTPS на mlrig, проверяет их,
распаковывает отдельный runtime и запускает `setup_mlrig.sh`:

```bash
uv sync --locked --extra dev
OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y .venv/bin/python \
  isaaclab_arena/evaluation/policy_runner.py \
  --policy_type zero_action --num_steps 20 cube_goal_pose
```

`setup_mlrig.sh` проверяет контрольные суммы исходников, Lab VERSION,
версию установленного Lab, Sim6.2 и импорт Arena из нового checkout.
В лог записываются абсолютный Python executable, версия Python, хеш lockfile,
ревизии, команды и результат. Установка защищена `flock`; повторная попытка
возвращает 75 и не заменяет ссылку на предыдущий лог.

После SSH timeout сначала прочитать состояние, не запускать установку заново:

```bash
ssh ml-rig 'tmux capture-pane -p -t green-runtime-issue1 -S -40'
ssh ml-rig 'cat ~/isaac_lab_arena/logs/bootstrap.latest; cat ~/isaac_lab_arena/logs/setup.latest'
ssh ml-rig 'ps -eo pid,etime,args | grep -E "uv sync|setup_mlrig|bootstrap_mlrig"'
```

Каждому `bootstrap-*.log` и `setup-*.log` соответствует `.exit` с числом.
Отсутствие `.exit` требует проверки PID и лога. Успешная установка требует
`setup-*.exit = 0` и `RUNTIME_VALIDATED_UTC`, а не только живой tmux.
Сохранённый dead pane позволяет прочитать завершение сессии.

## Реальные наблюдения

- `2026-11-13T21:28:30Z`: bootstrap PID `8687` запущен в remote tmux.
- Лог: `/home/mmv/isaac_lab_arena/logs/bootstrap-20261113T212830Z-8687.log`.
- `2026-11-13T21:29:25Z`: все три remote SHA-256 совпали; provisioning
  и полный `SOURCE_SHA256SUMS` прошли. Installer PID `9094`, uv PID `9144`.
- Setup log: `/home/mmv/isaac_lab_arena/logs/setup-20261113T212925Z-9094.log`.
  `uv sync --locked --extra dev` создал `.venv`, выбрал CPython `3.12.14`
  и загружает pinned git dependencies. `.exit` ещё отсутствует.
- Import и rollout пока не подтверждены; статус readiness остаётся непроверенным.

Таблица [требований Sim6.2](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html)
указывает tested driver595.58.03 и GPU4080. Это риск для имеющегося
580.178.04 / RTX3090, но не доказательство отказа: нужен реальный запуск.
Нельзя выдавать успешный dependency sync за проверку совместимости.

## Источники процедуры

- [Pinned installation guide](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/docs/pages/quickstart/installation.rst): native uv, EULA и 20-step rollout.
- [Pinned setup-arena skill](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/skills/user/setup-arena/SKILL.md): native route и readiness evidence.
- [uv sync](https://docs.astral.sh/uv/concepts/projects/sync/): `--locked` запрещает изменение lockfile.

В installation guide остался Sim6.0.1; закреплённые AGENTS и lockfile
определяют Sim6.2.0.0. Lockfile и зависимости не редактируются.
