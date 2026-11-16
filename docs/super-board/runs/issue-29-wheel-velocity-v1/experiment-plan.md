# Wheel speed reference v1 — fixed protocol before native launch

0 PPO updates. No trained checkpoint is loaded or reinterpreted. Seed20261116;
heldout17029/43029/91029 unused. Torque remains default. New opt-in P controller:
reference=20*clip(action,-1,1)rad/s, torque=.648Nm*s/rad*(reference-native dq),
then UNCHANGED WheelMotor envelope30Nm/20rad/s/150W peak motoring power.
Negative braking power is signed and can exceed150W in magnitude under the
accepted four-quadrant model;150W is not a regenerative power rating.
No integral, windup, q/dq writes, root forces, altered colliders/caps/gains.
Wheel Iaxis=.0324kg*m², selected unloaded tau=.05s, discrete pole .98 at1ms.
Loaded steady error=-external opposing torque/.648; no perfect tracking claim.

One cumulative native wall budget<=600s, dedicated tmux; per-job timeouts use
remaining budget, no training/grid. Order: existing #28 isolated fixed-axle
fixture2env FIRST; fullGreen freebase1env and2env only after fixture passes.
Fixture is explicitly NOT fullGreen balance. Same runtime/source immutable.
Fixture initial dq=+21rad/s set ONLY in pre-physics config for overspeed braking;
solver20rad/s can clip initial overspeed, so first-step impulse/energy is logged
separately and excluded from free-wheel inertia fit. Negative overspeed is
also checked directly through actual native actuator compute with dq=-21.
Then9 fixed350ms segments: 0,+2,-2,+8,-8,0,+20,-20,0rad/s. Both envs counted.
For low/moderate segments endpoint error<=.15rad/s, finite all q/dq/command/
applied moment/power/work; |moment|<=30Nm and exact signed scalar motor envelope
error<=1e-5Nm; max positive power<=150.001W; physical step impulse residual
|I*dq/dt-torque|<=.05Nm after first substep. Low/moderate unsaturated discrete
response error<=.05rad/s against qdot recurrence pole .98, using native initial
dq per segment. Saturation at±20 must occur and be reported, no gate retuning.
Reference0 must brake; sign/reversal and both overspeed signs must brake.
Native NaN/out-of-bound reference/nonzero effort bypass must raise, not dispatch.
Actual applied-torque buffer must match emitted explicit effort<=1e-5Nm.
Kinetic energy change vs signed work integral residual<=.02J after initial
solver clamp; calculate trapezoidal wheel work, report motoring vs braking.

Before stepping read shipped6.2 SETTING_COLLISION_APPROXIMATE_CYLINDERS path,
value/default, authored collision types and available native geometry readback.
Do NOT change setting/geometry; USD Cylinder does NOT prove cooked analytic
cylinder. Contact impact cause unknown; no PhysX bug claim.

FullGreen: normal action manager, all41 leg/body targets at normal zero residual
hold, wheel speed commands0,+2,-2,0 each300ms (120controls×10ms=1.2s).
No learned policy and no balance criterion. Count every fall/native failure,
first episodes and autoresets, report loaded rolling/slip and finite values.
110bodies/55DOFs/12mimics/freebase/model/inertia/caps audited vs accepted model.
Read native1ms dq/effort; reference bounded and model envelope unchanged.
Selected env0 reset must clear speed-reference/target/raw/action/failure state,
preserve neighbor root/q/dq/action/commands/counters/reward/history exactly.
Root-write guard must reject deliberate out-of-reset call. Record every failure;
untrained falls do not invalidate interface but do not count as learned stand.
Default torque1/2env comparison gets60controls within same jobs, old checkpoint
not loaded. No simultaneous history/critic/reward/geometry changes.

Source suite + shell/Python/JSON syntax; behavioral sign/nonfinite/no-windup/
saturation/bypass/checkpoint/reset/isolation tests and negative controls. All
own old/new jobs terminal at handoff. Ready/unclaimed WIP, no QA/Done/merge/watch.
