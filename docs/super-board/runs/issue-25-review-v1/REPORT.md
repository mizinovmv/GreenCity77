# Независимый Review #25 / PR #27

Вердикт: **merge-ready**, без технических блокеров. Независимый reviewer проверил product head `33561035446dd5ade4abd41190bb087a9ba9cad8` против merge-base/main `de684980ff8aa077cdf0f1e769128afd5af980e6`. Reviewer commit добавляет только этот отчёт, read-only audit source/readiness и исправление числа тестов в Builder docs. Финальный SHA и итог exact-head merge gate фиксируются в PR comment, не предсказываются здесь.

## Независимость и порядок

AGENTS, полный super-review, super-board, actual Codex resolved code-review/codebase-design, ml-rig-ssh и pinned upstream AGENTS/author-environment прочитаны. Readiness PASS; ponytail отсутствует, применена разрешённая over-engineering-ladder. Дочерних агентов/CLI нет согласно прямому указанию. Standards, Spec, Code-grounder и Historian проверены самостоятельно; это не два внешних независимых scores. Никаких новых SDK, весов, GR00T, runtime или симуляционных jobs.

До Builder/QA summaries прочитаны буквальные пять AC issue25 и raw product diff; сформулированы гипотезы:

1. Все100 native Green действительно активны одновременно; CLI count недостаточен.
2. Success вычисляется из физического displacement; падения/reset/неполные строки не исчезают из denominator.
3. Selected reset сохраняет соседей, изоляция относится к каждому physics substep.
4. Executed source/model/runtime совпадают с поставляемым head, без unmerged зависимостей.

Предыдущего `super-review:report` нет. PR threads прочитаны: только author notes, не findings, не автоматически resolved. Risk two-way/Medium соответствует diff. Main является предком проверенного head. История/blame: в WBC task изменён только guard count1/2→1/2/100; исходная dynamics/owner/controller пришла с merged main. `3fd0c20→7e13461` меняет только Builder docs; `7e13461→3356103` добавляет QA directory. ADR directory отсутствует; найденная ранее ошибка29/58colliders исправлена instance-proxy traversal и фактически проверена58/58.

## Буквальные пять AC

| AC | Независимая проверка Reviewer | Итог |
|---|---|---|
| Built-in G1/GR1 source/asset build/reset/contact observations; zero actions только loading | Перечитаны reference-final command/log/exit, result,20 trace observations. GR1 штатный, build/reset true;9 USD SHA заново сверены с файлами. Нулевые robot forces не выданы за управление/опору, cube forces наблюдаются. | PASS smoke only |
| Floor/light/free route/full Green, единый1/2/100launcher | Исполненный Python/launcher/profile manifest заново вычислен из текущего Git head:29files совпали во всех трёх snapshots.106bodies/53DOF/41leaders/12mimics, free base, gravity−9.81. Flat1000m floor,25m spacing. | PASS |
|100 реально активных WBC,10m,per-env falls/steps/contact/honest rate | Самостоятельно повторён QA stream auditor без Builder helpers; дополнительно написан `audit_raw.py`:1145rows×100poses/velocities, finite/norm quaternion XYZW, все height≥.8/tilt≤.35. Dx10.0027236938–10.1492862701m;100successes,0falls,min34steps/foot,68alternations; native support в каждой среде. Root max delta/control0.0125558646m. | PASS diagnostic walking |
| Reset env0 сохраняет pose/time/count/actions соседей; no cross contacts; behavioral+native2/100 | Сырые selected-reset snapshots сравниваются без compare_neighbors, selected pose/counts действительно меняются, все99соседей и scalar clocks exact.2-env аналогично. No-op и5neighbor mutations отвергнуты. Native58colliders; wrapper вызывает original sim.step ровно один раз и проверяет conservative separation каждый substep. Control-boundary envelopes повторно проверены по всем парам. | PASS, предел raw replay указан ниже |
| Scoped receipts, hashes,throughput/VRAM/nativevideo; independent QA/Review | Четыре exit0,PID/log/command/start/end прочитаны,8recorded native/supervisor PID отсутствуют. Runtime SOURCE_SHA256SUMS пересчитан без FAILED; frozen12files verified. ffprobe и два native кадра просмотрены. QA report проверен и команды повторены. | PASS |

Нативный100-run содержит actual mass arrays100×106,100разных origins и100строк outputs в каждом общем control, а не100последовательных single-env запусков. Root guards запрещают write_root_* во время rollout; controller выдаёт только joint targets, нет playback/attachment/root writes в walking loop. Запуск использует pinned новый runtime, не старую сцену. `green_arena` dependency snapshot побайтно совпадает с shipped main, включая pinned embodiment/inputs hashes; нет импорта незамерженных #3/#4/#19.

Все10600 masses/inertia eigenvalues проверены относительно URDF: max errors8.91113e-7kg/3.34830e-8. По всем native buffers mass/inertia/armature/position/effort/velocity limits сравнение1/2/100 даёт exact zero difference. Robot effective configs совпадают по drives/spawn; единственная численная разница — initial right_ankle_pitch target7.45058e-9rad между1 и2/100. Это batch-dependent float rounding reference inference, не изменение drive/массы/суставов. Hardware coupled-motor equivalence не заявлена.

