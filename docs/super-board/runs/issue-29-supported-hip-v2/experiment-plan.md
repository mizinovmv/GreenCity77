# #29 — predeclared supported hip causal diagnostic v2

WIP, 0 updates, seed20261116, frozen v22 original contractv2/legacy/entropy0,
checkpoint SHA8b457c68e997f7d73780c5f952cb205cff074896977a56f444cf909866770cd2.
Prior v1 gate FAIL (.0250600316<.03rad/s) RETAINED. .03 is a local research
criterion, not a physical impossibility result or user acceptance threshold.

Existing native v34 FIRST: 7 valid same-env triples; native1ms target/q/dq:
common-hip target integral .00057223.. .00059148rad*s vs requested .00075;
parent cancels21.14..23.70%; q integral/target integral .34699.. .36396.
Half-request q=.00375rad crossing85..90ms vs target1ms. At100ms median target
.00546308rad, q .00418427rad. Body omega is only10ms in v1, not falsely1ms.
This is descriptive decomposition, not a counterfactual or transfer function.

One new physical job, 8env ×3arms ×120controls ×10ms, total wall<=600s,
0 PPO/Adam updates. Fresh identical seeded native reset each arm: baseline,
+common L/R hip-roll .0075rad, −.0075rad; no amplitude/window grid. Before.8s
normal live parent inference. Controls80..89 use ALL43 raw baseline actions
computed in the baseline arm at the matching controls, then add ±.05 normalized
on named hips BEFORE clamp[-1,1], normal wrapper and native scale/default/clip.
Baseline uses its own normal actions. Controls90..119 resume live parent.
Live parent inference runs every control in EVERY arm on actual observation and
previous ACTUALLY dispatched action (reset rows zero). Log live raw parent,
reference raw parent, actual dispatch/targets/clips. This removes parent action
feedback only for100ms, retaining real physical dynamics/contact response.
Action replay is diagnostic ONLY, not policy/stand/training evidence. No replayed
observations, recorded poses, root forces, state writes, dq clips, fixtures,
attachments, mimic locks, model/gain/cap/guard changes. All old checkpoints immutable.

Prediction: common target half-difference remains .0075rad for the full100ms
(unless explicitly logged clipping), integral .00075rad*s, ~28% above v1.
First10ms response should match v1 because parent actions are initially identical.
Larger endpoint omega is NOT assumed: observed transient peaked before100ms.
Estimate supported sampled impulse/step response, tracking delay and post-window
rebound, with signed body roll/gravity/omega, world/body COM-relative-axle,
lateral velocity, native1ms q/dq/targets and normal/friction contact impulses.
Censor each matched pair after ANY first terminal in baseline or either sign;
retain all24first attempts, all autoresets/extra terminals. Require matching
initial raw state/obs and prefix through.8s; support both wheels Fz>20N there.
Do not borrow post-reset endpoints. Report all pairs, asymmetry and limitations;
v1 .03 remains historical comparison only. No stand/motion acceptance.

Native110bodies/55DOF/12mimics/freebase, 6rad/s stock,20rad/s wheels,
30Nm/150W wheels and original other caps unchanged. Pinned Arena12dd2bd,
Lab e3f7d9f (VERSION3/pkg28), Sim6.2.0.0/Torch2.11/RSL5.5.1 unchanged.
Inspect all old exits/PIDs/tmux/GPU/disk, runtime and exact source SHA before launch;
dedicated remote tmux with launcher/native PID/log/command/config/start/end/exit.
Tests temporal action replay/actual dispatch/censoring/negative cases; source
syntax and pinned suite; existing final-source native1/2 only if physical source
changed (diagnostic dispatch alone does not change default make_env/training).

After measurement deliver one numerical bounded physical closed-loop proposal
with correct sign, units and delay constraints, separate hybrid feedback prior
from learned residual. No automatic implementation or PPO. Optional single
prototype only if usable supported gain and stability prediction justify it,
then separate predeclaration of all8 training-seed first episodes5s and regression
stop, no heldout or amplitude grid. Existing WBC provenance explicitly authorized;
no hand-coded balance presented as learned. Heldout17029/43029/91029/#30/#31/
factory/100env remain untouched; all #29 AC unchanged. Return Ready/unclaimed,
PR draft, no merge/Done/watch.
