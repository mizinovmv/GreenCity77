# Builder #29 — parallel velocity collection v4

WIP; all full #29 acceptance remains open. Prospective protocol in experiment-plan.md
was posted before native launch. Parent actual path is v3/run/train-224/checkpoint.pt,
not nonexistent v3/run/checkpoint.pt; verified SHA7dea7f5c2d0a252f13b081d16609b2ce6056c593e99439b02ddc9502364aa0ea,
513lifetime saved updates/iter512/Adam10260. v3lost0; historical v2lost14 remain lost.

## Source and readiness

Actual-Codex ROOT readiness PASS, resolved implement/tdd/codebase-design/verification/
code-review loaded, declared simplest-first fallback. Issue29/all61comments, PRbody/
all43comments/all147review threads and author notes read; no builder change requests.
#28Done/#29Ready/unclaimed before claim. No children/agentCLI/shellworktree. Existing
old T3tree read-only. Fixed review merge-base4293aed4318df3ab82e0c82e5dd1e05d507607ac.

Small source change admits128/256 ONLY compatible matched velocity training; frozen
evaluation cannot expand. Two behavioral tests cover invalid collector semantics and
comparison population mismatch; RED ImportError then GREEN retained. Full165tests/33local
skips and165/8pinned skips PASS, source test exit0. Source checks are not physics PASS.
Native source8419b5f; full gitarchive SHA2568cdc1be1d7973fb33d705179d65745473185e3570504b5a122f6adb9d113ebca.
Of40native executable/profile/launcher files compared with v3final only train.py differs;
physical/reward/control/reset/model files byte-identical. External driver/proof/admission
source and SHA retained outsideGit. No new dependency or arbitrary upgrade.

Read pinned Arena README and author-environment SKILL.md (compose before extension),
installed RSL5.5.1 runner learn/save/load and fresh population-sized rollout storage.
Batch count is not a model/Adam contract mismatch; complete actor/critic/std/normalizer/
Adam/RNG restored, fresh32x256storage and new seeded physical episodes. Restored RNG
bytes do not promise identical trajectories with a different population/layout; no
PhysX contact-cache replay. Readiness weights never enter main lineage.

## Preflight and first phases

SSH-G localhost2222/noProxyJump/BatchMode; all76previous runs terminal/228recordedPIDs
absent, all27v3weight/rollout artifacts SHA-identical. GPU282/446MiB,106GiBfree.
Parent/source hashes checked before unpack/launch; foreign jobs/tunnel/services untouched.
External root /home/mmv/isaac_lab_arena/issue29/velocity-learning-v4; dedicated remote
tmux green29-velocity-learning-v4, launch.sh/launch.pid/log/exit, driver.py/proof.py,
run/progress.json/resources.jsonl. Each phase has exact command/config/source/runtime/
PID/nativePID/log/exit/full terminal trace. Combined prospective maximum7200s, reserve
>=240s, GPU<20GiB/artifacts<8GiB; all phase startups/gaps/proofs count.

Fresh frozen513 baseline exit0: first64median2.380s,0/64survive5s,130allterminals,
320env-s. Protocol byte-identical to v3final, physical SHA956afce66fb9e10270352ae507cb3c47c126ca2a58c8db1c8564c30c55d6f49e,
layoutSHAefb5092336ff2aaae8c718c75a7c0283f485e4e5ed6f0b58d8ee7b591094e99f;
frozen full algorithm/normalizer error0. Measured, not inferred from old curves.

Readiness256 planned/completed/saved2updates,16384PPO-used transitions,60actualAdam
calls including20discarded replay. Checkpoint93b9df91eb31567e83f89bb6887c5ec8f9999cbd5cef32959ecab44a41617d25,
iter514/Adam10300. Full native strict reload0, before-update actor/critic/Adam0, first
stochastic action RNG replay0. All256reset-neighbor errors0 across root/q/dq/actions/
clocks/refs/observations/rewards/failure counters. Contact mapping bijective; unchanged
finite/trueDone/control guards.17.090s/update measured between complete updates,
54.262s phase incl startup,76096682bytes output. Readiness improvement is not required.

SSH banner timeouts during admission transfer retained as access Blocked, not simulator
failure or job exit. Same coordinator1355297/launcher1355289 inspected before any retry;
no duplicate launch. Final reconciliation below must resolve state before handoff.

## Acceptance limits

Training population is not factory100-environment evidence. Same Green110bodies55DOFs/
12mimics/freebase/gravity/plane/geometry/mass/COM/inertia/body gains/legcaps/.648servo
1ms/30Nm20rad/s150W/166obs43actions/legacyrewardv2/entropy0/gamma.99lam.95/actor128x128.
Actual speed/mimic failures retained; finite exploration need not avoid every fall/slip.
No rootforces/dqclip/poseplayback/fixtures/attachment/fingerlocks/cap or threshold change.
5sstand diagnostic only. Reliable balance/physical limits/61s forwardbackturnstop10m/
3heldout17029/43029/91029/speedRMSE.2/yaw.25/stopv.1for1s/nativevideo/QAReview required.
Heldout/#30/#31/factory untouched. No sim-to-real, merge, Done, QA or whole-goal PASS.

