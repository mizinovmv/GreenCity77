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

Численный кандидат: dt0.0005s, actor solver64/4 с scene minimum
velocity iterations0 (effective4), automatic rigid/articulation sleep energy0,
friction correlation1mm,
collisionStack512MiB,100 сред с origins25m. Парный опыт r103/r104 сохранял
геометрию, материалы,12s baseline+12s decay и реальные impulse:
r103@1ms FAIL4env; r104@0.5ms PASS4env/48001steps. Это обоснование кандидата,
не принятие batch100. R110@0.5ms/minVelocity0 завершил100env с
двумя baseline/одним post wrench motion failures. R112/min16 отклонён:
294/293 motion failures. R113/min0/energy0/24s фаз завершён96001steps,
exit1: один knurl failure env67 в обеих фазах; все400 strict containment,
contact/support/wake/reset пройдены. Automatic-deactivation гипотеза не
подтвердилась. Coulomb0 ухудшил результат и отклонён. Contact-last также отклонён.
Текущий численный кандидат меняет только position iterations32→64: короткий
R129100env12s baseline проходит raw motion всех400tools, shortpost имеет1failure.
Полный R134100env24s/24s завершён96001steps: baselinePASS, postFAIL из-за
whole-wrench env36 angular.0534068rad/s. R13724s table baseline такжеFAIL
(209object-gate failures); его post остановлен владельцем. Профиль не принят;
SDF уточнение верстака пока только diagnostic, не executable profile.
Green WBC на main имеет период1ms; интеграция должна
делать два native substeps на один его шаг управления, без смены контроллера.

`scenes.green_factory.simulation_configuration(device)` задаёт настройки
профиля. `scripts/check_factory_physics.py --cache <cache> --layout container
--num-envs 100 --source-head <SHA> --output <outside-git.json>` проверяет
24s baseline, физический force/torque impulse,24s decay, строгие raw
v<.01m/s,w<.05rad/s для всех links на каждом substep последней секунды,
полную source-vertex containment, signed support, ground guard и isolated
native reset. `--layout table` отдельно проверяет опору исходной раскладки.
Малые и сокращённые опыты — diagnostic only; приёмка требует100 сред
с полными24s фазами на одном опубликованном профиле/head.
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
После native torque A/B R146/R147 текущий prepared cache —
`simready-7879e0e-inertia-r147`. В нём явные source mass/COM/diagonalInertia/
principalAxes jaw и knurl дополнительно authored на owning rigid prim:
установленный PhysX path (omni.physics.tensors110.4.4) теряет child
principalAxes в измеренной динамике.
Полный исходный физический тензор сохранён; meshes, joints и contact profile
не меняются. `factory_assets.py` воспроизводит исправленный layer SHA256
`78df6f7dbfef449e01f63c019bf9bf50e7d5ea1a4f3a6b0aaa304d7d5dd6116f`.
Старый cache теперь отклоняется current audit hash; raw source не менялся.
Это исправление source fidelity, не доказательство устранения contact failure.
Witness logs/snapshots: `/home/mmv/isaac_lab_arena/logs/issue3-*`.
GPU contact evidence — native tensors отдельно для каждого rigid link;
пустой CPU event stream на GPU не означает отсутствие контактов.

[Калибровка и сохранённые отказы](scene3-contact-calibration.md) содержат
r51/r78/r95/r97/r101, r87 damping calibration, r93/r94 geometry evidence,
r103/r104 сравнение. Полные Green walking/grasp/release episodes остаются
отдельной интеграцией. QA/Review и100-env physical acceptance обязательны.


Matched support diagnostics R150/R152 keep the corrected R147 inertia cache:
original workbench and analytic negative-control support both fail short-window
settling. R153 changes only pair friction mixing to min in the analytic case and
meets that short motion window, showing contact-law sensitivity, not a justified
source-material correction. Analytic support/min mixing are diagnostic-only and
are not used by this scene. Full100env physics remains unaccepted; reproduction,
condition matching, raw hashes and limitations are in
[contact calibration](scene3-contact-calibration.md#matched-support-negative-control-r150r152-not-an-asset-replacement).

The opt-in `support-min-candidate` contact model **fails R157 on the original
ready workbench** (all three wrench links fail the short motion window). Select it
with `--contact-model support-min-candidate` in either physics witness, or set
`runtime.support_contact_model` to that value for callers of `make_scene`.
The committed default is `baseline`; `--contact-model baseline` explicitly opts
out. The shared spawner references each resolved source physics material into a
private material and changes only `physxMaterial:frictionCombineMode` to `min`.
It rebinds only the main workbench table mesh and the one cardboard-box
mesh; all surfaces contained in each selected collider are in scope, including
possible bench/floor contacts on that main mesh. All other bench links retain their original bindings. Box floor, walls
and box/ground contacts share that one mesh and are all in scope; robot/support
contacts also use the selected law if integrated later, and are not yet tested.
Original material coefficients, geometry, mass/full inertia and joints remain.
This is a reversible simulation contact-model assumption, not a source defect
claim or empirical hardware identification. Native coefficient getters cannot
read the combine enum: composed USD readback and actual motion/contact evidence
must be reported separately. R147's source full-inertia correction and its
prepared cache remain mandatory. No analytic support belongs to this profile.
