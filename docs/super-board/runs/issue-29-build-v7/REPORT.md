# #29 Builder continuation v7 — WIP-PARTIAL

Один recovery-objective pilot остановлен на заранее объявленном64-update midpoint:
frozen all64=57falls+7native failures,0survive5s,median1.700s<2.313s guard.
Новая controller-specific гипотеза: ранний credit для бокового восстановления.
Ни один результат ниже не является надёжной стойкой, движением или sim-to-real PASS.
Продолжение PR33 head47a8b556d259cab8afb78659113133acffc7500f. T3-prepared
checkout был b4b2e70; clean branch t3/green-wheels-balance-training fast-forwarded
к required unpublished source47a8b556. Старые worktrees read-only, новых
веток/worktrees/children/agentCLI нет; публикация только в существующий PR33.

Actual Codex Build readiness PASS, resolved implement/tdd/codebase-design/
verification/code-review/ml-rig-ssh прочитаны; simplest-first fallback использован.
AGENTS/issue29/all comments/PR author notes и69review threads прочитаны;
human replies/independent approval нет. Root board config auto/cap0 unchanged.
#28 Done; #29 Ready/unclaimed до claim→Building. #30/#31/factory untouched.
Перед запуском прочитаны все32old exit.status, recorded timeout/native PIDs absent,
wheel tmux отсутствовали,GPU0=282MiB,disk113GiB. SSH-G localhost2222/noProxyJump,
BatchMode,task-specific ControlPath. Tunnel/unrelated workloads unchanged.

## Разбор всех64first trajectories v22

Existing full physics/failure-substeps/model/mappings прочитаны. В них нет native
COM и actual targets; это реальный диагностический gap, не missing-observation bug:
policy уже получает root linear/angular velocity и projected gravity.
Один zero-update replay mechanics64-v27 заполнил gap. Все500control samples
q/dq/root/gravity/actions/contact forces/axle exact vs v22after-pilot(error0).
Все64first outcomes прежние:56falls+7native failures+1genuine5s survival.
Оригинальные326/entropy.005baseline454/entropy0new454 сохранены отдельно.
Native timeout=500, old v17actual2 vs phantom4 не переписывается.

|age s|surviving prefixes|median gravity_y|median roll-rate_x rad/s|median vy m/s|median COM_y relative axle m|roll dominates|
|---|---:|---:|---:|---:|---:|---:|
|0.25|57|-0.01742|0.17169|-0.00873|-0.01035|0.00%|
|0.5|57|-0.01227|-0.17457|-0.03738|-0.01626|0.00%|
|1.0|57|0.04902|0.03363|0.11083|0.00848|0.00%|
|1.5|57|0.06890|-0.17398|0.09493|0.04662|59.65%|
|2.0|57|0.14347|-0.19880|0.35738|0.12230|80.70%|
|2.5|46|0.26873|-0.59261|0.80937|0.30731|95.65%|
|terminal/all64|64|0.45255|-1.11629|1.49442|0.61085|85.94%|

Early failures remain in all64terminal rows; later-age rows explicitly count only
prefixes that reach that age. Positive gravity_y goes with negative body roll-rate
later; neither sign alone is a diagnosed control bug. At2s COM_y q90=.22090m,
wheel separation median=.29699m; at2.5s COM_y median=.30731m vs separation.28234m.
COM projection is a diagnostic, not a dynamic support-feasibility certificate.
Loaded median falls from~840N at1s to~433N at terminal.

All four roll channels terminal clipped0%, actual targets generally within±.06rad;
roll URDF ranges hipL[−.785,1.047],hipR[−1.047,.785],ankles±.436rad.
Action residual remains±.15rad; no measured all-roll saturation. Terminal target−q
and torque are retained in external analysis: right hip-roll median target−q+.03322,
47.95Nm vs unchanged120Nm cap; right ankle-roll+.02090,24.92Nm vs60Nm.
Torso yaw terminal clipping84.375% is separate; there is no waist-roll joint.
No action/obs/URDF mapping defect or global controllability proof follows.

Startup native failures at19–25ms: env15leftankle pitch−6.016/roll−6.003;
env59rightankle pitch−7.667/rightwheel−22.532; env29rightankle pitch+6.00186;
env37leftankle roll−6.01461;env61leftankle pitch−6.00923/roll−6.02484;
env9leftankle pitch−6.00116;env54leftankle pitch−6.09772/roll−6.09439rad/s.
Caps remain6/20rad/s with.001tolerance; all events count native failure at normal
10ms done boundary, no bootstrap or omitted attempt. At10ms median wheel load0:
startup/contact dynamics differ from sustained lateral falling. Target/torque/contact
rows for all7early episodes retained; exact solver impulse cause remains unproved.

External issue29/v7-mechanics-analysis.json SHA256
eaa9d1a79933c56cf1cef4aa0c0398013ca8dd7a9738e746a8ba7c52acf01d3d.

## Local native controller-authority bench

