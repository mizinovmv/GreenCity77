# #29 — независимый технический аудит управления, WIP-PARTIAL

**Корневая ошибка интеграции, объясняющая неустойчивую стойку, не доказана.**
Повторять неизменённое PPO не рекомендую. Следующий эксперимент — измерить
эффективность малого общего hip-roll residual **после физического входа parent
в опору**, до нового обучения. Ниже один конкретный пилот и критерий отказа.
Это solver audit, не формальные QA/Review и не acceptance #29.

Проверен PR33 на `e069ef498aeaf8bf2d88b88cc82cd12ff67db70e`, база #28
`4293aed4318df3ab82e0c82e5dd1e05d507607ac`. T3 checkout первоначально был
`b4b2e70`; текущая подготовленная ветка fast-forward к исходникам PR, без нового
worktree/ветки/children/agent CLI. До чтения Builder summary прочитаны AGENTS,
полный AC issue29 и raw diff task/train/config/resume/audit; сформулированы четыре
гипотезы: неверный привод/target; reset/observation/bootstrap ordering; critic/
normalization подавляют actor; неверная экстраполяция authority на опорную фазу.
Затем прочитаны recipe, отчёты v1–v7, issue/PR discussion и raw evidence.
Actual Codex build readiness PASS; resolved skills загружены, conditional
code-review/diagnosing-bugs разрешены. Simplest-first: только этот отчёт в Git.

## Находки по приоритету

**P1, пробел доказательства управления: поддержанная hip authority не измерена.**
`green_wheels/authority.py:38` начинает все импульсы непосредственно с reset.
В `authority2-v26` первый 10ms sample всех девяти arms имеет нулевые wheel forces.
Hip ±0.075rad действительно даёт omega_x около ∓0.152rad/s: среднее ускорение
∓15.2rad/s², gain около −203rad/s²/rad **в воздухе**. Но left-hip negative env0
имеет terminal на 70ms, positive env1 на 50ms; right-hip negative env0/env1 на
20/50ms. Поэтому на 100ms нет ни одной пары одного env с обоими знаками hip input
без предшествующего terminal/reset. Центральную опорную производную из этих
endpoint нельзя получить. Это новая количественная проверка полноты сравнения,
не обвинение прежнего отчёта, который уже оговаривал пределы authority.
Следствие: оснований назначать стабилизирующий hip feedback по airborne gain нет;
оснований считать привод физически неспособным к балансировке тоже нет.

**P2, credit сильно зависит от обученного value, но его поломка не найдена.**
`green_wheels/rl_config.py:8,19`: 32×10ms rollout; gamma=.99 имеет e-fold 0.995s,
gamma×lambda=.9405 — 0.163s. Прямой GAE-вес ошибки через 32 controls=.14044,
через 100=.002167; gamma^200=.13398. Поздний lateral уход parent на 1–2.5s
должен передаваться преимущественно через value/раннюю shaping, а не прямой
terminal credit. Это конкретный временной разрыв, **не доказательство**, что
rollout32 или gamma неверны: хороший critic способен его компенсировать.

Read-only разложение сохранённого первого rollout: A_reward — обратная рекурсия
`r + gamma*lambda*(1-done)*A_reward`, A_value=A_raw−A_reward; обе части центрированы
и поделены на общий std(A_raw). Bootstrap последнего шага входит в A_value.
Это разложение, не объявление reward-only gradient правильным контроллером.

|first rollout|done / 2048|std A_reward / A_value|norm actor gradient reward / value|cos(total,reward)|KL только нового input norm|
|---|---:|---:|---:|---:|---:|
|v17|17|.34579 / .50257|.98445 / 1.63227|.83328|.0005130|
|v18|13|.30072 / .46939|1.04396 / 1.62896|.75022|.00005391|
|v22|13|.30072 / .46939|1.04396 / 1.62896|.75022|.00005391|
|v33 fresh value|11|.27910 / .10477|2.34268 / .90925|.93064|.00002710|

В v33 гипотеза «случайный fresh critic доминирует policy-gradient» не подтверждается.
Но этот первый rollout не доказывает качество critic поздних updates/состояний.
v18/v22 совпадают до первого update, как и заявлено в v6; не считать их двумя
независимыми исходными выборками. Все четыре log-prob ratios воспроизводятся
с max|ratio−1|≤9.54e−6, V(s) с maxerror≤9.54e−7.

