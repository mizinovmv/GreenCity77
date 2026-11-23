# Учебные площадки Sirocco

На mlrig команда `GREEN_RUN_ROOT=/tmp/sirocco-city-98 scripts/run_green_city.sh base --terrain city --courtyard --seed 17` добавляет площадки вдоль северной границы улицы. Для лёгкой сцены используйте свежий каталог и `base --terrain light --seed 17`. Green начинает на ровной полосе. Геометрию задаёт один файл configs/green_city_terrain.json. Каждая запись задаёт длину и две высоты верхней поверхности. Движение от start_x к goal_x соответствует подъёму, обратное направление — спуску. Штатный запуск измеряет стояние Green, прохождение маршрутов требует отдельного эпизода.

The courtyard specifications live in `configs/green_city_courtyard.json`. Equipment dimensions, masses and friction are simulation assumptions. In courtyard coordinates, parcels can approach the platform edge from `x < 3` or use the ramp at `y = 11.3`. The receiver and scoring stages use native contacts and poses. A full city delivery still requires Green to lift, carry and release the parcel. The retired factory mallet task in #26 used different assets and geometry.

## Упражнения и зачёт

Для отдельного упражнения добавьте к `base --terrain light` аргумент `--lane flat|curb05|curb10|curb15|ramp|stairs|uneven`. Для обратного направления добавьте `--down`. После 3 с стояния исходный WBC получает команду 0,45 м/с вдоль полосы. Предел попытки — 20 с. Зачёт требует, чтобы обе лодыжки прошли отметку цели и оставались за ней 0,2 с без падения. В отчёте saturation_fraction означает долю управляющих отсчётов, когда хотя бы один из 41 приводов достиг 99% лимита момента. Это выборка с частотой 50 Гц.

Футбольный мяч должен целиком пересечь линию вперёд внутри ворот. Для корзины центр мяча должен пройти плоскость обода сверху вниз с запасом на радиус мяча. Базовый двор регистрирует нормальную силу между основанием кисти и каждой перекладиной. Порог 1 Н в течение 1 с фиксирует устойчивый контакт. Вис с отрывом обеих стоп требует дополнительной проверки. Для посылки датчик регистрирует контакт кисти, подъём на 5 см возле выдачи и перенос через край платформы. Для сдачи требуется отпустить посылку внутри приёмника со скоростью ниже 3 см/с и удержать её там 0,5 с.

## Воспроизведение на mlrig

Рабочий каталог должен содержать checkout указанного SHA. Каждый запуск требует нового внешнего каталога. GREEN_CITY_GPU выбирает карту для Kit, физика профиля base работает на CPU. В проверках использована свободная GPU 0. Исторические запуски использовали копию штатного скрипта с заменой номера GPU на 0.

```bash
export GREEN_CITY_GPU=0
export GREEN_RUN_ROOT=/tmp/quay-probe-17
scripts/run_green_city.sh base --terrain light --courtyard --quay-probes --seed 17
```

В режиме quay-probes стартовые условия задают свободное движение футбольного мяча и падение баскетбольного мяча через кольцо. Тестовый груз массой 0,5 кг нагружает нижнюю перекладину. Посылка падает на приёмник. Тест проверяет приём посылки как отдельный этап, а полный маршрут при таком старте сохраняет начальное состояние. После сброса среды 0 с тем же seed мячи повторяют зачёт, а объекты и счёт среды 1 сохраняются. В обычном дворе источником контакта для турников служат кисти Green.

Прогоны seed 17 в каталоге mlrig `/home/mmv/isaac_lab_arena/issue98/` сохраняют команду и метрики в result.json, вывод в run.log и код выхода в exit.status. `light-17` (2e98179) проверяет лёгкую сцену, `city-17` (984e2f6) проверяет город с двором и отсутствие ложных зачётов при стоящем Green. `contact-17` (4663e4f) проверяет положительные физические события и сброс в двух средах. Успешные действия Green с мячом, вис и полный маршрут с посылкой предстоит продемонстрировать.

Для тренировки у конкретного снаряда используйте `base --station kick|throw|bar_low|bar_high|delivery --seed 17`. Эта команда размещает настоящий Green перед мячом, перекладиной или столом и запускает исходный контроллер стояния. Точки старта заданы в starts_xy. Высоты перекладин 1,35 и 1,55 м, кольца 1,35 м, центр коробки при выдаче расположен на высоте 0,62 м.

## Исходный контроллер на бордюрах

Одна попытка на направление, seed 17, SHA 4663e4f. Команда `scripts/run_green_city.sh base --terrain light --curb curb05 --seed 17`. Для остальных высот подставляются curb10 и curb15, для спуска добавляется --down. Каталоги mlrig имеют вид `/home/mmv/isaac_lab_arena/issue98/v2-curb05-up` и `v2-curb05-down`, аналогично для 10 и 15 см.

| Высота | Подъём | Спуск | Доля отсчётов на пределе, подъём / спуск |
|---|---|---|---|
| 5 см | падение | пройдено | 0% / 0% |
| 10 см | падение | пройдено | 3,29% / 0% |
| 15 см | падение | падение | 0% / 0% |

Тайм-аутов в этих шести попытках не было. Оценка нескольких seed и изменение весов относятся к #57 и #94. Для проверки исходного поведения на ровной полосе используйте `--lane flat`.

The current city and lightweight court were replayed at seed 17 on mlrig. The probe scored the test football and basketball, held the low bar using the test load and received the falling parcel in both courts. Resetting court 0 reproduced its scores while court 1 kept its positions and counters. The idle city run recorded zero scores and contact holds. Full parcel delivery remained at `pickup`. The six baseline curb outcomes reproduced the table above. The trained terrain controller for 5, 10 and 15 cm ascent and descent is documented in the [capability matrix](../robot/green-capability-matrix.md#curb-ascent-and-descent).
