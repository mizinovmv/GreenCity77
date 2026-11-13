# Закреплённый runtime на mlrig — issue #1

Проверка относится к новому runtime и upstream 20-step zero-action rollout.
Она не подтверждает GreenChallenge, ходьбу, сбор предметов или 100 сред.

## Источники

| Компонент | Закрепление |
|---|---|
| Arena | `12dd2bd73077ac3dd842202c74b152596a806014` |
| Isaac Lab | `e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4` |
| Isaac-GR00T | `e29d8fc50b0e4745120ae3fb72447986fe638aa6` |
| Lab source VERSION / Python distribution | `3.0.0` / `28.0.0` |
| Isaac Sim | `6.2.0.0` |
| Original uv.lock SHA-256 | `f99faae8c47e4559e7d34947c30de3028cd5aaf4599a024128c026cfc826a7b2` |

`provision_mlrig_sources.sh` проверяет SHA-256 полных commit archives до
распаковки, сохраняет `SOURCE_REVISIONS` и полный `SOURCE_SHA256SUMS`,
отказывается перезаписывать runtime. Все три remote archive hashes и полный
manifest прошли проверку. ZIP с commit URL побайтово совпал по всем 1499
файлам с исходным main.zip, чей comment содержит Arena commit.
Оборванный 10 MB архив в родительском каталоге не используется.

## Воспроизведение

Runtime: `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main`.
Python: `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`.
Проверенный interpreter — CPython `3.12.14`; uv — `0.12.21`.
Скрипты запуска находятся в `/home/mmv/isaac_lab_arena/issue1-scripts/`.
Старый checkout `/home/mmv/isaac_lab_arena/IsaacLab-Arena` не менялся.

Для нового runtime, после проверки существующих remote jobs:

```bash
bash /home/mmv/isaac_lab_arena/issue1-scripts/bootstrap_mlrig_runtime.sh
```

Bootstrap работает в remote tmux, скачивает исходники по HTTPS на mlrig и
запускает setup. После подтверждённого завершения неудачной установки
повторяют только `setup_mlrig.sh`, сохраняя распакованные исходники и cache.
Скрипт защищён `flock`; пересекающийся запуск возвращает 75 и не заменяет
ссылку на предыдущий лог. Все долгие задания имеют `.log` и `.exit`.

Фактическая команда установки:

```bash
uv sync --frozen --extra dev --no-group gr00t-client
OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y .venv/bin/python \
  isaaclab_arena/evaluation/policy_runner.py \
  --policy_type zero_action --num_steps 20 cube_goal_pose
```

Почему `--frozen`: оригинальная Arena dependency-metadata override для
`gr00t==0.1.0` фиксирует только `msgpack==1.1.0`, `numpy==2.3.1`, `pyzmq==27.0.1`.
Pinned GR00T source также объявляет extras `dev` и `tensorrt`, которых нет в
lock metadata. `uv lock --check --offline -v` явно сообщает `mismatched extras`,
Requested `{dev,tensorrt}`, Existing `{}`. Это воспроизведено с uv 0.12.21 и
upstream CI/Docker uv 0.12.9, а не выводится из отсутствующей `.git` или
различия source VERSION и distribution version. Поздняя ошибка offline audit
о некэшированном `nvidia-sphinx-theme` не доказывает несовместимости.

Источник override сверён с lock, default groups не включают `gr00t-client`.
Frozen dry-run завершился 0, выбрал 421 пакет из 445 lock entries и сохранил
исходный SHA-256. User-authorized recovery использует исходный lock без новой
резолюции; GR00T policy/training extras не устанавливаются, pins не меняются.

## Устранённые сбои

- Первый setup `setup-20261113T212925Z-9094` и bootstrap
  `bootstrap-20261113T212830Z-8687` завершились 1: Git LIBERO дважды получил
  HTTP/2 CANCEL / early EOF. Launcher задаёт HTTP/1.1 только Git children,
  сохраняя caller config, не меняя `~/.gitconfig` или TLS.
