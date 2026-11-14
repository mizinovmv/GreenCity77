# Green: нативный свет и портретная запись (#23)

Это предварительный непрерывный тест настоящей ходьбы GreenChallenge, а не
готовый заводской эпизод. Полный сбор четырёх инструментов, handoff и 100 сред
не подтверждаются этим видео. Монтаж не скрывает падения и не заменяет движения.

## Воспроизведение на mlrig

Использовать готовый pinned runtime
`/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`:
Arena `12dd2bd73077ac3dd842202c74b152596a806014`, Lab
`e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4` (root VERSION 3.0.0,
metadata 28.0.0), Isaac Sim 6.2.0.0. Ничего не обновлять.

Перед запуском: `tmux list-sessions`, `ps` для прежнего собственного PID,
`nvidia-smi`, `free -h`. Не запускать вторую свою запись до завершения первой.
При потере SSH проверить PID, лог и `exit.status`, не перезапускать вслепую.

Скопировать каталог `green_presentation`, JSON и launcher на mlrig, сохранив
структуру репозитория. Например, в `/home/mmv/isaac_lab_arena/issue23/presentation-code`.

```bash
# Только новый каталог результата; команда выполняется на mlrig.
tmux new-session -d -s green-hero-issue23-NEW \
  'GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue23/runs/hero-NEW bash /home/mmv/isaac_lab_arena/issue23/presentation-code/scripts/run_green_presentation.sh'
```

Launcher:2 env, seed 17/43,2 s zero navigation + 5 s ходьбы, velocity 0.5 m/s,
350 controls, dt 0.001, decimation 20. RTX: физический GPU 0 через UUID,
логический cuda:0; multiGPU выключен. Резерв 8 GiB, запуск разрешён только при
used+8192<20480MiB; OMP/OPENBLAS/MKL=2; timeout 1800 s.

`pid` указывает timeout supervisor, `native.pid` — Python процесса. Доказательства:
`run.log`, `exit.status`, `start.utc`, `end.utc`, `source.sha256`,
`physics-handoff.json`, `wbc-provenance.json`, `configuration-audit.json`,
`presentation.json`, `wbc-result.json`, `wbc-trace.jsonl`, `video/*.mp4`.
Снимок исходников и все медиа остаются вне Git, включая неудачные запуски.

Контроллер импортируется из отдельного неизменяемого снимка r69:
`/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/source/green_locomotion`.
Launcher копирует его в собственный run directory; pinned runtime и checkout#5
не изменяются. Dependency:
`/home/mmv/isaac_lab_arena/issue5/dependency-green-20261114T000149Z-100032`.
Авторизованная ONNX SHA256:
`2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75`.
Никаких изменений геометрии, масс, inertia, суставов, приводов или controller weights.
Все исходные root-write guards и контактные gates WBC сохранены.

## Свет и камера

`configs/green_presentation.json`: мягкий нейтральный dome, тёплый направленный
key, прохладный fill и бирюзовый rim. `DistantLightCfg.angle` смягчает тень.
Положение камеры задано относительно настоящего root; native asset tracking
следует за роботом. Изменяется только внешний вид существующего пола.

Два настоящих NVIDIA SimReady верстака — фон за проходом на y=2.5 m. Исходный
package `furniture_workbench_standard_e01`, root
`simready_usd/sm_furniture_workbench_standard_e01_01.usd`, dataset revision
`7879e0e50423290300ac20ecd6e727325f680b60`. Поворот 90° вокруг Z, масштаб 1.
Объекты добавляются через `{ENV_REGEX_NS}`, поэтому размещение сохраняется
при сдвиге origin каждой среды. Исходные bounds до поворота: x[-.276,.257], y[-.766,.766], z[0,1.384]m.
PhysX/Newton/MuJoCo варианты отключены. Этого недостаточно: у исходного USD
сохраняются нейтральные rigid/collision/joint API. Поэтому отдельный spawn adapter
явно выключает их, снимает ArticulationRootAPI только у фоновых копий и проверяет
отсутствие активной физики до клонирования. Результат и world bounds записываются
в `background-*.json`. Верстаки не являются физическими опорами или рабочим
столом задания. Исходный root SHA256:
`7956014afcc1746716a19a233fc14ba3af04fd71b1785da899b85bf55d045347`. NVIDIA SimReady Assets, CC-BY-4.0,
https://huggingface.co/datasets/nvidia/simready-assets . Геометрия не менялась.

Для полного factory episode использовать тот же `apply_profile` после получения
конечной Lab cfg и перед `launch_simulation`. Scene#3 имеет имена `floor`/`light`:

```python
apply_profile(cfg, profile, video_dir, floor_name='floor', light_name='light',
              robot_name='robot', include_background=False)
```

Это сохраняет настоящие factory assets/placement/colliders/seed/reset/task.
Для съёмки манипуляции выбирать другой camera eye/lookat в том же профиле,
сохраняя стопы, рабочий стол и crate в кадре. Нативное применение к полному
заводскому эпизоду ещё требует проверки после интеграции Scene#3/#5.

## Временная шкала и экспорт

Нативный recorder захватывает каждый второй 20 ms control: 25 fps; кадр i
(нумерация с0) соответствует физическому времени `(i+1)*0.04s`.
Первый кадр — 0.04 s, 175-й — 7.00 s. Скорость воспроизведения не меняется.

