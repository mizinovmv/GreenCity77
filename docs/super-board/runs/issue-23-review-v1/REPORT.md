<!-- super-review:report -->
[reviewer] [report] ✅ merge-ready · round 1 · независимый Reviewer #23
Did: literal issue23 AC → raw diff → собственные гипотезы → QA/Builder; product head `92607a9f86ac65b19918b967def6f792a9cdae2a`, base main `2a22770f7859fbe8b9355465012d64bcaeafc4e1`.
✅ Done: все пять AC preliminary presentation; immutable evidence, visual/media checks, current-main integration и тесты ниже.
Next: exact-head Super Board merge gate; Done только после подтверждённого merge ancestor.

| ID | Owner | Class | Where | Finding | Status |
|---|---|---|---|---|---|
| — | reviewer | No issue | `green_presentation/capture.py:14`; `scripts/run_green_presentation.sh:6` | Frozen r69 и actual merged WBC проверены раздельно; актуальный capture достигает pre-launch seam с merged probe и эквивалентной конфигурацией. | verified |
| — | reviewer | No issue | `green_presentation/background.py:5`; `profile.py:21` | Реальные SimReady benches визуальны; neutral rigid/collision/joint/articulation отключены, геометрия сохранена. | verified |
| — | reviewer | No issue | `scripts/export_green_social.py:25`; `docs/presentation/green-native-hero.md:75` | Native175/7s и social125/5s при25fps, непрерывный excerpt и достоверные титры. | verified |

## Независимость и гипотезы

До QA/Builder: проверял устаревший импорт WBC, скрытую физику фона, неверную временную шкалу и несовпадение evidence/source. Затем прочитаны actual QA REPORT, PR body, обе lane summaries, все11 native author-note threads с replies. Это пояснения автора без finding/reply, не approvals; unresolved defect threads отсутствуют. Дополнительные QA-файлы объяснены native file notes при публикации review. Предыдущего super-review report именно в PR24 нет. Review19 R1/R2 относятся к другой PR: здесь не закрываются и не переносятся автоматически.

Readiness actual Codex/root config PASS; загружены resolved super-board/super-review/code-review/codebase-design. Ponytail отсутствует: применена объявленная over-engineering-ladder. Standards/Spec, code-grounding и history проверены лично: прямой запрет пользователя на детей имеет приоритет над subagent-рецептами навыков. История diff: product `ef4b09c`, затем docs-only QA `92607a9`. Новых внешних зависимостей/solver/controller не добавлено. Небольшой adapter оправдан реальным seam: immutable r69 не имеет callback, merged probe уже имеет; monkeypatch обратим в finally. Дублирующий controller не создан. Confidence95/100; две независимые дочерние оценки не заявляются.

## Actual merged WBC, source equivalence и зависимости

`origin/main` действительно содержит WBC stack17/21/22; main `2a22770`. Пофайлово сравнен фактический remote `hero-r4/source/green_locomotion/*.py` с Git objects main. Единственная разница — `probe_wbc.py`; остальные17 Python файлов совпадают. Merged probe SHA256 `9611b926718ddbb89812d18ed1fc4ea4bb926cdf25cea75ebf3668a054628657`.

Дельты probe: visual callback, proof_seeds/participating и исправленная проверка shoulder/wrist handoff. Handoff/reset/seed-proof изменения условны для ten_metre_proof; launcher23 его не включает. В short режиме initial/live seeds остаются17/43, participating=True, navigation/targets/reset/step совпадают. Source/controller bytes не объявляются одинаковыми целиком: historical r4 относится к r69, а не автоматически к новому main.

В pinned runtime независимо выполнен **configuration-only integration** текущего `capture.main` с фактическим merged probe (модули main извлечены из Git в /tmp, без worktree). `app.launch_simulation` заменён sentinel, который останавливает выполнение до SimulationApp/env/renderer. Пройден actual probe config path и presentation allowlist. С launcher ISAACSIM_ASSET_ROOT и после нормализации только output_dir recorder конфигурация побитово эквивалентна JSON cfg r4: `MERGED_CFG_DELTA []`. Первый диагностический вызов без launcher asset-root выявил4 marker-path отличия и output_dir; исправлено окружение проверки, не product. Это не новый rollout и не доказательство физики merged ten-metre режима.