## Own review and current access boundary

Standards review against fixed merge-base4293aed and focused588b4d3..HEAD: smallest
existing validator/launcher seam, no new abstraction/dependency, no physical or optimizer
configuration edits. Source admission rejects changed semantics before environment build;
meaningful tests exercise accepted resumes and forbidden eval population/modes. No hard
Standards findings. Spec review: narrow collector admission implemented, matched baseline
and native256readiness proven; main/final/allmotion acceptance incomplete until real
terminal artifacts. No independent approval claimed; user nochildren overrides skill's
parallel review implementation. Current-head fullsource tests and syntax receipts retained.

Readiness full trace audit before positive admission:34native-failure outcomes/0falls,
23full frames, everyterminal/control frame present, all retained returns finite and every
native failure trueDone/no-timeout-bootstrap. Direct contact-position error0 both sensors;
256mapping bijection and reset isolation checked. Wheel peaks17.695/12.737rad/s in this
short check do not prove future cap compliance; mimic peak.000465558rad. GPUmax3035MiB.
Main starts ORIGINAL513parent, readiness2updates/16384samples/60Adam not added to main.

Latest confirmed main state before renewed access outage: coordinator1355297/launcher
1355289/native1359199, train-64 update8/64 at combinedwall603.084s,294terminal outcomes
including122native-failure flags; sampledGPU3037MiB,outputs498145580bytes. Main terminal
status/actual saved count/final checkpoint and final frozen64 must NOT be inferred from
this progress. Every update contains8192samples; first8completed=65536PPO-used samples,
not a confirmed safe checkpoint. Native cadence16 may later save complete updates.
SSH timeouts do not prove job exit; no duplicate launch/foreign interruption/tunnel change.

Own work remains bounded remotely: coordinator maximum7200s measured from
launch.start.utc, wall/artifact/GPU watchdog, chunk hardlimit<=2400s and cooperative
AFTER-full-update save deadline; measured finaleval reserve256.587s. Exact current
command, start/deadline and phase PIDs are in run/progress.json and each command.txt.
If access stays unavailable, a finite-bound external-block handoff is required; no
unobserved training/finaleval/terminal reconciliation/quality PASS may be claimed.

## Finite-bound access handoff

Access remained unavailable through repeated BatchMode/ConnectTimeout10 banner failures;
SSH ControlMaster probe also failed, no control socket established. Local client session
failures are terminal; remote main job is NOT declared terminal. No normal-stop signal,
restart, duplicate launch or unconfirmed checkpoint transfer. #29 Blocked on actual access,
PRdraft; release Builder claim for supervising-session continuation. CIrollup empty;
independent QA/Review pending. Author notes explain changes, never count as approval.

Configured remote bounds:7200s combined coordinator watchdog from launch.start.utc,
<=2400s each native phase, post-complete-update safe deadline preserving measured
256.587s finaleval reserve. Main target256updates is a maximum; actual main saved/final
counts after8observed completed updates remain unknown. No new native phase may be
launched until the existing coordinator and all retained phase artifacts are reconciled.
Admission observed at2026-11-16T10:28:27.644Z proves coordinator already running then;
its configured7200s window ends before12:28:28Z (plus emergency process cleanup if needed).
This is a configured bound, not evidence of actual exit or finaleval completion.

After access returns, first read existing state (never rerun launch.sh):

```bash
ssh -o BatchMode=yes -o ConnectTimeout=10 ml-rig 'python3 - <<'"'"'PY'"'"'
from pathlib import Path
import json
b=Path("/home/mmv/isaac_lab_arena/issue29/velocity-learning-v4")
print((b/"launch.start.utc").read_text())
for f in ("launch.pid","launch.exit.status","run/pid","run/exit.status","run/progress.json"):
 p=b/f; print(f,p.read_text() if p.exists() else "MISSING")
for pid in (1355289,1355297,1359199):
 p=Path("/proc",str(pid),"cmdline");print(pid,p.read_bytes().replace(b"\0",b" ") if p.exists() else "absent")
PY'
```

Then inspect ALL phases listed in progress.json, their PID/nativePID/log/exit/result/
checkpoint/physics/characterization/source hashes. Exact config and commands are retained
under run/<phase>/. Main completed/saved/Adam/transitions and readiness2separate must be
reconciled from actual artifacts; verify saved iter and full resume proofs, all first/
additional/censored outcomes and final frozen64 before any success statement. External
analyze.py/reconcile.py and their sources remain in root for bounded offline audit after
native jobs terminate. Prior source-test terminal artifact is source/tests.exit.status=0
(the test launch trap used its final cwd); tests.pid1355753 already absent. All logs and
old failed outputs stay retained; no output/weight/assets/video/curves committed to Git.
