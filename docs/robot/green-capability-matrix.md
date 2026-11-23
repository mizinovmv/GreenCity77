# Матрица возможностей Green

Матрица выполнена 2026-11-21 на mlrig: код `2e3a992`, одна CPU-среда, seed 17, шаг физики 1 мс. Сырые результаты: `/home/mmv/isaac_lab_arena/capability-2e3a992/runs`. Это симуляция. Настоящий робот недоступен, поэтому значения не являются данными железа.

```bash
GREEN_RUN_ROOT=<новый каталог> bash scripts/run_green_capability.sh real-v1 4
```

## Профиль `real-v1`

| Параметр | Значение | Источник |
|---|---|---|
| Пиковый момент, инерция ротора, трение | Из `green_full.interface.json` и `green.xml` | Открытый GreenSim |
| Предел скорости | Числа конфигурации как об/мин | Допущение, сверено по порядку с Unitree G1 и H1 |
| Кривая момент-скорость | Полный момент до 60% скорости, далее линейно до нуля | Допущение |
| Задержка команды | 8 мс | Допущение |
| Шум датчиков | Угол 0,002 рад, скорость 0,05 рад/с, гироскоп 0,02 рад/с, гравитация 0,01 | Допущение |
| Длительный момент | Предупреждение выше 40% пика | Допущение, близко к RobStride 04 (40/120 Н·м) и maxon HEJ 70 (11/30 Н·м) |
| Лимит мощности шины | 2,4 кВт | Допущение: 48 В и 50 А |

## Итог

Из 99 сценариев 71 прошёл, 26 с замечаниями, 2 с падением. Проблемные случаи повторены на исходных лимитах. Почти все воспроизводятся, поэтому основное ограничение находится в контроллере.

| Приоритет | Что исправить | Замер | Цель в симуляции |
|---|---|---|---|
| P1 | Шаг вбок и назад | Вбок 1–30% команды, назад 45% | Не менее 80%, без падений |
| P1 | Разворот на месте | 4–75%, вправо при 0,5 рад/с почти не поворачивает | Не менее 80% в обе стороны |
| P1 | Ступени | 2 см проходит, 4–6 см на пределе, 8–10 см падает | 15 см без насыщения |
| P2 | Медленная ходьба | При 0,25 м/с 67% команды | 80–120% от 0,1 до 1,2 м/с |
| P2 | Присед и наклоны | Команда высоты без углов ног игнорируется, присед 51–76% | Таз до 0,70 м, наклон ±0,3 рад |
| P2 | Руки | 36 из 40 движений в норме, плечо хуже в сторону корпуса | Не менее 80% в рабочем диапазоне |
| P3 | Груз и захват | До 10 кг на кисть только с опущенными руками, захват не проверялся | Подъём и перенос с вытянутыми руками |
| P3 | Толчки | 12 из 12 в одной фазе шага, в другой фазе 60 Н·с вбок роняли робота | Не менее 95% по фазам и seed |

Первыми в лимит упираются лодыжка, тангаж и крен бедра.

## Генератор опорной походки

Контроллер отслеживает опорное движение, поэтому шаг вбок, назад, разворот на месте и присед получают согласованные углы ног из `green_locomotion/reference_gait.py`. Ходьба вперёд и дуги остаются на исходном пути. Веса ONNX не менялись.

```bash
GREEN_CAPABILITY_ARGS="--reference --seed 211" GREEN_RUN_ROOT=<новый каталог> bash scripts/run_green_capability.sh real-v1 4 side-left-0.3 spin-right-0.5 height-0.75
```

| Движение | Без генератора | С генератором, 5 seed |
|---|---|---|
| Шаг вбок ±0,3 м/с | 1–36% | 96–114% |
| Шаг назад 0,3 м/с | 45–72% | 82–95% |
| Разворот ±0,5 рад/с | 4–66% | 102–117% |
| Разворот ±1,0 рад/с | 62–82% | 91–93% |
| Высота таза 0,65–0,85 м | 3–5% | 84–109% |

Полная матрица: 82 PASS, 15 WARN, 2 FAIL вместо 71, 26 и 2. Ни один сценарий не ухудшился. Коэффициенты подобраны на части seed, а 211 и 307 не участвовали в настройке. Результаты: `/home/mmv/isaac_lab_arena/issue62/final-204007f`.

## Поза корпуса и руки

Наклоны и присед используют обратную кинематику ног при плоских стопах. Плечи, локти, торс и шея в режиме `--reference` получают прямые цели с ограниченной поправкой против трения и провисания.

| Движение | До | После, 3 seed |
|---|---|---|
| Присед с согласованными ногами | 51–76% | 97–102% для глубины 0,2–0,4 рад, все варианты в пределах 83–117% |
| Наклон вперёд и назад до ±0,3 рад | -28–89% | 83–117% |
| Наклон вбок ±0,1 рад | 28–34% | 86–92% |
| Плечи, локти, запястья, торс, шея, кисти | 36 из 40 движений тела в норме | 40 измеримых движений и кисти: 91–101% |

Полная матрица на seed 17: 93 PASS, 4 WARN, 2 FAIL. Остаются сильный толчок вправо, ступени от 4 см и ходьба 0,25 м/с. Для `elbow_pitch-pos` точность не считается, потому что цель почти совпадает с исходной позой. Результаты: `/home/mmv/isaac_lab_arena/issue58/final-f4e5c2e`.

## Груз в руках и толчки по фазам шага

