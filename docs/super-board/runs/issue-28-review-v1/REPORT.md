<!-- super-review:report -->
[reviewer] [report] ✅ merge-ready · round 1
Did: независимый review #28 / PR #32 против main e72b62e; product/QA head 664e2a472a9fa22bc816b6afc4c5da7d4fab0d3a; source tests и native replay PASS.
✅ Done: все пять AC; `green_wheels/run.py:311` model audit, `actuator.py:9` clamp, `diagnostic.py:4` rolling, `run.py:270` reset; truth 93/100.
Next: exact-head Super Board merge gate; #29 не запускать в этом review.

| ID | Owner | Class | Where | Finding | Status |
|---|---|---|---|---|---|
| — | reviewer | No issue | commands below | Блокирующих и неблокирующих findings не обнаружено | PASS |

## Независимость и scope

Сначала прочитаны issue28 AC и raw merge-base diff; до Builder/QA сформулированы
четыре гипотезы: изменение исходного корпуса/ограниченных ankles; обход motor
clamp; ложный rolling PASS на slide/air spin; изменение соседа при reset.
Затем прочитаны полные Builder и QA reports, security audit, матрица и staged
recipe, root AGENTS.md, issue comments, PR body/comments/reviews и все14 threads
с14 comments. Pagination complete, replies отсутствуют; это12 file author notes
и2 inline author notes, без human requests/открытых findings. Предыдущего
`super-review:report` нет; первый review, сохранённых R-id нет.

Actual Codex review readiness PASS через root skill resolver; прочитаны resolved
super-board/super-review, code-review и codebase-design, ml-rig-ssh. Обе оси
Standards/Spec выполнены самостоятельно; явный лимит пользователя имеет
приоритет над дополнительными агентами code-review/security skills.
Inline over-engineering ladder применён: новые geometry/motor/rolling modules
нужны для AC; существующие embodiment, root guard и neighbor audit переиспользованы.
Гипотетических новых framework/seams/dependencies не добавлено. Model extension
живёт за spawn interface, motor predicate отделён от native adapter; углубление
module не требуется для принятия этого diff. Factory/WBC/assets/lockfiles не меняются.

Ровно два native shared-checkout read-only агента с brief super-review:
Code-grounder95/100, Historian93/100, findings отсутствуют. Aggregate MIN=93,
выше default threshold70. История/blame сохраняет неудачи v9/v13; acceptance
усилен Fz/per-wheel predicates, а не ослаблен. ADR/revert-противоречий не найдено.

## Runtime replay и все AC

SSH resolved localhost:2222 без ProxyJump; BatchMode PASS. До возможного запуска
проверены remote tmux, ps, GPU и диск: GPU282/460 MiB,115 GiB free; wheel jobs
отсутствуют, PID1092883/1093572 терминальны. Процессы/tunnel не менялись.
Свежий simulator job не потребовался: полные исходные traces скачаны непосредственно
с mlrig в `/tmp/review28-native`, converted URDF — `/tmp/review28-green.urdf`.
Наличие remote exit.status=0 проверено отдельно от SSH. Raw/video/robot вне Git.

Проверены runtime SOURCE_SHA256SUMS, Arena12dd2bd73077ac3dd842202c74b152596a806014,
Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4, root VERSION3.0.0,
package28.0.0, Sim6.2.0.0. Прочитаны pinned author-environment skill и native
spawn_ground_plane source. Ground USD SHA2568d86d2473acd68f6e4f3763c52347eee283b521303c56d29b8bd733c72811636 совпадает.

