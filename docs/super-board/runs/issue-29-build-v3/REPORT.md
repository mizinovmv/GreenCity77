# #29 Builder continuation v3 — WIP-PARTIAL

PR33 continues from547303736afccb0b6dcfa3bd0799b74326af7c37. Prepared T3 checkout
was on an older branch/base; switched to the existing PR branch and fast-forwarded.
No worktree/branch/child/agent CLI was created. Old checkout remained read-only.
Actual Codex build readiness PASS against authoritative project root; resolved
implement/tdd/codebase-design/verification/code-review skills and declared
simplest-solution-first fallback loaded before claim. Review is inline because
user forbids children; it is not independent QA/Review. Reports v1/v2 remain intact.

## Scope and causal question

Read issue29/all comments, PR body/comments/review threads/author notes and raw v5
substeps before implementing. #28 accepted source4293aed, assembly110bodies/55DOFs/
12mimics, all masses/inertias/geometry/gains/finite caps remain unchanged. #30/#31,
factory WBC/config and heldout seeds17029/43029/91029 were not used or changed.
No ankle-factor grid, general8-env run, root force, velocity clipping, runtime
attachment, hidden fixture, mimic disabling or rollout state writes were added.

Preflight: SSH-G localhost2222/no ProxyJump; BatchMode probe, remote tmux, old
PID/log/exit artifacts, GPU/disk checked. Old wheel jobs terminal and PIDs absent.
GPU0:282MiB used/23843MiB free; disk115GiB free. Board #29 Ready/unclaimed before
claim. Source readiness, issue dependency #28 and authoritative config auto/cap0
checked. Source checks never substitute for native physics acceptance.

## Contact measurement A: contacts2-v6

Predeclared2env×120controls/1200substeps,seed20261116,0updates,wall900s. Same recorded
inputs as v5A, not a controller or trained policy. Exact installed
`omni.physics.tensors`110.4.4 API was read before integration:
`create_rigid_contact_view`, sensor/filter paths and
`get_normal_contact_data(dt=1)`. dt=1 preserves scalar normal impulses in N s;
point, normal, separation and actual pair identity are logged after integration.
Pinned Lab contact sensor source confirmed the tuple layout and view ownership.
No SDK/dependency upgrade. Shipped extension is omni.physx110.4.4; exact solver SDK
version and velocity/contact-constraint solver order remain unproved.

Read-only views:16 lower-leg bodies (both wheels, stock ankle roll bodies, shins,
adapters in both envs) versus85 actual collider bodies/plane. Sensor/filter order
is checked against native paths. Every1ms trace also records raw mapped q/dq,
root/link transforms and the existing pre-step targets/actuator torque telemetry.
USD collider body-local bounds, attributes and relationships are saved externally;
they are not a cooked-surface intersection certificate. Tensor contact report
coverage does not prove absence of all geometric overlap or explain solver order.

A exit0,1200substeps; PID1135178/1135179 absent. Raw q/dq/root/targets/wheel forces
are exactly equal to v5A for all1200substeps. Thus read-only instrumentation did not
change this reproduced trajectory. Initial-state SHA remains
4ac754223ef5d9bec1f54b548bec5681b07d5b2b3e2bdcbbe1e4a6ffb75e936c.

First ankle overspeed219/env0/right_ankle_roll_joint9.103796rad/s versus6cap:

-218: right wheel/CollisionPlane contact patches exist, but normal impulse0;
  distal patch separation+13.9426µm. Target unchanged at−0.01452414rad.
-219: right wheel versus `/World/Ground/GroundPlane/CollisionPlane`, normal
  impulse9.034722N s (9034.722N at1ms), normal approximately(0,0,1), distal patch
  separation+4.94224µm. No reported foot/shin/adapter self-pair in this window.
-220: right normal impulse0 again; ankle dq2.620062rad/s. Actuator torque telemetry
  before219−1.148697Nm is not a solver joint impulse measurement.

