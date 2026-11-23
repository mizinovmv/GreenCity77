# Единое обучение Green (#94)

Одна сеть учит все навыки каталога `green_train/skills.py`: ходьбу, дуги, повороты, шаг вбок и назад, присед, наклоны, руки, толчки, груз и ступени. Обучение стартует с точных весов исходной сети `body_latest.onnx`. Входы карты высот подключены с нулевыми весами, поэтому в начале сеть ведёт себя как исходная. На ровном полу штраф `stay_near_original` удерживает её рядом с исходной сетью.

## Запуск на mlrig

Проверь текущие задания, tmux и GPU0. Затем запусти обучение в новом tmux и в новом каталоге:

```bash
tmux new-session -d -s green-train-NEW \
  'GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue94/train-NEW bash <код>/scripts/run_green_training.sh --iterations 400 --num_envs 2048'
```

Параметры тренера: `--iterations` (обязателен), `--num_envs` (100, 512, 1024 или 2048), `--seed` и `--resume <checkpoint.pt>`. Устройство, визуализатор и каталог весов задаёт скрипт. Скрипт отказывается от запуска, если каталог уже есть, если на GPU0 меньше `GREEN_TRAIN_GPU_MIB` (по умолчанию 16000 МиБ) свободной памяти или если на диске меньше `GREEN_TRAIN_MIN_DISK_GB` (по умолчанию 20 ГБ). Ограничение по времени задаёт `GREEN_TRAIN_WALL_SECONDS`.

В каталоге запуска сохраняются `command.txt`, `source.sha256`, `start.utc`, `pid`, `train.log`, `end.utc` и `exit.status`. В `model/` записываются чекпоинты, `final.pt`, экспорт `unified.pt` и `training.json`. Обрыв SSH не означает завершения задания: смотри `exit.status`.

Старое обучение ходьбы со случайных весов перенесено в `scripts/run_green_walk_fresh.sh`.

## Походка

Награда `single_stance` повторяет `feet_air_time_positive_biped` из задачи G1 в Isaac Lab. Она учитывает время одиночной опоры до 0,4 с и действует только при команде скорости больше 0,1 м/с. В журнал пишутся `Gait/double_support` и `Gait/airborne_foot` для роботов с командой движения.

Сейчас исходная сеть при 0,5 м/с держит каждую стопу в воздухе 27% времени, а двойная опора занимает 46% (трасса `issue5/runs/original-wbc-proof-r70`). У G1 перенос занимает около 45% цикла.

## Проверка

Пробные запуски на mlrig, код `78123e2`, 100 сред:

| Запуск | Итерации | Результат |
|---|---:|---|
| `issue94/smoke-launcher-1` | 2 | Выход 0, сохранены `final.pt`, `unified.pt`, `training.json`. Штраф `stay_near_original` равен 0,0013, это совпадает с шумом исследования 0,08, то есть средний выход сети равен исходному. |
| `issue94/smoke-launcher-2` | 40 | Выход 0, сбросы и выбор навыков работают. Двойная опора 0,43–0,54, стопа в воздухе 0,23–0,29, ступени проваливаются в 89% эпизодов. |

Это проверка запуска, а не результат обучения. Приёмка #94 требует полной матрицы не хуже 93 PASS, 4 WARN, 2 FAIL и бордюров 5, 10 и 15 см на трёх seed.

## Verify the exported actor in native physics

The current curriculum applies 20–60 N·s disturbances through torso forces over five controls. It raises the swing-clearance target when the live rays see higher ground immediately ahead. The frozen controller supplies the initial weights. Each evaluation below uses the exported unified actor directly through the native Green joint interface.

```bash
actor=/path/to/training-run/model/unified.pt
export GREEN_CAPABILITY_ARGS="--unified-policy $actor --seed 17 --enforce-bus-power"
GREEN_RUN_ROOT=/path/to/new-matrix bash scripts/run_green_capability.sh real-v1 5
GREEN_RUN_ROOT=/path/to/new-curbs bash scripts/run_green_capability.sh real-v1 3 \
  curb-5cm curb-10cm curb-15cm
```

Repeat the curb command with seeds 23 and 41. Each result records the actor hash, loaded contacts on both levels, torque saturation and peak mechanical power. Summarize all native results before scoring the policy against the baseline.

For a checkpoint trained with two previous WBC observations, add `--unified-history 2`. The input order is the current 116-value WBC observation, the 153 height samples, and the two older observations from oldest to newest. A new episode starts with zeros in both history slots.
