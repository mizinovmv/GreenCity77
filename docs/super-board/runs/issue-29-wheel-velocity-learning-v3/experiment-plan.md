# Prospective safe velocity continuation v3

Parent model_288.pt SHA25652ca22822dec487f69822955d95f3e0061676b716ea047c071df46f4d078a5a9,
289 lifetime saved updates. Prior239NEW completed/225saved remain distinct;14lost
updates never recovered/relabelled. No changes to algorithm/reward/entropy/normalizers,
geometry/servo/gains/limits/safety/reset semantics. New seeded physical episodes,
full native actor/critic/Adam/normalizer/RNG restore. No torque transfer/noise reset.

Combined ALL native phases/startups/gaps/serialization <=4200s from coordinator start.
First frozen mean characterize latest parent: seed20261116,64env,same layout/initial
physical hash,500controls/320env-s, frozen own statistics, exact algorithm-state check.
All first/additional/censored outcomes retained, same paired engineering/sign-test gate
as v2 plan. No inference from unsaved curves. Stop on actual matched regression.

Then two2env lifecycle smoke phases from the same parent, discarded from main lineage:
plan2 updates, expired cooperative deadline stops only AFTER1complete update+atomic
checkpoint; strict native resume1update, replay/RNG proof. Report2extra retained updates
and extra replay Adam calls separately. No large training until both pass.

Up to256NEW main updates in64 chunks,32 only if conservative remaining budget admits.
Frozen64/128/256 checkpoints if reached, plus final saved checkpoint when budget ends.
At least240s reserved for final evaluation/serialization. Admission uses1.5x measured
chunk seconds/update plus120s startup/close allowance and240s reserve; initial14s/update.
Native completed-update hook saves safely if another rollout/update could consume budget.
No signal-time half-Adam snapshots. Temp->fsync->rename saves; failures propagate.
Small native16update checkpoint cadence retained. Launcher timeout last resort only.
Training never receives the final240s reserve. Planned/completed/saved counts separate.

GPU<20GiB,new outputs<8GiB sampled; no dependency/tunnel/service/foreign-job changes.
Dedicated remote tmux/script/PID/nativePID/log/exit/source/runtime/config artifacts.
Keep every failure, native+fall overlaps and stochastic equal32update diagnostics;
stochastic windows never substitute for frozen means. Per1ms effort/power/servo/mimic/
speed guards unchanged. Actual overspeed is FAIL even if reference bounded.

5s stand is diagnostic only. No translation without separate budget/frozen stand proof.
Heldout17029/43029/91029,61s/10m/RMSE.2/yaw.25/stop.1for1s/video/QAReview still required.
#30/#31/factory100env untouched. No merge/Done/QA or whole-goal completion.
