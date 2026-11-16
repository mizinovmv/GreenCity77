# Green wheel speed reference v1 (opt-in, separate lineage)

This is a controller interface, not a trained balance policy or a hardware model.
Default `make_env()` and `train` still use the original effort actions. Select
`--wheel_control velocity-v1` only for a separately initialized velocity policy.
The historical v1 physical FAIL is immutable:
[v1 report](../super-board/runs/issue-29-wheel-velocity-v1/REPORT.md).
The separate corrected protocol and subsequent evidence are recorded in
[v2 report](../super-board/runs/issue-29-wheel-velocity-v2/REPORT.md).

The final two of43 normalized actions mean wheel reference speeds, in named
left/right order, `omega_ref=20*clip(a,-1,1)` rad/s. Nonfinite actions are rejected.
The other41 position actions, observations (including actual previous action),
critic, rewards, reset/failure conditions, geometry, inertia and physical caps
are unchanged. A different checkpoint contract is mandatory despite the same
actor output shape. Torque checkpoints are rejected BEFORE RSL loads any model
or Adam state; the old reward-only actor transfer also rejects this interface.
The controller-validation waves did not train a policy. The separate
[learning-v1 report](../super-board/runs/issue-29-wheel-velocity-learning-v1/REPORT.md)
records fresh seeded velocity actor/critic/Adam initialization, native PPO and
strict same-interface resume. This is an architecture fork, not a torque-head
resume or evidence of reliable balance. Prior torque checkpoints stay immutable.

`WheelSpeedAction` writes an articulation **target**, not native q/dq.
`WheelVelocityMotor.compute()` reads actual joint velocity each1ms physics
substep, emits only an explicit torque, and clears position/velocity outputs
before the physics backend. This reuses Lab3's explicit actuator dispatch,
not an implicit/unlimited velocity drive. Selected reset clears raw/reference
and target rows; there is no controller integrator/history to leak between envs.
Nonzero/nonfinite feed-forward effort is rejected to prevent a bypass.

Controller equation: `tau_request=.648*(omega_ref-omega_native)` Nm.
The accepted2kg,0.18m wheel has axle inertia `I_y=m*r²/2=.0324kg*m²`.
Choosing unloaded closed-loop time constant50ms gives `Kp=I_y/.05=.648Nm*s/rad`.
At1ms the ideal free-wheel error pole is.98. These are CONTROLLER design
parameters, not identified Green hardware ratings. No integral implies no
windup; ideal constant opposing load L produces speed error `L/.648`rad/s.
A loaded Green base is not the isolated inertia, so this does not establish a
full-body bandwidth or stability guarantee. Native fixture e-fold crossings
were50ms for±2/±8;350ms endpoint residuals≤.033264rad/s include native dynamics
and remaining transient, not an identified steady-state error.

The final authority is UNCHANGED `WheelMotor._clip_effort`:
`lower=-30*clip(1+omega/20,0,1)` and
`upper=+30*clip(1-omega/20,0,1)` Nm. It clips request to[lower,upper].
No q/dq clamp, state write, root force or new motor cap is introduced.
Positive motoring power≤150W follows the accepted curve. Negative torque×speed
is braking work; its magnitude can exceed150W (fixture minimum−515.815W), and
there is no invented150W regenerative cap. Signed work is retained.

At these controller bounds, physical saturation is not required: at±20rad/s
opposite-reference command is at most25.92Nm<30Nm; for positive-speed
acceleration to20, `.648*(20-omega)` is below `1.5*(20-omega)`.
The predeclared assertion that±20 steps must activate clipping was incorrect.
It remains a failed historical gate; no gain increase/criterion relaxation was
used to obtain a PASS. Native synthetic final-limiter saturation and overspeed
braking checks are explicitly distinct from physical rollout evidence.

Architecture inspiration: pinned Flamingo develop
[b5a91c03](https://github.com/jaykorea/Isaac-RL-Two-wheel-Legged-Bot/blob/b5a91c03e6b2f0c59cacd5b27d8e4aa45411527b/lab/flamingo/tasks/manager_based/locomotion/velocity/flamingo_env/velocity_env_cfg.py),
`ActionsCfg.wheel_vel`: JointVelocityAction scale40. Its stand-drive config
selects [flamingo_rev03_2_3](https://github.com/jaykorea/Isaac-RL-Two-wheel-Legged-Bot/blob/b5a91c03e6b2f0c59cacd5b27d8e4aa45411527b/lab/flamingo/assets/flamingo/flamingo_rev03_2_3.py):
DelayedPD wheels, stiffness0, damping.7, effort36Nm, velocity50rad/s,
armature.01 and delay0..4 steps. Those settings, policy/model and nested runtime
were NOT ported. GitHub repository metadata and pinned README advertise MIT;
the inspected Python files separately carry BSD-3-Clause/Isaac Lab copyright.
Only the speed-reference/torque-regulation idea is used; new controller code
is independently written. No40rad/s or Flamingo physical parameters are Green
hardware claims. No simultaneous history/privileged-critic changes.

## Fixed-axle energy accounting (v2 diagnostic protocol)

The original integral ledger omitted body angular damping. Shipped6.2 schema
110.4.4 fallback is .05000000074505806, linear damping0. Native readback:
IbodyY=.03240000084042549kg*m², identity principal/COM frame and jointY,
armature0, drive damping0, static/dynamic/viscous joint friction0.
Body d is a decay rate (s^-1 in the discrete dynamics), not .05Nm/(rad/s).
The installed schema labels it dimensionless; the native coast A/B independently
checks its actual time dependence, without fitting a coefficient.

For this isolated fixed axle only: J=Ibody+armature, D=Ibody*d,
vbar=(pre+post)/2. The work ledger uses deltaK=.5*J*(post-pre)*(post+pre),
Wmotor=h*tau*vbar and Wpassive=-h*D*pre*vbar. All totals accumulate in double.
The residual remains measured; it is never replaced by a fitted loss term.
This scalar formula does not describe a loaded freebase Green wheel's total
energy: chassis/legs, gravity and contact exchange work with the wheel.

Native coast: legal initial10rad/s,500x1ms, actual servo effort0. Original
default fixture ends9.753091812rad/s versus independent prediction9.753093021;
explicit diagnostic-only damping0 fixture ends10 exactly. The product model
and controller retain all passive parameters. Corrected tracking ledger residual
-.000180674J per env<unchanged.02J; this is not exact conservation or a claim
that all remaining numerical/solver error has been identified.

Protocol separates (1) reachable closed-loop physical tracking/stop/reversal,
(2) forced native COMPUTE limiter saturation, both signs and overspeed braking,
(3) analytical unreachable closed-loop saturation under legal bounded states.
An additional three-step direct-torque fixture tests physical saturation through
the same final WheelMotor; it is explicitly outside the velocity controller.
No gain/cap increase or illegal initial speed is needed. Overspeed +/-21 is
COMPUTE-only evidence. Neither this correction nor a new PASS changes v1 FAIL.
