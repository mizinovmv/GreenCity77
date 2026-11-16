# Green wheel speed reference v1 (opt-in, untrained)

This is a controller interface, not a trained balance policy or a hardware model.
Default `make_env()` and `train` still use the original effort actions. Select
`--wheel_control velocity-v1` only for a separately initialized velocity policy.
The failed physical bench and missing fullGreen1/2 validation are recorded in
[the report](../super-board/runs/issue-29-wheel-velocity-v1/REPORT.md).

The final two of43 normalized actions mean wheel reference speeds, in named
left/right order, `omega_ref=20*clip(a,-1,1)` rad/s. Nonfinite actions are rejected.
The other41 position actions, observations (including actual previous action),
critic, rewards, reset/failure conditions, geometry, inertia and physical caps
are unchanged. A different checkpoint contract is mandatory despite the same
actor output shape. Torque checkpoints are rejected BEFORE RSL loads any model
or Adam state; the old reward-only actor transfer also rejects this interface.
No transfer, wheel-head reinterpretation, pretrained velocity policy or PPO
training is claimed in this wave.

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