All4207 reported lower-body pair rows in A are wheel/plane pairs. Initial native
wheel-plane separations are positive1.68–4.25mm, first-substep wheel conservative
bounds min z1.51/3.55mm in env0. Stock foot lower bounds≈0.386m and adapter≈0.182m;
no evidence of a deep initial floor overlap. Actual force-bearing contacts begin
within the small startup drop, long before219. Minimum reported separation across
A≈−42.70µm. These facts reject a *demonstrated deep initial floor penetration* and
identify the impact partner; they do not prove a PhysX bug or exact impact cause.

A retains all previous failures:60joint/env/substep excursions, physical falls
0.95/0.86s, peak right wheel111.682365rad/s after reset at1118. At1118 the partner
is again the plane, normal impulse184.063568N s, separation+166.494µm. At740 left
wheel−95.684753rad/s coincides with94.062462N s plane impulse. No mimic3057rad
explosion reproduced; old8-env fault635 tail remains missing. All numeric failures
from v1/v2 remain failures, never relabelled PASS.

## One causal A/B: failure lifecycle B terminal2-v7

The physical impulse cause is not established. A separate demonstrated integration
problem is actionable: the original harness continues exploration episodes after
native limit failures until fall or eventual fatal mimic assertion. A valid RL
harness can terminate failed episodes and keep finite transitions without demanding
that an untrained random exploration policy never falls/slips/overspeeds.

B budget was published before launch:2env×120controls,0updates,same seed/input,
wall900s. One factor: opt-in per-substep failure latch, manager true termination
at the next normal10ms control boundary. Failure criteria remain native |dq|>
readback limit+0.001rad/s or physical mimic residual>=0.05rad. No threshold increase.
Remaining0..9 scheduled substeps retain the same physics and commands; no
mid-control state/action writes or reset are performed. A nonfinite q/dq remains
fatal rather than sanitized. Normal manager reset is the episode-start write. The0..9ms termination delay is
explicit; this is not an immediate per-body physics freeze or a universal guarantee
against numeric failure within the remaining substeps.

New reward/termination contractv2 adds−100/s native-failure cost (−1 at10ms), true
termination rather than timeout bootstrap. Failure and physical fall are separate
outcomes. Only reset env IDs clear latches. Current source also gives failure
priority over a simultaneous timeout; its behavioral test fails without the
priority method. Checkpoint contract rejects old reward/termination semantics.

B exit0 confirmed and PID1136642/1136643 absent after an intermittent access loss.
1200substeps finite, all envelopes disjoint.14 native-failure episodes (7/env),
0 physical falls and0 timeouts in this short diagnostic. This is **not** better
balance: first episodes fail at0.22/0.27s instead of continuing until later falls.
Native failures and their overspeeds remain counted as failures.

Counterexample/isolation evidence:

- A/B initial state exactly equal; q/dq/root match until the first event219.
- env0 first difference220, immediately after its scheduled reset.
- env1 remains exactly equal through269 despite env0 reset; its own failure is
  latched261 and its scheduled reset causes first difference270.
- Failure events at219,261,385,523,568,679,711,762,838,852,995,1027,1125,1156 are
  saved with q/dq/caps/env/age. Substep-to-manager delay stays within0..9ms.
- B mimic peak0.000660244rad; no catastrophic numeric explosion. This bounded
  experiment validates finite failure lifecycle, not immunity to every numeric fault.

| Hypothesis | Measurement | Conclusion / remaining gap |
|---|---|---|
| Target step causes219 | target constant across218→219; reduced residual v5B still fails | not a demonstrated sole cause; grid not repeated |
| Wheel impacts stock foot/shin/adapter |85-filter detailed pairs; only wheel/plane rows | no reported self-pair in reproduced run; filters not modified |
| Deep initial floor penetration | positive initial native separation; stock foot far above floor | not observed; no geometry/height change justified |
| Large startup freefall solely causes219 | prior support/release already exists; startup clearance millimetres | sole-cause claim unsupported |
| Global reset/cache defect | env-local A/B equality; v8 reset/v9 fresh first-episode q/dq/root/actions exactly equal109/83controls | general defect unsupported; exact1ms warmstart replay of original impact inputs still unproved |
| Solver velocity cap ordering bug | readback limits unchanged; direct q/dq and impulses measured | exact enforcement/order not proved; cannot call requested limit merely a drive cap |
| RL must abort on any exploratory failure | B forms finite, counted terminal/reset transitions | lifecycle improved; actual stand learning required next |