| AC | Независимая проверка | Результат |
|---|---|---|
| 1 | Матрица/staged recipe и официальная статья https://bostondynamics.com/blog/atlas-on-a-roll/; URDF/native limits pitch Y[-1.221,.872], roll X[-.436,.436] | PASS; новые hubs и ratings явно SIM assumptions |
| 2 | Native model buffers против hash-pinned converted URDF f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2; оригинальные mass/COM/full inertia/limits; добавленные wheel/adapters | PASS;106/53→110 bodies/55 DOFs,85.828138418 kg; freebase/gravity, без root fixture |
| 3 | Каждый raw substep: independent torque envelope, power, signed work обоих articulations; physical impulse и reversal; negative/boundary source tests | PASS;30 Nm/20 rad/s/150 W; impulse .061699495 vs .061728395 rad/s; +speed>18 и затем <-18 |
| 4 | QA audit.py повторно запущен Reviewer на raw v15/v16; axle/slip восстановлены из native quaternion/velocities;13 reset fields сравниваются непосредственно | PASS;683 steps,659 samples каждого wheel каждой env, neighbor errors ровно0 |
| 5 | Все19 executed source/profile/launcher bytes совпадают с Git и remote snapshots; PID/log/exit/commands/video присутствуют; syntax/configured checks и suite | PASS;104 tests,9 skip,95 executed; независимые QA и Review выполнены |

Replay не импортирует product predicates. Fz>5 N, centre speed>.02 m/s,
slip<.5speed, |axle_z|<.1 проверены независимо для каждого колеса/среды.
Slip recompute error≤2.936e-7 m/s; median speed≈1.059 m/s, Fz≈351–352 N,
slip ratio .00050–.00084; native q≈.019→5.013 rad. Air spin, slide,
lateral-only force, stationary/tilted wheels и заимствование counters отвергаются
behavioral witnesses; проверены strict boundaries и отрицательный overspeed.
Native NaN rejection не принят на веру по flag: прочитан executed source и
сверен actuator clamp/dispatch. Fixture только в отдельном bench в4 m от Green.

v9/v11-plus/v12-minus raw trajectories побитово совпадают на749 общих шагах.
v13 retained FAIL действительно Cube; v14/v15/v16 — реальный Plane collider.
v13/v14 startup q/dq/targets/root и robot materials/contact/rest offsets точно
совпадают; профиль всех четырёх runs одинаков. Cube→Plane меняет геометрию
контакта: это не «идентичная contact physics» и не доказанный внутренний PhysX bug.
Материал статического пола не имеет записанного native getter: только USD и
pinned spawner/default, без выдуманного readback. Native video v15 на .32 s
просмотрено: полный Green, видимые колёса/пол, без опоры корпуса; оба final video
сохранены вне Git. Пустой launcher.log допустим: simulator вывод находится в run.log.

Все наблюдаемые среды сохраняют `untrained_fall` при .683 s и root drop>.300 m.
Это transient loaded rolling, не learned balance, hardware identification или
воспроизведение закрытого Atlas stack. #29 training, factory и100-env success
не выполнялись и не заявляются. Raw Builder acceptance flags остаются false
как историческое свидетельство; независимое принятие фиксирует этот review.

## Повторённые команды

```bash
python3 -m unittest discover -s tests -v
python3 docs/super-board/runs/issue-28-qa-v1/audit.py /tmp/review28-native "$PWD" /tmp/review28-green.urdf
bash -n scripts/run_green_wheels.sh
bash -n scripts/setup_mlrig.sh
python3 -m py_compile green_wheels/*.py tests/test_green_wheels.py scripts/prepare_green_robot.py docs/super-board/runs/issue-28-qa-v1/audit.py
python3 -m json.tool configs/green_wheels.json > /dev/null
python3 -m json.tool configs/green_factory_collect.json > /dev/null
git diff --check origin/main...HEAD
```

Все PASS; configured verification readiness тоже PASS. Девять локальных skips
требуют Kit; physics acceptance опирается на реальные native traces/readback,
а не на static tests. Report-only commit не меняет19 executable blobs; после
него они повторно сверяются и binding сохраняется отдельно от QA/Builder.
Разрешён automerge только через authoritative root config auto/cap0 и
`super-board-merge-gate.sh --expect-head <reviewed head>`; Done требует MERGED
и доказательства merge SHA ancestor origin/main.
