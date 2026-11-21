# Время шага Green (#46)

База: `96cf4fd`, mlrig, RTX 3090 GPU0, pinned runtime из
`configs/green_runtime.json`, seed 17, скорость 0,5 м/с.
Одной среде теперь по умолчанию назначается **CPU PhysX**; 2/100 средам —
`cuda:0`. Явный `--device` всегда имеет приоритет. Это смена устройства
исполнения того же PhysX TGS, а не уменьшение точности решателя.

## Измерение и результат

Короткие сравнения: 250 controls, первые 100 исключены, окно 101–250 = 3 с
симуляции. Внешние артефакты: `/home/mmv/isaac_lab_arena/issue46/runs/`.
Это измерения Builder, независимые QA/Review остаются обязательными.

| Стадия, с | GPU `timed-before` | CPU `cpu-probe` |
|---|---:|---:|
| Физика (native step, включая ожидания) | 60,9292 | 1,7591 |
| Kit / render | 0 | 0 |
| WBC, включая подготовку входов | 0,1903 | 0,0903 |
| Сенсоры | 0,8283 | 0,4610 |
| Сериализация и запись трассы | 0,0358 | 0,0098 |
| Проверка изоляции после каждого substep | 0,9411 | 0,2997 |
| Запись приводов | 2,4979 | 0,8368 |
| Прочее (остаток, включая менеджеры среды) | 1,8946 | 0,7652 |
| Всё окно | **67,3171** | **4,2220** |
| simulation / wall | **0,0446** | **0,7106** |

Ускорение окна — **15,94×**, real-time **не достигнут**. Главная исходная
причина — GPU-решение одной большой артикуляции, не рендер и не WBC.
В `nsys/cuda-profile.nsys-rep` (10 controls после прогрева, Nsight 2025.3.2)
ядра `artiSolveInternalConstraintsTGS1T`,
`artiSolveInternalTendonAndMimicJointConstraints1T`, `stepArticulation1TTGS`
и `artiApplyTgsSubstepForces` занимают суммарно 91,1% времени GPU-ядер.
Это отдельная метрика Nsight; её нельзя складывать с host wall time.
`numThreads=0` не устраняет ограничение: GPU physics 60,44 с, CPU 1,75 с.
Для одной среды диагностика явно передаёт `/persistent/physics/numThreads=0`;
явное значение в `--kit_args` имеет приоритет. Для 2/100 сред аргументы прежние.
`result.json:numThreads` содержит фактическое значение из Kit во время запуска.
Это добавочное поле: прежним потребителям результатов миграция не нужна.

На CPU предел сейчас задаёт native physics (42% окна), затем запись приводов
(20%). Следующий проверяемый шаг: отдельный профиль CPU native solver и
пакетирования приводов; сравнить p50/p95 шага при прежних 32/4 и dt=0,001.
Не уменьшать число substeps, не отключать контакты или аудит ради throughput.

`native-model.json`, `collision-envelopes.json`, `physics-handoff.json` и
`wbc-provenance.json` CPU-пробы побайтно совпали с `ladder/96cf4fd/runs/L2-walk-1`.
Config diff: только `/sim/device` и длительность короткого эпизода. Сохранены
dt=0,001, decimation=20, TGS 32/4, массы/инерции/приводы/геометрия и веса WBC.
CPU/GPU траектории не обязаны быть побайтно одинаковыми; критерии ходьбы прежние.

## Воспроизведение и проверка релиза

После проверки remote tmux, PIDs, exit предыдущего запуска и GPU выполнить
в новом remote tmux (CODE — checkout проверяемого коммита, OUT — новый каталог):

```bash
GREEN_RUN_ROOT="$OUT" bash "$CODE/scripts/run_green_diagnostic.sh" \
  --num_envs 1 --controls 250 --profile --visualizer none \
  --kit_args=--/renderer/multiGpu/enabled=false
# Для сравнения GPU добавить --device cuda:0; для полного прохода --controls 1400.
# Повторить полный проход с --num_envs 2 и 100: они по умолчанию используют GPU0.
```

`step-profile.json` содержит исключающие друг друга host-интервалы; вложенные
вызовы вычтены. GPU синхронизируется только на границах общего окна; это не
GPU kernel timer. Остаток публикуется явно, суммарное покрытие — 100%.
Без `--profile` сохраняется только `result.json:steady_state`, без обёрток стадий.
Запуски до конца прогрева не заявляют steady-state измерение.
Сырые результаты, source hashes, команда, runtime pins, логи и exit — вне Git.
Первый `cProfile` охватил только 7,94 из 69,01 с и не принят как разбор wall time.
В раннем `timed-before` результат записан в `profile.json`, затерев копию
presentation profile; исходная копия сохранена в `issue46-timed-before.tar.gz`.
Исправленный формат `step-profile.json` отделён от входного `profile.json`.

Перед выпуском проверить на текущем PR head 1/2/100: `exit.status=0`,
`walking_acceptance=true`, successes=num_envs, fallen=false во всех outcomes,
selected reset и все substeps disjoint; сравнить физические артефакты с baseline.
При деградации single-env вернуть `--device cuda:0` либо revert PR; прежний
runtime, исходные ассеты и frozen WBC остаются доступными без миграции.

Документация: [NVIDIA physics performance](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/110.0/dev_guide/guides/physics-performance.html)
обосновывает проверку CPU для малой сцены и потоков;
[Python profile](https://docs.python.org/3.12/library/profile.html)
различает профилирование и benchmark;
[pinned sensor contract](https://raw.githubusercontent.com/isaac-sim/IsaacLab/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/sensors/sensor_base.py)
объясняет учёт ленивого обновления сенсоров.
