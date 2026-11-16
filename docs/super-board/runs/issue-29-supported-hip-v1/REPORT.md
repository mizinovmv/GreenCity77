# #29 — supported common-hip bench v1, WIP-PARTIAL

**FAIL локального необходимого structure gate.** 7/8 полных пар валидны и имеют отрицательный знак, но median
|half-difference Δωx|=0.0250600316rad/s <0.03. Это отклик frozen parent+plant, не open-loop B matrix и не
stand/motion acceptance. Новых PPO updates **0**; протокол не менялся.

## Протокол, зафиксированный до launch

Полностью прочитан control-audit-v1/REPORT.md из указанного read-only oldtree. Его airborne
gain≈−203rad/s²/rad и отсутствие полной hip± пары на100ms исключают вывод о supported authority по прежним
endpoint. Предсказание экстраполяции: 2hips×203×.0075×.1≈.30rad/s на знак, ≈.60 между знаками; на опоре оно
могло не сбыться. План опубликован до launch:
[issue](https://github.com/mizinovmv/isaac-lab-arena/issues/29#issuecomment-6907787066),
[PR](https://github.com/mizinovmv/isaac-lab-arena/pull/33#issuecomment-6907787351).

Ровно baseline,+common L/R hip roll .0075rad,−.0075rad: каждый8env,seed20261116, 120controls×10ms. Parent mean
inference каждые10ms все1.2s;0–.8s без изменения, residual±.05 normalized только controls80–89 через normal
action manager, parent feedback .9–1.2s. Это запрос residual поверх текущего parent, не фиксированная итоговая
разность targets между arms. У каждого arm новый одинаково seeded reset; raw q/dq/root/obs snapshot ДО первого
control, без mid-rollout state injection.

Gate:≥6/8 полных пар с baseline и обоими знаками, без terminal до конца1.2s; обе wheel Fz>20N непосредственно
перед.8s; одинаковый initial state и весь prefix; согласованный знак в≥6парах и median abs
half-difference≥.03rad/s на.9s. Потерянные первые попытки не заменяются endpoint после autoreset.

## Все24первые попытки и signed response

Все initial snapshots byte-identical; q/dq/root/obs/action prefix0–.8s exact во всех arms. Каждый arm:7первых
попыток right-censored на1.2s,1native failure env4 на.03s; 0falls,0timeouts. Всего21censored+3native
failures,3autoresets,0дополнительных terminal после этих resets. Эти1.17s вторых эпизодов сохранены, но не
входят в пары. Env4 Fz на.8s относится ко второму эпизоду и НЕ спасает его validity mask.

Δ+=ω(+)-ω(baseline), Δ−=ω(−)-ω(baseline), central=(ω(+)-ω(−))/2, rad/s, .9s. Fz показаны непосредственно
на.8s; у трёх arms значения одинаковы.

|env|Fz L/R, N|first terminal baseline/+ /−|valid|Δ+|Δ−|central|
|---|---|---|---|---|---|---|
|0|361.531/423.148|none/none/none|yes|-0.026479524|+0.025722936|-0.026101230|
|1|337.792/445.502|none/none/none|yes|-0.025484532|+0.024635531|-0.025060032|
|2|319.171/444.707|none/none/none|yes|-0.025070257|+0.023518991|-0.024294624|
|3|327.505/435.646|none/none/none|yes|-0.027309723|+0.026033133|-0.026671428|
|4|352.699/417.458|native .03/.03/.03s|no|excluded|excluded|excluded|
|5|346.675/444.135|none/none/none|yes|-0.025099363|+0.024955451|-0.025027407|
|6|356.664/432.050|none/none/none|yes|-0.025646295|+0.026456572|-0.026051434|
|7|340.002/421.118|none/none/none|yes|-0.022863448|+0.023783313|-0.023323380|

Env4 raw failure на1ms substep23 каждого arm: left ankle pitch−6.094761rad/s, left ankle roll−6.108875rad/s
против неизменного6rad/s cap; speed latch=true, mimic=false. True done на30ms, no timeout bootstrap; reset
accounting retained. 7valid pairs/7negative signs проходят эти части gate; magnitude не проходит. Median
between-sign difference≈.0501201rad/s, примерно12раз меньше airborne .60. Это не доказательство невозможности
балансировки и не отдельная оценка open-loop gain.

## Native action, frames и physical identity

Raw parent → residual → clamp[−1,1] → wrapper clamp → native scale/default/physical clip. Offset после clip
отсутствует; actual dispatch в previous-action observation точен (error0; reset observations содержат0). Hip
interface clips0/0/0; all-channel clips 370/364/365 из41280 на arm сохранены, а не скрыты. Native hip targets
совпадают с physical-clipped default+.15×dispatch: maxerror5.961e−9rad. На.9s parent сам противодействует
perturbation: hip parent-action central −.0111…−.0183; actual target central .004756… .005831rad и native q
central .003968… .004587rad. Это наблюдение feedback/target tracking, не причинное разделение contact и
parent.

Все q/dq/guard/root XYZW/targets/actuator telemetry/normal+friction wheel impulses сняты
каждые1ms;3600samples=1200на arm,3.6batch-native seconds/28.8env-seconds. Contacts read dt=1 дают N·s за
native1ms interval. COM вычислен в world из link pose, rotated local COM и mass; COM-relative-axle и lateral
velocity — world; ωx/gravity — body; signed roll=atan2(−gravity_y,−gravity_z). COM/gravity/velocities записаны
каждые10ms. Implicit-drive applied_torque остаётся telemetry, НЕ независимым solver impulse.

110bodies/55DOF/12physical mimics/2continuous hubs/freebase сохранены. Native mass/inertia/local
COM/position/effort/speed buffers exact относительно v22 (maxerror0); native-model SHA совпал с прежним.
Gains/geometry/failure thresholds исходного make_env неизменны; finite wheel30Nm/20rad/s/150W, leg
caps120/120/60Nm,6rad/s. Нет root forces, q/dq clipping, rollout state writes, fixture/attachment/mimic locks.
Model/Adam/normalizer до/после bench exact, frozen_algorithm_error0, optimizer updates0. Native selected-reset
isolation PASS. Heldout17029/43029/91029/#30/#31/factory не запускались.

## Identity, reproduction и terminal artifacts

Starting PR head5da448fd687ce7677854de800f5dc2379494e827; physical source e069ef4 с добавленным opt-in
supported mode. Source/config34/34 SHA match перед launch; обычный training path неизменён.
Arena12dd2bd73077ac3dd842202c74b152596a806014, Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4, root
VERSION3.0.0/package28.0.0, Sim6.2.0.0,Torch2.11.0+cu130,RSL5.5.1; runtime SOURCE_SHA256SUMS PASS. Parent v22
original contractv2/legacy/entropy0 checkpoint:
`/home/mmv/isaac_lab_arena/issue29/runs/entropy0-64-v22/checkpoint.pt`, SHA
`8b457c68e997f7d73780c5f952cb205cff074896977a56f444cf909866770cd2`. Failed v3 actor не использован; parent
weights не изменены.

External run `issue29/runs/supported-hip8-v34/`, supporting scripts/tests/analysis `issue29/supported-hip-v1/`
под `/home/mmv/isaac_lab_arena/`; raw traces/weights вне Git. Tmux green-wheel29-supported-hip-v1,
launcher1236523/timeout1236549/native1236550; 2026-11-16T05:06:39Z–05:08:47Z=128s<600s, launcher/native
exit0/0, PID absent. Tests PID1236103 exit0/absent; own tmux gone, GPU0/1 back282/460MiB, artifacts190.21MiB.
Preflight: SSH-G localhost2222/noProxyJump/BatchMode=no;40old runs terminal/95PIDs absent, disk112GiB. До
launch banner/transfer timeouts; partial archive retained, verified v7 snapshot+patch без дубля. Legacy v7
reconciliation helper обновил свой current-state JSON; physics/checkpoints неизменны. Tunnel/services/foreign
workloads/dependencies неизменны.

Reproduction: cwd `/home/mmv/isaac_lab_arena/issue29/supported-hip-v1/source`, remote tmux:
```bash
GREEN_RUN_ROOT="${GREEN_FRESH_RUN_ROOT:?set a fresh external directory}" GREEN_WHEEL_WALL_SECONDS=600 bash scripts/run_green_wheel_rl.sh --mode supported-hip --num_envs 8 --seed 20261116 --safe_terminal --balance_objective legacy --entropy_coef 0 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/entropy0-64-v22/checkpoint.pt --trace_stride 1 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```
Точный command.txt, launch.sh, source/config snapshots и start/end/exit/PIDs сохранены.
Read-only reproduction анализа: `/usr/bin/python3 issue29/supported-hip-v1/analyze.py`,
затем `details.py`; launch нового bench этим отчётом не разрешён.

|artifact (run relative unless marked support)|SHA256|
|---|---|
|supported-native.jsonl|3a319fd802e647b74cd2a5c522c572423c79c84c3e17dec546f564efd425b0e2|
|supported-controls.jsonl|f3a64777f456b14cff2d400fb650d87e637f1330cb05ec23ab37d052b9097c67|
|supported-0-initial.json|7664ea6b1d74a97e79092e31674011ecbbd718c78521c3d98041371b7cd312f3|
|supported-result.json|ec1f0c73fab4739ee6cd46e36be27990bb899ab73e80eb533570d800cd6a5cb1|
|supported-protocol.json|79bcb9bc800dcbdfa0647c43d28adc0659c12d434d5a4b10a40a22acd9501204|
|physics-summary.json|7db805c5dbf7a3d3201ca5e31743d0ab19f591c07bfe34d43a4277470aef152b|
|failure-substeps.jsonl|c2cf86260789e75b0eace07e0c5554b1807b8f04380da54a33e24fa92a2dfb0c|
|native-model.json|7620031cd657f40247e39655088d762b0dbceb21a7c7c4cecedd5ba513eb29f7|
|mappings.json|8dccf9352ce4e9aec4d0dd55985fed3ce22e51345dcc64387b346de4a0cd2a56|
|source.sha256|4252d17b6215fd107bdf5908936e210968cd1826d68477b14447e5160a2eb67d|
|config.json|167a38a0484679db5efefbf2fe7ec2003a0092cb62981e1079e6f26651597b69|
|command.txt|2268fdfb88069b8bf70cf1db2837f5ab1d7007fcbcf360db1f1be3e387519747|
|support/analysis.json|1fdd448211c3ed31c1d348e6b69113f0ab2ba86660d9cbdb0d2de84f29f99d5b|
|support/launch.sh|fa0b69caed6d1d3c4832f16713a45428408fd1d151687a30a500604a4e9f431c|
|support/pinned-tests.log|d16cee2322c8e6cb4e9cf0bb48da330ffe350c554ddf44f438966e5667ad5b9f|
|source/green_wheels/supported_hip.py|375d3e5f9f37fc94eb1e137ced2a1197ff45664b26bb878394512ab9cbc18d09|
|source/green_wheels/train.py|c7252604b77efb9c70fcc1e27a9522b405c80033c00a72a7bf2e23c7141dcf58|
|source/tests/test_wheel_supported_hip.py|aaf672a2125b4be51810387e6d545f754d2a648767000caaef475ca0220c13d7|

## Source checks, review и handoff

Actual Codex readiness PASS; resolved Build skills прочитаны, simplest-first fallback: opt-in module с
existing action/reset/failure/audit, без зависимости. Test seams заданы пользователем. RED missing helper →
GREEN139tests; local28skips/pinned8skips. Three negative controls отвергают wrong window/channel
ordering/post-reset endpoint borrowing. Базовые136tests сохранены; simulator bench — отдельное физическое
evidence, не следствие source PASS. Full-PR syntax21Python/1shell/9JSON, project required checks и whitespace
PASS.

Docs read: pinned JointAction affine→physical clip; RSL5.5.1 inference eval/native wrapper clamp; Sim6.2
contact API dt=1 impulses; pinned Arena author-environment SKILL.md (composition retained).

Two-axis inline self-review от merge-base4293aed4318df3ab82e0c82e5dd1e05d507607ac, children запрещены.
Standards: finite/bounded action path, неизменные gates и first-attempt accounting; unresolved finding0 в этом
slice. Spec: fixed bench выполнен, gate FAIL честно сохранён; AC29
stable5sstand/10m/back/turn/stop/3heldout/video/independent QA/Review остаются открыты. Self-review и author
notes не independent approval.

Следующий один ограниченный mechanistic question: какая доля ослабления supported отклика обусловлена
противодействием parent output, а какая — реализацией hip target под нагрузкой? Нынешние target/q/parent
traces задают наблюдения, но не причинную декомпозицию. Дополнительный waveform/PPO в этой волне не запускать.
Ready/unclaimed handoff, PR draft; без QA/Done/merge/watch или overall-goal PASS.

root-cause-hash: 7012956139d0
