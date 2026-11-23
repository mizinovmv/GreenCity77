# Телеметрия Green v1

Контракт `green-telemetry/1` описан в `green_telemetry/contract.py`. Файл трассы хранится вне Git в формате `jsonl.gz`: первая строка содержит метаданные, остальные строки содержат отсчёты.

## Что записывается

- Непрерывный поток каждые 20 мс времени симуляции на всём эпизоде.
- Реальные отсчёты каждые 1 мс в окне 50 мс до и 50 мс после касания, отрыва стопы и падения.
- Позиция и скорость суставов, команда, приложенный момент, признаки насыщения, механическая мощность, контакт и положение стоп, положение корпуса, IMU и фаза задачи.
- Версии схемы, сцены, модели Green, контроллера и симулятора.
- Для физических параметров: значение, единица, источник и статус `measured` или `assumed`. У измеренного значения указаны метод и среда.

Момент берётся из `applied_effort` привода симулятора. Линейное ускорение IMU и материал поверхности в точке контакта в v1 недоступны и явно указаны в `unavailable_channels`. Касание считается событием после 10 мс устойчивого состояния, поэтому дребезг решателя не создаёт ложных окон.

## Проверка

`validate_trace` отклоняет пропуск обязательного поля, другую версию схемы, дубли, нарушение порядка, пропуски шагов, лишние отсчёты, интерполированные записи, расхождение времени и мощность, не совпавшую с моментом и скоростью.

```bash
GREEN_CITY_MODULE=green_telemetry.run_trace GREEN_RUN_ROOT=<новый каталог> bash scripts/run_green_city.sh detailed
```

## Climb the city curb with a trained terrain residual

```bash
export GREEN_CITY_MODULE=green_telemetry.run_trace GREEN_CITY_GPU=0
GREEN_RUN_ROOT=/path/to/new-run \
  bash scripts/run_green_city.sh detailed --seed 17 \
  --curb-residual /home/mmv/isaac_lab_arena/issue57/train-t6/model/residual.pt
```

The residual augments the pinned Green whole-body controller with a 17 × 9 height scan from the city's collision boxes. The frozen controller handles the flat approach. The residual checkpoint SHA-256 is `675ecc991c88834876a1b994b99085eca6e41182a86923180cee833d3f9ed2fb`. To evaluate a standalone unified actor instead, pass `--curb-policy /path/to/unified.pt` in place of `--curb-residual`.

Green starts 4 m from the 10 cm curb and receives a 0.5 m/s command after 2 s of standing. It follows the route centerline and stops on top. The verdict requires at least 3 m of approach and one continuous second with both feet on the upper platform. The contact threshold is 20 N per foot. The `detailed` profile uses 1 ms physics steps. The `real-v1` actuator limits and 8 ms command delay are simulation assumptions.

Check `result.json` for `curb.success`, the phase sequence, and the checkpoint digest. Replay the verdict by reading `trace.jsonl.gz` with `green_telemetry.contract.read_trace` and passing the metadata and samples to `green_city.episode.evaluate_episode` with `curb_start(load_layout())`. The `edge-clearance.json` file records the measured clearance of each sole collision box through the leading plane of the curb at the physics rate. Negative values indicate a crossing below the curb lip. The report also records the closest approach when a sole does not cross the plane.

## Контрольный прогон, 2026-11-22

Сцена `green-street-slice-v2`, профиль `detailed`, 1 мс, seed 17. Green стоит, идёт со скоростью 0,5 м/с, получает боковой толчок 200 Н·с и падает. Результат относится к симуляции и не подтверждает поведение реального робота.

| Показатель | Значение |
|---|---|
| Физических шагов | 5520 |
| Записей в трассе | 2132 |
| События контакта | 11 касаний, 11 отрывов |
| Падение | шаг 5419 |
| Физических параметров с источником и статусом | 280 |
| Проверка контракта после чтения файла | пройдена |
| SHA-256 трассы | `4cf9c10532590f0bfd2888325dda67f87d05d5391b3f817e8ece69865d71a7e1` |

Трасса: `/home/mmv/isaac_lab_arena/issue38/trace-5/trace.jsonl.gz` на mlrig.
