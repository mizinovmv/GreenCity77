# V7: one recovery objective, actor transfer, bounded learning

Declared before learning. Parent is entropy0-v22 checkpoint8b457c68e997f7d73780c5f952cb205cff074896977a56f444cf909866770cd2,
454 effective old-objective updates. Preserve parent326, old entropy.005 baseline454,
and this entropy0 parent454 separately. Training seed20261116; heldout17029/43029/91029 untouched.

Evidence: mechanics64-v27 exactly reproduces500controls of v22, all64first outcomes.
At2s57surviving prefixes: median vy=.35738m/s, COM_y relative axle=.12230m,
gravity_y=.14347, roll_rate_x=−.19880rad/s;80.70% roll dominant. All four roll
channels terminal clipped0%; actual targets lie far inside original URDF ranges.
2env nine-arm local bench changes native targets/COM/contact loads; four hip probes
terminate as genuine speed failures. Effects after each reset are censored for
causal comparisons. It does not prove recovery authority from large falling states.
No demonstrated action representation defect; reward intervention is better supported
than an unmeasured gain/action expansion. No waist-roll joint exists.

Exactly one coherent intervention: multiply existing supported upright rate
`2*exp(-10*abs(g_z+1))` by
`exp(-[(g_y/.15)^2+(v_y/.25m/s)^2+(omega_x/.75rad/s)^2
       +.1*mean((q_leg-q_default)/.3rad)^2])`.
No additional positive rate or negative living penalty; resulting upright remains
0..2/s and integrates once with native dt=.01s (0...02/control). Each cost and
score logged. Fall/airborne earn0; existing survive/track/yaw/torque/smooth/limits/
failure terms and physical fall/native thresholds unchanged. Native task success
is never inferred from this reward. Obs166/actions43, residual scales/gains/model/
inertia/caps/termination/reset/eval unchanged. Entropy remains0, all other PPO
config fields unchanged. Contractv3 distinguishes reward from oldv2.

Transfer uses installed RSL5.5.1 PPO.load(actor=True), strict matching channels;
actor parameters/std/obs-normalizer exact. Fresh seeded critic value parameters,
only critic input normalization retained; fresh shared Adam (old moments/steps
incompatible with changed objective), parent adaptive LR inherited. Parent RNG
restored before training, new seeded physics episodes. Iteration starts0 for new
objective, parent iteration recorded; NOT exact old objective resume. Later v3
chunks resume complete new-objective actor/critic/Adam/RNG normally.

Budget: native1debug + native2reset/max180s each, pinned source/behavioral checks,
then ONE pilot128updates/64env, staged64+64 at midpoint, total learning launch wall
≤3600s, each chunk≤1800s. Actual maximum262144transitions,2560learning Adam calls
plus40extra Adam calls for two final-update replay checks. Checkpoints every16.
GPU0<20GiB/new outputs<8GiB. Dedicated remote tmux, immutable per-run executable/
config/runtime hashes, command/PID/nativePID/log/start/end/exit. Prelaunch reconcile
existing own jobs; no concurrent native runs or timeout-based duplicate launch.

Midpoint after64updates: stop on any nonfinite/error/model guard, resources breach,
frozen64 median<2.313s (−10% from parent2.570), or native first failures>14
(parent7). Continue second64 only if also measurable progress: frozen median≥2.6985s
(+5%) OR (last16training median≥1.10*first16 AND last16native failures≤first16).
Otherwise retain learned checkpoint and all failed attempts, stop this hypothesis.
Full64outcomes/quantiles/failure counts, all training episodes, std/clipping/KL/
critic/reward terms and optimizer/replay counts reported. Training progress does
not require an untrained policy with no failures. If all64genuine5s stand at end,
new explicit command-training budget must precede expansion; frozen61s final
motion10m/RMSE/stop and three heldout seeds remain unchanged and unrun until ready.
#30/#31/factory not claimed or started. No grid/second intervention authorized here.
