# Независимая QA #23 / PR #24 — PASS

Проверенный product head: `ef4b09ca4af01bf6088f26d25a9890493a818993` (actual GitHub head сверён перед takeover). База diff: merge-base с `origin/main`. QA выполнялась в отдельном предоставленном T3 checkout; использован upstream существующей PR branch `t3/issue23-robot-visual-polish`, без нового PR и shell worktree. Дочерних агентов/agent CLI не было. Builder checkout и QA19 checkout не изменялись.

Это независимый пересчёт сохранённого физического запуска r4 и новые host/OpenUSD проверки, а не новый rollout. Доказательства Builder не принимаются по его утверждению: проверены фактические файлы, хеши, полный trace, код runtime и декодированные медиа. Полный заводской эпизод, 10 м, сбор и 100 env не являются AC этой карточки и не закрыты данным PASS.

## Literal AC issue #23

- [ ] На реальных кадрах лучше читаются корпус и суставы Green; стопы и рабочая зона не обрезаны, отсутствуют провалы в чёрное и сильный пересвет. Сохранены сравнимые до/после кадры и native/render настройки.
- [ ] Есть короткий нативный MP4 и вертикальная версия для соцсетей1080x1920 (допустим720x1280 preview), с корректной временной шкалой и фактическим движением; заголовки краткие и достоверные.
- [ ] Свет/материалы/камера отделены от контроллера и физики: не меняются геометрия,массы,суставы,приводы,seed/состояния ради кадра; нет pose playback, телепортации, скрытых опор, AI-замены или фальшивого сбора. Источник кадров и source/model hashes сохранены.
- [ ] Запуск воспроизводим на mlrig с tmux/PID/log/exit; чужие jobs и SSH tunnel не затронуты. Медиа/ассеты/веса вне Git; в Git только код, конфигурация, тесты и документация.
- [ ] Профиль пригоден для записи полного заводского эпизода. Предварительное видео честно показывает только фактически подтверждённую ходьбу/манипуляцию, не утверждает10м,сбор или100env до получения доказательств.


## Покрытие и результаты

| AC | Unit / component | Runtime / media / наблюдение | Результат |
|---|---|---|---|
| 1 | Визуальная читаемость оценивается на реальных кадрах, unit n/a | Независимо извлечены native frame99 r69 и r4 (4,00 s); одинаковое физическое состояние подтверждено full-trace comparison. Просмотрены полноразмерные before/after/social PNG и независимо созданный contact sheet 35 кадров по всему master. Шея, плечи, локти, таз и колени различимы; голова/стопы/площадка вокруг ног целиком. Нет сильного клиппинга светлых поверхностей или потери корпуса в чёрном. Настройки сохранены в profile/configuration audit. | PASS |
| 2 | `test_native_frame_time`; export CLI guard | ffprobe с декодированным count: native 720×1280,175 кадров,25fps,7s; social 1080×1920,125 кадров,25fps,5s. Новый запуск export CLI дал побайтово идентичный итоговый MP4. Титры короткие, достоверные, не закрывают тело/стопы. | PASS |
| 3 | `test_unknown_physics_field_rejected`, `test_configuration_diff_catches_controller_changes`; native USD test | Все 350 trace records побитово совпали со всеми полями r69 prefix, включая feet/contacts, policy observations/actions, root/q/dq, targets/torques/seeds. Исходники locomotion, реальные веса/robot inputs проверены SHA256. Native joint buffers, cooked frames, drive profile, root guards равны baseline. Из cfg изменены только 11 визуальных путей (см. remote-audit.log). | PASS |
| 4 | Shell/Python/JSON syntax; fresh host suite | r4 имеет log/command/source snapshot/PIDs/start/end/exit0; процессы421170/421171 отсутствуют. Run 08:45:41–08:48:59 UTC. Launcher ограничен2env/1800s, GPU0 UUID и budget guard. Перед CPU проверками осмотрены tmux/PIDs/GPU/RAM; чужие jobs и tunnel не менялись. | PASS |
| 5 | Проверен публичный adapter `apply_profile` и документированный вызов | floor_name/light_name/robot_name, include_background=False позволяют применить профиль к финальной factory cfg; камера задаётся JSON. Adapter не меняет task/reset/control. Наличие уже готового полного эпизода не требуется. Полная factory capture остаётся интеграционной работой после Scene#3/#5. | PASS |