Declared issuecomment6906714146/PRcomment6906714338 before launch. authority2-v26:
2env,zero+each actual hip/ankle-roll±.5action=±.075rad request,9arms×20controls,
240s cap. All initial root/q/dq exactly equal per arm, existing reset only.
Native action targets confirm both signs, model/gains/caps unchanged. No optimizer.
Four hip env-arm probes genuine native terminal events (Lnegative env0,Lpositive env1,
Rnegative both); all other probes no terminal. All failures/autoresets retained;
post-reset endpoints MUST NOT be used for causal recovery comparisons.

At first10ms hip torque telemetry≈±57.13Nm, target±.075rad,q≈±.00199rad;
ankle target±.075rad,q≈±.01168rad. At200ms healthy Rhip+ arm COM_y−.01804/−.01206m
vs zero−.00316/−.00021m, with corresponding contact redistribution.
Ankle±arms have no failures and measurable angular/COM/load differences. This
measures local action effect on a small known physical state, not a learned policy,
large-state recovery authority, stand success or true constraint-impulse readback.
No causal endpoint claim is made for failed hip arms; applied_torque is implicit
actuator telemetry. One small recovery-objective change is better supported than
unmeasured action/gain expansion; interface validity remains local evidence only.

Native mean angular acceleration over first10ms from zero angular reset:
Lhip−/+≈+15.190/−15.197rad/s²,Rhip−/+≈+15.187/−15.179;
Lankle−/+≈+.289/−.324,Rankle−/+≈+.325/−.290. Both2env responses agree
before first contact. These are averaged local base reactions, not constraint
impulses or supported recovery guarantees. At100ms the finite-difference roll
acceleration/contact loads are compared only for env-arms with no prior terminal;
failed arms are censored, not silently reused after reset. External
issue29/green29-v7-authority-analysis.json retains all arms and validity masks.

## One coherent objective and explicit transfer

[Predeclared plan](experiment-plan.md); published issuecomment6906813195 and
PRcomment6906813353 before learning. Existing upright0..2/s is multiplied by
exp of dimensionless roll-tilt/side-speed/roll-rate/leg-posture costs. Other reward
terms/fall/native gates unchanged. Costs use.15(projected gravity),.25m/s,.75rad/s,
.3rad units; posture coefficient.1. Native dt integrates once at.01s, so bonus
stays0...02/control. No new negative living return makes early death cheaper by
avoiding future shaping penalties. Other reward exploits still require runtime
inspection; source tests cannot prove learned behavior. All four costs exported.

Contractv3 changes reward only;166obs/43actions and model/reset/action/gains/caps/
termination/61s final evaluation remain unchanged. Entropy stays0. Installed
RSL5.5.1 selective PPO.load(actor=True) transfers full matching actor/std/inputnorm.
Critic value parameters freshly seeded; only critic inputnorm retained. Fresh
shared Adam discards old-objective moments/steps, inherits parent adaptive LR.
Parent RNG restored before learning/new episodes, new-objective iteration0 with
parent iteration/SHA explicit. NOT exact old-objective resume. Subsequent v3
continuation restores all new-objective state normally. No walking weights loaded.