Launcher по умолчанию **явно** сохраняет historical immutable r69 для воспроизведения опубликованного r4; не подменяет main и не выдаёт r4 за новый WBC-run. `GREEN_WBC_SOURCE` позволяет выбрать current snapshot. Этот выбор пригоден для AC23, где неизменность short-run physics обязательна. Имена `green_locomotion.probe_wbc`, GreenWBCCfg, launch_simulation и hook main проверены. Handoff вставляет hash-verified immutable green_arena dependency; реальные inputs/robot meshes/weights сверены аудитом. Отдельные green_task/scenes deps PR18/8 всё ещё OPEN: их не сливали и готовность full factory не заявляется.

## Проверки Reviewer

- Exact QA command `bash docs/super-board/runs/issue-23-qa-v1/verify.sh`:56 RUN,51 PASS,5 SKIP; Python/shell/JSON и diff checks PASS.
- Temporary noncommitted merge main в этом checkout, затем тот же exact command:92 RUN,83 PASS,9 SKIP. Merge clean; затем `git merge --abort`; product не изменён. Скрипты syntax/JSON проверены также на combined source. Gate повторяет owning root-config checks против актуальной main.
- Новый CPU audit сохранённых remote artifacts:6245 runtime files, Arena12dd2bd/Labe3f7d9f, VERSION3.0.0/package28.0.0/Sim6.2.0.0; actual model/assets/source bytes PASS. Все350 trace records и все поля побитово равны r69 prefix, включая root/q/dq, targets, applied torques, seeds/observations/contacts. Gates PASS;2.33005/2.34065м. Результат `runtime-audit.log`.
- Remote presentation Python/profile SHA256 совпали с reviewed Git bytes; QA commit product tree эквивалентен ef4b09c. Последующий review commit меняет только этот docs-каталог.
- Независимо повторён native OpenUSD test:1 PASS (pinned runtime, существующий presentation source с подтверждёнными хешами). Никакой новый renderer/simulator не запускался.
- ffprobe с полным decode count: native720×1280,175frames/25fps/7s; social1080×1920,125frames/25fps/5s. SHA256 master `15f966c29af04037cd8a5ca9eb592ae14b30e2ac18ded59efcc4145fe5565f43`, social `124d48e4bccf450c71eb856c573922637486822b0408a0629246fe1d216bb385`. QA byte-identical re-export проверен как дополнительное свидетельство, не назван новым re-export Reviewer.
- Просмотрены реальные full-size before/after4s,35-frame contact sheet и social frame. Суставы, корпус, голова и полные стопы читаемы, сильного black crush/overexposure нет. Native первый фон кратко темнее из-за material warmup, тело видно; social не использует первые2s. Time mapping native(i+1)*.04 и social(i+51)*.04 подтверждён recorder/probe path и trace time.
- До remote действий осмотрены tmux/jobs/GPU/RAM; r4 PIDs отсутствуют, exit0. Чужие jobs, tunnel, runtime, package versions не менялись. Все медиа/raw/model assets вне Git.

## Gaps и риски

Полный factory episode/10м/4tool pickup-release-settle/crate/100env и кадрирование будущего рабочего стола остаются открыты. `apply_profile(...floor_name='floor',light_name='light',include_background=False)` предоставляет нужный seam; readiness полного factory runtime здесь не доказана и не AC23. Camera сейчас рассчитана на короткую ходьбу. Social CLI намеренно ограничен данным7s master. Исторические JSON/logs не криптографическая аттестация измерений; уверенность опирается на согласованные immutable sources/model hashes, полный trace и настоящие native media. Review source/config проверки не объявляются physics validation. Security review diff: конкретных exploitable High/Medium не найдено. Human merge gate не придумывается: authoritative root config auto/auto_max_lines0/human_approves_mergefalse.
