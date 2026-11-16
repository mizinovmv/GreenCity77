# Prospective support-critic v1

Single intervention: asymmetric critic169 (old policy166 then3privileged features).
Actor166/action43/velocity-v1 remains exact parent705 SHA
4c3e3fea8359a1de9f5d0ce2493c74ab75f8d7944e0b5b1a965fa82e2f36520b.
Height is world rootZ minus verified flat worldZ0 plane, metres, h/(1+abs(h)).
L/R wheel positive worldZ force is native net_forces_w, latest1ms substep,
f/(total110bodymass*9.81+f); negativeFz/lateral force cannot count as support.
No threshold reward/done input, no history, no hardware availability claim.
Direct position subtraction/bijection1e-4m resolves native rows. Actor group policy;
critic separate native group critic concatenates state then support. Lab owns reset.

Migration is explicit velocity-v2 -> v4 only; exact parent SHA required in launcher.
Expand FIRST critic weight166->169 with ZERO3columns; copy all old weights/biases,
normalizer mean/var/std/count. Extra mean0,var/std1 with retained count (finite prior).
Native Adam chain actor then critic proven by names/shapes/order; expand first-critic
moments with ZERO3columns; all other moments/steps/adaptiveLR unchanged. No fresh critic,
no optimizer reset; this is a declared migration, not exact old-contract resume.
RNG preserved during construction/proofs then parentRNG restored before rollout.
Strict newcontract resume afterward. Initial actor weight/std/stat errors0, actor-only
inference error0, old/newV matched observations <=1e-5 numerical GEMM tolerance,
extra0/1/current invariance; fullstate/Adam/normalizer/RNG/first stochastic action proof
before first update, strict reload, native last-update fixed-rollout replay.

Native prerequisite1/2env30controls physical actor means + feature/source/frame/plane
provenance and selected reset neighbors including169critic rows. Then8env2updates
finite native RSL5.5.1 PPO/Adam/replay/initial preservation. These weights NEVER main.
If prerequisites pass: ONE256env128NEWupdates pilot, chunks64 then64 or32+32 if
resource admission requires. 32horizon =>1048576planned transitions. No alternate
reward/gamma/mocap/torque/history/controller/grid or unchanged extra hour.

All native work (tests/startup/proofs/smoke/eval/phasegaps) <=5400s;
finaleval reserve>=240s, adjusted upward to1.3*measured eval runtime. GPU<20GiB,
new artifacts<8GiB. Previous wave~6.5GiB/192updates =>raw projection128updates
4.334GiB + startup/smoke/evals/checkpoints512MiB +1.5safety =7.0GiB approx;
use actual byte-rate before each admission and reject if projection exceeds cap.
Prospectively allow LOSSLESS gzip AFTER each terminal phase, retain original raw
JSONL untouched (no deletion/rewrite), compressed file SHA + uncompressed bytes SHA
and replay equality. Compression without deletion does not reduce projected disk!
No sampled terminal reduction: full pre-reset frames EVERY terminal,1ms guards,
finite checks EVERY control; training regular frames same trace_stride32.

Mandatory disposable frozen64 seed20261116 baseline/mid64/final128 (or safe final).
Same layout/initial rawstatehash/500controls/320env-s/mean-policy/frozen own stats.
Baseline uses migrated parent (function identical); protocol newcontract v4 throughout,
compare physical/layout hashes additionally against old frozen192 without relabeling
its v2contract. All first outcomes, terminals, overlapping flags and censored tails
counted. Existing compare_frozen gate unchanged: engineering median<.75baseline OR
>=8survival loss OR>=8early-native increase, AND>=16pairs worse>=.25s and one-sided
sign p<=.01. Stop on that true regression. Report milder deterioration too; no claim
that gateFALSE means improvement. Extra unchanged training after target forbidden.
Heldout17029/43029/91029 untouched until stable. Full#29 needs61s10mforward/back/
turn/stop RMSE.2/.25/stop.1for1s,3seeds/video/independentQAReview. #30/#31/factory
and100env acceptance untouched. Actual speed>20rad/s and mimic failures remainFAIL.
