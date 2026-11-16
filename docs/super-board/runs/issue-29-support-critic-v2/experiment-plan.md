# Support-critic v2: prospective stand consolidation

Parent833 checkpoint external support-critic-v1/run-v2/train-128/checkpoint.pt,
SHA256 5fed1a5da266c72385b901f19b435257e93039f7c8ce761f50cbb8c0183bb852.
Source parent95f2cec0dd24fc316ff01f77574eeb4fdf6aa53a; strict stand contractv4,
actor166/critic169/action43; full actor/critic/std/normalizers/Adam/adaptiveLR/RNG.
New seeded physical episodes, no contact-cache continuation. Old torque head never loaded.

Read all8 first native failures and compare all56 survivors BEFORE evaluations.
Retain raw substep/q/dq/limits/mimic/initial commands/actions/support/servo clipping.
These startup failures count; no exclusions. All304 recorded prior PIDs absent,
191 prior weight artifacts inventoried; all existing exits read before claim.

ONE budget5400s starts at remote budget-start.json BEFORE tests/evaluations/startup;
GPU<20480MiB, all new artifacts<8GiB. Reserve>=240s and >=1.3*measured final eval
plus90s startup. Max128NEWupdates256env, chunks64; no new allowance on retry.
Admission conservatively projects remaining time and bytes; atomic completed-update
checkpoint/exit lifecycle unchanged. No physical/servo/cap/reward/gamma/lambda/
PPO32horizon/history/feature changes. Every terminal full pre-reset frame; all1ms
finite/speed/mimic/servo checks, true done/no failure timeout bootstrap stay active.
Raw output retained. Optional lossless gzip only after terminal phase, raw byte SHA
and compressed SHA and full replay equality required; do not delete originals.

First fresh standard frozen64: seed20261116,500controls/320env-s, mean inference,
checkpoint statistics and entire algorithm frozen. Same protocol/layout/rawinitial
hash as old final64. All first/additional terminals/flags/tails counted. Paired
mean-vs-mean comparison only, unchanged compare_frozen resource regression gate.

ONE long stand diagnostic:8env20s/2000controls seed20261116, same parent833 frozen.
Separate8env5s prefix control. Only episode TIMEOUT horizon extends in long run;
fall/native limits remain exact, all outcomes counted. No initial/rollout root
writes beyond real episode reset. Compare initial state, first500 mean actions and
raw pre-reset physical frames; control timeout at5s is the sole permitted prefix
termination difference. Native video if feasible named DIAGNOSTIC; no full29PASS.
Report first survival through5/10/20s, all extra terminals and right censoring.

Prospective curriculum ADMISSION (engineering permission, not final robustness):
fresh833 OR consolidated frozen64 >=56/64survive5s, zero first falls (remaining
native failures explicitly reported), AND >=6/8 longstand first episodes survive
10s without native failure or real height loss. No impossible100% startup gate.
If FAIL: strict stand consolidation within bounded remaining budget, final frozen64.
If PASS: replace one further stand chunk with ONE slow-translate chunk<=64updates,
256env, vx[-.1,.1],yaw0, via existing high-level command manager only. Before launch
explicit allowlisted standv4->slow-translate contract, parentSHA/range provenance,
full native RSL model/Adam/stats/RNG continuation and negative/roundtrip tests.
No global allow-stages override or claim same command distribution. Long diagnostic
never changes training5s horizon; any later motion diagnostic horizon explicit.

Final optional small mean forward/back/stop diagnostic only if curriculum admitted:
actual root velocity/rolling/slip/load/caps/stop counts, no rootvelocity writes or
handcoded joint trajectory. No heldout17029/43029/91029 until final motion eligible.
Final61s10m/speedRMSE.2/yaw.25/stop<.1for1s/3seeds/video/QAReview unchanged and open.
#30/#31/factory100 not launched. Caps20rad/s wheels and6rad/s ordinary joints remain
FAIL when exceeded; old overspeeds/failures never relabeled. Nochildren/agentCLI.

Test seams authorized by task: diagnostic option/horizon isolation, prefix provenance,
all-outcome admission, explicit curriculum contract/load and native continuation.
Source tests do not establish physics acceptance. Existing reset/isolation audits retained.