## Runtime access interruption

A and all earlier jobs reconciled before B. During B reconciliation, mux broke,
independent probe got `Connection reset by peer`, then `Connection refused`;
subsequent probe got banner timeout. Access failure was recorded on issue and
card moved Blocked. Tunnel/unrelated workloads were not changed and no job was
duplicated. Access later returned: B exit0/PIDs absent/raw artifacts read, card
returned Building. SSH timeout was never treated as job exit.

## Stand PPO pilot and process resume

Predeclared stand2-v8:2env×64updates×32controls/update,seed20261116,wall900s,
from scratch, installed RSL-RL5.5 PPO and unchanged166obs/43actions. No legacy
checkpoint transfer. Baseline first episodes0.72/0.67s, both physical falls;
no native failure during baseline. This reproduces the old untrained baseline.

Each wrapped step checks finite observation/reward and logs done/native_failure/
time_outs/reset age. A native failure with missing done or timeout bootstrap aborts
before it reaches PPO. Live exploration failures are counted, not a launch gate.
Expansion criterion: finite valid pipeline, no fatal numeric guard, and improved
training-seed first-episode survival; no reward-only expansion. Full heldout/frozen
motion is still ineligible until stable stand. One +2-update process restart is
reserved only for contract/model/Adam/RNG verification after successful pilot exit.

stand2-v8 finished exit0, PID1139355/1139356 absent; start23:59:42Z,
end00:10:37Z (655s, within900s cap).64 effective PPO updates,1300 actual Adam steps:
65 update executions because the final fixed-rollout replay executes an update
twice with model/Adam/RNG restoration. Replay state error0.0, actor changed.
Checkpoint SHA2a9ef30d309af0a7d5a72a07bada27aa7eeab91a803cf3f8573cd6cf8451ab8a.
All first post-pilot episodes fall:1.09/0.83s, versus baseline0.72/0.67s. This modest
training-seed improvement is not stable stand or an expansion permit. Whole run:
2229controls, physical falls3/4, native-failure episodes104/96,0timeouts,
mimic peak0.001146372rad, selected reset isolation true. All2229 logged transitions
have finite obs/reward; all200 native-failure env transitions have done=true,
time_out=false and reset age0. No failed transition reached PPO as a timeout.

resume2-v9 performs the reserved2 effective PPO updates from this checkpoint with
model/Adam/RNG and fresh episode semantics.60 actual Adam steps include final
replay; replay error0.0. Baseline1.09/0.83s (both falls), post-resume1.00/0.86s
(both falls). No seed/iteration extension. Whole run273controls, physical falls2/2,
native failures0/2,0timeouts; mimic peak0.000924932rad. Checkpoint SHA
43bf28a07398eba82a493b1d708a7e99ffb6fb865108a97888a3ebeb32c03a22.

**v9 failed exit1 is retained.** The new audit included bool failure latches in an
otherwise numeric neighbor snapshot. The unchanged comparator rejects NumPy bool
subtraction at final reset audit (`train.py:191`, `rl_audit.py:153`,
`green_diagnostic/evidence.py:14`). This author-introduced evidence serialization
defect occurs after both PPO updates/checkpoint/post-pilot. It is not a physics
failure and is not counted as a whole-run PASS. Both v9 PIDs1143827/1143828 are absent.
A behavioral test reproduces that exact TypeError through snapshot→comparator;
owned int8 snapshots fix it and preserve positive/negative neighbor checks without
changing the shared factory helper or any physical state. `reset-bool-red.log`
and `reset-native-unit.log` preserve red/green evidence.

Fresh spawn versus repeated reset: v8 post-pilot and v9 baseline use the identical
frozen64-update policy and seed. q/dq/root/actions are exactly equal through all
109 controls of env0's first episode and83 of env1's first episode. This is a
control-level same-action-prefix counterexample to a general reset/cache defect;
it does not establish per-substep equality for the original impact prefix or
explain the old8-env explosion. Both runs retain original initial q/default model.

