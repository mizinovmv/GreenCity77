# SimReady factory tool kitting — issue #3

Сценарий и точные шесть пакетов: [task-spec.md](task-spec.md). Источник NVIDIA
SimReady Assets, CC-BY-4.0, revision `7879e0e50423290300ac20ecd6e727325f680b60`.
Прежние фрукты/дрель/YCB и bespoke tools/container/workbench удалены.

`python scripts/factory_assets.py --cache /outside/git/cache --audit /outside/git/audit.json`
проверяет package manifest → SHA256 BOM → все файлы выбранных пакетов, включая
кешированные. Сохраняет отдельные LICENSE.txt и root-usds metadata. Только шесть
пакетов: около 1.06 GB вместо полного датасета. `--download-only` работает без USD;
для source inspection использован изолированный OpenUSD25.11, без изменения runtime.
Generated provenance фиксирует hashes, размеры в метрах, массы тел, joints и
исходные SDF colliders. Native MDL modules требуют resolver Isaac Sim.

Подготовленные USDA — только reference layers с ArticulationRootAPI для сборок;
meshes, текстуры, массы и авторские joints остаются из оригинальных пакетов.
Пассатижи: 2 тела; ключ: 3; верстак: 6. Jaw/tool actuation не реализуется.
`make_scene(cache)` вызывается после SimulationApp и использует Arena Object/Scene
и native USD spawner. Задачу и настоящего Green передаёт отдельная интеграция.
Ground/light — обычная композиция. Клонов 100, spacing 20 m, env-local prim paths;
Arena PhysX использует replicate_physics=False и collision filtering.

Верстак стоит x=10.8; его front-facing край x≈10.543. Верстак развёрнут передней стороной к маршруту (0,0)→(10,0).
Измеренная поверхность z≈0.668313; предметы начинают на 5 mm выше. Ящик повёрнут
на 90° для опоры на верстак. CCD включён; исходные SDF не заменены convex hull.

Открытая проблема: triangle-ray source checks crate_black_a14 обнаружили проёмы
между рёбрами дна, включая XY=(0,0); thumbnail не доказывает сплошную физическую
опору. Не добавлялись вставка дна, крышка convex hull или другой ящик.
Нужны actual PhysX cooking, удержание тонкой отвёртки, contacts/settling, build/reset
и изоляция env0 от env1…99 на mlrig. Source inspection их не заменяет.
Длинные jobs — remote tmux с log/exit artifact, без второго runtime installer.
