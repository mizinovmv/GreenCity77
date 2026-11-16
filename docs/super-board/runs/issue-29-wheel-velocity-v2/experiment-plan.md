# Velocity v2: protocol correction; v1 FAIL immutable

One cumulative native wall budget 600s including startup/failures/timeouts.
Seed20261116, no heldout seeds, no checkpoint/PPO/grid. Product controller,
model, caps, gain, damping and geometry unchanged. Default remains torque.

FIRST retained v1c raw offline accounting, then native fixture-readback2
(ZERO physics steps, <=90s) to inspect composed USD/shipped fallback and live
armature, friction, drive damping, mass/inertia/COM frames/mass matrix/dt.
No coefficient fitted to energy residual. Reconcile all old jobs/PIDs first.
Exact shipped schema and tensor API settle semantics; no upgrade.

After parameters and discrete energy model are documented, ONE causal coast
A/B: two fixed-axle diagnostic fixtures, initial10rad/s via prephysics config,
500x1ms, zero effort achieved through reference=current native speed each step.
Env0 uses original default damping; env1 ONLY has body angular damping0 authored
before physics. This negative control is not a product/Green model change.
Predictions use actual parameters: default discrete decay vs constant10 for0.
Speed prediction error <=.005rad/s, signed corrected energy residual <=.02J.
All outcomes retained; no retry/parameter fit. Readback exception before physics
may be fixed as an API defect with failed launch retained within same budget.

THEN unchanged original fixture2 legal initial20, nine350ms references
0,+2,-2,+8,-8,0,+20,-20,0. Reachable tracking/reversal/stop uses previous
.15rad/s endpoint/.05rad/s recurrence bounds for +/-2/8; finite/envelope/
buffer/power gates unchanged. Cumulative energy gate remains .02J per env,
now including independently read passive energy and native armature/body-axis
inertia. Numerical derivation and bound recorded BEFORE physics launch.

Final limiter is tested separately: native COMPUTE +/-999Nm with +/-10rad/s,
both motoring/braking signs; +/-21 overspeed braking COMPUTE only, not physical
initialization. Closed-loop legal states cannot saturate: .648<1.5Nm/(rad/s)
and opposite bounds25.92<30Nm. No impossible physical saturation/overspeed AC.
If physical limiter coverage is needed, predeclare a direct-torque diagnostic
through unchanged final WheelMotor, legal init0/+10/-10, no illegal state write;
it is not a velocity policy. This v2 protocol never relabels original v1 PASS.

FullGreen1 then2 only AFTER energy/coast/closed-loop native PASS: freebase
110bodies/55DOFs/12mimics, source guard/caps/geometry/mass/inertia unchanged.
Normal actions:41 body defaults, wheel0,+2,-2,0 each300ms, torque-default60
controls comparison. ZERO learned policy/optimizer updates. All falls, native
failures, rolling/slip/load/substep effort and signed wheel work reported.
Reset row0 clears actions/reference/targets/history/failure; preserves neighbor
state/actions/commands/counters/reward/history. Root-write guard tested.
Untrained falls are balance FAIL, separately from controller integration.
No source acceptance flags until native proof; no stand/task/#29 completion.
No #30/#31/factory/100env actions. Jobs dedicated bounded remote tmux with
PID/log/exit/config/source/command/revisions. Terminal reconciliation at handoff.

## Parameters/derivation fixed after zero-step readback, before coast/fixture

Native readback exit0/7s: h=.001s, IbodyY=.03240000084042549kg*m²;
COM0/principal frame identity, jointY/identity localRot, armature0,
joint static/dynamic/viscous friction0, drive damping0. Joint-space mass
matrix .0323999784886837 differs by2.24e-8kg*m² (native representation).
Composed body angular damping fallback .05000000074505806; linear0.
Shipped schema110.4.4 calls damping 'dimensionless'; discrete velocity factor
1-d*h implies physical rate s^-1. Public tensor API has no body damping getter;
USD fallback alone is not a causal measurement, hence coast A/B.

For scalar fixed axle J=Ibody+armature, D=Ibody*d, vbar=(u+v)/2:
J*(v-u)=h*(tau-D*u)+numerical impulse;
deltaK=.5*J*(v-u)*(v+u), Wmotor=h*tau*vbar,
Wpassive=-h*D*u*vbar. Residual=deltaK-Wmotor-Wpassive.
Do not treat body d=.05 as joint coefficient .05Nm/(rad/s)!
With zero friction/offset/other motion these are all analytic passive terms.
Use native tensor Ibody; no rotor term invented or fitted. CPU double ledger
avoids cancellation in GPU float32 deltaK and accumulation.

Offline old trace (skipfirst as historical v1): raw residual=-.4308695J,
passive prediction=-.4306890J, unexplained≈-.0001805J. NOT forced to zero.
This is already within unchanged .02J; source flags remain native-unvalidated.
The dy/dt residual after subtracting passive is ~.001014Nm maximum.
No damping coefficient/regression was inferred from these values.

Independent coast prediction from shipped parameters: default final
10*(1-.05000000074505806*.001)^500≈9.753093rad/s; negative control10.
Coast bound .005rad/s fixed before launch. Body inertia difference changes
energy over initial20 by<4.5e-6J. Ledger binary64 arithmetic: <=3150steps,
|v|<=20,|tau|<=30,h=.001, |Wstep|<=.6J; standard gamma_n bound for n<32
per-step operations and total accumulation <1e-9J. Float32 endpoint
quantization <=2^-20rad/s at20 gives deltaK uncertainty<1.3e-6J per endpoint;
work quantization (two endpoints each step) <=30*.001*2^-20*3150<9.1e-5J.
A change from pre-step to post-step damping work is bounded a priori by
sum(h*D*|v-u|*|vbar|); evaluate and report it, not fit d. Native solver/rotation
rounding is distinct from ledger arithmetic; remaining residual is explicitly
unexplained within .02J, not a claimed exact PhysX conservation proof.
No threshold change or damping/gain/product-parameter change.

Before physics: separate physical limiter3step diagnostic (two fixture envs
initial0 legal): +/-999Nm direct efforts for2steps then reverse for1step,
normal JointEffortAction(scale1) -> unchanged WheelMotor, no velocity servo.
Expected first moment+/-30Nm, next speed-dependent slope, then braking both
signs; buffer/envelope error<=1e-5Nm, legal20speed, passive-corrected energy<=.02J.
Distinct provenance: neither velocity-policy saturation nor trained motion.
Native COMPUTE at+/-10 checks15Nm motoring/30Nm braking; +/-21 compute-only.
No extra gain/cap changes or state writes. Same cumulative600s budget.