- `recovery-20261113T215235Z-19785` выполнил bounded shallow fetch и проверил
  exact gitlinks OpenPI c23745b: ALOHA d1dc83afd89ded4379851257fe5d85632d31d5ec,
  LIBERO f78abd68ee283de9f9be3c8f7e2a9ad60246e95c. Следующий locked sync
  `setup-20261113T220032Z-23098` завершился 1 из-за GR00T extras freshness.
- Первый frozen install `setup-20261113T222508Z-34370` завершился 1 при сборке
  egl-probe: `/usr/local/bin/cmake` — Python entrypoint с отсутствующим cmake
  module в build isolation. Task-scoped PATH теперь выбирает `/usr/bin/cmake`
  3.28.3. Системные файлы и зависимости не заменялись.

## Hardware checker

`/home/mmv/isaac_lab_arena/logs/compatibility-fixed-issue1.log` содержит
`System checking result: PASSED`, одноимённый `.exit` содержит 0.
Sim 6.2.0.0 считает driver 580.178.04 supported (checker minimum 535.161),
обе RTX 3090 supported/active через Vulkan, 24 GB VRAM на каждой.
Отсутствие display допустимо для этой headless проверки.

Checker использует отдельный `compatibility/.venv`, original locked versions
и upstream overrides; добавлен ровно `packaging==26.0` из Arena lock.
Ранний range-checker exit 0 с отсутствующим packaging НЕ считался pass.
CloudFront GET зависал после 16 KiB; official missing loop extension 0.2.2
доставлено Range-запросами и проверено SHA-256
`91257e817051757b96a2f25dffa7bb0488f1413bd65625411bb63c635ced99e5` и ZIP CRC.
Источник: `https://d4i3qtqj3r0z5.cloudfront.net/omni.kit.loop-default-bed25b31d2661e5e.zip`.
Оно подключено только checker через `--ext-folder ~/isaac_lab_arena/kit-extensions`.
Предыдущие checker exits 137 — адресные SIGKILL builder к его зависшим
PID14432/17651/24509; это не свидетельство OOM или driver failure.
Системные драйверы, services, reverse tunnel и чужие процессы не менялись.

## Последний основной запуск

- Tmux: `green-runtime-cmake-retry-issue1`; start `2026-11-13T22:28:20Z`,
  launcher PID35801, physics PID36562.
- Log: `/home/mmv/isaac_lab_arena/logs/setup-20261113T222820Z-35801.log`.
- Script SHA-256: `b8cefbf739c373a40ff97d2070aca10219b081a8a8b215c7c05f33c358aad42e`.
- Install завершён; подтверждены Python3.12.14, Lab3.0.0/distribution28.0.0,
  Sim6.2.0.0 и import Arena из нового checkout; original lock hash сохранён.
- Physics rollout ещё выполнялся при последней проверке. Readiness не
  объявляется до `.exit=0` и `RUNTIME_VALIDATED_UTC`.

После SSH timeout сначала читать состояние, не запускать дубликат:

```bash
ssh ml-rig 'tmux capture-pane -p -t green-runtime-cmake-retry-issue1 -S -40'
ssh ml-rig 'cat ~/isaac_lab_arena/logs/setup.latest'
ssh ml-rig 'ps -p 35801,36562 -o pid,etime,args'
```

Отсутствие `.exit` требует проверки PID/лога. SSH timeout не доказывает exit.
Локально: bash syntax всех трёх launchers, Python syntax и 4 behavioral tests
прошли; Git transport regression воспроизведена на старом launcher.

Docs: [pinned native installation](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/docs/pages/quickstart/installation.rst),
[pinned setup-arena](https://github.com/isaac-sim/IsaacLab-Arena/blob/12dd2bd73077ac3dd842202c74b152596a806014/skills/user/setup-arena/SKILL.md),
[uv frozen semantics](https://docs.astral.sh/uv/concepts/projects/sync/),
[Sim6.2 Python/cache packages](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/install_python.html).
Installation guide ещё упоминает Sim6.0.1; pinned AGENTS и lock определяют6.2.0.0.