## Команды, числа и физический смысл

- `python3 -m unittest discover -s tests -v`: **95total=86PASS+9SKIP**,0failures. Прежняя Builder docs фраза95passed исправлена. Skips относятся к внешним fixtures и не засчитаны в PASS.
- Точная external QA команда из REPORT повторена на mlrig с `GREEN_WBC_PARITY=/home/mmv/isaac_lab_arena/issue5/qa-independent-8a69324/parity-fresh.json`: **6/6PASS**,0skips. Старые ошибочные QA fixture attempts не засчитываются.
- `bash -n scripts/run_green_diagnostic.sh`; py_compile всех добавленных/изменённых Python; json.tool JSON; `git diff --check`: PASS.
- QA `source_mutations.py`:2expected RED; independent reset auditor:6data mutations rejected. Reviewer `PYTHONPATH=. python3 docs/super-board/runs/issue-25-review-v1/adversarial.py`: root writes forbidden/restored, NaN/neighbor actions/reset clocks, touching/inverted envelopes, failed/missing denominator rows PASS. Эти source assertions не являются physics validation.
- Повторён `audit_native.py` из PR с заново вычисленным manifest, не Builder seal: exit0. Собственный `audit_raw.py` на pinned remote Python: exit0; minz0.8627407551,max raw-quaternion tilt0.1210844165.

1145controls×20decimation=**22900общих native physics ticks**,dt.001s,**22.9sim seconds каждого env**.100env дают114500env-controls/2290000env-substeps. Это не22900controls и не22900секунд. Wall915.718108s,125.03848env-controls/s,25.0077global physics ticks/s. Пик7404MiB включает overlap scoped probes; steady≈2847MiB, не isolated performance benchmark. На момент проверки GPU0/1=282/431MiB; посторонние tmux/jobs и reverse tunnel не тронуты. Диск33GiB свободно, симуляции не перезапускались.

Arena12dd2bd,Lab e3f7d9f; VERSION3.0.0,metadata28.0.0,Sim6.2.0.0 проверены отдельно. ONNX2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75,USD a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88; URDF f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2. Original Green WBC reuse явно разрешён; weights остаются внеGit.

Видео `/tmp/issue25-green-native.mp4`:720×1280,25fps,75frames,3s,SHA c459f251a54388a9a766efe24edb446ccb8c817e00b4885633e02ed47002dcfe. Извлечены и просмотрены native кадры1.0/2.8s: полный Green,стопы,пол; видимое изменение позы. Это two-env короткий ролик, не визуальное доказательство всех100. Raw100trace несёт batch proof. Медиа/rawtraces/веса не добавлены в Git.

## Gaps, risks, truth-check

Нет обязательных product fixes. Standards0blocking; Spec5/5; самостоятельно выполненный adversarial truth-check high confidence90/100; отсутствие второго агента не скрывается. Ladder не выявила лишних abstractions/dependencies: маленький evidence interface, отдельно native measurement adapter, существующий WBC constructor вместо копии controller. Удаление measurement module убрало бы запрошенную contact/isolation проверку.

Явные пределы доказательства, не новые AC:

- `reset_audit` проверяет neighbors, но no-op selected reset самостоятельно не отвергает. В этом принятом batch independent checker проверил изменение selected pose/count/actions и убил no-op mutation; будущим runs нужен тот же independent audit. Не заявляем проверку дальнейшей ходьбы после reset. Gait selected env обновится при следующем sample, немедленный snapshot ещё старый; соседи сохраняются.
- Полные transforms каждого substep не записаны. Каждый substep покрыт verified-source instrumentation/накопительным fail flag; raw replay доступен на control boundaries. Это сильнее zero-events inference, но не полный per-substep replay.
- Повторены три seeds, а не100independent seeds; это single100-env diagnostic batch. Короткие1/2runs не прошли10m и не объявлены success.
- Первые собственные assertions Reviewer были излишне строгими: launcher.log может быть пустым при успешной перенаправленной работе; quaternion сначала ошибочно трактовался как WXYZ. Проверены pinned XYZW semantics и исправлен только аудитор; product не менялся. Ошибочная readiness попытка передала имя shell script как skill; повтор с зарегистрированным super-board PASS, skill не устанавливался и настоящий missing requirement не обходился.

Scene3 PR8/head5a6daf4 physicsFAIL/Ready не пересмотрен; #26single pickup,#6fourtools,#7factory остаются нерешёнными. Review не утверждает factory success и не закрывает общий goal.

Merge разрешён только через authoritative root config auto/cap0/human_approves_merge=false, `super-board-merge-gate.sh --expect-head <finalReviewedSHA>` после ready. После gate необходимо отдельно подтвердить MERGED и ancestry mergeCommit на fetchedmain; только затем issue25Done/close. Gate/pending outcome фиксируется PR/issue comment.
