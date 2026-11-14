# Original Green WBC on pinned Lab3/Arena — issue5

The user authorized reuse of the old Green WBC on2026-11-14. This exception covers
`policy/network.py`, `policy/rl_controller/*.py`, the named ONNX and configuration;
old scenes/runtime are not imported. The current robot remains the audited native
Green:105 retained joints,106 bodies,53 DOFs,41 leaders and12 physical mimics.
AGILE/G1 explorations remain preserved; this controller does not consume them.

`old_wbc.GreenWBC` ports the numerical116→25 residual controller with per-env
previous clipped25 actions and named commander references. Commander ankles are
always M2J transformed; open measured q/dq and targets are physical joint-space.
Observation defaults, action defaults, clipping and residual/reference addition
retain source semantics. Native open knee_pitch/ankle_pitch/ankle_roll explicitly
map to policy knee_crank/ankle_u_crank/ankle_b_crank. The other19 channels match by
name. Four wrist and12 finger leaders stay outside the25 WBC outputs and share
one41-target owner. Body references are source commander radians; direct wrist/
finger references are native physical radians. No root support or object writes.

The source is frozen outside Git by `scripts/freeze_green_wbc.py` at
`/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114`.
Its provenance records every source hash; ONNX SHA256 is
`2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75`,
config SHA256 `3f69ace3e5fe65b59499b579d12376229942a2d08388e97efe3fb0942a9bdfb7`.
The loader checks frozen files and original weight/config pins; only IO batch
labels change in-memory. No weights, original Python bundle or rollouts enter Git.

Numerical tests on the pinned mlrig runtime pass with the independent root v2
fixture `/tmp/green-old-wbc-source-parity-fixture-v2.json`, SHA256
`a84fc55239f9b4323e915ef80cb4952af179021c08e97d514bcf95bd4bbdb856`.
All8 sequential rows across both kinematics compare actual inference observations,
targets and action history at2e-6 absolute tolerance. Batch100 tests compare
single/batch results and same-batch survivor outputs through env1 perturb/reset.
The original v1 fixture is retained: its closed packed_obs were manually prepared
before __call__ M2J, although targets were correct. It is a fixture red witness,
not evidence to change correct port semantics. Batch float roundoff~1.2e-7 is not
state coupling. A separate actual-inference capture utility is provided.

```bash
GREEN_WBC_FREEZE=/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114 \
GREEN_WBC_PARITY=/tmp/green-old-wbc-source-parity-fixture-v2.json \
/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main/.venv/bin/python \
-m unittest discover -s tests -p test_old_wbc.py -v
```

Native adapter uses new Lab3 IdealPDActuator with Green numerical friction;
PD gains come from frozen WBC config. Rotor, torque/speed and friction constants
follow Green motor asset/interface parameters. Open ankle gains/rotor/viscous
coefficients are reflected by2u²/2b²,u=.957,b=.826; effort and Coulomb limits use
2u/2b and speed uses inverse ratio. These independent open-joint limits are a
simulation profile, not a proof of coupled motor torque-box or hardware equivalence.
Breakaway equals Coulomb, eliminating the source Stribeck amplitude; smoothed sign
uses breakaway_velocity .2/10. Passive followers retain native mimic constraints.
Pinned Lab's `use_newton_actuators=False` selects supported Python explicit-drive
execution; physics remains native PhysX. dt=.001/decimation20 gives trained20ms
policy period (source .005×4). The old wrapper's250Hz call rate is not the training
period. Grouping all41 leaders changes dispatch overhead, not numerical gains.

The inherited gait diagnostic updates its reference to the lowest stable supported
ankle position. This retained prior fix avoids treating the initial spawn air gap
as stance clearance. A step needs15mm rise,>=66ms unloaded and stable landing;
height>=.8m/tilt<=.35 throughout. Position/displacement alone cannot prove walking.

Native recording uses the installed rendering experience (`enable_cameras=True`).
The selected-reset support grace uses each row's episode age, never the global step;
a regression test ensures this does not exempt the survivor from contact checks.

