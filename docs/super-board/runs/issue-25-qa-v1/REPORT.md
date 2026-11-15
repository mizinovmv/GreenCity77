# Независимая QA #25, PR #27, v1

Вердикт: **QA PASS → Review**, 2026-11-15. Проверяемый product head `7e1346129391fdf7aa8af82722b24b3ceccdd61f`, base `main`, branch `t3/green-arena-runtime`. Последующий QA commit добавляет только эту evidence directory; его полный final SHA фиксируется в PR status/history и QA comments после push. Это не разрешение merge и не Done. Независимый Reviewer должен проверить именно final head.

QA выполнена самостоятельно, без детей/agent CLI. Прочитаны AGENTS.md, буквальное issue #25, raw diff относительно origin/main, PR/comments/file notes, upstream Arena AGENTS и author-environment. Actual Codex readiness PASS (`readiness.json`); прочитаны все восемь resolved skills, без неразрешённых fallbacks. Прямое указание nochildren имеет приоритет над subtask-шагами security/code-review skills. Опционального project verifier map в checkout нет; использованы issue-specific assertions.

## Буквальная матрица пяти AC

| AC из issue #25 | Проверка QA и наблюдаемый результат | Статус |
|---|---|---|
| Один выбранный встроенный G1/GR1 reference загружается на mlrig с корректными source/asset hashes; сохранены build, reset и наблюдения контактов. Нулевые действия разрешены только для smoke загрузки reference, не как доказательство управления. | `reference-final`: exit0, штатный `gr1_table_multi_object_no_collision`, `gr1_joint`, `dex_cube`; build/reset, placement100/100,20 trace rows с двумя robot poses. Все9 загруженных USD layer SHA пересчитаны и совпали. Robot contact norms0, cube max2.1189518N: нулевые robot forces не засчитаны как успешная опора или управление. | PASS, loading smoke only |
| Минимальная сцена Green содержит плоский пол, свет, свободный маршрут и настоящий полный Green; одинаковый launcher поддерживает 1, 2 и ровно 100 env без копирования логики сцен. | Source и native1/2/100: общий make_env,106 bodies,53 joints,41 targets, floating root; floor1000×1000m/light/spacing25m. Все snapshot Python/launcher/profile hashes совпали с проверяемым head. `native-model` содержит реальные per-env arrays, в100-run масса shape100×106. | PASS |
| На 100 реально активных Green env выполняется проверенный WBC: сохраняются конечные per-env displacement/fall/step/contact outcomes. Показать 10-метровый batch и честную success rate; падения не скрываются, root teleport/pose playback запрещены. | QA stream-аудит всех1145 строк trace, каждая100 poses/velocities/41targets/25WBC outputs; все100 outputs активны каждый control. Независимый пересчёт dx:10.0027236938–10.1492862701m;100/100 success,0falls, min34steps/foot,68alternations. Step events и критерии gait проверены; support во всех1145controls каждой среды. max root delta/control0.0125558646m. Root writes guarded, reset после frozen outcomes, источник WBC main неизменён. | PASS для этого диагностического batch |
| Выборочный reset одной env не сбрасывает позы, время, счётчики и действия соседей; нет межсредовых контактов. Проверены behavioral tests и native trace на 2 и 100 env. | QA сравнила сырые before/after без Builder compare_neighbors: env0 pose меняется, counter1145→0, actions/history очищаются; все99 соседей и scalar clocks точно равны. Native2 аналогично. Полный inventory58colliders; консервативные native envelopes disjoint на каждом substep по instrumented source; сохранённые control-boundary envelopes пересчитаны QA для всех пар. Independent reset checker отвергает no-op и5neighbor mutations. Реальные WBC tests убивают reset-all mutant. | PASS |
| Сохранены remote tmux/PID/log/exit, команда, source/model hashes, throughput/VRAM и короткое нативное видео; независимые QA/Review обязательны. Это диагностическая ходьба, не сбор и не финальный заводской batch #7. | Четыре exit0/log/command/start/end/PID прочитаны; все9записанных PID отсутствуют, issue25 tmux отсутствуют, GPU0/1=282/431MiB. Сохранено имя прежнего100-job `green-walk100-issue25-r2`, pane928070/supervisor928095/native928096. Runtime/asset/model SHA пересчитаны. Видео локально ffprobe+кадр2.8s просмотрены. QA независима; Review ещё обязателен. | PASS на QA этапе; Review pending |