The only post-fix native job is reset2-v10: frozen v9 checkpoint,2env first
training-seed episodes (max5s each), selected reset,0 optimizer updates,wall900s.
This verifies the audit correction and final-source checkpoint reload; it is not
another training attempt or heldout evaluation. Terminal results are appended below; the failed v9 exit remains unchanged.

## Commands and external artifacts

Remote root `/home/mmv/isaac_lab_arena/issue29/runs/`; each run has immutable source
snapshot, source.sha256, SOURCE_REVISIONS/runtime-source-check, command.txt,
pid/native.pid, start/end.utc, run.log/launcher.log and exit.status. Runtime remains
Arena12dd2bd/Lab e3f7d9ff/root VERSION3.0.0/package28.0.0/Sim6.2.0.0.
Raw q/dq/contact data, video, checkpoints/weights/optimizer/RNG/curves stay outside Git.

Remote tmux cwd `/home/mmv/isaac_lab_arena/issue29/contact-v6-source`:

```bash
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/contacts2-v6 \
GREEN_WHEEL_ENTRYPOINT=green_wheels.diagnose bash scripts/run_green_wheel_rl.sh \
 --actions /home/mmv/isaac_lab_arena/issue29/actions.json --contact_pairs \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
# B: fresh run root terminal2-v7, same command plus --safe_terminal
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/stand2-v8 \
 bash scripts/run_green_wheel_rl.sh --mode train --num_envs 2 --iterations 64 \
 --stage stand --safe_terminal --seed 20261116 --visualizer none --device cuda:0 \
 --kit_args=--/renderer/activeGpu=0
```

SHA256:

- A/substeps.jsonl:0df9e9f6fb0344bce468b766458b6ffb282cc12d5893681536d18f590439c4fb
- A/source.sha256:7deb78673157f86ec1caf126e13425bf94ed249980d2022030113c1aa04e0a64
- A/contact-pair-maps.json:d1e0c74abfd134879237f0879c293ecb4d39a5f8b343779b5880e61c90eb41e5
- B/substeps.jsonl:027846a5bade13db4a740bee96da6afe76373f7ccd79b13dc1ee45f78f6642f5
- B/source.sha256:69d1666e73b83598dbb58e1f24d37a4dbc417bc9eaaef61d648b116caae8ca25
- B/failure-substeps.jsonl:770bd6559b7af210ca609b6dacbfcf0158ab8035ff8d865cc037c45290a54f69

## Source validation and review

Fresh final pinned source suite126tests/8skips PASS; latest snapshot fix9native
tensor tests PASS; local final126tests/18skips PASS (Torch unavailable locally). New contact point decoder tests reject truncated/nonfinite slices. Native
failure tests cover signed mimic residual, latched events, neighbor-preserving
selected reset, NaN rejection and simultaneous timeout priority. Checkpoint contract
tests reject changed version/control rate/stage. Python/shell/JSON syntax of entire
PR diff and configured project checks PASS. Source tests are not physics validation.

Standards self-review against merge-base4293aed: no model/factory changes, installed
APIs used after definition read, no new dependency, explicit opt-in harness contract,
raw outputs outside Git. Spec self-review: #29 remains partial; stable stand,
forward/back/turn/stop10m, frozen3-seed outcomes/video and independent QA/Review are
not delivered. Exact physics impulse mechanism and old8-env numeric explosion are
still unexplained. No Done/merge/watch; final card state follows runtime evidence.

Additional external SHA256:

- v8/source.sha256:607860975a24a3fc03cc18a821a18a9fe8ce52ead04622143e800a4e1b1bf333
- v8/updates.jsonl:04bde1d4a9b667ff90eafa0c7ff07175f57534610c5ee0bdcd13b0bed3006fb8
- v8/transitions.jsonl:00eed34a26e2aa3dbcb17946a5a59ce5438d800fab091c1b75bb77b6e760dbb1
- v9/source.sha256:85c2f8c46d3bbdd7e51494eab0d396df0812d2bd2203e6ceec731d0106f0d846
- v9/updates.jsonl:bc6c4678e10dc6037e658d89507c2d7706e1c847d27b32a9f3ca05c7eb0ebf38
- v9/transitions.jsonl:9855e521e569959a6d9940f318b88ed4cbe7af28b20e8c6e9d319a7afb5e3747