Docs read before integration: installed exact PPO/runner and pinned Lab actions,
[official RSL5.5.1](https://github.com/leggedrobotics/rsl_rl/blob/v5.5.1/rsl_rl/algorithms/ppo.py)
settles selective model/optimizer/iteration loading;
[pinned Lab reward manager](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/managers/reward_manager.py)
settles rate×dt integration. Pinned author-environment skill read; retained native
manager RL extension because graph YAML cannot express optimizer/custom observations.
No dependencies upgraded.

## Every frozen v22/v27 first outcome

|env|seconds|type|gravity_y|body roll-rate|body vy|COM_y relative axle|
|---|---:|---|---:|---:|---:|---:|
|0|3.01|F|0.4556|-1.2285|1.4943|0.6105|
|1|3.68|F|0.4461|-1.0825|1.4323|0.6241|
|2|2.46|F|0.4537|-1.1425|1.5025|0.6158|
|3|3.72|F|0.4507|-1.1044|1.4629|0.6148|
|4|3.04|F|0.0931|0.2355|0.3521|-0.6953|
|5|2.46|F|0.4568|-1.1307|1.5186|0.6178|
|6|3.51|F|0.4553|-1.1210|1.4842|0.6097|
|7|2.51|F|0.4526|-1.1343|1.4875|0.6156|
|8|2.72|F|0.4557|-1.0936|1.5068|0.6023|
|9|0.03|N|0.0027|0.2362|0.0405|-0.0023|
|10|3.01|F|0.0987|0.1774|0.3907|-0.6894|
|11|2.59|F|0.4525|-1.1262|1.4913|0.6100|
|12|2.49|F|0.4554|-1.1383|1.5095|0.6216|
|13|2.96|F|0.4605|-1.1321|1.5383|0.6143|
|14|3.53|F|0.4578|-1.1357|1.4902|0.6224|
|15|0.02|N|0.0038|-0.0828|-0.0352|-0.0032|
|16|2.68|F|0.4576|-1.1225|1.5342|0.6182|
|17|2.73|F|0.4602|-1.0913|1.5375|0.6069|
|18|2.73|F|0.4548|-1.0755|1.5113|0.6034|
|19|2.46|F|0.4498|-1.1301|1.4888|0.6051|
|20|2.44|F|0.4526|-1.1351|1.5013|0.6085|
|21|2.47|F|0.4558|-1.1422|1.5123|0.6160|
|22|3.35|F|0.4533|-1.1176|1.4850|0.6166|
|23|2.54|F|0.4580|-1.1960|1.5099|0.6160|
|24|2.52|F|0.4510|-1.1046|1.4967|0.6127|
|25|3.93|F|0.4360|-1.0778|1.3641|0.6280|
|26|2.50|F|0.4553|-1.1462|1.5081|0.6084|
|27|3.25|F|0.4565|-1.1206|1.5055|0.6166|
|28|2.46|F|0.4544|-1.1421|1.5060|0.6168|
|29|0.03|N|0.0004|-0.1339|-0.0449|-0.0118|
|30|2.51|F|0.4545|-1.1627|1.5049|0.6116|
|31|2.53|F|0.4513|-1.1149|1.4865|0.6098|
|32|3.92|F|0.4293|-1.0556|1.3383|0.6187|
|33|2.76|F|-0.4798|1.3330|-1.7303|-0.5980|
|34|3.09|F|0.4601|-1.1631|1.5319|0.6112|
|35|3.70|F|0.4525|-1.0939|1.4774|0.6118|
|36|2.50|F|0.4525|-1.1445|1.4963|0.6141|
|37|0.03|N|-0.0015|0.1172|0.0132|-0.0074|
|38|2.55|F|0.4574|-1.1265|1.5245|0.6128|
|39|2.74|F|0.4512|-1.2072|1.4862|0.6141|
|40|2.48|F|0.4548|-1.1312|1.5107|0.6119|
|41|2.65|F|-0.5091|1.3876|-1.8299|-0.6171|
|42|2.56|F|0.4509|-1.0871|1.4976|0.6083|
|43|2.58|F|0.4546|-1.1584|1.4951|0.6206|
|44|2.78|F|0.4582|-1.0700|1.5404|0.6068|
|45|2.44|F|0.4500|-1.1176|1.4943|0.6089|
|46|2.87|F|0.4486|-1.1574|1.4676|0.6236|
|47|2.53|F|0.4482|-1.0957|1.4744|0.6019|
|48|2.64|F|-0.4553|1.2851|-1.6639|-0.6150|
|49|5.00|S|0.0040|0.0693|-0.0560|0.0282|
|50|2.77|F|0.4526|-1.1387|1.4998|0.6162|
|51|2.39|F|0.4575|-1.1719|1.5181|0.6084|
|52|2.51|F|0.4527|-1.1092|1.5015|0.6139|
|53|2.50|F|0.4575|-1.1272|1.5193|0.6197|
|54|0.03|N|-0.0015|-0.2425|-0.0672|-0.0140|
|55|2.50|F|0.4525|-1.1100|1.4994|0.6128|
|56|3.11|F|0.4571|-1.1603|1.5071|0.6215|
|57|3.67|F|0.4563|-1.0887|1.5028|0.6073|
|58|2.53|F|0.4493|-1.0901|1.4945|0.6080|
|59|0.02|N|-0.0046|-0.6906|-0.1848|-0.0131|
|60|2.47|F|0.4557|-1.1434|1.5128|0.6182|
|61|0.03|N|-0.0007|0.0681|-0.0071|-0.0083|
|62|3.77|F|-0.5269|1.4204|-1.8798|-0.6016|
|63|3.64|F|0.4523|-1.0808|1.4859|0.6056|

## Learning and final validation

Initial balance64-v30 retained exit1 after500baselinecontrols,0updates:
map_location=cuda in actor-transfer moved saved CPU RNG bytes to GPU;
torch.set_rng_state rejected them at train.py:209/resume.py:71. This is an
author-introduced transfer defect, not a physics failure. Recorded native/timeout/
launcher PIDs absent before restart.198s charged against original3600s learning
launch budget. No learned progress discarded; parent actor/std/norm exact,error0;
critic differs.337119,critic inputnorm exact,Adam empty,parent LR1e-5 retained.

Actual CUDA torch.save/load(map_location=cuda) reproduces same TypeError RED.
restore_rng now puts CPU/CUDA generator byte states back on CPU; exact next
Python/NumPy/TorchCPU/CUDA draws pass. No policy/PPO/reward/model change.
136tests/8skips pinned and136tests/28skips local PASS. Prior135tests and failed
RED harness import are not claimed as physical gates. New native1-v31/2-v32
follow before same64env64update attempt balance64-v33,wall1800s. Recovery plan
published issuecomment6906933869/PRcomment6906934040. No silent duplicate.

Docs: https://docs.pytorch.org/docs/2.11/generated/torch.set_rng_state.html and
installed torch/random.py establish CPU ByteTensor contract. Final pilot
results and quantitative stop follow below; no full task completion claim.


Baseline v33 exactly reproduces v22:500controls q/dq/root/gravity/actions/contact/
axle and all64first outcomes error0. Entire reward difference is explained by the
single declared upright multiplier (maxerror9.173418700375059e−8). Real first-rollout
actor/std/inputnorm exact parent(error0),Adam empty; old critic not restored.
This is changed-objective actor transfer, not matching old GAE/value targets.
Source33/33 and unchanged model/reset native1-v31/2-v32 PASS. Runtime pins remain
Arena12dd2bd73077ac3dd842202c74b152596a806014,Lab e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4,
rootVERSION3.0.0/package28.0.0/Sim6.2.0.0/Torch2.11.0+cu130/RSL5.5.1.

Trace exposure is explicit: standard physics training samples stride32, all nontraining
controls; transitions retain all true-done controls and stride32other training controls.
Finite observation/reward checks and native speed/mimic guards still run every control/
1ms substep. New mechanics fields (COM/velocities/targets/fourcosts/score) are recorded
on every control with `--mechanics`, including pre-reset terminals. They do not silently
turn sampled native q/dq/contact trace into full-rate training-state evidence.

Primary COM_y and wheel-centre separation above are WORLD horizontal components.
Body-frame COM from the pinned Lab3 XYZW root quaternion is computed separately:
at2s median−.02219m vs body-frame wheel separation.30815m. This differs from the
world-plane COM offset.12230m because the whole body is tilted. Do not treat these
coordinate frames as interchangeable or infer a mandatory hip command sign from
world COM_y alone. Wheel centres measure support separation; actual foot-link
separation is not logged independently. Native geometry and body readbacks retain
the accepted rigid foot/adapter/wheel construction. The exploratory WXYZ offline
conversion was rejected before use; corrected XYZW analysis is external
issue29/v7-mechanics-body-xyzw-analysis.json. Main native world COM and all64physics
identity results were unaffected.


All7startup cases have zero wheel load on first10ms sample. First roll targets
are finite/unclipped: Lhip≈+.05517...05578rad,Lankle≈+.09682...09738,
Rhip≈+.00210...00246,Rankle≈+.06590...06661. Env59 at20ms has right-wheel
force(+7024.7,+2834.1,+11659.4)N and right-ankle-roll torque telemetry60Nm;
env15at20ms last control force0 does not rule out an earlier1ms contact impulse.
Other final left-wheel vertical loads742.9(env9),656.4(env29),721.4(env37),
979.7(env54),201.9(env61)N; env61right348.5N. Left ankle-roll telemetry reaches
60Nm in env15/env54. These records distinguish actual target/force/torque from
clipped-action speculation; exact constraint impulse ordering remains unproved.
No causal hip/ankle target sign is inferred from terminal values alone.


## Итог64updates и обязательный STOP

balance64-v33 exit0,04:06:15–04:23:10Z,1015s=16m55s.64new-objective updates,
131072transitions,1300actual Adam calls=1280accepted learning+20extra final replay.
Replay state error0; serialized Adam step1280. Old parent step9080 was intentionally
NOT loaded for changed reward. New-objective checkpoint iteration63=64updates,
actor lineage454+64=518; this is not an old-critic518-update exact resume.
Checkpoint SHA25690c1a0f49d1cd2c7608ee2056105abd946c57e335107080b2081b070206693a8.

Planned128updates were conditional on midpoint. Actual frozen median1.700s is
below the published2.313s guard; native first failures7≤14 does not waive median
regression. Last16training median improves1.460→1.615 (+10.62%), but native failures
increase131→180, so alternative progress gate is also false. No second64chunk,
additional hyperparameters or new intervention. Failedv30uses198s; total learning
launch wall198+1015=1213s=20m13s, within3600s cap. Stopping before128updates is the
predeclared regression guard, not exhaustion of arbitrary compute or a requirement
that an untrained policy never fail. All retained states remain available.

|window|completed episodes|median s|q90 s|native failures /32768transitions|falls|timeouts|
|---|---:|---:|---:|---:|---:|---:|
|first16|179|1.460|2.802|131|48|0|
|last16|248|1.615|2.525|180|68|0|

All793training episodes=256falls+536native failures+1actual5s timeout,median1.690s,
q903.018s. One genuine training survival does not establish reliable mean-policy
stand. Frozen first64:57falls+7native failures,0survivors,median1.700,q901.807,
max1.930s vs parentmedian2.570/q903.677/max5.000. No heldout/motion acceptance.

|full phase, including autoresets|controls|episodes|falls|native failures|actual timeouts|
|---|---:|---:|---:|---:|---:|
|baseline|500|86|71|14|1|
|train|2048|793|256|536|1|
|after-pilot|193|76|64|12|0|

All955audit episodes match retained actual done transitions/reset age0. All failures
have timeout=false; both timeouts are real5s native events. All562native failures
(14baseline+536train+12post) are true-done without bootstrap. The live last-update
counter550 is BEFORE post; an initial stop progress comment mistakenly called it
all phases. Both owned comments append an explicit562correction, preserving the
old line and raw counters. No physical outcome changed. After-pilot first64 differs
from full76 because autoreset episodes are also retained; exposure500vs193controls
must not be used as a paired full-phase failure-rate comparison.

## Механизм регрессии и пределы вывода

New frozen first native failures: env0/.03,7/.02,29/.03,31/.02,34/.03,47/.02,
60/.02s; same count7 as parent but different episodes. At1s all57remaining prefixes
have median body vy−.33772m/s vs parent+.11083, world COM_y−.11361m vs+.00848,
gravity_y−.05817 vs+.04902,roll-rate+.25054 vs+.03363rad/s. Measured recovery
score median.12134 vs.70783 on the SAME new objective. Thus the intended lateral
errors are already worse, in the opposite direction; there is no evidence of a
successful lateral recovery merely exchanged for pitch failure.

At1.5s median vy−1.13635,gravity_y−.27311,gravity_x+.21424; roll still dominates
all57prefixes. At terminal pitch dominates63/64rows; medians gx+.49778,gy−.34825,
wx+1.21546,wy+1.96268rad/s,world COM_y−.52175m. Parent terminal is predominantly
roll (55/64rows),gy+.45255,wx−1.11629. Terminal first64action clip17.30% vs11.26%;
at1s23.42% vs2.33%. Saturated upper-body/finger channels also contribute: do not
interpret this as exclusive roll-channel saturation or true solver impulse telemetry.

The complete changed-objective + fresh value/Adam learning route regressed. This
experiment does not isolate the reward formula from the required new value fitting,
diagnose a sole simulator cause, or prove model/control impossibility. No action/
controller gain change was made. Full raw mechanics and all64cost/target/torque/
contact histories remain external for a genuinely new future hypothesis. Repeating
this unchanged learning arm or silently promoting an intermediate checkpoint is not
supported. Intermediate checkpoints are retained, not selected on heldout data.

Native KL range[0.0, 0.03782942146062851]; adaptive LR range[1e-05, 3.375000000000001e-05], initial inherited1e-5.
Actor gradient norms{'min': 0.9999995827674866, 'max': 1.0},critic{'min': 0.2643335163593292, 'max': 0.9999998807907104}.
Entropy13.028096→12.864019;
actual sampled action clip range[0.02476607821881771, 0.1532067507505417]. All saved tensors finite.

Read-only identical first-v33 observation bank comparison (not extra policy rollouts):

|state|saved iteration|learned std mean|expected raw clip|mean action RMS shift from parent|saved Adam step|
|---|---:|---:|---:|---:|---:|
|parent454|453|0.328305|2.4874%|0.000000|[9080]|
|new33updates|32|0.327761|2.7922%|0.051059|[660]|
|new49updates|48|0.327348|2.8782%|0.062664|[980]|
|new64updates|63|0.327074|2.8328%|0.071348|[1280]|

The bank counterfactual clip2.49%→2.83% is not the on-policy training clip rise:
state visitation changed too. Normalizers are loaded from each checkpoint, not
silently swapped; initial full actor/std/inputnorm transfer was exact.26TensorBoard
scalar tags exported to curves.json/png outside Git; plot visually inspected.
Native mean-duration curve peaks around update29 then decreases. It contains
reset-sensitive partial prefixes; all outcome claims use actual physics/transition
records above, not this reward/command success metric.

## Каждый новый frozen first outcome

F=fall,N=native failure,S=genuine5s survival. All64 included, no selected successes.

|env|parent454 s/type|new64 s/type|new gx|new gy|new body vy|new world COM_y|
|---|---|---|---:|---:|---:|---:|
|0|3.01/F|0.03/N|-0.0034|-0.0007|-0.0469|-0.0148|
|1|3.68/F|1.71/F|0.4411|-0.4042|-1.5835|-0.5346|
|2|2.46/F|1.76/F|0.5165|-0.3472|-1.3813|-0.5309|
|3|3.72/F|1.68/F|0.5128|-0.3465|-1.4133|-0.5171|
|4|3.04/F|1.67/F|0.4444|-0.3937|-1.5418|-0.5289|
|5|2.46/F|1.75/F|0.5330|-0.3362|-1.3537|-0.5222|
|6|3.51/F|1.68/F|0.4500|-0.3982|-1.5586|-0.5351|
|7|2.51/F|0.02/N|-0.0094|0.0027|-0.0510|-0.0059|
|8|2.72/F|1.68/F|0.5441|-0.3290|-1.3560|-0.5133|
|9|0.03/N|1.76/F|0.5335|-0.3387|-1.3607|-0.5261|
|10|3.01/F|1.67/F|0.4808|-0.3831|-1.5298|-0.5338|
|11|2.59/F|1.71/F|0.5228|-0.3493|-1.4109|-0.5282|
|12|2.49/F|1.64/F|0.4269|-0.4042|-1.5851|-0.5324|
|13|2.96/F|1.72/F|0.5502|-0.3140|-1.2999|-0.4922|
|14|3.53/F|1.68/F|0.4697|-0.3847|-1.5096|-0.5195|
|15|0.02/N|1.74/F|0.5008|-0.3651|-1.4439|-0.5338|
|16|2.68/F|1.86/F|0.5086|-0.3452|-1.3491|-0.5338|
|17|2.73/F|1.76/F|0.5345|-0.3302|-1.3287|-0.5237|
|18|2.73/F|1.67/F|0.5148|-0.3434|-1.3869|-0.5145|
|19|2.46/F|1.79/F|0.5697|-0.2858|-1.2030|-0.5100|
|20|2.44/F|1.70/F|0.4890|-0.3678|-1.4473|-0.5411|
|21|2.47/F|1.76/F|0.4637|-0.3868|-1.5065|-0.5382|
|22|3.35/F|1.69/F|0.5217|-0.3354|-1.3563|-0.4981|
|23|2.54/F|1.82/F|0.4874|-0.3607|-1.4011|-0.5295|
|24|2.52/F|1.70/F|0.5733|-0.2962|-1.2697|-0.4996|
|25|3.93/F|1.69/F|0.5098|-0.3516|-1.4082|-0.5044|
|26|2.50/F|1.70/F|0.5513|-0.3029|-1.2717|-0.4887|
|27|3.25/F|1.70/F|0.5680|-0.3006|-1.2881|-0.4939|
|28|2.46/F|1.78/F|0.4223|-0.4103|-1.5845|-0.5405|
|29|0.03/N|0.03/N|-0.0122|-0.0000|-0.0327|-0.0116|
|30|2.51/F|1.81/F|0.5713|-0.2978|-1.2421|-0.5270|
|31|2.53/F|0.02/N|-0.0051|0.0022|-0.0304|-0.0063|
|32|3.92/F|1.69/F|0.5107|-0.3502|-1.4030|-0.5086|
|33|2.76/F|1.66/F|0.4529|-0.4017|-1.5820|-0.5377|
|34|3.09/F|0.03/N|-0.0099|-0.0005|-0.0124|-0.0093|
|35|3.70/F|1.67/F|0.4867|-0.3768|-1.4981|-0.5267|
|36|2.50/F|1.80/F|0.4457|-0.4003|-1.5450|-0.5493|
|37|0.03/N|1.65/F|0.4415|-0.3971|-1.5628|-0.5256|
|38|2.55/F|1.83/F|0.4645|-0.3882|-1.4964|-0.5421|
|39|2.74/F|1.88/F|0.5192|-0.3349|-1.3188|-0.5372|
|40|2.48/F|1.78/F|0.5836|-0.2695|-1.1716|-0.5013|
|41|2.65/F|1.65/F|0.4455|-0.3954|-1.5620|-0.5302|
|42|2.56/F|1.72/F|0.5087|-0.3518|-1.4059|-0.5152|
|43|2.58/F|1.73/F|0.4567|-0.3886|-1.5198|-0.5322|
|44|2.78/F|1.70/F|0.4924|-0.3722|-1.4759|-0.5225|
|45|2.44/F|1.73/F|0.5605|-0.2934|-1.2376|-0.5017|
|46|2.87/F|1.88/F|0.5722|-0.2785|-1.1690|-0.5251|
|47|2.53/F|0.02/N|-0.0010|0.0018|-0.0282|-0.0067|
|48|2.64/F|1.68/F|0.4555|-0.3932|-1.5435|-0.5193|
|49|5.00/S|1.64/F|0.5016|-0.3561|-1.4385|-0.5117|
|50|2.77/F|1.93/F|0.5972|-0.2640|-1.1454|-0.5458|
|51|2.39/F|1.70/F|0.5533|-0.3159|-1.3113|-0.5004|
|52|2.51/F|1.75/F|0.4916|-0.3727|-1.4673|-0.5377|
|53|2.50/F|1.75/F|0.4546|-0.3896|-1.5160|-0.5328|
|54|0.03/N|1.68/F|0.4717|-0.3783|-1.4906|-0.5132|
|55|2.50/F|1.73/F|0.4940|-0.3595|-1.4250|-0.5224|
|56|3.11/F|1.69/F|0.4438|-0.3996|-1.5632|-0.5459|
|57|3.67/F|1.66/F|0.5141|-0.3568|-1.4389|-0.5213|
|58|2.53/F|1.70/F|0.5534|-0.3026|-1.2683|-0.4903|
|59|0.02/N|1.71/F|0.5791|-0.2840|-1.2318|-0.4909|
|60|2.47/F|0.02/N|-0.0072|0.0062|-0.0938|-0.0009|
|61|0.03/N|1.66/F|0.5232|-0.3447|-1.4041|-0.5129|
|62|3.77/F|1.64/F|0.4947|-0.3602|-1.4459|-0.5166|
|63|3.64/F|1.67/F|0.5138|-0.3444|-1.3973|-0.5183|

## External artifacts, commands and terminal reconciliation

Run root `/home/mmv/isaac_lab_arena/issue29/runs/balance64-v33/`.
All assets, weights, model/Adam/RNG, raw physics/curve PNG remain outside Git.

|artifact|SHA256|
|---|---|
|checkpoint.pt|90c1a0f49d1cd2c7608ee2056105abd946c57e335107080b2081b070206693a8|
|source.sha256|e9524f1357ff5f8f4d5c1ef727013790cdc8eb762457e0708bc6dfe25b2bb0a5|
|updates.jsonl|318f5b92e294292d790d520258085dc3c86ecde003c5f18535bede7dd24e6177|
|transitions.jsonl|cb094ad11fc0ba93f35b436947dd9446baf34c8f862708242a2a795754f5eee7|
|physics.jsonl|508f5e9e75d3a27d42f5280c47c2ac84eaac0c7ea8ae2b0ce0ea92f59ab44c38|
|config.json|9b4b3746d5a4a65b200d838282adaff2932c11a509cdbc5b70d44bf822081af3|
|result.json|1eff10fae3bc6569a5666780d010cb4308c9fe654fb9d21af254c5afca96d24e|
|first-rollout.pt|1b0062a570dd8730a5c28a97a229ecd6f0b53d449a931bfe056248e598f335cf|
|transfer-state.pt|b58dd586532d3359b4769bc89af4c2e795610e785bfcc32aa499befca9243f7a|
|resume-protocol.json|f3fbd8b29742c418563155a9aea65e3f53564bfc7c5c2674065c23e7196753e4|
|mechanics.jsonl|746cde06b452da7a1868d2ba8bbf8c9d011a1c2ea3590cae2f06d5aae4820bae|
|resume-update-replay.json|24b6722b13d4b93cfdbe7dcc0544e4fdfbb1d372890c9ad91de6c0f32c5a376c|
|SOURCE_REVISIONS|ed0bff14135142c79d4aa710818b0f9cd3e96e99de67bfddec4f85014694b97e|
|curves.json|c9e28559784ac6ad01eaf01552e1a9f75b317f90e96a9fe804783fdbe47f537f|
|curves.png|4c8654ac17a1d229311b7b41ba1daf83e25ef4112752ae0a3e5f2ae5a8f147a7|

All periodic checkpoints retained with their original full provenance:

|path|new-objective updates|SHA256|
|---|---:|---|
|checkpoints/model_0.pt|1|5adee73d6705c2250715ee17b2741ee969e7cd746f13026c4afc1be12d8d015e|
|checkpoints/model_16.pt|17|4b039b8e87598ad963dceca962ae18232496f0338bea1db249126d92c10c3a2e|
|checkpoints/model_32.pt|33|95451725f97802ae2c3a8b96212b9380322c0b75d3814b37e6d6b2455b8e3855|
|checkpoints/model_48.pt|49|4c03366cc8de078fc5c2fdc1d75f53732b1a3334db9d45a0002a8c2377920be3|
|checkpoints/model_63.pt|64|dffc67ca80586eaec5eeeba62a19cbba4d14ebf11a93ae03b85a62f2e3b96634|

External analyses, relative to issue29/:

|artifact|SHA256|
|---|---|
|v7-post-mechanics.json|f0f2dc3d37c1f2c73b2fac6f778e8c2c202d20846bd917bbac62c02304dd054e|
|v7-preflight-final.json|3cbaf9bc7d39070256b8563dd49e98c85ffa5f61388493709242226f2bd4dca5|
|v7-transfer-check-v33.json|a95e878fcc12102d8c06175f83fcfc10a656f2db787f069d685379963672623e|
|v7-baseline-and-reward-check.json|2f8901c705f9a3a912ea69bd9045f5cc8e8f244be836279aa6ee45d4d15d6451|
|green29-v7-midpoint-decision.json|8a301c9738a0f44d6b74ade5d962326a62c67f2fb9d732f55939b52b11022362|
|v7-actor-analysis.json|f83967f939af3765cea90741ba8cd487015e0ca7dfeb88c6a418fa28c2880950|
|v7-mechanics-analysis.json|eaa9d1a79933c56cf1cef4aa0c0398013ca8dd7a9738e746a8ba7c52acf01d3d|
|v7-mechanics-body-xyzw-analysis.json|0f2ec3184d367e12a4f7bff9c6a134248de3802829297e28007e1bf20d6197a8|
|green29-v7-authority-analysis.json|a9072ad350c4a8dde661d24225cb96c2c7409d7561bbd23ee2a5afcae92dbfad|

Exact successful learning command, cwd issue29/v7-source, pinned Arena venv:

```bash
GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue29/runs/balance64-v33 \
 GREEN_WHEEL_WALL_SECONDS=1800 bash scripts/run_green_wheel_rl.sh \
 --mode train --num_envs 64 --iterations 64 --stage stand --safe_terminal \
 --trace_stride 32 --mechanics --balance_objective lateral-v1 --actor_transfer \
 --entropy_coef 0 --seed 20261116 \
 --checkpoint /home/mmv/isaac_lab_arena/issue29/runs/entropy0-64-v22/checkpoint.pt \
 --visualizer none --device cuda:0 --kit_args=--/renderer/activeGpu=0
```

Diagnostic/regression commands are in their immutable command.txt/config.json.
Authority uses modeauthority/2env/trace1/wall240,mechanics replay characterizes
parentv22/64env/trace32/wall360. Debug1 uses lateral-v1/safe_terminal/mechanics,
120controls/wall180. Reset2 adds modecharacterize/actor_transfer/entropy0/parentv22,
355controls/wall180. All use same seed/device/Kit GPU flags as above. V30 used the
same64env64update learning command but old RNG device restoration and failed before
first rollout/update; never rerun in the existing directory.

|new run|exit|actual controls|scope|
|---|---:|---:|---|
|authority2-v26|0|180|9local freebase arms,0updates|
|mechanics64-v27|0|500|same parent all64 replay,0updates|
|debug1-v28|0|120|new reward native dispatch/reset|
|reset2-v29|0|355|actor transfer frozen/reset|
|balance64-v30|1|500|retained RNG defect,0updates|
|debug1-v31|0|120|RNG-fix final source native1|
|reset2-v32|0|355|RNG-fix final source native2|
|balance64-v33|0|2741|64genuine new-objective updates|

Final native1/2/64 executable/config source33/33matches. Their native mass/inertia/
body-local COM/position/effort/velocity limits match parent/accepted model exactly;
110bodies/55DOFs/full freebase/12physical mimics preserved. Dynamic body poses are
not treated as immutable model constants. Physics pipeline and reset pass; policy
limit violations remain failed episodes, never compliance PASS.

Observed GPU0 peak2843MiB; final GPU0=282MiB,GPU1=460MiB. New8run artifacts
981.76MiB<8GiB. All40historical/new runs terminal;
all91recorded native/timeout/launcher/offline PIDs absent, no wheel tmux.
Original failure exits retained. All3parent checkpoint SHA unchanged, tunnel/unrelated
workloads unchanged. External final reconciliation:issue29/v7-final-reconciliation.json.

## Current-source checks and two-axis self-review

136tests/8skips pinned,136tests/28skips local PASS; actual CUDA-mapped RNG and native
RSL actor/value/Adam transfer are behavioral tests. Recovery-error/sign symmetry/
fallen/airborne/evasive postures and batch isolation tested. Constant-score bypass
fails the negative control; RNG CUDA load reproduces the real failure RED then
restores exact next draws GREEN. Full PR Python/shell/JSON syntax, required project
commands and whitespace PASS. Source checks do not certify physics task success.

Fixed review point4293aed4318df3ab82e0c82e5dd1e05d507607ac. Standards and Spec
reviewed inline because user forbids children; this is not independent QA/Review.
Standards: one opt-in objective, native selective RSL load, explicit fresh value/
Adam/RNG semantics and version3, immutable snapshots/finite guards; no dependency,
model/cap/termination threshold, rootforce/velocity clipping, rollout state write,
fixture/attachment/mimic-lock or factory/WBC change. Owned RNG defect reproduced,
fixed and retained; all initial transfer states and replay checks accounted for.
No remaining Standards finding for this bounded slice.

Spec: one measured local-authority/recovery hypothesis implemented and actually
learned; stop obeys predeclared regression criteria. Full #29 remains incomplete;
no reliable stand, heldout motion10m/RMSE/stop or continuous native motion video.
All failed/learned states preserved, no unchanged repeat or fresh-noise discard.
No impossibility/sim-to-real claim. Runtime success cannot be inferred from source
checks or exit0. No human gate or access blocker currently applies.

|AC|evidence / remaining gap|
|---|---|
|1 contracts/reset/native limits|PARTIAL:166obs/43actions, opt-in rewardv3 and explicit actor transfer tested; stable limit-compliant controller missing|
|2 actual RL/budget/seed/config/hash/optimizer/resume|EVIDENCED:64new updates, explicit changed-objective transfer,1300actual Adam incl20replay,error0, checkpoints/curves/source hashes retained; independent QA pending|
|3 frozen3heldout forward/back/turn/stop10m|NOT RUN:17029/43029/91029 untouched,61s protocol/.2/.25/.1 thresholds unchanged|
|4 physical balance/slip/saturation/no cheats|PARTIAL: freebase/model/guards/authority/reset traces verified;57falls+7native failures,0survive5s|
|5 full native video/heldout/tests/independent review|PARTIAL: source/native gates pass; full sequence/video/heldout/independent QA/Review missing|

Handoff protocol: retain draft PR33, return #29Ready/unclaimed after publication,
never QA/Done/merge/watch on these failures. #30/#31/100env/factory untouched and
incomplete. Author file notes are refreshed on published head and verified there;
they are explanations, not independent approval. GitHub check rollup is empty.
root-cause-hash: 1cac55dd47ea

Native run2741controls/27410scheduled1ms substeps: motor error0.0,
peak motoring power150.00001525878906W,peak mimic residual0.001236115349456668rad.
Finite traces/dispatch are pipeline evidence; observed speed failures remain failures.