## Источник и физический смысл счётчиков

Выполненный product revision `3fd0c20`; `git diff --name-only 3fd0c20 7e1346129391fdf7aa8af82722b24b3ceccdd61f` даёт только `docs/diagnostics/green-reference.md`. Проверка `expected-source-sha256.json` против immutable snapshot каждого Green run совпала для всех Python в green_diagnostic/green_locomotion/green_presentation, shell launcher и profile. Зависимые green_arena/embodiment.py и inputs.py совпали с main и разрешённым merged snapshot; unmerged factory modules не импортируются. PR меняет WBC task только разрешением count100; drives/weights не повышены.

SDK подтверждён чтением pinned исходников: ManagerBasedRLEnv.step:213–229 выполняет20decimation iterations для PhysX, SimulationContext.step:745–746 вызывает physics_manager.step, PhysxManager.step:568–569 вызывает simulate(cfg.dt,0) и fetch_results. Physics dt0.001s, control dt0.020s. Wrapper считает реальные sim.step calls и вызывает original ровно один раз. **1145controls =22900 глобальных native physics steps =22.9s каждого env**, а не22900controls и не22900s.100env одновременно дают114500env-controls и2290000env-substeps, не2290000 последовательных глобальных physics ticks. В1/2 runs соответственно30/150controls,600/3000substeps; они НЕ прошли10m и не объявляются walking success.

Throughput пересчитан:114500/915.718108s=125.03848env-controls/s; глобально1.25038control/s,25.0077physics ticks/s, sim/wall≈0.025. Наблюдаемая общая VRAM0=282–7404MiB, steady headless≈2847MiB; пик и время включают overlapping scoped probes/audit overhead, не isolated benchmark. GPU1=431MiB весь trace.

Native support не подменён Python callbacks: callbacks на этом backend пустые, поэтому отсутствие cross-env collisions опирается на консервативное разделение всех collision bounds, а положительная опора на native foot forces. Raw trace хранит bounds на control boundaries и накопительный результат всех20substeps; полные per-substep transforms не записаны. QA проверила выполнявшийся wrapper и отсутствие накопленных overlaps; это предел независимого raw replay.

Все10600 native masses и inertia eigenvalues пересчитаны из URDF: max error8.91113e-7kg /3.34830e-8. Native model joint/limit/armature arrays сохранены внеGit; exact unchanged numerical actuator source и effective config соответствуют frozen main profile. Эта open-joint simulation profile не доказывает hardware coupled-motor equivalence.

ONNX `2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75`; config `3f69ace3e5fe65b59499b579d12376229942a2d08388e97efe3fb0942a9bdfb7`; все12frozen bundle hashes проверены. USD `a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88`; URDF `f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2`. Runtime SOURCE_SHA256SUMS свежая проверка без FAILED; Arena12dd2bd,Lab e3f7d9f,root VERSION3.0.0,metadata28.0.0,Sim6.2.0.0. SDK/пакеты не устанавливались.

## Команды и тесты

Local tests: `python3 -m unittest discover -s tests -v` —95total,86PASS,9explicitSKIP,0failures. `source-tests.log` содержит точный результат; source tests сами по себе не physics proof.

```bash
bash -n scripts/run_green_diagnostic.sh
python3 -m py_compile green_diagnostic/*.py green_locomotion/wbc_task.py docs/super-board/runs/issue-25-qa-v1/audit_native.py
python3 -m json.tool configs/green_presentation.json > /dev/null
git diff --check
PYTHONPATH=. python3 docs/super-board/runs/issue-25-qa-v1/source_mutations.py
```

Syntax/JSON/whitespace PASS. Последняя команда намеренно даёт2EXPECTED RED с process exit0: neighbor-always-pass и touching-allowed, каждый убит одной настоящей assertion; мутации только в памяти. `source-mutations.log`.

Remote read-only raw audit (script и expected-source manifest скопированы из этой directory; он не вызывает Builder seal/evidence helper):

```bash
ssh -o BatchMode=yes -o ConnectTimeout=10 ml-rig '/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python /home/mmv/isaac_lab_arena/issue25/issue25-audit-upload.py /home/mmv/isaac_lab_arena/issue25/issue25-qa-expected.json'
```