Remote artifacts in `/home/mmv/isaac_lab_arena/issue5/runs/`:

- `original-wbc-r64`: terminal1 before physics; custom actuator rejected by default
  Newton-native execution. Preserved failure; explicit-drive execution fixes it.
- `original-wbc-r65`: terminal124, both PID388178/388179 absent. Watchdog stopped
  the180s diagnostic at197 controls. Zero2s passed; this is a timeout, not a
  physical failure or full pass. No complete result artifact is claimed.
- `original-wbc-r66`: terminal0, PID391428/391429 absent.350controls/7s, seeds17/43;
  dx2.3300495/2.3406534m, steps[8,7]each,14alternations each, finite/no falls,
  min height.8644168/.8644785m,max tilt.1163406/.1172949rad,mimic peak3.224e-7,
  no joint-limit clipping, controller selected-reset isolation passes.
  Result SHA256 `db4b87c0bb34e7ee1e12f53b28a334848ab45c28fac8da53dbc28403a77f3f6e`.
  This proves a short gait, not10m or collection.
- `original-wbc-proof-r67`: terminal1 before first step, Replicator was not enabled.
- `original-wbc-proof-r68`: deliberately stopped own PID397463 with SIGINT after
  identifying the per-env support-grace bug before reaching selected reset.
  Terminal130 and PID397462/397463 absent;387controls/7.74s,dx2.70243/2.71783m,
  steps[9,8],16alternations; native video193frames at640×480/25fps retained.
  This prefix is neither a physical failure nor10m acceptance. Camera framing
  was inspected and widened to include the feet for the next immutable run.

`scripts/run_green_wbc.sh` requires fresh external GREEN_RUN_ROOT, immutable
GREEN_CODE_ROOT, GREEN_WBC_FREEZE and GREEN_PHYSICS_HANDOFF; it snapshots/hashes
source, launcher and provenance, records command, timeout/native PIDs, log and exit.
Inspect the previous handle, tmux and GPU use before every launch. GPU0 UUID maps
to logical cuda0; memory used+6GiB estimate must remain below20GiB. Default wall
limit600s, explicit GREEN_WBC_WALL_SECONDS may be<=7200 for authorized10m proof.
No SSH timeout is treated as a terminal job.

Scoped diagnostic arguments: `--num_envs 2 --zero_seconds 2 --motion_seconds 5
--velocity .5 --visualizer none --device cuda:0` plus the established Kit GPU flag.
The authorized full proof uses `--ten_metre_proof --motion_seconds 90`: up to5000
controls/100sim seconds, sufficient episode timeout, early stop on failed gates.
Seeds17/43 walk10m then transition to named shoulder/wrist goals in the SAME
live episode. Only after that, env0 starts a NEW seed91 episode through selected
initial reset; native and controller survivor state is checked. Seed91 then repeats
10m and handoff. All root write entry points are guarded during each rollout.
For an independent continuation seed, `--proof_seeds 91` walks only env0 while
env1 holds its stance; the completed episode is followed by a selected initial
reset audit. The result acceptance covers its explicitly requested seed list,
not an implicit three-seed or factory acceptance.

Optional `--native_video` uses the native Kit recorder at640×480,stride2,automatic
fps (25 at50Hz), tracking robot env0; physics telemetry remains independent.

This card does not prove physical grasp/release of the four tools or100 factory
episodes. Integration must feed named full-body references into the WBC; it cannot
overwrite arm outputs independently. Revalidate contact/manipulation with this
same profile, use actual20ms dwell timing and native contacts/settling predicates.

Docs read from pinned installed sources: Arena README, developer/author-environment,
Lab actuator_pd.py/actuator_base_cfg.py/schemas_actuators.py and VideoRecorderCfg.
They establish native composition, explicit custom actuator execution, gain/limit
fields and frame_stride/fps semantics. No dependency versions were changed.

