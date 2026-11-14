# SimReady factory tool kitting — issue #3

Точные шесть пакетов и roots: [task-spec.md](task-spec.md), NVIDIA
CC-BY-4.0@7879e0e50423290300ac20ecd6e727325f680b60. `factory_assets.py`
проверяет полные BOM/SHA256 и лицензии. Исходные meshes и simulation outputs
остаются вне Git. Старые сцены/runtime не используются.

Текущий **кандидат**, не 100-env PASS: исходные mallet/box/PH2 meshes с native
convex decomposition128/128/256; остальные SDF сохранены. Box:16M voxels,
error0.1%, min thickness0.2mm; mallet/PH2:64M,0.01%,0.1mm; vertex limit128,
shrinkwrap. Source geometry/masses/inertias/joints/limits не заменяются.
Metadata-only USD и prepared references проверяются SHA256.

Нормальная модель cardboard: force spring5000N/m, damping300Ns/m,
acceleration=false. PH2 angular loss0.5/s; knurl passive friction2mNm static,
1.5mNm dynamic,0.2mNm*s viscous; drive stiffness/damping0. Это явные
неизмеренные model assumptions, не идентификация реального оборудования.

Численный кандидат: dt0.0005s, actor solver32/4 с scene minimum
velocity iterations16 (effective minimum16), friction correlation1mm,
collisionStack512MiB,100 сред с origins25m. Парный опыт r103/r104 сохранял
геометрию, материалы,12s baseline+12s decay и реальные impulse:
r103@1ms FAIL4env; r104@0.5ms PASS4env/48001steps. Это обоснование кандидата,
не принятие batch100. R110@0.5ms/minVelocity0 завершил100env с
двумя baseline/одним post wrench motion failures; минимум16 ещё проверяется.
Green WBC на main имеет период1ms; интеграция должна
делать два native substeps на один его шаг управления, без смены контроллера.

`scenes.green_factory.simulation_configuration(device)` задаёт настройки
профиля. `scripts/check_factory_physics.py --cache <cache> --layout container
--num-envs 100 --source-head <SHA> --output <outside-git.json>` проверяет
12s baseline, физический force/torque impulse,12s decay, строгие raw
v<.01m/s,w<.05rad/s для всех links на каждом substep последней секунды,
полную source-vertex containment, signed support, ground guard и isolated
native reset. `--layout table` отдельно проверяет опору исходной раскладки.
Четыре среды имеют только diagnostic pass; `acceptance_pass` требует100.
`scripts/check_factory_scene.py` остаётся ограниченным structural check.

Box стоит на полу XY(10.76,1.15), вне верстака и прохода10m; fixed root
верстака — его rigid table body. Source joint initial/reset positions лежат
строго внутри original SI limits с min(1e-5,range/1000) margin.
`container_boundary.generated.json`: прежние bounds(-.276,-.218,0)→
(.276,.218,.12)m, free prism z.014→.32. Для box128 bare seam diameter
bound1.125mm; имеющийся1mm skin закрывает floor projection без gaps.
Сертификаты PH2 shaft/grasp и mallet head/grip относятся к указанному cooked
hash; глобальная Hausdorff/volume fidelity не заявляется. Исторический handle
hole certificate используется только при идентичном native PH2 subset.

Raw source/cache: `/home/mmv/isaac_lab_arena/asset-cache/simready-7879e0e`.
Новый небольшой prepared cache `simready-7879e0e-halfms-r104` ссылается на те
же raw package directories; старые prepared layers и failures сохранены.
Witness logs/snapshots: `/home/mmv/isaac_lab_arena/logs/issue3-*`.
GPU contact evidence — native tensors отдельно для каждого rigid link;
пустой CPU event stream на GPU не означает отсутствие контактов.

[Калибровка и сохранённые отказы](scene3-contact-calibration.md) содержат
r51/r78/r95/r97/r101, r87 damping calibration, r93/r94 geometry evidence,
r103/r104 сравнение. Полные Green walking/grasp/release episodes остаются
отдельной интеграцией. QA/Review и100-env physical acceptance обязательны.