Exit0; `native-audit.json` — независимый итог, per-run hashes/denominator/displacement/continuity/steps/support/reset/mass. Исходник `audit_native.py` включён для воспроизведения. No-op/pose/count/action/clock/WBC-history mutations сырых snapshots отвергнуты. Новый native100-job не понадобился: текущие полные данные существуют и product source эквивалентен текущему head.

External behavioral tests (скопирован неизменённый tests/test_old_wbc.py в qa25-test-old-wbc.py):

```bash
ssh -o BatchMode=yes -o ConnectTimeout=10 ml-rig 'PYTHONPATH=/home/mmv/isaac_lab_arena/issue25/runs/hundred-r2/source GREEN_WBC_FREEZE=/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114 GREEN_WBC_PARITY=/home/mmv/isaac_lab_arena/issue5/qa-independent-8a69324/parity-fresh.json /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python /home/mmv/isaac_lab_arena/issue25/qa25-test-old-wbc.py -v'
```

6/6PASS,0skips; fixture SHA06e6a5f75f424bf34bb76dce33453aeb58645b4354413344bdcc7a4f3e8961e0. Мутация GreenWBC.reset, игнорирующая env_ids и вызывающая original(self,None), дала3/3expected behavioral failures, `external-reset-mutation.log`. До этого QA ошибочно выбрала старую v1fixture:1parity failure, затем другую schema:4errors; обе попытки сохранены в external-tests-wrong-v1.log / external-tests-incompatible-schema.log. Они не засчитаны в PASS; корректная fixture установлена из merged QA#5 документации, product код не менялся.

## Test-gap ledger и ограничения

| AC | Unit | Component | Native evidence |
|---|---|---|---|
|1|n/a SDK lifecycle|none host-only|reference-final build/reset/20observations,asset hashes|
|2|count guard/source syntax|frozen controller100 tests|native1/2/100 model buffers|
|3|test_forward_evidence.py:56 success thresholds; diagnostic denominator test|test_old_wbc.py:104 batch100|полный100-env raw audit|
|4|test_green_diagnostic.py:7,25 neighbor/clock/envelopes; negative mutations|test_old_wbc.py:44,88,104 owner reset/perturbation|selected-reset2/100,58collider audit|
|5|n/a receipts|source hash/profile audit|logs/PIDs/exits/GPU/native video|

Medium gaps (не скрыты): reset_audit сам проверяет соседей, но не отбрасывает полностью no-op reset; QA отдельно потребовала изменение selected pose/counts и проверила отрицательный no-op. Для будущих run рекомендуется встроить этот selected-state gate. Gait snapshot selected env0 сразу после reset остаётся прежним до следующего sample_forward; счетчик эпизода уже0, следующий sample создаёт новый GaitEpisode. Проверка последующих шагов после reset не заявляется. Нет полного per-substep raw transform replay; есть exact-source instrumentation и control-boundary raw replay. Seeds повторяются17/43/91:100env — не100независимых seeds. Новых high gaps без observational proof не осталось.

Security pass по всему diff: **0 HIGH/MEDIUM findings**. Trusted local CLI/filesystem automation, нет нового сетевого auth/input boundary; пути/env-vars не объявлены attacker-controlled. Полный diff и ownership источников просмотрены; проверки source не выдаются за physics validation.

Native video `/tmp/issue25-green-native.mp4`: SHA c459f251a54388a9a766efe24edb446ccb8c817e00b4885633e02ed47002dcfe; ffprobe720×1280,25fps,75frames,3s. ffmpeg frame2.8s просмотрен через local image tool: весь настоящий Green, обе стопы/пол видны. Медиа/модели/rawtraces остаются внеGit по явному заданию, screenshot embeds пропущены намеренно: это не browser/UI issue. Remote original `two-final/video/green-native-hero_0000.mp4`.

Сценарии factory/pickup не запускались и config владельца Scene3 не изменялся. Scene3 physics FAIL на PR8 head5a6daf4 не пересмотрен. #7 остаётся открытым. Для merge требуется независимый Review final head с exact-head gate; QA не merge/Done. Standing root authorization auto/cap0 применяется Reviewer, локальный старый cap400 не создаёт новый permission gate.
