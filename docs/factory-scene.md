# Новая заводская сцена — issue #3, частичный Build

`scenes/green_factory.py:make_scene()` возвращает Arena Scene без робота и task.
Вызывать только после запуска SimulationApp в pinned runtime. Подключающий код
обязан передать настоящий GreenChallenge и walk/collect task; здесь нет политики,
подмены embodiment или старой сцены. Python-композиция выбрана потому, что полный
graph YAML требует embodiment и task, которых эта карточка не реализует.
Опорный upstream пример: `isaaclab_arena_environments/workbench_cleanup/scene_tool_bin_scope.yaml`.

Подготовка на хосте (stdlib, без установки зависимостей):

```bash
python3 scripts/factory_assets.py --output /absolute/path/outside/git/factory-assets
python3 -m unittest discover -s tests -v
```

Тяжёлые OBJ/texture и сгенерированные USDA остаются вне Git. Загрузчик проверяет
SHA-256 всех трёх файлов immutable YCB revision, включая cached downloads.
Атрибуция: Berk Calli et al., YCB Object and Model Set; зеркало LL4MA Lab,
CC-BY-4.0. Wrench mesh перенесён в центр XY и на z=0, без изменения масштаба;
UV и исходная текстура сохранены. `configs/factory_asset_sources.json` содержит
источники, revision, root hashes и нерешённые вопросы лицензий Arena-моделей.
Лицензия Apache-2.0 кода Arena не выдаётся за лицензию внешних meshes.

Маршрут: (0,0) → (10,0), свободная полоса шириной 0.8 м. Стол начинается x=10.4,
поверхность z=0.90, размер 1.4×2.2 м. Заводские пол/стены/стол — новые статические
box colliders; масс для статических тел нет. Корзина: 0.55×0.50×0.24 м, стенки
и дно 0.02 м, внутренний просвет 0.51×0.46 м, масса 1 кг, одно свободное rigid
body с пятью отдельными box colliders. Нет общего convex hull, закрывающего верх.
Массы предметов — выбранные параметры задачи, не измерения этих USD.
Banana/apple/drill наследуют collision geometry Arena; wrench использует
convexDecomposition scanned mesh, результат cooking ещё не проверен.

`builder_configuration()` задаёт 100 сред и расстояние 16 м. Все asset prims
используют Arena `{ENV_REGEX_NS}`; фон не является общим global ground plane.
Arena создаёт collision filtering с `replicate_physics=False` для PhysX.
`make_scene(asset_directory, audit_path=...)` измеряет эффективные bounding boxes,
проверяет опору/начальные пересечения, пишет размеры вне Git. Reset poses и
скорости восстанавливает существующий Arena reset event, без собственного loop.

Незавершённые критерии, до QA/закрытия #3:

- YCB 042 узнаваем как разводной ключ, но скан имеет фиксированную губку.
  Нужны настоящая подвижная губка, ограниченный prismatic joint и collision check.
- Asset-specific лицензии трёх Arena USD, dependency/texture hashes и фактические
  размеры должны быть подтверждены в runtime; root USD hashes уже зафиксированы.
- Build/reset на mlrig, проверка cooking, падения/контактов всех предметов на столе
  и внутри корзины, устойчивого покоя и reset isolation среды 0 против 1…99.
  Source tests и отсутствие геометрического пересечения этого не доказывают.
- После готовности #1 собрать Scene с Green/task через ArenaEnvBuilder,
  выполнить upstream CLI `--mode build` и placement-pool validation. Сохранить
  команды, полный лог, exit-status и audit JSON вне Git. Длинный запуск — remote
  tmux после проверки существующих jobs. Не запускать второй installer.

2026-11-13: SSH доступен; согласованный путь
`/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`
отсутствовал (`ls`: No such file or directory). Физическая проверка не запускалась.