```bash
python3 scripts/export_green_social.py /absolute/native.mp4 /absolute/social1080.mp4
```

Social export убирает только первые 50 кадров проверенного стояния (2 s).
Оставшиеся 125 кадров / 5 s идут непрерывно при исходных 25 fps, без внутренних
склеек: social frame i = native frame i+50, physics time = (i+51)*0.04 s.
Добавляются upscale 1080×1920 и короткие фактические титры. Рядом создаётся JSON с ffprobe,
SHA256, точной ffmpeg filter chain и отображением кадров в physics time.
Нативный master хранится отдельно, без титров, цветокоррекции, кропа и склеек.
Экспорт проверен на FFmpeg 4.4.2 с libx264 и DejaVuSans; codec, CRF 17,
preset slow и фильтры зафиксированы в скрипте и export JSON.
[FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html) описывает используемые
trim/setpts/scale/drawtext; trim удаляет только начальный zero-navigation сегмент.

## Прочитанные API и проверка

Прочитаны upstream AGENTS и `skills/developer/author-environment/SKILL.md` из
pinned Arena. YAML не заменяет нужную здесь точку применения к уже готовой WBC cfg.
Повторно используются Lab `AssetBaseCfg`, native light spawners,
`KitVisualizerCfg`, `VideoRecorderCfg`; новый solver/reset/контроллер не вводится.

- [Pinned light API](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/sim/spawners/lights/lights_cfg.py): intensity/color/angle; цвет передаётся кортежем для USD Color3f.
- [Pinned Kit configuration](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab_visualizers/isaaclab_visualizers/kit/kit_visualizer_cfg.py): asset tracking и resolution.
- [Pinned recorder](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/envs/utils/video_recorder.py): FPS делится на stride; close flush сохраняет неполный клип.

Локально: `python3 -m unittest discover -s tests`, `bash -n` launcher,
`py_compile` новых Python и `json.tool` профиля. Это проверки исходников;
реальную физику и читаемость кадра подтверждает только отдельный нативный run.
OpenUSD integration test дополнительно выполнен в pinned runtime: вложенные
rigid body/collider/joint отключаются, исходная геометрия сохраняется.

## Фактически выполненный захват и handoff

Финальный run: `/home/mmv/isaac_lab_arena/issue23/runs/hero-r4`, tmux
`green-hero-issue23-r4`, supervisor 421170; процесс завершён, `exit.status=0`.
Профиль SHA256:
`30a976600050a0a5bf3ea37bbe8851abd7c01e55a18ea87c749bb7b984d55180`.
Все четыре Python файла presentation, launcher и JSON совпали по SHA256 с
этим checkout. Модель и dependency проверены исходным WBC handoff.

350 controls, 7.00 s, 2 env, исходные seed 17/43. Пройдено 2.33005/2.34065 m,
по 8/7 шагов и 14 alternations; минимальная высота .86442 m, максимальный tilt
.11730 rad; peak mimic 3.224e-7 rad. Все gates finite/no_reset/upright/support/
mimic/zero_drift=true, падений нет. Это короткий проход; walking_acceptance
для полного 10 m/handoff proof здесь false по назначению диагностического режима.

`baseline-physics-comparison.json`: все 350 controls побитово совпали с первыми
350 controls r69 по live_seeds, root_pose, root_velocity, q, dq, targets,
applied_torque. Сравниваются реальные физические состояния, не похожие позы.
Оба `background-*.json` подтверждают active_physics=[]; world bounds y 2.224–2.757 m
вне прохода. R1 сохранён с exit 1 (ошибка Color3f), r2/r3 сохранены с exit 0;
варианты SimReady без явного отключения neutral API не считаются достаточным
доказательством визуального фона в этих ранних итерациях.

Нативный master: `video/green-native-hero_0000.mp4`, 720×1280, 175 frames, 25 fps, 7 s.
SHA256: `15f966c29af04037cd8a5ca9eb592ae14b30e2ac18ded59efcc4145fe5565f43`.
Локальная копия для просмотра:
`/tmp/green-hero-issue23-r4/green-native-hero_0000.mp4`.
Social export и PNG находятся в `social/` того же remote run; локально —
`/tmp/green-hero-issue23-r4/`. Финальный social файл:
`green-social1080-final.mp4`, 1080×1920, 125 frames, 25 fps, 5 s; JSON рядом.
SHA256: `124d48e4bccf450c71eb856c573922637486822b0408a0629246fe1d216bb385`.

PNG `before-r69-4s.png` и `after-4s.png` — native frame 99, физическое время 4.00 s.
У них разные камеры и освещение, но побитово одинаковое физическое состояние.
До: r69 master SHA256
`ca229bda64eba2b4762cd4c271da9b3d6ff919eab4ffe75cd1f46b2c3921372b`.
После: герой занимает около 65% высоты, детали корпуса и суставов читаются;
стопы и голова имеют запас. Проверены полный contact sheet 35 кадров и
полноразмерные PNG; native master и social preview переданы для независимой QA.
Самостоятельный review относительно merge-base `b4b2e70` выявил и исправил
neutral-physics проблему фона. Независимые QA/Review и merge gate ещё обязательны.