Runtime r69 at source82abcf7 terminated1 at1209controls because the initial
handoff gate incorrectly required positive shoulder displacement. Actual seed17
shoulder moved .1640157→.1299127rad while its WBC target was.1427913rad
(error−.0128786rad); wrist moved.0066056→.0812135rad for target.08.
Moving toward a new target from the current gait arm phase can be negative.
The corrected gate requires actual motion in either direction and <.05rad
tracking error for both joints; a regression uses this retained real witness
and rejects frozen or incorrectly tracked joints. Controller/dynamics unchanged.

r69 still provides real10m evidence for seeds17/43: crossing at22.68/22.60s,
final dx10.085722/10.080967m, steps[35,35]/[35,34],69/68alternations,
all native finite/upright/contact/mimic/no-reset gates pass. It does not provide
seed91 or selected native reset evidence. Native video604frames/25fps retained.
The r70 continuation targets seed91 with the corrected handoff gate and native
selected-reset audit; original r69 failure and raw trace remain untouched.

Build runtime evidence is now complete for this card (independent QA/Review pending):

| Seed |10m crossing s|Final dx m|Steps L/R|Alternations|Handoff tracking error shoulder/wrist rad|
|---|---:|---:|---|---:|---|
|17|22.68|10.085722|35/35|69|−.012879/.001213|
|43|22.60|10.080967|35/34|68|−.009086/.001398|
|91|22.64|10.124300|35/35|69|−.018027/.000895|

Seeds17/43 are retained r69 native observations, re-evaluated against the corrected
handoff definition; original native exit1/result remain unchanged. Derived audit:
`/home/mmv/isaac_lab_arena/issue5/wbc-validation-20261114/r69-retained-handoff-audit.json`.
This is a posthoc audit, not a new rollout or a claim that r69 exited successfully.

Seed91 ran at committed source `e7b96a3442799027b971fa7cad94a6836438b236` in
`original-wbc-proof-r70`, terminal0/PID406743/406744 absent.1207controls/24.14s;
all finite/upright/support/mimic/no-auto-reset gates pass, min height.8644114m,
max tilt.1174507rad,mimicpeak3.639e-7,no position-limit clips. After physical10m
and1.5s SAME-episode body/wrist handoff, env0 began a NEW seed17 episode for the
native selected-reset audit. Survivor env1 root pose/velocity and joint q/dq had
EXACT zero change; its controller/reference buffers remained exactly unchanged.
This reset was not used to reach10m or to transition into the handoff.

r70 result SHA256 `be733a9d376b81a51c9f1e595b71abd00c6acc4b1afefb72a9b052e97081e53a`.
Native video `video/green-native-wbc_0000.mp4`:640×480,25fps,603frames,24.12s;
SHA256 `6d7fa1dcdfa1c0f6e66e99e6a95efc5228f8d7b87803c28521ef703c6151f27a`.
Both feet and full robot are visible in the inspected10s frame. This is diagnostic
native video; brighter cinematic/portrait presentation belongs to separate issue23.

All19 runtime source/launcher hashes match the current Git source exactly, and
remote source.sha256 verifies unchanged. Combined external receipt:
`/home/mmv/isaac_lab_arena/issue5/wbc-validation-20261114/green-wbc-final-acceptance.json`.
All105 cooked joint origins/axes/body relations/limits were independently compared
to pinned prepared URDF from r66 runtime stage; max matrix discrepancy2.091e-6,
within declared1e-5 USD-float tolerance. The stricter2e-6 diagnostic is retained;
there is no claim of bitwise cooked floating-point geometry equivalence.

Validation: local41tests pass with4 external-artifact tests explicitly skipped;
all6 WBC tests actually pass on pinned mlrig runtime, including numerical parity,
100-row isolation, all41-target routing, selected reset and handoff regressions.
All changed Python/JSON/shell syntax checks pass. Builder self-review is not
independent QA/Review and grants no merge approval. Root coordinates the normal
exact-head gate using supervising auto-merge configuration (no400-line cap).
Physical four-tool grasp/release/settling and100 factory episodes remain open.