## Физическое доказательство и provenance

Фактический run: `/home/mmv/isaac_lab_arena/issue23/runs/hero-r4`; baseline: `/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69`. `audit_saved.py` — воспроизводимый CPU audit; `remote-audit.log` содержит новый вывод независимого запуска, не копию Builder comparison JSON.

- 350 controls ×20ms=7s, seeds17/43,2env. Нулевой navigation первые100 controls; движение следующие250. Displacement2.330049514770508 /2.340653419494629m; по8+7 шагов и14 alternations, min height0.8644168m, max tilt0.1172949rad, peak mimic3.2241223379969597e-7rad. Все шесть записанных gates PASS. По всему trace повторно проверены finite/upright/support>5N после grace15/mimic/zero-drift; отсутствие reset подтверждено непрерывными controls/seeds, root guards, кодом fail-fast и завершением350 controls. Raw terminated/truncated отдельно в trace не пишутся, поэтому no_reset не представлен как независимое измерение этих двух bool.
- Все Python locomotion файлы r4 равны r69. Проверены все файлы `source.sha256`, фактический frozen bundle по provenance и dependency executed_sha256, physics-log hash, audited conversion inputs/outputs и исходные robot assets по provenance. Проверены реальные исходные meshes/URDF из `green_open_source`, без копирования в Git. ONNX `2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75`; USD `a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88`; prepared URDF `f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2`.
- Четыре presentation Python, launcher, profile и native USD test совпадают SHA256 между tested PR и remote источником. Profile `30a976600050a0a5bf3ea37bbe8851abd7c01e55a18ea87c749bb7b984d55180`.
- Pinned runtime — архив без .git: проверены SOURCE_REVISIONS и все6245 записей SOURCE_SHA256SUMS. Arena12dd2bd73077ac3dd842202c74b152596a806014; Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4; root VERSION3.0.0, installed package28.0.0, Sim6.2.0.0. Никаких upgrades. Прочитаны upstream AGENTS и author-environment, native recorder.step и env.step: capture после control с stride2, первый кадр0.04s.
- Background root `furniture_workbench_standard_e01/simready_usd/sm_furniture_workbench_standard_e01_01.usd`, revision7879e0e50423290300ac20ecd6e727325f680b60, SHA7956014afcc1746716a19a233fc14ba3af04fd71b1785da899b85bf55d045347. Оба background audits active_physics=[]; bounds y[2.22417,2.75726] вне прохода. Код выключает neutral rigid/collision/joints и снимает articulation API до clone. Native USD integration1/1 PASS на настоящем pxr, без mock и без simulator launch.
- Root write methods запрещены после initial reset; task подтверждает floating base, физические контакты и реальные actuator targets. Презентация не содержит playback, root/object writes, attachments, скрытых опор или AI. Движение совпадает с baseline по всем состояниям и моментам, а не только по картинке. Существующий WBC используется как данный task input; QA #23 не переутверждает решения по его авторизации за пределами этой карточки.

## Медиа и точная временная шкала

Медиа остаются вне Git по прямому указанию пользователя. Поэтому inline screenshots/стандартные browser viewports не публикуются; это native app, браузерные средства не использовались. Сохранены исходные кадры и сравнимые физические timestamps, без AI обработки.