v8 source predates timeout-priority/boolean snapshot extensions; v9 exercises
priority but exposes the bool snapshot defect. Final source is validated in v10;
none of these source/runtime differences are hidden by rewriting prior artifacts.

Finalization access caveat (00:17–00:19Z): repeated SSH banner timeouts prevent
reading reset2-v10 terminal artifacts. Native PID1145107/timeout1145106 must be
inspected; initial log is not an exit result. Card temporarily Blocked on actual
access, tunnel unchanged. Final source identity/full source rerun/curve export
script `/home/mmv/isaac_lab_arena/issue29/` is attempted only after access returns.
No duplicate v10 or new training may be launched from a timeout inference.

## Final native regression and handoff

Access returned without tunnel changes. reset2-v10 finished exit0 at00:16:30Z
(start00:15:52Z,38s). PID1145106/1145107 absent. Frozen66-update checkpoint reload
and selected reset isolation PASS, including failure latch snapshots;0 optimizer
updates. Both first episodes still fall at1.00/0.86s, identical to v9 post-resume.
All native mass/inertia/COM/position/effort/velocity readback buffers and
model profile of v8/v9/v10 equal the accepted v5 diagnostic readbacks exactly.
Dynamic body_link_pose_w differs at the audit sampling point: the RL wrapper has
already performed a randomized episode reset, while the diagnostic audit precedes
its explicit seeded reset. No dynamic-pose equality is claimed for that model dump;
the matched reset/fresh trajectories above are the relevant pose evidence.

Final native snapshot30/30 executable/config files match current local SHA256.
Fresh final pinned suite126tests/8skips PASS, local126tests/18skips PASS;
full Python/shell/JSON syntax and diff whitespace PASS. Native reset/isolation,
finite transitions and checkpoint replay/reload are actual runtime checks;
physical balance and limit-compliant policy are **not PASS**.

Final v10/source.sha256:
7a510a59e785ec1b7c74d9154d328aeea3f17aa1b0f480068af0e427f51ed89b.
Final v10/result.json:
76e39dd43f4b56579606d3bd77a76e6249064483bcc51321c76779416ceda5b3.

All64+2 native TensorBoard update curves exported outside Git:

- v8/curves.json:d6f0fbffe4e316ec686c1a4fbd0a3720f9f5273d7d21dd87e240019e71fab767
- v8/curves.png:50e3a53875f069e7e3413397c0fc13c2b9582309e3b1fa599429913a5495ed94
- v9/curves.json:ac5cf11a6f6f348bd5f9c254743abebddc94fd1ccabea5a66dc8d9aa61a9cb98
- v9/curves.png:601d93ca71ccd233ae42fb2c8e4ecb12084862ec26f111c70da75ed86e350aec

Commands after v8 use the same launcher/cwd above:

```bash
# resume2-v9 (retained exit1 after optimizer/checkpoint, audit bool failure)
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/resume2-v9 \
 bash scripts/run_green_wheel_rl.sh --mode train --num_envs 2 --iterations 2 \
 --stage stand --safe_terminal --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/stand2-v8/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
# reset2-v10 (post-fix audit, frozen inference, 0 updates, exit0)
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/reset2-v10 \
 bash scripts/run_green_wheel_rl.sh --mode characterize --num_envs 2 --iterations 1 \
 --stage stand --safe_terminal --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/resume2-v9/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

Final read: all ten identified new PIDs absent; no wheel tmux sessions. Every job
has terminal artifacts, including v9 exit1. No running task is handed back.
Transient access Blocked is resolved; card returns Ready and claim is released.
PR stays draft, no QA/Done/merge/watch. Author notes are refreshed after push.

Remaining mechanism/gap: the plane impact partner is established; exact solver
contact/velocity-cap ordering and old8-env mimic explosion are not. Exploration
now produces finite, counted failures in the bounded pilot. A learned robust
whole-body balance controller remains missing; mean-policy first episodes still
fall after≈1s, so translation/turn/stop/10m/heldout/video acceptance cannot follow.
Next work should use the documented finite contractv2 and explicit bounded
controller/learning hypotheses; no blind seed/grid expansion or requirement that
an untrained policy never fails. Frozen final acceptance is unchanged.
