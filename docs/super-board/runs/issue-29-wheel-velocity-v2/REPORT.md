# #29 velocity v2 — WIP-PARTIAL; energy/bench/interface PASS, balance FAIL

Причина почти всего старого энергетического остатка установлена: в ledger
не учитывался штатный body angular damping. Новый отдельный протокол прошёл
native coast A/B, tracking и physical final-limiter diagnostic; полный Green
в 1/2 env прошёл проверку интерфейса, но все три первых скоростных эпизода
упали. **Ни learned stand, ни обучение velocity policy, ни выполнение #29
не заявляются. Старый v1 FAIL, v22 policy и все прежние результаты сохранены.**

## До запусков

Прочитаны AGENTS, issue29/все comments, PR33/все comments/review threads/author
notes, старый REPORT/control/velocity_bench (oldtree read-only). T3 checkout
переключён detached на требуемый unpublished `beb4a128eb90e1ee364fad3033b7394ed1757389`.
Actual Codex readiness ROOT config PASS; resolved implement/tdd/design/
verification/review загружены; declared simplest-first fallback, без детей,
agent CLI и shell worktree. #28Done/#29Ready/unclaimed проверены перед claim.
Merge cap0 не является разрешением merge: Builder оставляет draft/WIP.

[План](experiment-plan.md) опубликован до startup:
[первая декларация](https://github.com/mizinovmv/isaac-lab-arena/pull/33#issuecomment-6908927921),
[параметры/вывод до coast](https://github.com/mizinovmv/isaac-lab-arena/pull/33#issuecomment-6908998685).
Один native budget600s, включая ошибки/startup; фактически186s. Seed20261116,
0updates/0checkpoints. Heldout17029/43029/91029, #30/#31/factory не использованы.

Сначала read-only проверены46старых terminal runs/121PID absent; SSH-G:
localhost2222/IdentitiesOnly, без ProxyJump; BatchMode probe, tmux/GPU/disk.
Работа выполнялась в отдельных remote tmux, все команды/PID/log/exit/start/end/
source/config/revisions сохранены. Посторонние процессы/tunnel/services и
зависимости не изменялись. Текущий pinned runtime:
Arena12dd2bd73077ac3dd842202c74b152596a806014,
Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4, root VERSION3.0.0,
package28.0.0, Sim6.2.0.0/Torch2.11/RSL5.5.1. Launcher проверил
runtime SOURCE_SHA256SUMS для каждого native запуска.

## Реальные параметры и причинная модель энергии

До stepping прочитаны shipped `omni.usd.schema.physx-110.4.4+110.4.0.../
plugins/PhysxSchema/resources/schema.usda`, installed tensor api.py,
Lab ActuatorCollection и ManagerBasedEnv prestartup, pinned Arena README и
`skills/developer/author-environment/SKILL.md`. Диагностический Python нужен
для actuator substep accounting, которого placement/completion tools не дают.

`fixture-parameters.json`/`fixture-stage.usda` вне Git фиксируют:

|параметр|readback|
|---|---|
|physics dt|.001s|
|body inertia diagonal|(.01679999940097332,.03240000084042549,.01679999940097332)kg*m²|
|COM / principal frame|translation0, quaternion identity, обеих bodies/envs|
|revolute axis / local frames|Y / identity, непрерывный joint без limits|
|native generalized mass matrix|.0323999784886837kg*m²|
|joint armature / drive damping|0 / 0|
|joint static/dynamic/viscous friction|0 / 0 / 0|
|body linear/angular damping|0 / .05000000074505806 (не authored; shipped fallback)|

Разница scalar mass matrix и bodyY inertia2.24e-8kg*m² даёт <4.5e-6J при20rad/s.
Body damping getter отсутствует в публичном articulation tensor API; значение
получено из composed USD/shipped schema fallback, а не выдано за такой getter.
Schema помечает damping как dimensionless. Проверяемая динамика трактует его
как rate s^-1: damping torque `-Ibody*d*omega`, не `-.05*omega`Nm.
[Официальный PhysX source, pinned7d6f6ac8](https://github.com/NVIDIA-Omniverse/PhysX/blob/7d6f6ac8b83e1610bdf715f1f2f1d6b718aee586/physx/source/lowleveldynamics/src/DyFeatherstoneArticulation.cpp)
содержит inertia-weighted angular damping. Это пояснение, а не заявление, что
новый public source побитово совпадает с установленным binary. Exact6.2
семантику независимо проверил следующий native A/B.

Для fixed axle: `J=Ibody+armature`, `D=Ibody*d`, `vbar=(u+v)/2`:

```
J*(v-u) = h*(tau-D*u) + numerical impulse
DeltaK = .5*J*(v-u)*(v+u)
Wmotor = h*tau*vbar
Wpassive = -h*D*u*vbar
residual = DeltaK-Wmotor-Wpassive
```

Модель использует actual body-axis inertia; rotor/armature0 подтверждён, не
забыт. Нет translation, gravity work или joint friction на этом неподвижном
COM/свободной оси. Все суммы — CPU double, знак braking сохранён.
Ни gain, ни damping, ни tolerance не подобраны по residual.

Offline retained v1c raw (оба env одинаковы, skipfirst как в исходном критерии):
DeltaK−Wmotor=−.4308696419J; Wpassive=−.4306889678J;
**необъяснённый остаток −.0001806741J**. С первым шагом residual−.0001959893J.
Native v2 tracking дал идентичную raw trace SHA256, тот же corrected residual
и PASS прежнего .02J критерия. Старый v1 результат остаётся FAIL своего
исходного протокола; его файл/trace/утверждения не переписаны.

Coast A/B — один завершённый эксперимент500×1ms: legal initial10 через config,
normal speed action=текущая native speed/20, actual emitted effort0. Env0 со
штатным damping; только fixture env1 имеет damping0 через prestartup до physics.
Это явный отрицательный контроль, не изменение product/Green model.

|env|независимый прогноз rad/s|native final rad/s|max prediction error rad/s|energy residual J|
|---|---:|---:|---:|---:|
|default .05|10*(1−d*h)^500=9.7530930208|9.7530918121|4.611e-6|−3.955e-7|
|diagnostic0|10|10|0|0|

Следовательно штатное пассивное демпфирование причинно подтверждено, без fit.
Первый A/B startup assertion FAIL сохранён: Scene clone появился после spawn
callback, поэтому env1 ещё не имел0; **0rollout steps**. Исправлен lifecycle
hook по installed Lab (prestartup после clone, до sim.reset), параметры/прогноз/
порог сохранены, grid/повторного физического A/B не было.

## Sampling, интегрирование и численная погрешность

Torque относится к pre-step dq: actuator computes перед native step, feedback
каждый1ms, post-step applied-torque buffer совпадает с dispatch (error0).
В9×350steps не было reset/decimation>1; pre/post между соседними строками
непрерывны. Максимум impulse residual после passive correction .00101394Nm.

Ledger binary64 arithmetic bound <1e-9J (3150steps, |v|<=20, |tau|<=30,
|Wstep|<=.6J, <32операций/строку). Float32 endpoint quantization даёт
<1.3e-6J для DeltaK; speed quantization work bound<9.1e-5J; torque rounding
аналогично<6.1e-5J. Они не объясняют произвольно любой solver residual.
Замена pre на post в passive quadrature ограничена явно вычисленным
sum(h*D*|v-u|*|vbar|)=.001816066J для retained trace. Порог .02J не менялся;
оставшиеся −.000180674J не объявляются полностью идентифицированным noise.

Независимо проверена coordinate work `tau*Deltaq`: native q имеет2скачка на
4pi. Без unwrap получился ложный огромный residual; использован remainder2pi,
однозначный при20rad/s×1ms<pi, **только для анализа**, без dq/q writes.
После unwrap Wmotor=−5.7752822578J, Wpassive=−.4306728967J,
residual=−.0167823548J, также <.02J. Native position increments отличаются от
h*vbar максимум1.333e-5rad; суммарная разница motor work .0165856096J.
Это измеренная разница native position integration и midpoint momentum work;
не доказательство дефекта PhysX и не основание выбрать интегратор по PASS.
Обе оценки приведены, а не скрыта менее благоприятная. Coordinate float32
ошибка ограничивается через суммирование по частям: error(q)*total variation
(torque167.894Nm плюс endpoint terms), <.0002J при halfULP(q)<=4.77e-7rad.
Общий запас coordinate criterion остаётся >.003J. Точное побитовое доказательство
внутреннего solver energy conservation не заявляется.

## Исправленный протокол контроллера и limiter

Gain .648Nm/(rad/s),1ms и bounds±20 неизменны; WheelMotor30Nm/20rad/s/150W
positive motoring остаётся последним authority. Torque-default unchanged,
velocity-v1 opt-in; старые same-shaped torque checkpoints ранне отклоняются.
Нет state/root writes вне normal reset, forces, implicit ideal drives, dqclip,
attachments, mimic locks, caps increase или passive product changes.

1. **Reachable closed-loop physical tracking/stop/reversal:**9×350steps/2env
   выполнены. ±2/±8 endpoint error<=.033264rad/s, идеальная recurrence error
   <=.019783rad/s, e-fold50ms (retained identical trace). Максимум torque
   25.876865Nm, speed19.933432rad/s после initial20, positive power64.796501W;
   envelope/buffer error0, raw perstep impulse .033242Nm. Corrected integral
   energy .000180674J<.02. Все finite. **v2 fixture PASS**.
2. **Native COMPUTE forced limiter coverage:**±999Nm при±10rad/s даёт15Nm
   motoring/30Nm braking с нужными знаками. ±21 braking — только COMPUTE,
   не физическое overspeed evidence. NaN/state Inf/out-of-bound reference/
   effort bypass отвергнуты actual actuator; effort-only output.
3. **Closed-loop saturation недостижима в legal state:** при одинаковом
   знаке .648*(20−|omega|)<1.5*(20−|omega|); при противоположном запрос
   <=.648*40=25.92<30Nm. Отрицательная половина симметрична. Поэтому
   saturation count0 ожидаем; требовать такой runtime event для этого servo
   было ошибкой протокола. Нет повышения Kp ради срабатывания limiter.
4. **Отдельный physical limiter diagnostic:** normal JointEffortAction scale1,
   исходный WheelMotor, legal initial0, два env±999Nm×2steps, reversal×1step.
   Actual moments±30→±28.611111→∓30Nm; post speeds±.925926→±1.808940→±.882924.
   Buffer/envelope error0; energy residual5.495e-8J. PASS, явно **не velocity
   controller/policy saturation**. Native initial>20 не разрешался/не обходился.

## FullGreen native 1/2: integration PASS; untrained balance FAIL

После fixture/limiter PASS прошли normal actions:41 default body/leg positions,
wheel refs0,+2,−2,0 по300ms;120controls/1200physics substeps. В каждом job до
этого отдельный torque-default comparison60controls/600steps, effort.6Nm.
Разная длительность не является matched balance comparison.

Live model:110bodies/55DOFs/12mimics/freebase. Native масс/COM/inertia/limits
original bodies и wheel/adapter assembly проверены audit_model; collision
inventory и native1ms disjoint envelopes сохранены. Common native physical
buffer hash (first env, без body_link_pose) обоих interfaces/1/2:
`885c7df9fd4f41db0c8fbdb4e6dcfb0e9a98d998ee08f74989325b21b5adb4aa`.
Source input guards проверили реальные URDF/USD/conversion SHA перед dispatch.
Stock geometry/physical profiles/legcaps/mimics/gravity не менялись.

|env count/interface|falls/native failures|wheel speed peak rad/s|torque peak Nm|slip RMS m/s|max vertical wheel load N|
|---|---|---:|---:|---:|---:|
|1 torque, .6s|0/0|9.60852|.6|.023432|7741.31|
|1 velocity,1.2s|1/0|10.79523|6.99531|.026519|7734.86|
|2 torque,.6s|[0,0]/[0,0]|9.61242|.6|.026834|7742.85|
|2 velocity,1.2s|[1,1]/[0,0]|11.02112|7.14168|.025397|7735.85|

Все55DOF/control states и contact/slip finite, speed-exceedance samples0;
wheel effort/power envelope error0, velocity positive power peak .648W.
Relative wheel work per env:1env[−21.76024,−21.88565]J;
2env[−21.62100,−21.75616]/[−20.16154,−20.19554]J.
Это signed joint actuator work с aligned pre/post samples; freebase/contact/
gravity exchange не разрешает приравнять его изолированной wheel kinetic
energy. Loaded full-body energy closure не заявляется и не fitted.

Первый velocity эпизод1env упал на1.18s;2env — env1на1.13s, env0на1.18s.
Все3falls/autoresets учтены, post-reset продолжения не выданы за stand.
Loaded speed tracking не равен unloaded fixture: внешний rolling/load раскручивает
колёса до11rad/s при reference±2. Это не learned stand/motion PASS.

Actual selected env0 reset: action/raw/reference/native target/history/failure/
reward/counters clear; neighbor root/q/dq/actions/commands/timers/reward/history
unchanged (all snapshot errors0). В2env проверка невакуозна. Root-write guard
отверг вызов вне reset. Native envelopes disjoint на всех600/1200substeps,
contact supports velocity117controls (1env), [118,116] (2env).
Raw contact events недоступны; отсутствие событий из этого не выведено.
Cylinder flag/default=false, authored types сохранены; cooked type по-прежнему
не определён, collider fault/PhysX bug не заявляется.

## Все попытки и terminal reconciliation

|run suffix|UTC start–end 2026-11-16|wall s|exit|результат|
|---|---|---:|---:|---|
|v2-readback2|06:14:49–06:14:56|7|0|native parameters,0rollout|
|v2-coast2|06:19:18–06:19:25|7|1|negative-control spawn timing assertion,0rollout|
|v2b-coast2|06:20:29–06:20:39|10|0|coast A/B PASS|
|v2b-fixture2|06:20:39–06:21:00|21|0|tracking/energy PASS|
|v2b-limiter2|06:21:00–06:21:07|7|0|physical torque diagnostic PASS|
|v2b-full1|06:21:07–06:21:15|8|1|observer compute keyword mismatch at reset,0rollout|
|v2c-full1|06:24:29–06:25:31|62|0|torque/velocity1env, balance fall retained|
|v2c-full2|06:25:32–06:26:36|64|0|torque/velocity2env, both falls retained|

Вторая ошибка — старый diagnostic wrapper `(q,dq)` не принимал installed
ActuatorCollection keywords `(joint_pos,joint_vel)`; исправлена только сигнатура
наблюдателя. Контроллер/model не менялись; завершённые physics arms не повторяли.
SSH banner timeout во время reconciliation был зарегистрирован как access
Blocked полным шаблоном issue/PR; неизвестный статус не объявлялся exit.
Доступ восстановился, прочитан прежний exit/PID/log, затем только full1/2
продолжены в свежих dirs. Зависшую собственную локальную SCP передачу test
bundle отменили; её native test job не запускался. Никаких tunnel edits.

Финально54runs terminal,143recorded PID absent, own wheel tmux отсутствуют;
GPU0/1=282/460MiB, utilisation0%, disk112GiB free. Claim release/Ready WIP,
не QA/Done/merge/watch. Source/read-only работа продолжалась при access failure.

## Проверки и воспроизводимость

RED отсутствующего ledger API → GREEN3behavioral tests: независимые worked
energy examples/armature/body damping/dt/braking sign/invalid values/false
closure. Три мутации (omit passive, omit armature, reverse work) ловятся
AssertionError, не import failures. Final local150tests/33skips, pinned
150tests/8skips PASS; pinned suite повторён после исправления wrapper signature,
не вместо physics. Old-checkpoint pre-load rejection остаётся проверенным.
FullPR28Python/1shell/13JSON + project-required syntax/whitespace проверены.
Self-review inline по Standards/Spec от fixedbase4293aed4318df3ab82e0c82e5dd1e05d507607ac:
Standards — нет открытой source ошибки в новом slice; Spec — все29AC всё ещё
не выполнены; runtime balance FAIL не скрыт. Независимые QA/Review pending.

Все raw traces/USD/assets/weights/outputs **вне Git**:
`/home/mmv/isaac_lab_arena/issue29/runs/velocity-v2*`.
Launchers/source/suites/exit/log artifacts:
`/home/mmv/isaac_lab_arena/issue29/wheel-velocity-v2/`.
Offline retained trace analysis: `issue29/wheel-velocity-v2/offline.py` на mlrig,
локальная копия `/tmp/wheel-energy-v2/offline.py`;
никакой raw trace не переписывался. Immutable source snapshots в каждом run.

Python `/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python`;
запуск из `issue29/wheel-velocity-v2/source` по сохранённым
`launch-readback.sh`, `launch-physics.sh`, `launch-physics-b.sh`, `launch-full-c.sh`.
Общий command shape (только fresh run dir):

```bash
GREEN_WHEEL_ENTRYPOINT=green_wheels.velocity_bench GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/<fresh> GREEN_WHEEL_WALL_SECONDS=120 bash scripts/run_green_wheel_rl.sh --scope <fixture-readback|coast|fixture|limiter|full> --num_envs <1|2> --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

Ни один checkpoint не загружался, PPO smoke опционален и не запускался.
Надёжный баланс/learned forward/back/turn/stop10m/3heldout/native video и
независимые QA/Review остаются открыты. Общая factory/100env цель не выполнена.

root-cause-hash: df810eb5a3a6

## Artifact/source SHA256

|artifact (relative to issue29/runs)|SHA256|
|---|---|
|velocity-v2-coast2/source.sha256|de9ee803bc3909dcf82f3f6f5ad38904f75d9d21f74ef60335caeb332d0eb9cf|
|velocity-v2-coast2/fixture-parameters.json|8255cedca349428b68e7141ebba07e5bbbfa7ed9c830dbe5903711c46cbb0748|
|velocity-v2-readback2/source.sha256|ed8058fa77efec33df1e796b587e2331f3ed65110d1d828c8b3478db1415ae0b|
|velocity-v2-readback2/fixture-parameters.json|8255cedca349428b68e7141ebba07e5bbbfa7ed9c830dbe5903711c46cbb0748|
|velocity-v2b-coast2/source.sha256|d8f7c58e4c4f5dfa198de18a1ae707f270c6cfe873a0a89a56ca49e244f3853f|
|velocity-v2b-coast2/coast-result.json|f7ae9a80ee7d62102d94d9f52e5d9b734393aaef2bcfd86ad6560b27f9cc3ba5|
|velocity-v2b-coast2/fixture-parameters.json|263253248e430f497e7dcae41deaf4332aa6266674b430285942d6b354b73734|
|velocity-v2b-coast2/fixture-native.jsonl|f1e0266ded5bd725244c6c465fe891456e11d63e184834563c74e73303aad714|
|velocity-v2b-fixture2/fixture-result.json|66b6719be474b42176dd2ea6b8ca296ae17a96c225eee2e24ce7513681cc9a39|
|velocity-v2b-fixture2/source.sha256|6f46866b5423c5e3976c25e23bedb9e8c5e85693265833e3e12f2365b94b76d7|
|velocity-v2b-fixture2/fixture-parameters.json|8255cedca349428b68e7141ebba07e5bbbfa7ed9c830dbe5903711c46cbb0748|
|velocity-v2b-fixture2/fixture-native.jsonl|94c9fd358393effccf3b71acbe293e748e11b03a7d7c5e70d3debbaa7864809e|
|velocity-v2b-full1/source.sha256|2e3de7e9641bf5c7a2682b7ff8492b4858b861f2d1238ed96fbd69810e9d9dce|
|velocity-v2b-limiter2/source.sha256|73cc2d7d329784844d0129a6c8de550e0bb535928e6f5924bad28d7c79f109b3|
|velocity-v2b-limiter2/limiter-result.json|a01766f022e2a7ebc6cd53f0dbc9780698c6656171e5595eb7d34a3a2539a21e|
|velocity-v2b-limiter2/fixture-parameters.json|8255cedca349428b68e7141ebba07e5bbbfa7ed9c830dbe5903711c46cbb0748|
|velocity-v2c-full1/source.sha256|bf60a0a8e0de17209da3bf853e2edc37369f55a11c2863d8ea7d55b7cb54eebf|
|velocity-v2c-full2/source.sha256|b70bb61ba0c34b72f11c3832a7100851f05d071b1cdf5dd167fef5bd31cd0e50|

Final8/8critical executable/profile files совпадают с full1/2 snapshot.
Controller/model/profile одинаковы во всех новых snapshots; energy module
одинаков во всех physics snapshots. Только observer keyword signature
исправлена перед final full1/2; не переименованы старые snapshots.

|current source|SHA256|
|---|---|
|green_wheels/actuator.py|2959660f8e307ba7f258db96feec1610750292531dc22544521ec32db266283c|
|green_wheels/velocity.py|be7bc4c726ebf36faa84cae69b31ad83fa65bce040ad02d8cd6b92660625295e|
|green_wheels/velocity_action.py|a07734c98b21013f738fe063c89e4ddfdb588db5bbf398b0baaf6925ba065300|
|green_wheels/model.py|2eba8141e3940739cf7900b6f9e7c00bef223820392a7f7821de1cb9822a1ae9|
|green_wheels/rl_task.py|b59163682db75b7e781c4a09adcac544f04c77489af6583e02db3795f9b2871a|
|green_wheels/fixture_energy.py|ae581f50f3d884045f18511c7f5a7013057cf2d0988c628fcb1d5c5e6f20e21a|
|green_wheels/velocity_bench.py|abd4ebd98b684a285a39cb4d559c66d3ef0c7288f3424fb97c9925989897f6b9|
|configs/green_wheels.json|04e648d19273243fc989353ba8e6dcc54b353317396a3d415b262307f96bf8f8|

External offline.py SHA256: `5337ca7892d23b8e9e95837119b6e029ab9b7b2538854aea30ced71ac5155a0b`.

Final read-only identity:38/38executable/profile/launcher files match both
full1/full2 immutable snapshots AND final pinned test-source. File-level author
notes121/121 verified (11new/2updated),1existing inline retained,0fallback.
Own COMMENTED notes are explanations, not independent review approval.