**P2, наблюдение не полностью определяет support-dependent value.**
`green_wheels/rl_task.py:17` и `rl_config.py:13`: один MLP input для actor/critic,
без root height, contacts, COM relative support или истории сверх previous action.
Вертикальный перенос одинаковых q/dq/gravity/velocities оставляет этот input
неизменным, но может изменить loaded/height reward/done. Это структурная
частичная наблюдаемость, не доказанная причина нынешнего падения. Нельзя выдавать
общий obs_normalization за нормализацию returns: native critic output/value loss
не нормализованы. Добавлять новые critic inputs до проверки physical control
authority сейчас менее информативно, чем рекомендованный ниже пилот.

## Проверенные альтернативы и физические интерфейсы

- **Mapping/reset.** Raw `compare-0-initial.json` снят до первого action/step,
  8env: native quaternion XYZW восстанавливает projected gravity с maxerror
  2.371e−7; wheel block `[sinL,sinR,cosL,cosR]=[0,0,1,1]`, previous actions нулевые.
  Во всех четырёх rollout previous-action input точно совпадает с предыдущим
  clipped dispatched action на nonterminal transitions (maxerror0).
- **Actions/доступность.** Пассивные 12 mimics не action channels. 41 leader position
  targets плюс 2 wheel efforts; в pinned JointPositionAction сначала scale,
  затем default offset, затем physical-range clip. Это absolute default+residual,
  не интегратор и не приведение crank/motor углов из старого WBC. На180 raw
  authority controls all41 targets совпадают с default+scale×action с maxerror
  2.981e−9rad; readback compare8-v19 подтверждает перечисленные ниже caps.
  Hip/knee/ankle leaders имеют ненулевые Kp1000/Kd50, caps120/120/60Nm и 6rad/s;
  wheel scale30Nm и finite speed20rad/s. Actual small roll targets и native
  реакции опровергают гипотезу отсутствующего leg drive. `applied_torque` implicit
  drive остаётся telemetry, не независимым измерением solver joint impulse.
- **RSL interfaces.** Установленный PPO отдельно клипует actor и critic, поэтому
  общий Adam не означает общего gradient budget. На первом последовательном
  512-sample diagnostic batch v33 preclip norms actor7.551/critic3.831; их нельзя
  выдавать за конкретный случайный minibatch исторического optimizer. Adam
  частично компенсирует равномерное масштабирование градиента; postclip norm1
  сам по себе не доказывает недостаточный learning signal.
- **Normalizer/clip.** Actor/critic обновляют input statistics после PPO update,
  не при каждом forward. Isolated norm KL в таблице меньше target .01; он не
  объясняет v33 regression. Raw Gaussian actions/logprob хранятся до clamp,
  физика получает clamp±1; это native RSL convention, не найденная подмена PPO.
  Ненулевая saturation остаётся измеряемым фактором, не доказанной причиной.
- **Temporal ordering.** Pinned manager: actions → десять 1ms steps → counters →
  done → dt-scaled rewards → selected reset → new observations. Native failure
  latch читается до reset; done обрывает GAE. Timeout bootstrap использует native
  RSL V(s_t) convention, не reset-state critic. Это приближение upstream, не
  доказательство точного terminal-value bootstrap. Закрытые bool reset/RNG/
  timeout499/contact-cdist проблемы не объявляются новыми находками.
- **Dynamics/units.** Reward manager умножает rate weights на .01 один раз;
  PD uses rad, rad/s, Nm; wheel motor τω peak150W следует параболе
  τ=30(1−ω/20) для положительного motoring. Generalized mirrored ankle signs
  нельзя назначать по внешнему виду robot. COM_world и COM_body не смешивались.
  Impact9.034722Ns=9034.722N за1ms остаётся wheel/plane событием с малой positive
  separation; ни initial deep overlap, ни механизм этого overspeed здесь не доказан.

