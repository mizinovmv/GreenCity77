# QA #46 / PR #47

Проверяемый код: `e3073e964b1b3c6bc28d7f23cc3951ddc80ea627`, база `96cf4fd`.
QA меняет только этот отчёт; продукт и тесты остаются побайтно теми же.
Проверки выполнены inline в Codex по acceptance-and-regression и super-qa.

| AC | Проверка | Результат |
|---|---|---|
| Профиль после прогрева | `tests/test_step_profile.py`; независимые mlrig GPU/CPU окна 101–250 | Exclusive stages + явно выделенный остаток покрывают 100% wall time; это host time, не CUDA kernel time |
| Скорость и ограничитель | Одинаковые 150 controls, 3 с симуляции; команда ниже | Real-time не достигнут; измеренный предел — CPU physics, затем приводы; следующий CPU solver/dispatch профиль описан в отчёте разработчика |
| Физика и WBC | Native config, model, collision, handoff и provenance против baseline | dt=.001, decimation=20, TGS 32/4; единственный config diff `/sim/device` для n=1; четыре артефакта совпали SHA256 |
| Ходьба 1/2/100 | Независимый повтор n=1; независимый аудит полных исходных трасс автора для n=1/2/100 | 1/1 повторно, 103/103 в исходных запусках; падений 0; полный знаменатель сохранён |
| Тесты и размер | `python3 -m pytest -q tests`; diff против main | 76 passed, 9 skipped, 19 subtests; исходный PR 267 строк, отчёт сохраняет размер менее 400 |

Local tests: `python3 -m pytest -q tests`.
Python syntax проверен для всех пяти изменённых Python-файлов; дополнительно
`bash -n scripts/setup_mlrig.sh`, JSON parse runtime config и `git diff --check`.
Три изолированных мутации пойманы: потеря вычитания вложенного времени (1 fail),
включение прогрева (2 fails), неверное default-device (1 fail). Чистые 7 targeted
тестов затем прошли. Мутации выполнялись во временных копиях, продукт не менялся.

## Native evidence

Внешний каталог: `/home/mmv/isaac_lab_arena/issue46/qa-v1/`.
Запуск: remote tmux `issue46-qa-v1`; launcher `../issue46-qa-launch.sh`.
Полный повтор n=1: 1143 controls, 10.006646 м, 22860 native substeps,
максимальное перемещение базы за control 0.012446 м, падений нет.
20.86 с после прогрева заняли 29.5307 с: RTF 0.70638.
Изоляция проверена по исходным bounding envelopes каждого control и счётчику
всех native substeps; selected-reset сверён по полным before/after, соседи
и глобальный clock неизменны. Это не утверждение о доступности raw contact events.

Аудит `../issue46-qa-audit.py` написан QA без импорта продукта; `audit.log`,
`audit.exit=0`, `audit.json` сохраняют результаты и hashes. Каждый Python-файл
запусков сверён с локальными Git bytes; `source.sha256` и launcher также проверены.
Артефакты автора: `../runs/final-{one,two,hundred}`; их terminal exit=0.
2/100 в QA заново не запускались: независимо проверены уже выполненные native
прогоны того же кода. Их перекрывавшееся wall time не используется как benchmark.

Команда каждого нового запуска:
`GREEN_RUN_ROOT=<fresh-out> bash <code>/scripts/run_green_diagnostic.sh --num_envs 1 --controls <1400|250> [--profile] [--device cuda:0] --visualizer none '--kit_args=--/renderer/multiGpu/enabled=false --/persistent/physics/numThreads=0'`.
Окружение: pinned Lab 3.0.0/package 28.0.0, Sim 6.2.0.0, Python 3.12.14,
RTX 3090 GPU0; thread limits OMP/OpenBLAS/MKL=2. На старте других jobs не было.
Исходное persistent numThreads до эксперимента автора неизвестно; QA задаёт 0
явно одинаково для обеих сторон и не приписывает ускорение исходной настройке.

Короткое независимое сравнение: GPU 64.4856 с / RTF 0.04652,
CPU 4.2063 с / RTF 0.71321, ускорение 15.33× (одна пара, не оценка дисперсии).
CPU physics 1.7576 с (41.8%), приводы 0.8376 с (19.9%), остаток 0.7628 с (18.1%).
GPU physics 60.4065 с (93.7%); Kit/render 0 в headless без визуализатора.
Без профайлера: `step-profile.json=null`, steady-state измерение сохранено.
Все четыре QA-запуска завершились exit0; `qa.exit=0`, `audit.exit=0`.

## Review и пробелы покрытия

Standards: блокирующих нарушений нет. Spec: все пять AC подтверждены в указанных
границах. pr-security-review: 0 findings; новых путей ввода/прав/секретов нет.
Test gaps (not written), Medium: main-loop границы controls=100/101 и профиль
с native_video не покрыты интеграционным тестом; optional project-verifier отсутствует.
9 skipped локальных тестов требуют внешних артефактов; их нельзя считать passed.
UI не меняется, screenshots не требуются. Сырые результаты симуляций и веса
остаются вне Git. Merge выполняет отдельный Reviewer после проверки текущего head.
