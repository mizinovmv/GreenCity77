# SimReady factory tool kitting — issue #3

Точные пакеты и задача: [task-spec.md](task-spec.md). NVIDIA SimReady Assets,
CC-BY-4.0, revision `7879e0e50423290300ac20ecd6e727325f680b60`.
`python scripts/factory_assets.py --cache /outside/git/cache --audit /outside/git/audit.json`
проверяет manifest → SHA256 BOM → все файлы выбранных пакетов и отдельные лицензии.
`--download-only` не требует USD; source audit использует изолированный OpenUSD25.11.
Generated provenance содержит hashes, размеры, массы, joints и authored SDF.
Reference layers добавляют только ArticulationRootAPI сборкам, сохраняя meshes/joints.
`make_scene(cache)` вызывается после SimulationApp; Green/control подключаются отдельно.
100 сред, spacing20m, env-local prims; floor/light — обычная композиция.
Верстак x10.8 развёрнут к проходу (0,0)→(10,0), поверхность z≈0.668313.
Ящик box_cardboard_open_a01 стоит на полу рядом: XY=(10.76,1.15), исходный масштаб.
Source certificate: configs/container_boundary.generated.json; frame ящика совпадает
с rigid-body frame. Containment min=(-.28,-.22,0), max=(.28,.22,.12)m. Не путать
с free insertion prism, который начинается z=.012: settled предметы лежат ниже него.
Сплошное дно доказано source sweep1359 сечений; старые щели≈24.7×25.8mm пропускают
shaft отвёртки≈4.60mm (handle≈33.94×32.38mm), возможны проникновение/заклинивание.
Source geometry не доказывает PhysX cooking/retention. Нужны actual100-env build,
contacts/settling, containment всех links и selective reset/isolation на mlrig.
Длинные jobs — remote tmux с log/exit artifact, без второго installer.