Старый разрешённый WBC полезен как контрольная архитектура: separate obs/action
defaults, named ankle M2J, 25 body residuals вместо 43, 20ms period, motor-reflected
gains/armature/friction (`green_locomotion/old_wbc.py`, `wbc_dynamics.py`). Это
не wheel checkpoint и не основание переносить его caps, сцены или runtime.
Original URDF effort1e7 не motor rating. [Atlas On a Roll](https://bostondynamics.com/blog/atlas-on-a-roll/)
описывает настройку существующего whole-body framework и actuation; готового
численного Green recipe это не задаёт. [Native RSL5.5.1 PPO](https://github.com/leggedrobotics/rsl_rl/blob/v5.5.1/rsl_rl/algorithms/ppo.py)
сверен с установленным source; SDK/dependencies не обновлялись.

## Ровно один рекомендуемый следующий пилот

**Supported common-hip residual, 0 PPO updates, parent v22 frozen.** Три arms
(baseline, common left+right hip-roll +.0075rad, −.0075rad), каждый 8env одного
training seed20261116, одинаковый initial reset. Все первые0.8s — настоящий
parent inference/physics; intervention0.8–0.9s только через action manager
(±.05 normalized/channel), затем parent feedback до1.2s. Parent продолжает
пересчитываться каждые10ms во всех arms. Это измеряет **эффективный замкнутый
отклик parent+plant**, не open-loop B matrix. Параметры/thresholds/caps прежние;
никаких mid-rollout state writes, recorded pose playback или hidden support.

Численное проверяемое предсказание экстраполяции airborne gain:
две hips ×203 ×.0075 ×.1 ≈.30rad/s изменения omega_x на arm, около.60rad/s между
знаками. Оно может оказаться неверным на опоре — это и проверяется. Считать
положительным результатом для дальнейшего support-aware residual controller:
минимум6/8 **полных пар** без terminal до1.2s, оба wheel Fz>20N непосредственно
перед0.8s, одинаковые pre-intervention states; устойчивый знак central response
в≥6парах и median half-difference |Δomega_x|≥.03rad/s на0.9s. Сохранить signed
roll/gravity, world COM-relative-axle, lateral velocity, targets, raw native dq,
contact impulses и caps на1ms/10ms. Результат по каждой из24попыток, включая
startup failures, обязателен; нельзя заменять потерянную пару autoreset endpoint.
Wall≤600s remote tmux; не добавлять training при отказе критерия и не расширять
амплитуду задним числом. Это проверка необходимой control structure, не stand PASS.

## Новое evidence и состояние handoff

Новой физики/обучения не запускалось: только bounded native-RSL CPU offline audit,
без optimizer updates. Remote `/home/mmv/isaac_lab_arena/issue29/control-audit-v1b/`:
`OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 timeout --signal=TERM --kill-after=10s 240
/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python -u audit.py`.
Remote tmux, launcher/pid/log/start/end/source hashes/exit сохранены, wall2s, exit0.
Предыдущий `control-audit-v1` exit1 сохранён: CPU map_location не переносит строку
storage.device, native batch generator создал CUDA indices. Аудитор исправлен
на read-only slices без изменения storage/модели runtime; это ошибка диагностического
скрипта, не training defect. Оба своих задания terminal, recorded PIDs отсутствуют.

|external artifact|SHA256|
|---|---|
|control-audit-v1b/audit.py|e89e7a8fe78dd04036f70faf6873a03cdc994f00c7fc8dcd45bdbd475d5ab3cc|
|control-audit-v1b/audit.json|4aa3dd754a533ad405b88c82263e8c526a0d0657b0527d2e851d88ab8ffe738d|
|control-audit-v1b/source.sha256|058ddc329468a727feb4670b0046994c57efcc003acd937d7d7a779ff4e18eb6|
|runs/authority2-v26/physics.jsonl|be4b0234e774005b90f0d3cf90c8a2f660083c8f79dac43bbae1ad895237700d|
|runs/authority2-v26/mechanics.jsonl|a02fe79ef49a517422ed1fd0bd14534426fe512b9c45c40a72eb4eb863a2b6b4|
|runs/compare8-v19/native-model.json|7620031cd657f40247e39655088d762b0dbceb21a7c7c4cecedd5ba513eb29f7|
|runs/compare8-v19/mappings.json|8dccf9352ce4e9aec4d0dd55985fed3ce22e51345dcc64387b346de4a0cd2a56|
|runs/compare8-v19/compare-0-initial.json|0c905216ce0d2427022cab8a773e3def895a531eb8325ddb6f68516596ab7d0f|

Rollout input hashes/configs/finite statistics находятся в audit.json. Проверены
SSH-G localhost2222/noProxyJump, old PID/exit/tmux/GPU/disk перед работой; все40
исторических run exit.status существуют, все recorded old/new PIDs отсутствуют.
Исторические ошибки не переименованы в PASS. v22 all64=56falls+7native failures+
1timeout5s; v33 all64=57falls+7native failures,0timeout, как в сохранённых отчётах.
Новый аудит не заменяет их полной повторной симуляцией или новых all-episode audits.
Tunnel/foreign workloads/weights/assets неизменны, raw outputs вне Git.

Inline code-review относительно e069ef4 (children запрещены): Standards — один
отчёт, без product/source изменений; Spec — диагностика частичная, AC29 stable
stand/motion/heldout/video/independent QA остаются невыполнены. Source tests не
повторялись для неизменённого кода; historical136tests/8skips не новый PASS этого
аудита. Fresh syntax:19Python AST,1shell bash−n,9JSON parse PASS;
whitespace отчёта PASS. #29 вернуть Ready без
claim; PR33 draft, не QA/Review/Done/merge/watch. Heldout17029/43029/91029,
#30/#31/factory/100env не использовались.

root-cause-hash: 58b5f04909d0