Замер на seed 17, 211 и 307, профиль `real-v1`. Груз задан массой на звене запястья, плечи подняты вперёд на 1,4 рад.

| Груз на кисть | Стоя | На ходу 0,5 м/с | Что ограничивает |
|---|---|---|---|
| 1 кг | PASS | PASS, скорость 112–113% | Запас есть |
| 3 кг | PASS | PASS по приводам, скорость 123–126% | Смещение центра масс |
| 5 кг | WARN | WARN, скорость 138–139% | Длительный момент лодыжки выше 40% |
| 10 кг | WARN | WARN, скорость 187–189% | Лимиты момента, скорости и мощности |

Падений с грузом нет. Плечо и локоть остаются ниже 50% и 60% пикового момента, поэтому первым ограничением становятся ноги и баланс.

| Импульс | Выжило |
|---|---|
| 20 Н·с | 96 из 96 |
| 40 Н·с | 95 из 96 |
| 60 Н·с | 82 из 96 |
| Всего | 273 из 288, 94,8% |

Самые слабые направления при 60 Н·с: влево 18 из 24 и вправо 19 из 24. Цель #59 не менее 95% пока не достигнута. Результаты: `/home/mmv/isaac_lab_arena/issue59/final-6284aff`.

## Поправка восстановления равновесия

Экспериментальная поправка обучена поверх замороженного ONNX: 2048 сред, 400 итераций, физика `balanced`, случайная задержка 0–40 мс, трение, масса, центр масс и толчки. Она выключена по умолчанию и включается флагами `--residual` и `--residual-gate 0.8`.

| Режим | Толчки 20–60 Н·с | Полная матрица | Вывод |
|---|---|---|---|
| Без поправки | 273 из 288, 94,8% | 93 PASS, 4 WARN, 2 FAIL | Текущий режим |
| Поправка всегда включена | 284 из 288, 98,6% | 80 PASS, 12 WARN, 7 FAIL | Отклонено |
| Поправка при скорости опрокидывания от 0,8 рад/с | 284 из 288, 98,6% | 92 PASS, 3 WARN, 4 FAIL | Только эксперимент |

Режим с порогом улучшает боковые толчки, но ухудшает случаи вне обучения: ступень 6 см, отдельный толчок влево 60 Н·с и 10 кг на кисть в вытянутых руках. Поэтому он не включён в основной путь. Веса: `/home/mmv/isaac_lab_arena/issue59/train-4a5c08d/run/model/residual.pt`, проверка: `/home/mmv/isaac_lab_arena/issue59/final-gated-6593c55`.

## Push recovery and wrist loads with a power budget

The `real-v1` diagnostic can share the 2.4 kW budget across all joints doing positive work. With `--enforce-bus-power` the drive scales motoring torque before applying it. The measurements still use the applied torque and native joint velocities at each physics step. Use the angular-rate gate with the recovery actor for pushes. The wrist-load cases use the frozen controller and the extended-arm joint targets.

```bash
residual=/home/mmv/isaac_lab_arena/issue59/train-4a5c08d/run/model/residual.pt
export GREEN_CAPABILITY_ARGS="--reference --seed 17 --enforce-bus-power --residual $residual --residual-gate 0.8"
GREEN_RUN_ROOT=/path/to/new-push-run bash scripts/run_green_capability.sh real-v1 3 \
  pushphase-{forward,back,left,right}-{20,40,60}-p{0..7}
export GREEN_CAPABILITY_ARGS='--reference --seed 17 --enforce-bus-power'
GREEN_RUN_ROOT=/path/to/new-load-run bash scripts/run_green_capability.sh real-v1 3 \
  arms-forward-{1,3,5,10}kg-{stand,walk}
```

Repeat with seeds 211 and 307. Use `status`, `mechanical_power_w`, `torque_use`, `speed_use`, and the per-joint metrics to identify trials that finish within the drive limits. Thermal warnings remain useful for identifying loads that require a sustained-torque margin.

## Curb ascent and descent

The curb cases use a 0.45 m/s walking command. Each run records loaded contacts for both feet on top of the platform and again after descending. At 1 ms resolution, `any_joint_torque_saturation_fraction` is the fraction of measured steps with at least one joint at 99% or more of its nominal limit. Mechanical power is the sum of positive joint powers. The curb acceptance limits are 1% of steps at the torque limit and 2.4 kW peak mechanical power.

```bash
export GREEN_CAPABILITY_ARGS='--reference --seed 17 --terrain-residual /home/mmv/isaac_lab_arena/issue57/train-t6/model/residual.pt'
GREEN_RUN_ROOT=/path/to/new-run bash scripts/run_green_capability.sh real-v1 3 curb-5cm curb-10cm curb-15cm
```

For the flat comparison, run the same walking and turning cases with and without `--terrain-residual`. The terrain gate only applies the correction when the local height scan detects a height change.

## Границы результата

- Один seed даёт приблизительную границу.
- Точность команды сравнивается на участке удержания и не доказывает качество движения.
- Груз моделируется массой на звене запястья при опущенных руках.
- Открытые источники не раскрывают единицы скорости, кривую мотора, нагрев, задержку и ёмкость батареи.

Источники: [GreenSim](https://github.com/greenvla/GreenSim), [Unitree ROS](https://github.com/unitreerobotics/unitree_ros), [RobStride 04](https://openelab.io/es/blogs/learn/what-is-robstride04-120nm-qdd-high-torque-robot-joints), [maxon HEJ](https://global.maxongroup.com/high-efficiency-joints).
