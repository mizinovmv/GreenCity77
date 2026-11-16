# #29 — supported hip causal diagnostic v2, WIP-PARTIAL

**Parent feedback materially attenuates supported hip authority; no stable controller is claimed.**
Prior v1 research gate **FAIL retained**: median central omega −.0250600316rad/s.
The same-amplitude diagnostic with baseline actions during100ms gives
−.0452652816rad/s. This does not change the user acceptance criteria, demonstrate
physical impossibility, or satisfy stand/motion/100env/factory acceptance. New PPO/Adam updates **0**.

## Predeclaration and physical counterfactual

[Plan](experiment-plan.md) was posted before launch to
[issue](https://github.com/mizinovmv/isaac-lab-arena/issues/29#issuecomment-6908120011) and
[PR](https://github.com/mizinovmv/isaac-lab-arena/pull/33#issuecomment-6908120324).
Exactly3arms×8env×120controls: baseline, common L/R hip roll±.0075rad,
seed20261116, original v22 contractv2/legacy reward/entropy0. Normal native
parent inference and physics before.8s; controls80..89 use ALL43 baseline raw
actions plus only the signed hip residual before interface clamp. After.9s
live parent dispatch resumes. Parent inference runs every10ms even inside the
window on REAL observations with previous ACTUALLY dispatched actions; unused
live output is logged separately from reference and actual dispatch.

This is action-only diagnostic replay, never policy evidence or a training
recipe. No replayed observations/poses/root motion, rollout state writes,
forces, q/dq clips, attachment/fixture/mimic locks or cap/gain changes. All parent
checkpoints remain immutable. Full baseline is recomputed through normal physics,
not injected. Raw initial q/dq/root/obs exact across arms and vs v1; entire800ms
native1ms prefix exact; baseline all1200 native samples exact vs v1, including
contacts/targets. First10ms after perturbation also exact vs v1 in all arms.
This rules out changed initial states/default dynamics as explanation here.

## Existing traces FIRST: cancellation and tracking

Read-only native1ms v34 analysis preceded implementation/launch; script/output
outsideGit: `issue29/b29-decompose-v2.py`, `b29-decomposition-v2.json`.
Seven valid same-env triples; env4 excluded after its first30ms native terminal.
Common hip means (both hips, central± half-difference): target integral over100ms
.00057223.. .00059148rad*s against requested .00075rad*s; parent cancels
21.14..23.70% of command area. Actual q integral/target integral .34699.. .36396.
Target first exceeds .00375rad at the first1ms read; q crosses after85..90ms.
At100ms median target=.00546308rad, q=.00418427rad. Parent cancellation and
finite tracking delay are both observed, not an additive causal partition.
v1 omega was10ms readback; its1ms q/dq/target trace must not imply1ms omega.

## New supported response and all24 first attempts

All env0/1/2/3/5/6/7 in each of baseline/+/− have no terminal through1.2s:
21right-censored first attempts. Env4 in EACH arm has native failure at.03s,
3failures+3autoresets; its remaining1.17s is retained but never borrowed for a
pair. No falls/timeouts/extra terminals. Same failure-substeps SHA as v1:
left ankle pitch−6.094761rad/s and roll−6.108875rad/s exceed original6rad/s
at native substep23. True done/no timeout bootstrap/reset age0 retained.
Both wheel Fz>20N at.8s in all valid triples. Every comparison is censored after
ANY first terminal of its own baseline/+/− triple, never replaced by a neighbor.

|env|Fz L/R before, N|Δ+ω, rad/s|Δ−ω, rad/s|central ω, rad/s|q=.00375rad crossing|
|---|---|---|---|---|---|
|0|361.531/423.148|-0.045656938|+0.046439752|-0.046048345|74ms|
|1|337.792/445.502|-0.045394201|+0.045136362|-0.045265282|75ms|
|2|319.171/444.707|-0.043914638|+0.044555113|-0.044234876|72ms|
|3|327.505/435.646|-0.045664772|+0.045109510|-0.045387141|76ms|
|5|346.675/444.135|-0.047242910|+0.047848135|-0.047545522|74ms|
|6|356.664/432.050|-0.045443691|+0.044900872|-0.045172282|74ms|
|7|340.002/421.118|-0.042244239|+0.043517491|-0.042880865|73ms|
|4|post-reset only; excluded|excluded|excluded|excluded|excluded|

Seven pairs all negative. Endpoint asymmetry half-sum relative baseline is
−.00027763..+.00063663rad/s, small relative to central response. Raw helper's
`decision: PASS` means only that this diagnostic exceeds the unchanged historical
.03 research threshold; it does NOT overturn v1 FAIL or confer task acceptance.

|time after onset|target central, rad|q central, rad|dq central, rad/s|body ω central, rad/s|body roll central, rad|
|---|---|---|---|---|---|
|1ms|+0.0075000|+0.0000038|+0.0069615|-0.0031969|-0.0000015|
|10ms|+0.0075000|+0.0002413|+0.0385880|-0.0205141|-0.0001137|
|30ms|+0.0075000|+0.0012090|+0.0541482|-0.0380191|-0.0007079|
|50ms|+0.0075000|+0.0023566|+0.0587738|-0.0455937|-0.0015461|
|70ms|+0.0075000|+0.0035382|+0.0593070|-0.0473959|-0.0024645|
|100ms|+0.0075000|+0.0052484|+0.0554617|-0.0452653|-0.0038340|
|120ms|-0.0024747|+0.0055212|-0.0059191|+0.0022955|-0.0041525|
|200ms|+0.0007792|+0.0029491|-0.0366565|+0.0288181|-0.0021331|
|400ms|+0.0002844|+0.0002926|-0.0061666|+0.0026407|-0.0003260|

Prediction confirmed: target central stays .0075rad (integral .00075000013..
.00075000022rad*s), hip clips0, without increasing amplitude. Endpoint q reaches
median .00524842rad (~70.0% target); median q-area/target-area=.32559 and
half-request crossing72..76ms (median74), still substantial plant/drive delay.
Native body-omega peak occurs59..74ms; this is a transient, not a static torque gain.

Effective100ms sampled common-hip gain: v1 live feedback −3.34134s^-1;
action-window counterfactual −6.03537s^-1 (NOT per hip). Removing parent action
feedback increases endpoint magnitude80.63%; live feedback attenuates it44.64%
relative to this counterfactual. This total includes ALL parent action channels,
not just hip cancellation. The separately measured21..24% hip target-area
cancellation cannot be called44.64% of a fundamental plant deficiency. Average
acceleration/request over100ms is −60.3537s^-2 for the counterfactual, not the
airborne −203 per-hip estimate. Neither is an identified global B matrix.

At100ms median COM_y-relative-axle world central=−.00057643m, body central=
−.00448520m; root world lateral velocity central=−.0163990m/s. These are different
frames, not interchangeable COM motion. Both1ms/10ms readbacks cross-check:
gravity maxerror4.77e−7, bodyωx1.79e−7rad/s, worldCOM-relative4.66e−10m.
Local COM rotated from body to world, mass-weighted across all110links; body
relative vector uses inverse root rotation, native XYZW throughout. Parent
resumes at.9s; ω central becomes+.0288181rad/s at1.0s. That rebound belongs to
resumed parent+plant and cannot isolate a plant pole/DC gain.

Both wheel impulses integrated over intervention100ms (median across7triples):
normal total Z baseline/+ /−=80.747879/80.639623/80.855233N*s; friction total
Y=1.766735/1.232247/2.291755N*s. Native sensors read dt=1 per1ms step; these are
impulses, not force samples or independent implicit-drive joint torque impulses.
Point-of-contact moment/complete constrained inverse dynamics not identified.

## Concrete next controller design, not deployed

Recommend **hybrid feedback prior + learned residual**, explicit control
ownership, rather than another unchanged PPO wave. A conservative numerical
starting proposal on the existing LIVE parent interface uses the measured LIVE
gain (v1), not the more favorable100ms replay gain:

`u_n = clip(0.075 s * omega_x + 0.075 * phi, -0.0075 rad, +0.0075 rad)`

phi=atan2(−gravity_b.y,−gravity_b.z), radians; omega_x body rad/s. Common u added
to BOTH named hip-roll position targets via u/.15 normalized BEFORE clamp, live
parent every10ms. Propose sample/hold u for100ms (no100ms gain applied at every
10ms as if independent), with supported eligibility both Fz>20N; set u=0 at
reset/failure/contact loss. Other parent channels retain feedback. Bounds are
inside this measured target range; physical limits and1ms failure guards remain.
Positive omega/phi requests positive u because measured gain is negative.
Example phi=.02rad, omega=.05rad/s gives u=.00525rad and a local predicted
100ms change ≈−.01754rad/s using −3.34134s^-1, not a stand guarantee.

The idealized local incremental surrogate `phi_next=phi+.1s*omega`,
`omega_next=omega−3.34134s^-1*u` gives eigenvalues .87470±.09675i
(modulus≈0.88003) before saturation. This is a **design calculation only**: it
omits autonomous fall dynamics, contact mode changes, ~74–89ms tracking delay,
reference motion and overlapping sample memory. It therefore does not justify
stability on the real Green system. At .2rad/s with zero phi, request .015rad
already saturates; maximum measured live100ms correction only .02506rad/s.
Also100ms limited-command COM_y shift <1mm while body rotates milliradians.
This narrow transient authority does not demonstrate recovery of the historical
~.122m lateral COM excursion at2s. Consequently no optional5s feedback prototype
was launched: usable local sign exists, but a sufficient stability/recovery
prediction for the full8first episodes is absent. No amplitude grid/new PPO.

For actual WBC, next design must assign bounded hip/pelvis motion and rolling
wheel/contact constraints jointly, with a centroidal roll/COM task rather than
uncoordinated posture correction. Start with the numerical u law above as a
small bounded prior within that physical action solver; include native support
state and prior command/history in its model. Learned actor remains a declared
learned residual/high-level reference, not proof that hand-coded feedback was
learned. Future learned residual needs its own checkpoint/optimizer/native proof
and unchanged #29 AC. Authorized existing Green WBC interfaces/mappings/gains
are documented in `green_locomotion/old_wbc.py`, `wbc_dynamics.py`, `wbc_policy.py`;
no old WBC weights, scenes, runtimes or altered physical caps were loaded here.

External primary-source ideas were read through Tavily without changing this
bench: [Ascento](https://arxiv.org/abs/2005.11431) motivates an LQR motion task
inside rolling-constrained WBC; this is architecture inspiration, no Green gain
transfer. [LimX TRON2](https://github.com/limxdynamics/tron2_rl_lab) separates actor
proprioception/estimated velocity from privileged critic support/force/mass
inputs; Lab2.3.1/Sim5.1 code cannot be copied into this pinned3.0/6.2 runtime.
[Flamingo pinned develop](https://github.com/jaykorea/Isaac-RL-Two-wheel-Legged-Bot/blob/b5a91c03e6b2f0c59cacd5b27d8e4aa45411527b/lab/flamingo/tasks/manager_based/locomotion/velocity/flamingo_env/velocity_env_cfg.py)
was supplied by the supervisor after its GitHub/API/source read: develop
b5a91c03e6b2f0c59cacd5b27d8e4aa45411527b (2026-03-26, flamingo rev3) is newer
than main d922cce9e07a8877c37e12b2cb39dfdcf34b9d40 (2026-03-09). Use this pinned
reference for separate stacked actor/critic observations, actor contact/vx and
critic additional vy/vz/wheel height scan. Its wheel JointVelocityAction scale40
is a velocity command interface, unlike Green's direct bounded wheel effort;
40rad/s is NOT a Green hardware limit or a justified scale to copy. Its hip
position scale.125 and shoulder/leg.25 likewise are model-specific. Custom nested
IsaacLab modifications preclude blind integration. A future control hypothesis
is a bounded wheel-speed reference with an explicit low-level torque regulator
versus direct effort, preserving Green's original20rad/s/30Nm/150W envelope.
This was not implemented/tested and is not a demonstrated fix; no changes to
the completed bench or new variant. History/CaT remain reference ideas, not an
accepted Green model/policy.
[NVIDIA Colliders](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/dev_guide/rigid_bodies_articulations/collision.html)
describes cylinder-to-convex approximation controlled by
SETTING_COLLISION_APPROXIMATE_CYLINDERS, with different margin handling. A USD
Cylinder alone does not prove analytic cooked geometry. Actual shipped6.2
flag/geometry/cooked surface remains an UNTESTED contact hypothesis; not a found
fault, not a completed runtime audit/A-B, and no collider setting changed here.

## Identity, commands, tests and retained failures

T3-prepared checkout fast-forwarded to required unpublished PR source
`d2e01411e3f0aa9ed2596884f51e996322de984c`; oldtree read-only, no children/agentCLI/
shellworktree. Actual Codex skill readiness PASS; resolved Build/implement/tdd/
codebase-design/verification/code-review read, simplest-first fallback applied.
#29 Ready/unclaimed and #28 Done rechecked before claim. Source preflight34/34SHA
match. Default make_env/actuators/model/reward/failure/PPO untouched; new code is
strict opt-in. Full native model JSON SHA identical v22/v34:110bodies/55DOF/
12mimics/freebase, original6stock/20wheel rad/s,30Nm/150W wheel caps. No safe cap
increase, physical root compensation or model substitution. Native8selected-reset
isolation true;3600native substeps disjoint. Unchanged native1/2 checks remain
historical; this wave's fresh native evidence is the8env baseline identity and
selected-reset check, not a falsely claimed new1/2run.

Runtime Arena12dd2bd73077ac3dd842202c74b152596a806014, Lab
e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4, root VERSION3.0.0 / Python metadata28.0.0,
Sim6.2.0.0, Torch2.11.0+cu130, RSL5.5.1. Runtime SOURCE_SHA256SUMS PASS. Frozen
v22 checkpoint `/home/mmv/isaac_lab_arena/issue29/runs/entropy0-64-v22/checkpoint.pt`,
SHA8b457c68e997f7d73780c5f952cb205cff074896977a56f444cf909866770cd2;
model/Adam/normalizers exact before/after, error0; failed rewardv3 NOT used.

Command (cwd `issue29/supported-hip-v2/source` on mlrig, existing launcher):
```bash
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/supported-hip-counterfactual8-v35 GREEN_WHEEL_WALL_SECONDS=600 bash scripts/run_green_wheel_rl.sh --mode supported-hip-counterfactual --num_envs 8 --seed 20261116 --safe_terminal --balance_objective legacy --entropy_coef 0 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/entropy0-64-v22/checkpoint.pt --trace_stride 1 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```
Remote tmux green-wheel29-supported-hip-v2, launcher1244955/timeout1244980/native
1244981; start05:28:05Z/end05:30:19Z=134s<600s, exit0/0, all absent. GPU0/1 back
282/465MiB, new run206.45MiB; disk112GiB. Prelaunch41old runs/PIDs reconciled; final42runs terminal/106recorded PIDs absent,
no wheel jobs; final reconciliation retained externally. SSH-G localhost2222,
noProxyJump/BatchMode; task-local SSH multiplex client only, reverse tunnel and
unrelated jobs/services/dependencies unchanged.

First source tests attempt exit1 (105tests,10errors) and second exit1
(130tests,2errors): incomplete staged source omitted green_locomotion,
green_factory and a test-read document. No simulator/optimizer launched then.
Both failed logs/exits/PIDs retained. Restored missing unchanged files from prior
immutable snapshot without replacing updated files; third suite142tests/8skips
PASS. Final exact-code suite repeated after protocol metadata wording fix;
local142tests/28skips, three behavioral negative controls, fullPR21Python/1shell/
9JSON syntax and required project checks PASS. RED missing counterfactual helper
then GREEN; tests cover exact replay window/all-channel commands/clamps/NaN/
actual-action semantics and early/post-window terminal censorship. Actual dispatch
maxerror<1e−7; previous-action/reference errors0; native hip target error<1e−7rad.
Source tests are not physics acceptance. All controller proposals remain unrun.

Pinned APIs read before integration: JointAction affine/default→physical clip;
PhysX articulation raw link/root pose/velocity and public/backend body ordering;
Lab3 math uses XYZW in quat_apply/inverse; Sim6.2 contacts dt=1 impulse semantics;
pinned Arena author-environment composition contract. Upstream versions not
upgraded. Two-axis self-review at merge-base4293aed4318df3ab82e0c82e5dd1e05d507607ac
performed inline because children prohibited. Standards: no open findings in
this slice; Spec: diagnostic complete, full #29 AC still unmet. Own author notes
are COMMENTED explanations, never independent approval.

All #29 AC remain open: reliable5sstand; genuine learned motion10m/back/turn/stop
on3heldout seeds at original RMSE/stop thresholds; continuous native video and
independent QA/Review. v7 reward regression and all old attempts/checkpoints
retained. Heldout17029/43029/91029/#30/#31/factory/100env untouched. Return
Ready/unclaimed, PR draft; no merge/Done/watch/overall-goal PASS.

root-cause-hash: 4944fe0cfa63

## External artifact hashes (SHA256)

Run files are relative to `issue29/runs/supported-hip-counterfactual8-v35/`.
Raw physics/weights/videos/traces stay outside Git. Read-only analyses run via
`python3 issue29/supported-hip-v2/analyze.py` then `prefix.py` (no physics launch).

|artifact|SHA256|
|---|---|
|supported-native.jsonl|bcf9765741572d4d030aa7346111d2579e0e7aee1fe366523b73eb7ec85c409a|
|supported-controls.jsonl|30955c4a7929237b39dd2d11e655911c8f76d3015f6695506e1dfe1eefc01e49|
|supported-0-initial.json|7664ea6b1d74a97e79092e31674011ecbbd718c78521c3d98041371b7cd312f3|
|supported-protocol.json|f426b511bac495ae0d00c9f05f4f6a3029e83ac6614324156f72de88d4131ed0|
|supported-result.json|f783c1b3644961fdab3eebdebcece5ed47d680581aa52a34f27556010b990b56|
|native-model.json|7620031cd657f40247e39655088d762b0dbceb21a7c7c4cecedd5ba513eb29f7|
|mappings.json|8dccf9352ce4e9aec4d0dd55985fed3ce22e51345dcc64387b346de4a0cd2a56|
|failure-substeps.jsonl|c2cf86260789e75b0eace07e0c5554b1807b8f04380da54a33e24fa92a2dfb0c|
|physics-summary.json|058c7e4d5a9de034fe389b6451d5b74c4b053f4be1a9790ca7b404fc0c617a04|
|source.sha256|13b62f6235d0eca123e83be25959c775c0a8d4bcbcc19ca84a48c719c6a59968|
|config.json|0b5f4ef75ab1b227a1c39c89560ebf5148aec0367eb2972bf8d06b28875a0241|
|command.txt|52ddf11aeb5132502d134d882073029316d3674adabf7c4bde8a4e74fa981b83|
|runtime-source-check.log|48d4c1b235d359cc10c3511b3e5c38dd2e18362a914dd9e4d27758998561560d|
|source/green_wheels/supported_hip.py|993d2b2a0c39d73730bdb9fa75928ae0ac1a626252e43f2bc557cfa05431ab5c|
|source/green_wheels/train.py|4fda8edb9eee2e2278e70d130a2cf2097a96a81a4b0853f22984691a32bd62e0|
|source/tests/test_wheel_supported_hip.py|e07c9f06559d7c170bc7e4c6e873e51f4006b4a95d6b8715c1d2ba92d915e6ca|
|support/analyze.py|a74448ef34946ef03d0f15f4eccadb51e3b1207891c35a38b62b999946b35be6|
|support/analysis.json|7dddb8f55b878438f292d7ac0d76ff3f03b7ff3d44716b29881c36e0e8d5355f|
|support/prefix.py|4d029a3573752bff7e3fd9f1baba0989ca5cd48317c3c9a44b0aba22ff9b42ea|
|support/prefix-contact-audit.json|90be61a65180b584a8324b16613cfd43befc84702347d3de07c884b219d13240|
|support/pinned-tests4.log|726a5eb8d3c47d440973e5daf23a217c1664ac87fe7743379abe5262f014ec46|
|support/final-reconciliation.json|5326b4e09fc1ac58712ca550ed6da4e27147d1c9b6a25b8b9877592c7bf680f2|
