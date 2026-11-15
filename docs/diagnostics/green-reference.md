# Стенд #25: reference lifecycle и 100 Green WBC

Отдельная диагностика ходьбы, не сбор инструментов и не factory acceptance #7.
Ни `configs/green_factory_collect.json`, ни `scenes/` не изменены; зависимости
#3/#4/#19 не импортируются. База — main `de68498`, контроллер и физика из
`green_locomotion` main. Исходная библиотека WBC и веса остаются вне Git.

## Воспроизведение на mlrig

Использовать готовый runtime
`/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`:
Arena `12dd2bd73077ac3dd842202c74b152596a806014`, Lab
`e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4`, VERSION **3.0.0**,
package **28.0.0**, Sim **6.2.0.0**. Установок, upgrades, GR00T/VLA нет.

Перед каждым запуском проверить tmux, прежний собственный PID/exit, GPU и диск.
Нельзя делать вывод о завершении по SSH timeout. Снимок кода находится в
`/home/mmv/isaac_lab_arena/issue25/code`, результаты — в `issue25/runs`.
Повторять только в новом каталоге; launcher откажется перезаписывать старый.

```bash
# На mlrig; имена NEW заменить на новые уникальные значения.
tmux new-session -d -s green-reference-NEW \
  'GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue25/runs/reference-NEW GREEN_DIAGNOSTIC_MODE=reference bash /home/mmv/isaac_lab_arena/issue25/code/scripts/run_green_diagnostic.sh --visualizer none --num_envs 2 --device cuda:0 --presets physx gr1_table_multi_object_no_collision --embodiment gr1_joint --objects dex_cube'

tmux new-session -d -s green-walking100-NEW \
  'GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue25/runs/hundred-NEW bash /home/mmv/isaac_lab_arena/issue25/code/scripts/run_green_diagnostic.sh --num_envs 100 --controls 1400 --visualizer none --device cuda:0 --kit_args=--/renderer/multiGpu/enabled=false'
```

Тот же Green launcher принимает `--num_envs 1`, `2`, `100`; сцену не копирует.
Для короткого видео: `--num_envs 2 --controls 150 --native_video --visualizer kit`.
Используется уже влитый presentation profile без background, только свет/камера/пол.
Контроллер работает и при нулевой скорости первые 100 controls; нулевых joint
действий для Green нет. Затем команда скорости 0,5 м/с, максимум 1400 controls.
Досрочный выход — все дошли либо наблюдалось падение; все строки сохраняются
в знаменателе success rate. Падения не перезапускаются и не удаляются из batch.

Параметры сохраняют WBC main: полный Green **106 bodies / 53 joints / 41 actions**,
свободный root, dt 0,001 с, decimation 20, расстояние между средами 25 м,
физический GPU0 через UUID, Kit multiGPU выключен, OMP/BLAS=2.
Seeds `[17,43,91][env_id % 3]`; политика, drives, массы, inertia и joints
не подменяются. `native-model.json` хранит реальные буферы всех сред, а
`effective-config.json` — использованную конфигурацию. Время launcher ограничено
2400 с; старт допускается при used+12288<22528 MiB.

## Проверки и границы доказательства

Reference — встроенный `gr1_table_multi_object_no_collision`, `gr1_joint`, один
`dex_cube`. Arena выполняет placement/build/reset; 20 нулевых actions служат
только явно обозначенному reference smoke, без trained policy/success claim.
`reference-result.json` хранит hashes всех загруженных USD layers, placement
summary, robot/cube force observations и факт selected reset. Кэш для headless
physics содержит structural USD dependencies; визуальные UDIM textures не нужны
этому smoke. Полный visual-asset download не заявляется.

Для Green используются штатные `GaitEpisode` и native foot force sensor из main:
10 м, upright/finite, минимум два шага каждой ногой и три alternations.
`trace.jsonl` хранит per-env pose/velocity, feet forces, targets/WBC outputs,
счётчики, шаги, падения и displacement. `result.json` содержит итог для каждой
среды, success rate, число активных WBC controls и throughput.

На pinned direct-step пути Kit Python contact callbacks и прямые contact event
buffers оказались пустыми при ненулевых native foot forces. Пустой stream НЕ
используется как доказательство отсутствия контактов. Вместо этого после каждого
настоящего native `sim.step` читаются свежие PhysX link transforms и проверяется
разделение консервативных envelopes всех настоящих collision shapes. Обёртка
ровно один раз вызывает исходный native step, не изменяет dt/состояния/действия.
Радиусы получены из collision geometry с обходом instance proxies; per-body
количества обязаны совпадать с URDF (58 shapes), иначе запуск завершается ошибкой.
Добавлены измеренный native contact offset и 1 см cooking padding. Это измерительные
границы, не новые colliders и не замена геометрии робота. Disjoint envelopes на
каждом substep исключают межсредовые контакты; наблюдения опоры остаются native.

После завершения batch, отдельно от walking outcomes, reset env0 сравнивает всех
соседей: root pose/velocity, q/dq, episode counters, общий clock, action/previous
action, gait time/steps, sampler clock и все изменяемые WBC buffers. Допуск —
точное совпадение; before/after сохраняются в `selected-reset.json`.
Root-write methods запрещены во время rollout и разрешены только на initial
reset нового эпизода. Этот reset не участвует в достижении 10 м.

## Артефакты и аудит

Каждый run хранит `source/`, `source.sha256`, `source-revision.txt`, pinned runtime
`SOURCE_REVISIONS`/`SOURCE_SHA256SUMS`, проверку всех runtime source hashes,
physics handoff и frozen model provenance, `command.txt`, `start.utc`, `end.utc`,
`pid` (timeout supervisor), `native.pid`, `launcher.log`, `run.log`, `exit.status`
и GPU memory/utilization с интервалом 5 с. PyTorch peak не равен полной VRAM:
для полной VRAM использовать `gpu.csv`. Сырые артефакты, веса и видео вне Git.

ONNX SHA256: `2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75`.
Green USD SHA256: `a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88`.
URDF SHA256: `f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2`.
`load_handoff`/`load_inputs` проверяют dependency sources, asset manifests и hashes;
разрешённый dependency snapshot совпадает с уже влитым `green_arena` main.

Локальные behavioral tests проверяют обнаружение изменения соседнего action/clock,
неполного batch и касающихся/нечисловых envelopes. Они не заменяют native physics.
Самопроверка Builder не заменяет независимые QA/Review и не даёт разрешения merge.

Документация: pinned Arena AGENTS, author-environment, reference factory,
ArenaEnvBuilder/BuilderCfg, Lab sim_launcher/PhysxManager/ContactSensor,
USD BBoxCache/instance proxies и native VideoRecorderCfg. API contact reports:
https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/extensions/runtime/source/omni.physx/docs/dev_guide/contact_reports.html
Они определяют lifecycle, actual-substep semantics и ограничения наблюдения;
SDK не обновлялся.
