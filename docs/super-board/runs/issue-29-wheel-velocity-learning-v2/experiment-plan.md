# Prospective velocity continuation v2 — fixed before launch

Historical v1 exits/FAILs remain immutable. The stochastic32/64 medians .15/.21s
versus mean baseline1.065s were a legitimate predeclared RESOURCE stop, not an
identified learning regression. Mean first outcomes1.065→1.140s are insufficient
for stand acceptance;5244 native training failures remain failures.

ONE continuation, parent checkpoint SHA256
`d9b6562b64752b92e083b5baf908994c742ac560ceffd96c9f122263c75c8714`, iter63,
64 completed updates. Full166obs/43action actor/critic/Adam/normalizers/RNG restore;
new seeded episodes, no PhysX cache. No torque transfer or fresh policy/noise reset.
Seed20261116,64env, horizon32,128x128, legacyrewardv2/entropy0/gamma.99/lam.95,
learned std inherited. Same .648 servo/1ms/20rad/s references/final30Nm20rad/s150W,
original110body55DOF12mimic free Green, damping.05/all native caps/guards unchanged.

Maximum256 NEW updates (524288transitions), chunks64/64/128; disposable frozen
mean evaluations at0/64/128/256 NEW updates, each500controls×.01s×64env.
All64 first outcomes, all subsequent terminals and per-env censored tails retained.
Never stop evaluation when first episodes finish. Training process is separate:
no evaluation touches live rollout storage/normalizer/optimizer/env bookkeeping.
All chunk boundaries start NEW seeded episodes and restore checkpoint RNG after
reset. Every chunk's final fixed-rollout replay adds20 actual Adam calls, only one
update state retained, explicitly counted separately from20/update. Checkpoints
at native16update cadence plus exact chunk boundaries, none overwritten.

Mean comparisons require identical seed,64env layout/actual initial physical
state hash,5s exposure, contract and frozen-checkpoint-normalizer evaluation rule.
Each policy retains its OWN learned normalization, eval mode; state byte-equality
checked across evaluation. No resetting statistics or normalizer fitting on eval.
A malformed/mismatched comparison stops admission as protocol failure.

Compare each cadence to frozen0 baseline. Paired first durations: worse/better
means >=.25s difference. Stop remaining budget ONLY when >=16/64 worse AND
one-sided exact sign-test p<=.01 AND engineering deterioration: median<.75baseline
OR survival loss>=8/64 OR first native failures<=.5s increase>=8/64. This is a
training-seed resource decision, not a heldout inference or task PASS. All-zero
survival is not a prerequisite against learning. Adaptive KL/nonfinite/true-native
terminal/no-timeout-bootstrap/per1ms guards remain enabled.

Stochastic training early/late equal32-update windows are diagnostics ONLY:
65536transitions each, counts/failure denominators, per-env exposure/censored
boundaries and distributions reported. Different learned policies are not causal
replicates; do not compare stochastic windows to frozen mean. Optional additional
frozen stochastic evaluation omitted to conserve budget. No seed/gain/reward grid.

Cumulative wall<=3600s INCLUDING startup, chunk gaps and evaluations. A subprocess
gets remaining wall through existing timeout launcher; no restart after timeout.
GPU<20GiB, new outputs<8GiB, sampled during execution; breach terminates only own
identified process group. Failure/result/log/checkpoint preserved. Stop if budget
cannot accommodate next phase; incomplete checkpoint cadence is not fabricated.
Separate pinned tests have their own bounded tmux/log/exit record.

No heldout17029/43029/91029, frozen61s/10m/RMSE.2/yaw.25/stop.1for1s changes,
no #30/#31/factory.5s training seed timeouts never satisfy all #29AC.