- Native: remote `hero-r4/video/green-native-hero_0000.mp4`, local `/tmp/green-hero-issue23-r4/green-native-hero_0000.mp4`; SHA256 `15f966c29af04037cd8a5ca9eb592ae14b30e2ac18ded59efcc4145fe5565f43`.
- Social: local `/tmp/green-hero-issue23-r4/green-social1080-final.mp4` (remote `hero-r4/social/`); SHA256 `124d48e4bccf450c71eb856c573922637486822b0408a0629246fe1d216bb385`. QA re-export `/tmp/issue23-independent-qa/social-reexport.mp4` имеет тот же hash.
- Social i=native i+50; физическое время(i+51)×0.04s, от2.04 до7.00s; native от0.04 до7.00s. Удалено только2s начального стояния; внутри движения склеек, замедления, циклов, crop или grade нет. Полный master сохраняет старт. В исходном нулевом участке кадр0 имеет короткую тёмную фазу материала фона; тело остаётся читаемым, в social этой фазы нет. Это не падение или маскировка падения.
- Baseline master SHA256 `ca229bda64eba2b4762cd4c271da9b3d6ff919eab4ffe75cd1f46b2c3921372b`; independently extracted before99 `/tmp/issue23-independent-qa/before-frame99.png` SHA`1e58205ec56dbcdceb61e22ebc89f9b575da829eb817fb7e5f53c4262e205a10`; after99 `/tmp/issue23-independent-qa/after-frame99.png` SHA`386d9b3d16820f01ba87dadfddc945f6c82fadaa0066c93f495da25e896f140a`. Оба равны предоставленным PNG. Social full-size `/tmp/green-hero-issue23-r4/social-final-4s.png`; независимый contact sheet `/tmp/issue23-independent-qa/qa-contact.png`. Hashes/ffprobe — media-audit.json.

## Команды, test gaps и security

`Local tests: bash docs/super-board/runs/issue-23-qa-v1/verify.sh`

Новый host run:56 tests RUN,51 PASS,5 SKIP (не «56 PASS+5skip»). Skips требуют native dependencies. Python py_compile всех изменённых Python, bash -n обоих shell, JSON parse и git diff --check PASS. OpenUSD отдельно выполнен: `PYTHONPATH=/home/mmv/isaac_lab_arena/issue23/presentation-code /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python -m unittest discover -s /home/mmv/isaac_lab_arena/issue23/presentation-code/tests -p test_presentation_usd.py` →1 test PASS.

Remote audit: скопировать audit_saved.py на mlrig в новый /tmp path; выполнить `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python /tmp/issue23-independent-audit.py`. Это CPU/OpenUSD evidence inspection; новый simulator не нужен. Изменённый только в памяти torque control121 служит negative control: аудит обязан упасть на applied_torque, исходные runtime artifacts не меняются.

Test gaps (not written): Medium — отдельный automatic full-factory adapter integration после готовности Scene#3; Low — параметризованный exporter для произвольной длины native master (текущий social CLI намеренно принимает только этот7s master; сам adapter пригоден для полной сцены). Визуальные AC проверены фактическими кадрами, автоматический pixel score не подменяет визуальную оценку. Границы camera framing для будущего pickup должны проверяться на полной сцене. Состояния/score/reset isolation нового task этой PR не изменяются; host suite и frozen probe selected-controller isolation проверены. High непокрытых AC не осталось.

pr-security-review:0 findings. Полный diff к main прочитан; проверены subprocess argv, отсутствие shell=True/eval/untrusted deserialization, immutable output guard, локальные config/cache paths. Concrete exploitable High/Medium не найдено. Security и standards/spec анализ выполнены самим QA: прямое «без детей» пользователя имеет приоритет над skill sub-task предписаниями. Readiness всех required Codex helpers PASS; conditional browser/JS helpers не применимы.

## Ограничения и handoff

PASS относится к preliminary short clip и adapter. QA не запускала новую симуляцию и не доказывает полную задачу, но независимо проверила реальные существующие runtime state/torque/source evidence. Сохранённые JSON не являются криптографически заверенными измерениями; доверие основано на согласованном source snapshot, хешах, логах, полном trace, native master и воспроизводимом byte-identical export. Визуально проверены35 распределённых кадров плюс full-size сравнение, не каждый кадр вручную; все175/125 декодированы ffprobe, все125 social воспроизведены exporter.

Финальный QA commit добавляет только этот каталог docs с QA audit scripts/logs/metadata/report. Tested source SHA → final docs-only SHA: product tree (configs/green_presentation.json, green_presentation/, scripts/export_green_social.py, scripts/run_green_presentation.sh, tests/test_presentation*.py) идентичен ef4b09c; проверить `git diff --exit-code ef4b09ca4af01bf6088f26d25a9890493a818993 HEAD -- configs green_presentation scripts tests`. Финальный полный SHA фиксируется в issue/PR handoff comment после push. Независимый Review/current-head gate ещё обязателен; merge/Done/watch QA не выполняет.
