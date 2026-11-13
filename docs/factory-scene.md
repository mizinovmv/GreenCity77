# SimReady factory tool kitting — issue #3
Точные пакеты: [task-spec.md](task-spec.md). NVIDIA CC-BY-4.0, revision `7879e0e50423290300ac20ecd6e727325f680b60`.
`python scripts/factory_assets.py --cache /outside/git/cache --audit /outside/git/audit.json` проверяет manifest→BOM→все SHA256; `--download-only` не требует USD. Source inspector: OpenUSD25.11.
Generated provenance хранит размеры, массы, SDF, joints и SI initial state: ноль ограничивается пределами с отступом min(1e-5,range/1000) м/рад. Исходные пределы/приводы не меняются. Spawn solver16/4, contact/rest offsets=.002/.001м (как у выбранного box), исходные SDF meshes сохранены. Reference layers добавляют ArticulationRootAPI; fixed root верстака — его rigid table body.
`make_scene(cache)` вызывается после SimulationApp; Green/control подключаются отдельно. 100 сред, spacing20m, env-local prims; floor/light — обычная композиция.
Верстак x10.8 развёрнут к проходу (0,0)→(10,0), tabletop z≈.668313; unscaled box_cardboard_open_a01 стоит на полу XY=(10.76,1.15).
`configs/container_boundary.generated.json`: crate/body frame; containment min=(-.28,-.22,0), max=(.28,.22,.12)m. Free insertion prism начинается z=.012; это не containment minimum.
mlrig container100-r10:2880steps@240Hz,400/400 tool containment/contact, finite state и selective reset isolation PASS; settling FAIL (линейные/угловые нормы отдельно). Логи/JSON: /home/mmv/isaac_lab_arena/logs/issue3-container100-r10.*. Нужны исправление jitter и повтор на final head. Jobs: remote tmux+log/exit.
