# Scene3 contact calibration after upstream integration

Build #3 / PR #8 remains incomplete. These are scene diagnostics, not Green
walking, grasping, release-ledger or full-episode acceptance. Runtime outputs,
source mesh exports and immutable harnesses stay outside Git on mlrig.
Historical sections through r101 incorporate main `b4b2e70a67877ffe739ef24b090d7a2b803eb54a`
through merge `c8bde7f0fe4b800027eb1d5071c1651c43fc7d4b`. The resumed section
below records integration of current main de68498 and the next candidate.

## Measured reference and sensitivity

`logs/issue3-native_material2-r89.{json,log,exit}` exited 0, with two
actual environments, 2000 steps at 1 ms. Its actual crate material was a
force spring **20000 N/m, 300 N s/m, acceleration=false**. Native shape
readback confirms those coefficients; rigid PH2 material reports `[inf, 0]`.
The JSON's proposed **80000 N/m / 131.759 N s/m** was not applied in r89.

Detailed normal contact tensors agreed with aggregate forces within
6.1035e-5 N; maximum buffer occupancy was 0.207. Recorded blocks had no
negative physical mesh separation; peak contact-skin deflection was about
0.290 mm. These observations cover that two-second calibration only.
Rest/contact offsets remain 1/2 mm. Neither a rest offset nor its deflection
is automatically physical mesh penetration.

For active rigid PH2/box normal rows, `1/lambda_max(J M^-1 J^T)` was about
0.01496 kg. Median loaded single-row effective mass was about 0.06564 kg.
`2 sqrt(k m_eff)` motivates the following sensitivity candidates, without
claiming identification of real cardboard or all friction-coupled modes:

| Run | Environments | Actual k / c | Result |
| --- | ---: | --- | --- |
| r89 | 2 | 20000 / 300 | Force/material calibration only |
| r91 | 2 | 20000 / 35 | Baseline and post-impulse settling FAIL |
| r92 | 2 | 20000 / 70 | Baseline and post-impulse settling FAIL |
| r95 | 100 | 10000 / 50 | Baseline 86 / post-impulse 71 motion failures |

At k=20000, approximately 35 N s/m is critical for the fastest measured
normal block; approximately 72 N s/m is critical for the median loaded row.
Neither value solved scene settling. Articulated-link effective masses in
r89 are isolated-link approximations, not the full articulated mass matrix.

r91 and r92 each completed 24001 actual steps: 12 s baseline, one physical
force/torque impulse, 12 s decay. Both retained all eight tools with positive
signed support and passed genuine wake/displacement and selected-reset
isolation. r91 baseline failed env1 pliers (0.20524 rad/s); post-impulse
also failed PH2 and wrench in env1. r92 baseline failed both pliers
(0.13729/0.14365 rad/s); post-impulse also failed env1 PH2 and wrench.
The raw last-second limits remain v<0.01 m/s and w<0.05 rad/s for every link.
Crate/workbench link motion is additionally included in the new harness gate.
The r90 observer failed before stepping because the native compliant-material
getter returns a tuple; r91 corrected tuple handling. No r90 physics claim.

A further candidate k=10000 N/m, c=50 N s/m reduces normal stiffness by two
and scales damping by approximately sqrt(2) relative to r92. Its fastest
reference-mode omega*dt decreases from about 1.156 to 0.818. This is a
stiffness sensitivity, with the same geometry, friction, restitution,
masses, inertia, joints, offsets, solver and acceptance thresholds.
Actual r95 completed all 24001 steps in 100 environments and failed. Baseline
failures were pliers54/PH2-23/wrench8/mallet1; after the physical impulse,
pliers54/PH2-11/wrench5/mallet1 still failed the raw motion gate. All 400
tools retained positive signed support and containment; wake and reset
isolation passed. Baseline source-vertex bounds also satisfy the strict
crate contract without the diagnostic harness's 3 mm containment tolerance.
No lower-damping candidate is adopted. The subsequent A/B kept k=10000 and
restored c=300 to isolate stiffness from the unsuccessful damping reduction.

R95 result: `logs/issue3-material50_100-r95.json`, exit1, SHA256
`a29bdf9cfef5d2595a842d58f321f00fffbf27b51439d9487e4444c64d2a665d`.
R95 cooked geometry is bit-identical to r91/r92 below. These are source-head
`c8bde7f` diagnostic results, not current-head production-profile acceptance.

## Current geometry measurements

Transient r91/r92 use mallet128, box128, PH2-256 native decompositions from
original meshes. Their complete cooked JSON SHA256 is identical:
`d976a35afcc74a1cfb920aebe8da81cf48e803d14f6b3c30b82c9eb42c04974e`.
This differs from the committed box512 contact profile; no candidate is
adopted merely because it has a geometry certificate.

Fresh read-only r94 exited 0: all 1833 box, 22753 PH2 and 30124 mallet mesh
vertices, face counts/indices and exported prepared transforms agree exactly
with prepared references and pinned source meshes. Source exports and
prepared references have separate SHA256 records in
`logs/issue3-geometry-export-r94.json`.

Independent r93 calculations use the actual cooked union and existing 1 mm
rest skin. The box has no intrusion into the stated insertion prism and no
uncovered skin-floor projection; its bare floor gap diameter bound is
1.125 mm. Continuous PH2 shaft coverage has upper distance bound 0.937 mm;
the opposing grasp-patch contact envelope bound is 1.608 mm.
Mallet contact-envelope bounds are 2.526 mm for the head and 3.151 mm for
the grip. These are feature bounds, not a global Hausdorff/volume proof.

The earlier 37.576 mm mallet-head bound was a loose lower envelope at one
cell. A conservative 0.9 mm projected skin dilation with complementary
normal extent sqrt(1 mm^2 - 0.9 mm^2) closes that proof gap without changing
any physical geometry, offset or tolerance. Analytic cube regressions check
both helpers against exact 1 mm skin and deliberately added 3/4 mm overfill.
Immutable helpers/results are in `issue3-cert-r93/`; prepared-source checks
are in `logs/issue3-geometry-export-r94.*`. Physical support, retention,
settling and independent reset across 100 environments remain separate gates.


## Bounded WIP handoff (2026-11-14)

No settling candidate is accepted. Source head for the following native runs
is `64ab4dbe1eaf6ea7604fa4baa95eacee69721bfc`; the present handoff only
adds documentation. All paths below are relative to
`/home/mmv/isaac_lab_arena/`. Keep logs, failures, immutable snapshots,
source exports and asset caches for the next Scene3 session.

| Run / log prefix (`logs/issue3-`) | Actual k / c | Terminal result |
| --- | --- | --- |
| `material300_100-r96` | 10000 / 300 | Resource stop, exit143; no settling verdict |
| `material300_100-r97` | 10000 / 300 | 24001 steps, exit1; baseline41 / post32 motion failures |
| `settling_pose100-r101` | 5000 / 300 | 24001 steps, exit1; baseline38 / post28 motion failures |

r96 was stopped by its owner after discovering two foreign native jobs;
only its own process was terminated. Its stop-reason artifact is retained.
r97 baseline failures were PH2-24/wrench11/pliers6; post-impulse failures
were PH2-13/wrench11/pliers8. All 400 tools passed the diagnostic support
and containment checks, physical wake/displacement and reset isolation.
JSON SHA256: `4aa10fc21cca8f465df16021efa08d3380eee087b820f995c3f9f2e4a9b91ad8`.

r101 baseline failures were wrench28/PH2-10; post-impulse failures were
wrench22/PH2-6. Mallet and pliers passed both motion windows in all 100
environments. The new observer independently measures pose differences
at every 1 ms step: baseline PH2 env55 had native angular speed peak
20.11265 rad/s and pose-derived peak 13.1910 rad/s, orientation extent
0.09883 rad and angular path 0.95710 rad over the last second. Thus this
failure cannot be dismissed as a velocity reporting artifact. No gate was
relaxed or replaced by the pose observer.

r101 additionally checks every source-mesh vertex against the exact crate
boundary throughout each final one-second window, without the older 3 mm
containment allowance: all 400 pass both windows. Signed support, physical
wake/displacement and selected-reset isolation pass. Five detailed contact
samples per phase across all environments give maximum aggregate/detail
force discrepancy 2.288818359375e-5 N, buffer fraction 0.20703125, sampled
physical penetration zero and peak skin deflection 0.401423 mm. These are
sampled contact measurements, not a whole-trajectory penetration proof.
JSON SHA256: `ab8e5a1b60140a0fbb49954bfe7427fb6bffd5c41bb919c80c5fc3c5c3848dc7`.

These candidates still use the transient mallet128/box128/PH2-256 geometry
profile discussed above, dt=1 ms, solver32/4, friction correlation1 mm,
GPU collision stack512 MiB. Source mass, inertia, articulated joints,
friction and restitution are unchanged. They are not validation of the
committed box512/PH2-256/original SDF product profile. Native coefficients
and complete settings are preserved in each harness/snapshot/log; do not
infer final integration parameters from proposed summary values.

### Optional diagnostics and prepared work

r98 (`pose_mass100-r98`) stopped on a Jacobian/velocity self-check, not a
settling verdict. r99 (`point_frame2-r99`, exit1) stopped on NumPy2 batched
solve RHS shape: `[N,6]` requires `[...,None]`, then squeeze the final axis.
r100 (`point_frame2-r100`, exit1) retains that correction and completed
its 1000 steps, but the pliers joint-axis velocity sign/frame consistency
check remains unresolved. Native articulated mass reconstruction agreed
within 1.49e-8; that does not establish generalized force or velocity
frame/timing consistency. No joint axis, source limits or SDK was changed.
This reconstruction is optional diagnostic evidence, not an additional
acceptance requirement or a universal PhysX proof. Quaternion helper
positive/negative checks passed separately; none imply settling success.

The r102 original-profile stable-PH2-pose harness and analytical pose
selection are preserved in `issue3-source/` and local `/tmp/` preparation
files. At handoff there is no r102 native process, log, result or exit
artifact: preparation is not an executed settling experiment. Its proposed
initial pose is not adopted. No additional native launch is authorized by
this bounded handoff. No Scene3 native process remains running; foreign
presentation, controller and contact-ledger jobs are outside this worker.

### Remaining required gates and scheduling

Card #3 returns to **Ready**, with its Build claim released; PR8 remains
draft WIP, without QA/Review acceptance. Remaining engineering is not an
access blocker. The supervising session schedules its later continuation.

- Select and record one justified physical profile without changing the
  requested assets, source geometry/mass/inertia/joint limits, or thresholds.
  Independently measure prepared-source and actually cooked collision
  fidelity for that selected current profile. The r93 task-feature bounds
  and r94 exact source comparison remain evidence for their stated profiles,
  not blanket acceptance of a different profile.
- Run baseline and real post-impulse settling in 100 native environments:
  every body link must satisfy v<0.01 m/s and w<0.05 rad/s throughout the
  entire final second. Include bench/crate and articulated tool links;
  no forced sleep, velocity reset or threshold relaxation.
- Revalidate real contact/support, strict containment, ground exclusion,
  source mass/inertia/joints and reset isolation in 100 environments on
  that same selected profile and exact current source head/base. Passing
  individual checks in rejected candidates does not close this joint gate.
- Retain independent QA and Review and current-head source checks before
  any merge. Final integration must share the validated physics parameters
  with Green's actual 10 m walk and physical pickup/release of all four
  tools in 100 complete episodes. Those controller/episode results are
  separate from this scene-only diagnostic work.

Effective supervising merge policy is
`/root/.t3/projects/isaac-lab-arena/.claude/super-board/configs/isaac-arena.json`:
`human_approves_merge=false`, `merge_policy.default=auto`, `auto_max_lines=0`.
There is no 400-line gate or per-PR human approval requirement. Build does
not self-merge; root coordinates the normal checked/reviewed exact-head gate.

## Resumed numerical investigation after main de68498

The next Builder resumed the exact bc5b4fc WIP and integrated main
`de684980ff8aa077cdf0f1e769128afd5af980e6` without changing Scene3 geometry,
materials or the task object set. Build claim was reacquired after Codex
readiness and current board/job checks; the mechanical preflight's only
overlap was this same PR8. No previous worker was treated as running.

Local verification after that merge: `python3 -m unittest discover -s tests`
ran 96 tests successfully with 9 skips. Changed Python syntax, JSON parsing,
`bash -n scripts/setup_mlrig.sh`,
`python3 -m py_compile scripts/prepare_green_robot.py` and
`git diff --check` pass. These remain source checks.

The next controlled diagnostic isolates numerical timestep at unchanged
r101 k5000/c300, mallet128/box128/PH2-256, 32/4 solver, 1 mm friction
correlation and 512 MiB collision stack. The durations remain 12 s baseline,
one real impulse and 12 s decay; every link is observed at every substep
throughout the last second of each phase. Forces and torques scale inversely
with timestep so their one-step physical impulses remain equal. Contact
force readback and support averages use the actual timestep/window length.
No extra losses, pose selection, sleep or velocity writes are introduced.

`logs/issue3-dt_control4-r103.*` is a four-environment 1 ms control whose
origins include r101 env55's (-12.5,12.5,0) location. The actually cooked
JSON SHA256 is `d976a35afcc74a1cfb920aebe8da81cf48e803d14f6b3c30b82c9eb42c04974e`,
identical to the r93/r101 transient geometry. This is a small control, not
100-environment acceptance or adoption of that profile. The immutable
harness is `issue3-dt_control4-r103-snapshot/scripts/` on mlrig.

The r103 control completed 24001 real steps, exit1, report SHA256
`1a201b21430d150273fc9ee2fbb73750155fd0a406a57d5943d6be646da0984e`.
Baseline fails only the wrench in env0/1 (angular peaks
0.0682096183/0.0593783669 rad/s). Post-impulse all-link motion,
wake/displacement, strict whole-source-geometry containment, signed support,
contact measurement and selective reset isolation pass for these four
environments. PH2's large r101 env55 burst is not reproduced in this small
batch at the same position; position alone remains an insufficient cause.

The matched r104 diagnostic uses the same four origins and physics except
0.5 ms rather than 1 ms. It runs 24000 substeps per 12-second phase and
2000 observations per one-second window. Its one-step forces/torques are
doubled to preserve the r103 physical impulses. This is a numerical
convergence test, not an adopted physical profile or a 100-env verdict.

Read-only r105 (`logs/issue3-source-integrity-r105.*`, exit0) freshly
verifies all 415 package files, all six prepared layers and the existing
contact-profile SHA against the committed audit. It records current source
head cb76974 and actual per-package license hashes. It does not measure
native collision fidelity or physics.

The r104 matched control completed48001 real substeps, exit0, report SHA256
`fd82336d18142fdba3d342f053190c7a39963be34320cbeb885dad3eed649e97`.
All16 tools pass baseline and post-impulse raw motion windows; all links,
bench and crate are included. Physical wake/displacement, strict source-vertex
containment, signed support, contact measurement and reset isolation pass.
The two previously failing wrench peaks become0.004937/0.003119rad/s in
baseline. This supports a timestep-dependent numerical contribution for
this matched four-env defect; it does not explain every r101 burst or
establish batch100 stability.

The selected source candidate now records this exact r104 profile instead
of the former box512/original mallet SDF candidate: mallet128/box128/PH2256,
k5000/c300, dt0.0005, solver32/4, correlation1mm, stack512MiB. Materials,
source geometry/mass/inertia/joints and strict thresholds otherwise remain
unchanged. Prepared cache `asset-cache/simready-7879e0e-halfms-r104` has six
small wrappers and symlinks to original raw packages; old prepared/source
caches remain intact. Source/prepared dimensions, masses and source joint
limits/initial states agree in the r107 preparation log. Native cooked
readback and independent feature/source checks are required before batch100.

`check_factory_physics.py` now consumes the committed profile rather than
late diagnostic overrides, checks actual native cooked hash against its
certificate input, records native scene/material/body readback and applies
unchanged raw motion gates. The pure scoring seam rejects missing or short
windows, nonfinite values, exact threshold values and transient violations
in any link. Selective reset is still checked against real native tensors.

Read-only r106 source assembly support analysis/export is preserved under
`logs/issue3-wrench-support-r106.*`, exit0. It uses authored default transforms
and a source mass-weighted COM; changing jaw configuration is explicitly
excluded. No computed pose, offline convex envelope or substitute mesh is
adopted. r102 remains unexecuted and unadopted.

Pinned upstream author-environment was read before integration. The
[official articulation stability guide](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.3/dev_guide/guides/articulation_stability_guide.html)
and pinned `PhysxCfg` document timestep sensitivity and constraint ordering.
No solver-order or stabilization flag is changed by this candidate. The
[Sim6.2 geometry query documentation](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/py/source/deprecated/isaacsim.core.prims/docs/api.html)
describes mesh-local SDF samples; source samples alone remain distinct from
full native collision fidelity and physical retention.

## Current-head fingerprint and batch100, c072479

R108 selected-profile2env probe completed actual geometry extraction and
source comparisons, then exited1 on a new finite-difference normal check at
a curved knurl surface. This is a diagnostic observer calibration failure,
not a settling verdict. Its log/snapshot/cooked export are preserved. The
first flat-mesh calibrations establish that this installed SDF tensor ABI
returns gradientXYZ followed by distance (component3), unlike the distance-
first prose in the linked documentation. A curved/grid-feature finite-
difference discrepancy is reported separately, without re-inferring the
fixed ABI or changing a physics gate.

R109 reuses that calibrated ABI and exits0: all source/prepared/composed
point/index arrays match for six assets (393034 mesh vertices in total);
all11 source SDF shapes are sampled at their vertices. Tool maximum absolute
SDF samples: pliers0.430mm; wrench body0.337mm, jaw0.0315mm, knurl0.0151mm.
Workbench table maximum3.227mm and other parts≤0.629mm are disclosed. These
are vertex samples, not a continuous global surface bound. Convex cooked
SHA remains d976a35afcc74a1cfb920aebe8da81cf48e803d14f6b3c30b82c9eb42c04974e,
exactly the R93 certificate input. The256 PH2 hull subset is also bit-identical
to the old61f195 cooked witness (subset SHA
bfd575720e376b41bd355dbf012e7db2367b5a659469906397b2fa4e0837ef55),
so the old handle-hole certificate's reuse condition is satisfied.
R109 report SHA: dc7af6e6f365c862356941a7e88f2d791304f6b1539b0332856d93720a05c7ef.

Independent R111 compares R109 native mass/inertia against the preserved
R80 source-reference inventory: exact equality for all six assets. Its
report SHA7407eaa1585f4fb76bc0be4ea45688867570a8584c6e6607066250d7a10c7c41
is source-property identity evidence, not settling acceptance.

R110 completed48001 actual substeps in100env25m at c072479, exit1. SHA
d2699970aa100a1fc55a2a87e7f48e7435947081b5ac0e7cf0d2da843ebefad9.
Baseline has two wrench failures: env67 knurl0.295742rad/s while body/jaw
peak0.013598; env86 whole wrench0.088099rad/s. Only env67 knurl persists
post-impulse at0.295730rad/s. Every other tool passes both raw motion windows.
Both windows contain2000 actual samples. Strict source-vertex containment
of all400 tools, real wake/displacement, support/contact measurement and
selected reset isolation pass. This is still a rejected profile, not Build
PASS. Snapshot hashes match all seven committed source/config inputs.

The next focused candidate changes only scene minimum velocity iterations
0→16, retaining actor32/4, dt0.5ms, all physical materials/friction and
geometry. Pinned PhysxCfg documents the clamp and recommends more velocity
iterations for accuracy with enable_external_forces_every_iteration. This
is a convergence experiment for the residual contact/bearing motion, not
new hardware dissipation. R81's1ms/older-geometry velocity16 failure remains
valid for that different profile; no result is inferred for this candidate.
The witness now additionally reads native joint properties in every clone
and preserves per-link post peaks and target support to localize any failure.
Endpoint diagnostics use the same strict bounds as the already binding
every-substep containment gate.

[Official joint-friction model and units](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/110.0/dev_guide/rigid_bodies_articulations/articulations.html):
the installed≥Sim5 API uses static/dynamic effort plus viscous resistance;
these numerical values remain unchanged. The knurl's isolated Iyy reference
1.280358e-6kgm² gives static-effort impulse scale0.781rad/s at0.5ms. This
is only an isolated-axis scale, not a full articulated Jacobian proof or
measured hardware calibration. No joint lock, limit edit or velocity clamp
is introduced. Exact current-head100env evidence remains required.


## R112 rejection and active-integration candidate

R112 at ded37c098a6cc7300efd0cd7f81cc5d298b73123 completed48001
substeps,100env, exit1. Both final windows have2000 actual samples.
Baseline raw-motion failures294 (mallet66, pliers68, PH2 75, wrench85);
post failures293 (PH2 74, other counts unchanged).359 tools fail endpoint
bounds in each phase; strict dwell containment fails. Contact measurement,
real impulse/displacement and selected reset isolation pass. This is a
rejected numerical experiment, not physical acceptance. Report SHA256:
6b18fc0a0f098dd99d8cd2ced1aa468478be0d01e8895730333f8778e4760d62.
All logs/snapshots and earlier failures remain on mlrig. Native all100 joint
properties/friction match and scene minimum16 was read back.

The next candidate restores scene minimum0 (effective actor32/4). It changes
only numerical automatic-deactivation energy thresholds to0m²/s² for rigid
bodies and articulation roots, and observes24s per phase. Geometry, source
joints/inertias, materials and bearing friction remain unchanged. Native USD
readback of both kinds of threshold is required before stepping. No sleep
call, velocity write/clamp, link lock or per-link gate mask is introduced.
The strict raw .01m/s/.05rad/s gates still apply at every substep of the
last1s, plus the same source-vertex containment/support/reset checks.

This isolates a hypothesis, not a proven SDK defect: R110 env67 knurl raw
angular peak .295742rad/s coexists with pose-derived peak .00149879rad/s
and orientation extent7.49394e-7rad in that window. In contrast, env86 has
actual whole-body motion and only settles in the later24s window. The24s
horizon follows that observed decay; waiting alone did not fix env67 in
R110. Disabling automatic deactivation tests continued active integration;
it does not waive raw velocity failures. Articulation link-level sleep
queries cannot establish whether the articulation as a whole is active.

Docs: [PhysX articulation sleep semantics](https://nvidia-omniverse.github.io/PhysX/physx/5.8.0/docs/Articulations.html)
places sleep settings on the articulation and says links have no individual
sleep state. Pinned Lab schemas_cfg.py exposes sleep_threshold in mass-
normalized energy units for both PhysxRigidBodyCfg and PhysxArticulationCfg.
The runtime experiment, rather than documentation alone, must establish
whether this candidate resolves the measured residual. No100env PASS yet.


## Completed active-integration test and bearing diagnostics

R113, source head e628db429d5464b38dc8701809ea29bf28da55de,
completed96001 substeps/100env, exit1. Both raw windows contain2000 actual
samples. Only wrench env67 fails: baseline angular peak .2957301736rad/s,
post .2957944274rad/s. Other399 tools pass raw motion in both phases; all400
pass strict source-vertex containment. Contact measurement, signed support,
physical impulse/displacement and native selected-reset isolation pass.
Detailed/aggregate force maximum difference2.28882e-5N, maximum contact
buffer fraction .20703125. This remains a rejected profile. Report SHA256:
74322aaf5d52f8585c692b5a3aa8e749a16b04718b6b933f78806dda2a978458.
Native readback confirms1700 rigid/root energy thresholds0, unchanged
mass/inertia/joint properties across100clones and cooked geometry d976a35...
All seven snapshot inputs match the source head. Canonical JSON mapping
(relative seven input paths→SHA256, sorted keys, compact separators, no
trailing newline) SHA256 is
f7e79596718941a0381f48ecb84f91e91472077aeaa2ba1654c3285b6cbafaa6.

The default-deactivation and active-integration results do not support
sleeping as the explanation for the persistent peak. The24s horizon fixes
the former whole-wrench env86 failure, but not env67. No raw gate is waived.
The vendor explicitly documents sleepThreshold0 as keeping rigid bodies
awake: https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/simulation_setup/physics_scene.html .

R116 read-only source inspection, repeated by R119 with explicit session-
layer PhysX=Enabled, finds no authored friction/stiffness/damping attributes
on either source joint. R119 also confirms PhysX was already Enabled before
the session-layer selection. Prepared wrapper SHA766cec841133ec758e1d6cc9186005f9cef0f01d59eede1c3fd4d42b6a0e3f09
is unchanged. These are authored-attribute inspections, not native fallback
value or hardware-friction measurements. R116 SHAeca335776e62e4c3cb6668897230b94af29594e891e400d03b3388321d6ce735;
R119 SHA9091e088f49e5e364b6611c930a5bea67272023948539384e8ab41789468e43d.

R114 was deliberately stopped before scoring (exit143); its overlong24+24s
one-environment diagnostic was replaced with12s baseline/3s post. The abort
reason, log and source snapshot remain intact. R115/R118 one-environment
Coulomb-ablation launchers were prepared but never executed or adopted.
R117 completed30001 substeps/1env with the original profile and initial
world placement corresponding to env67. It does not reproduce the failure:
baseline wrench angular peak .00345096rad/s; the shorter post window fails
PH2 .449982rad/s. Strict containment/contact/wake pass; a selected reset
executes, but1env cannot establish environment isolation. This is not
acceptance. Relative knurl/root angular speed and |revolute qdot| agree
within2.12e-10rad/s in the observed windows. Report SHA256:
d662b3e9f8858676db7e6c190d5191123fa0e29d9d044b3a1d191c6512e43f01.

R120 therefore retains the original100env placement and pre-window contact
reads, adding synchronized knurl/root relative angular speed and |qdot|
observation for env67. This magnitude relation needs no axis sign/frame
choice; it does not replace any raw all-link criterion. Initial PH2 samples
at2000/4000 substeps exactly match R113 across all100clones. The planned
controlled ablation removes only Coulomb static/dynamic bearing effort,
retaining the same viscous coefficient. Both12s/3s diagnostic variants force
acceptance_pass=false; final24s/24s batch100 acceptance remains separate.

## Matched batch diagnosis and native joint calibration

R120 completes30001 substeps/100env12s+3s, exit1. Baseline exactly
reproduces R110's two wrench failures and the other tool maxima. In env67,
relative knurl/root angular speed and |qdot| peak .290840834rad/s, agreeing
within5.96e-8rad/s. The high speed exists in the joint state as well as the
link state; frame/sign permutation or only a link-cache interpretation does
not explain it. Source/raw motion gates remain unchanged. R120 SHA256:
ec441b5762e12cf4e09497cf07c3daadfb1b16338a855bceed4f9d666be097cc.

R121 changes only the Coulomb component to0 static/0 dynamic, retaining
viscous .0002Nm*s/rad. Native readback verifies every clone. It completes
30001 substeps, exit1:95 baseline/93 post wrench motion failures; other
three tools pass raw motion. Strict containment/contact/wake/reset pass.
Env67 relative angular peak .171536rad/s agrees with |qdot| within5.96e-8.
Removing Coulomb does not fix the failure and is NOT adopted. SHA256:
53bf53ffb1cc175909e4e08a559ecf5aa104745c658fece683665746cb0b04c9.

R122 calibration exits1 before measurement: the pinned index setter's
annotation accepts float, but its Warp kernel requires a2D float32 array.
R123 uses arrays, obtains a positive generalized mass matrix, then exits1
on an observer lookup: the USD body0 relationship targets a child mesh,
not the rigid-body ancestor. Both failed logs/snapshots remain intact.
[OpenUSD physics parsing](https://openusd.org/dev/api/usd_physics_page_front.html)
allows such child relationships; rigid-body paths and relationship paths
can differ. The calibrator resolves the ancestor without changing source
joint frames or geometry.

R127 repeats the two-environment calibration, exit0: wrench initially
raised5m before physics creation, gravity0, no external contact. Env0 uses
the original2/1.5mNm Coulomb plus .0002Nm*s/rad viscous model; env1 uses
viscous only. A real .01Nm opposite parent/knurl couple lasts one .5ms step.
No pose/velocity write, attachment or sleep call occurs during stepping.
The native floating-base8x8 mass matrix gives knurl effective inertia
1.278610078e-6kgm² and diagonal1.280359697e-6kgm². The viscous dt/I ratio
is .0782099. Its implicit predicted decay rate150.604377/s agrees with the
measured150.654477/s (about .0333% difference). Initial qdot is3.082727/3.626753rad/s;
after10ms approximately0/.803959; after200ms approximately0/5.39e-12.
The native bearing model works without external contact; neither ignored
damping nor a simple excessive viscous-step ratio explains the batch
residual. This is local calibration, NOT factory acceptance. R127 SHA256:
8b3ea672c79c6fbcbe5caf9c30717e280ae8eae295cfb37db5f013bcb1634ddf.

R128 therefore preserves the original physical friction/material profile
and tests only solve_articulation_contact_last=True in the matched100env
12s/3s diagnostic. Pinned PhysxCfg and the
[PhysX articulation solver-order guide](https://nvidia-omniverse.github.io/PhysX/physx/5.8.0/docs/Articulations.html)
document contact/internal-constraint ordering as relevant when their
coupling is hard to converge. Native flag readback is mandatory. No
acceptance is inferred; final full24s/24s runs remain required.

The committed witness additionally accumulates signed crate→floor support
for each environment throughout both final1s windows. It uses the same
strict >.1weight support criterion already used for tools and rejects a
missing/nonfinite/negative mean or an incomplete window. Four behavioral
tests cover these cases; the valid-support case first failed on a stub,
then all four passed. Source suite104tests/9skips.
This strengthened ground gate itself still requires current-head native
validation; source tests do not establish physical support.

## Recovery on 2026-11-15: solver convergence

The previous Builder stopped on a provider usage limit, not physics completion.
This checkout resumes PR8 at bcadf30; the old worktree, failed runs and caches
are preserved. Codex build readiness passes with the declared simplest-solution
fallback. Before launch, SSH works and no Green/Scene3 Python job or Scene3 tmux
is active; GPUs0/1 use282/431MiB and remote disk has34GiB free. No tunnel,
package or unrelated process is changed.

R128 completed30001substeps,100env12s/3s, exit1. Contact-last ordering causes
86baseline/84post wrench motion failures, compared with2baseline failures
in the matched original-order R120. Other tools pass raw motion; strict
containment, contact measurement, physical impulse/displacement and selected
reset isolation pass. Contact-last is rejected, not adopted. Report SHA256:
7b3210970847880690d0f9625409adc0c7e3b84353f159fe999e71c5246427c2.

R129's launcher and harness survived the interruption, but there was no
log/exit/PID artifact, live process or tmux session for it. It is now launched
once in remote tmux `issue3-position64-r129`, PythonPID874204. Its immutable
`logs/issue3-bearing_position64_100-r129-snapshot/` preserves the original
e628db4 inputs and explicitly diagnostic12s/3s durations; acceptance_pass is
always false. The only numerical override is position iterations32→64,
velocity4 and original contact ordering unchanged. Source scene/config hashes
match bcadf30. It does not contain bcadf30's new floor-support scoring gate.
Runtime USD readback reports64 at1700rigid/root prims after initialization;
no result is inferred while it runs. The vendor stability guide linked above
motivates this effective-TGS-step convergence test; no friction/material,
geometry, mass, inertia, source joint or raw threshold changes are made.

The production witness now verifies effective USD position/velocity iteration
counts at every asset rigid body and articulation root after initialization,
and records their scope explicitly. These are composed attributes, not a
native tensor getter (the installed public tensor API has none for solver
counts). This adds a profile consistency check, not physics acceptance.
Current-head ground support, full24s/24s table/container100env and independent
native fidelity on the ultimately selected profile remain required.

R130 on source665ad63253701138bc0d59cfa2dab7580044754e exits0 after native
build/reset in two environments, without a settling rollout. The production
witness prefix passes composed solver32/4 readback for34rigid/root prims;
native cooked hash is the expected d976a35... . Report SHA256:
43d1897be3c244e3ff9adc1bc8da56c8544d95859c2f44db60aa289862e3e44a.
It ran on physicalGPU0 while R129 usedGPU1, after inspecting both GPUs/jobs.
It is explicitly not100env/settling/episode acceptance.

Read-only R132 verifies415 package files, six prepared layers, licenses and
profile hashes at665ad63. Independent native masses/inertias from R130 exactly
match the R80 source inventory for all six assets, including body order.
R131 stopped on observer shape mismatch (rigid tensor inertia flattened vs
body-shaped data); R132 flattens both representations before exact comparison.
Neither source nor native values were modified. Failed R131 is retained.
R132 SHA256:ea6229778d5a2ce03a1d1436fec6f8381237111a2cd98c81f7b33366aca9aef1.

R129's12s baseline now completes: all400tools pass raw motion, signed support
and endpoint containment, with no motion failures versus two in original-order
32-iteration R120. Its shortened3s post phase is still running. This motivates
selecting64position iterations as the next *unaccepted numerical candidate*,
not declaring Build PASS. The committed config/profile/audit now agree on64;
all physical geometry/material/bearing/source properties and strict thresholds
remain unchanged. The final24s/24s production witness and its ground gate must
run on that published head in both layouts; native fidelity must match too.

## Full position64 witnesses: rejected, not Build acceptance

R129 completed30001substeps100env, exit1. Baseline all400 raw-motion gates
pass; short3s post fails env78wrench at.0563533rad/s. Former env67 relative
knurl angular speed is about3.2e-8rad/s, not the previous.29084rad/s residual.
All other diagnostic containment/contact/wake/reset gates pass. Report SHA256:
342e2d2de265414827067ae618cd4b64c7e4bdd78907c4d802fa436736fec5e1.

R133 was stopped by its owner, exit143, after early wall-time measurements
predicted its5400s launcher bound might be insufficient. Its abort-reason
JSON/snapshot remain intact. Identified timeout881930/Python881931 were absent
before replacement R137, same inputs and10800s bound. No foreign job changed.

R134 at ae4941f69d2629e6a91b1571c6064071dad15311 completed96001actual
substeps100env25m/24s+24s, exit1. Both raw windows have2000samples. Baseline
passes all400tool motion/endpoint/support gates and all100crate→floor support
gates. Full strict every-substep containment, contact measurement, physical
impulse/displacement, ground support and selected reset isolation pass.
Post motion FAIL: wrench env36 has.0534067973rad/s on body/knurl/jaw, above
unchanged strict.05. Final knurl/jaw speeds≈1.35e-9/−1.76e-8SI; the common
body peak is not the old isolated knurl residual. No pose-based waiver is used.
Crate post peaks.000263m/s/.002811rad/s; workbench≈4e-9m/s/1.4e-8rad/s.
No contact/collision overflow or dropped-contact warnings were found.
Report SHA256:5fd9d6c4b726176476ec9757c474a61a5a3ea6176ee474bb2a152d7cee0dc1b8.
Baseline SHA256:98c18bb6f6f33446c4bdd04b58a8a0e65944b18127fb7e99775ed81e59f9f3ef.

R137 at the same head completes its full24s/48000step table baseline: FAIL,
209object-gate failures. Raw-motion failures: pliers100, wrench100, PH2four.
Four PH2 and four mallets fail endpoint height/support gates (categories
partly overlap). Signed crate→floor support passes. The owner stopped this
already rejected candidate's post phase, exit143, with reason/PIDs retained;
it has no full post/acceptance report. No capacity warnings were found.
Baseline SHA256:93a9ee5d91a93569a46a41436ac411f3a9977fabceada305ee488ab3e8acecdc.

R135 on exact ae4941f64/4 exits0:393034source/prepared/live vertices plus
face/index arrays agree. Eleven native SDF shapes are sampled, with the
same disclosed maximum3.227mm table error; this is not global Hausdorff proof.
Cooked hash remains exactly d976a35... . Composed actor counts64/4, scene
TGS/2000Hz/maxPosition255/original contact-lastFalse are recorded. Its SHA256:
a9ea745cf60f8b4401345d0c2ef1d11fa444209ce892c968e76595c9e41318ac.
R136 rechecks415files/prepared layers/licenses and independently confirms
all six native masses/inertias against R80. SHA256:
657197391eb557a1299d7ec26ba8355fe8bcb8fc368278b12cc142196fe52165.
R138 verifies all seven code/config files in both full-run snapshots exactly
match ae4941f. These passing source/fidelity gates do not overturn motion FAIL.

R139/R140 are diagnostic matched two-env table probes, not accepted settings.
Initial placement is translated before physics to batch env0/env10 world
coordinates. Only table SDF resolution256 vs1024 differs between them; four
seconds of passive physics and actual contact/SDF samples are recorded.
No source points, joints, inertias, friction or material coefficients change.
The official SDF schema defines grid spacing as largest AABB extent/resolution
and defaults to256; table resolution has no authored override. Quarter-spacing
1024 targets the existing3.227mm sampled error relative to1mm contact skin.
Actual field/query readback and dynamics, not that hypothesis, decide whether
it helps. These probes cannot establish100env or full-duration acceptance.
Docs: https://docs.omniverse.nvidia.com/kit/docs/omni_usd_schema_physics/latest/physxschema/class_physx_schema_physx_s_d_f_mesh_collision_a_p_i.html .

All paths above are under `/home/mmv/isaac_lab_arena/logs/issue3-*`; source,
prepared caches, failures and immutable snapshots remain outside Git. Build
remains incomplete; #4/#6/#7 walking/pickup/release/full-episode work remains
separate. No external access/human blocker, QA/Review/Done or merge is claimed.

### R139/R140 result and engineering handoff

Both matched two-env4s observers exit0 with acceptance_pass=false. R139 SDF256
reproduces the hard-table failure: last1s peaks pliers.01605m/s/.74595rad/s,
wrench.02212m/s/15.8751rad/s. R140 SDF1024 reduces the sampled table vertex
error3.227→.693mm, but pliers.01804m/s/.51893rad/s and wrench
.02577m/s/15.9129rad/s still fail. Loaded table contact normals are vertical
in both cases; native signed table distances at these contacts are near2mm.
The refinement improves this sampled geometric metric, not task dynamics,
and is not adopted. Original source points/masses/inertias/joints/materials
remain unchanged. These small observers cannot prove100env acceptance.
R139 SHA256:90eaba427c21c82919d06134f15d4868ed230c7051ac6ca0952c079b1387cf50.
R140 SHA256:c2c9afed9ac5fc8ea59170199a2a47477affddef06c24d7bdd232df05ff49e1e.

**Remaining engineering:** source-faithful contact/articulation behavior on the
hard workbench remains unstable; the exact underlying solver/contact mechanism
is unresolved. The container additionally fails one whole-wrench post window,
not only the earlier isolated knurl case. Strict motion gates remain binding.
The observed failures are not missing runtime, source corruption or capacity
overflow; SDF resolution alone does not fix them. Do not repeat Coulomb0,
contact-last or SDF1024 as an established solution.

**Diagnostics versus delivery:** the supervising user's ready Unitree/GR1
reference diagnostic and Green single-object pickup steps are separate work.
They simplify finding a supported control/integration path; neither substitutes
for actual Green nor proves Scene3, four released tools or100complete episodes.
The #4/#19 dependency restructuring belongs to the supervisor. This Builder
owns the scene config and changes neither adapter nor release-ledger scope.

At the user's workflow update, R134/R137/R139/R140 were already terminal:
exit1/143/0/0 respectively. Fresh PID inspection finds no owned native job;
GPUs return to282/431MiB. No job is cancelled or restarted after that update.
All logs, source snapshots, caches and unsuccessful evidence are preserved.

Refreshed #3 plan was read after the supervisor board refresh. #25 owns the
minimal reference/100GreenWBC diagnostic; #26 owns one-mallet physical pickup.
Scene3 thresholds/scope remain unchanged. The executable reuse whitelist and
canonical task spec now explicitly include the authorized existing Green WBC;
box_cardboard_open_a01 and the six pinned asset roots remain unchanged. This
metadata/documentation sync changes no numerical physics parameter and provides
no additional runtime acceptance.

## Matched clone counterexample after accepted baseline #25

The resumed Builder integrates actual main `e72b62e` in merge
`e3c362fb533ba282ae1b7eeea1956f228fd92e65`. Scene/config physics files remain
bit-identical to PR8 head `5a6daf4`; the ready cardboard box and authorized
Green WBC specification are preserved. The accepted #25 native Green100
walking/reset evidence is comparative infrastructure, not tool physics or
pickup acceptance. No WBC/model install or training is repeated.

Pinned upstream AGENTS, author-environment, SimulationContext/PhysxManager,
Object and PhysxCfg were read. Both #25 and Scene3 use the same native
`simulate(dt, 0)`/`fetch_results` path. TGS, original contact order, minimum
velocity iterations0 and external-forces-every-iteration agree. The scenes'
dt, actor counts, contact models, correlation distance and collision-stack
capacity differ explicitly; the WBC settings are not copied into Scene3.

`scripts/diagnose_factory_clones.py` is a bounded measurement tool, not a
replacement for the production witness. Existing runners do not expose this
matched native clone/readback comparison. It constructs the same authored
assets/profile at1/2/100 environments, compensating the grid origin only
before physics creation so env0 always has origin(112.5,-112.5,0)m. It runs
4s/8000substeps at0.5ms, reads every link's native/cached COM velocity and
pose changes, records source/native properties and resets env0 after the
measurement. All other environments' state fields are compared exactly.
One environment alone cannot establish isolation. Float32 pose-difference
rates at these coordinates are quantized diagnostics; they do not replace
raw velocity thresholds. `acceptance_pass` is always false.

R1411env exits0 (observer success). Its3→4s angular peaks are pliers
.7459478378rad/s, wrenchbody/jaw .4857902527rad/s, knurl14.2169380188rad/s.
These peak values are bit-identical to the env0 values in R1392env at the
same world placement/profile. Cached/native articulation link velocities
agree exactly; quaternion differences independently show actual angular
motion. Thus this particular hard-table failure does not require multiple
environments. This does not establish the general cause of all failures,
including the different container whole-wrench residual in R134.

R1412env also exits0: env0 peaks are exactly equal to the1env values;
its env1 peaks match R139env1. R1421env removes the other three tools,
retaining the authored wrench, workbench, box/floor and exact physical
profile. It exits0 with wrenchbody/jaw angular peaks.2946384847rad/s,
knurl1.9100931883rad/s; corresponding linear peaks exceed.01m/s too.
Native/cached link velocities agree exactly and quaternion differences
show real motion. Other tools are therefore unnecessary for a hard-table
failure. R142 uses physicalGPU1, R141GPU0; the changed peak amplitudes do
not identify a causal effect of removing the other tools. Neither run is
24s/24s or acceptance. No new physical profile is adopted.

A separate Builder JSON comparison confirms identical env0 initial poses,
all source hashes, scene attributes and native mass/inertia/joint properties
between R1411/2env. R142's wrench native properties and initial pose also
match R1411env exactly. This is a Builder input audit, not independent QA.
Reported survivor-state equality flags are all true in2env;1env equality
is vacuous and is not isolation evidence.

Executed helper SHA256:
`19f2e875d48d8bcca664fa02d2afc841167b06ab0f79b7ac19f52b66f8c6d4c8`.
The historical source-head field names the pre-helper merge e3c362f; the
new helper was then uncommitted. Its executed hash and immutable input
snapshot, rather than that field alone, identify the actual code.
Scene SHA256 `efc5da3435f6fec108bda9cdb7035d36660888641de9cb8f3123e9095fc69178`;
task JSON `42b3aed92d9cd17f4696a304818cf1e98596ff8bd9868e929eca4f9261ad5360`;
provenance `63d4361eff561cde708388b60d47372aa3d2859eaaa6c3698311d16450bd2760`.
The prepared-cache hashes are verified by make_scene before native build.

Snapshot/launchers: `/home/mmv/isaac_lab_arena/issue3-clone-r141/`, including
`SHA256SUMS`, `launch.sh` (sequential1/2/100 onGPU0) and
`wrench-launch.sh` (isolated1env onGPU1). Reproduce in a new output path,
with the existing pinned Python and a scoped remote tmux/log/exit wrapper:

```bash
# From /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
HEADLESS=1 OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
.venv/bin/python /home/mmv/isaac_lab_arena/issue3-clone-r141/scripts/diagnose_factory_clones.py \
  --cache /home/mmv/isaac_lab_arena/asset-cache/simready-7879e0e-halfms-r104 \
  --num-envs 1 --source-head e3c362fb533ba282ae1b7eeea1956f228fd92e65 \
  --visualizer none --device cuda:0 \
  --kit_args='--/renderer/multiGpu/enabled=false --/renderer/multiGpu/activeCudaGpus=0,' \
  --output /home/mmv/isaac_lab_arena/logs/issue3-NEW.json
```

Only initial construction translates assets; stepping submits no actuation,
root/object pose writes, velocity writes, attachments or sleep commands.
Selected reset occurs after the measurement and does not score completion.
All original failures and raw caches remain intact. VERSION3.0.0,
package28.0.0 and Sim6.2.0.0 were freshly read from the pinned runtime.

R141100env completes8000actual substeps, exit0 (measurement success only).
The3→4s window has raw-motion violations in mallet9, pliers100, PH2-17,
wrench100 environments. Env0 initial poses and every tool's peak velocities are bit-identical
to the1env result. The sampled traces are retained separately; equality
of the complete time history is not claimed. The native mass/inertia/joint-property arrays match the
one-env reference in every clone, scene attributes match, and native/cached
articulation velocity error remains0. Selected reset reports exact equality
of all99survivors' root pose/velocity and joint position/velocity fields.
These are scene-state checks, not robot episode/action/clock/WBC resets.
The short window is not the full24s/24s acceptance horizon.

Raw reports in `/home/mmv/isaac_lab_arena/logs/`:

| Report | SHA256 |
| --- | --- |
| issue3-clones1-r141.json | 276bfa4f07687c7aabcb8d0af70b74cde8a1833d4b5c41e691bb5edc4cddf3f8 |
| issue3-clones2-r141.json | b7fe4de549db4c37f037ff261c95a197f309a5bb4a461ce69997f918fe53d818 |
| issue3-clones100-r141.json | 98f9f808903ce7fc072ae7e3b8cdf9db7b016563e0c0fce21b7dee9b30577b22 |
| issue3-wrench-only1-r142.json | 7b0265ebedcafe5fe24102dc632290c3213422e77458561f6b0ff86e1394a838 |

Each prefix also has.log/.exit/.start/.end/.source-head/.timeout.pid;
the observer's Python PID is in.json.native.pid. All four exit0 values mean
successful diagnostics with acceptance_pass=false, not physics PASS. The
snapshot's source manifest and both launch scripts remain outside Git.

**Bounded handoff:** native clone/readback/reset infrastructure works, while
the observed contact motion can occur in one factory and with one tool.
The exact contact/articulation mechanism remains unproved; this does not
resolve R134's different container whole-wrench post residual. No numerical,
friction, damping, geometry, mass, inertia or joint profile is changed in
this continuation. R134postFAIL and R137table baselineFAIL remain binding.
The next engineering step should localize contact impulses versus internal
joint motion in this minimal authored-wrench case before any new profile
or full witness; do not infer a cure from the successful observer.
Source verification is107tests/9skips plus Python/shell/JSON syntax and
whitespace checks. Independent QA/Review and all full native AC remain open.

## Single-wrench per-substep contact observation R143

This continuation adds `scripts/diagnose_wrench_contacts.py`, executed from
commit `db330fe` on physical GPU0
`GPU-60a2d9e3-3053-f72f-5467-c694faca4de3`. It retains the R142 one-wrench
scene, authored bench/box/floor, initial env0 origin(112.5,-112.5,0),
0.5ms/64-4/profile/cache. Only observation changes: all eight external
support-body filters, detailed normal/friction impulses and points/anchors,
native link poses/COM velocities, joints and all bench-link motion at each
of8000substeps/4s. No actuation, runtime writes, geometry/material/joint
changes or reset occur during measurement. Exit0 means observer completion;
`acceptance_pass=false`. No new100env run or accepted profile follows.

Read pinned Arena AGENTS/README/author-environment and installed
`omni.physics.tensors-110.4.4/.../omni/physics/tensors/api.py` first.
`get_link_velocities`: world linear velocity at COM and world angular
velocity; `get_link_transforms`: rigid-prim pose, quaternion xyzw.
`get_coms`: local COM/principal-frame pose; `get_inertias`: COM-centred
matrix documented in rigid-prim axes. Contact `dt=1` returns Ns; normals,
friction vectors, contact points and friction anchors are world-space.
Friction anchors are separate from normal contact points. Shared count/start
buffers are copied before the next getter. Sensor order body/jaw/knurl is
mapped by full prim path to native order body/knurl/jaw, never by index.
The official [tensor API](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/extensions/runtime/source/omni.physics.tensors/docs/api/python.html)
and [OpenUSD25.11 MassAPI](https://openusd.org/25.11/api/class_usd_physics_mass_a_p_i.html)
were consulted; installed source settles this runtime's API contract.

The final3→4s raw peaks reproduce R142: body/jaw .294638475rad/s,
knurl1.910093188rad/s; linear peaks .0107640/.0124966/.0127691m/s in
native order. All eight half-second native velocity checkpoints equal R142
bit-for-bit, despite R142 being onGPU1. This does not establish complete
trajectory identity or a GPU effect. Relative knurl angular speed and
abs(qdot) differ at most4.22e-6rad/s over the entire run. Last-second
qdot peaks are1.96257663rad/s and .01105734m/s. Jaw q stays near the
upper end of its source[-.011507,0]m interval (last-second min−.00025179m,
max5.64e-10m numerical overshoot); no material limit violation is inferred.

Detailed normal/friction sums match aggregate pair impulses within
1.485e-8Ns. Filtered sums equal independent net impulses exactly. Largest
normal/friction point count per sensor is7/512; no truncation inferred.
Only the three wrench-link↔table-body pairs are active; drawers, door,
box and floor contribute none. Whole-wrench linear momentum increments
match measured contact impulses plus gravity within8.88e-8Ns per component
in the final second. This is a measured consistency residual, not a supplied
or fitted expected contact impulse. All bench-link velocity components stay
below3.76e-9m/s and1.37e-8rad/s; moving support cannot explain these peaks.

A concrete window identifies contact re-excitation rather than autonomous
bearing spin. Steps7311/7312 have zero external impulse and knurl qdot
~3e-9rad/s. At7313, table normal impulses on body/knurl are
.002214196/.008056999Ns; their tangential impulses are
(−.000804332,−.000042339,0) and(.001538795,−.002587262,0)Ns.
Body omega jumps .0445205→.2946385rad/s, knurl .0445205→1.9100932,
knurl qdot becomes−1.9625766rad/s. At7314 qdot falls to−.55952;
at7315, with no external contact impulse, it is−1.09e-7rad/s.
Likewise jaw qdot peaks at6367 during body/knurl impacts with ZERO direct
jaw impulse. Thus external contact and internal transmission coexist.
These windows do not identify why impacts recur or prove a solver defect.

Native-tensor kinetic-energy estimates at7312→7313 decrease
3.43255e-5→1.61483e-5J while angular speeds increase: redistribution,
not demonstrated net energy creation. Over the final second the midpoint
normal/friction work estimates are−.0321711/+5.09783e-5J, while computed
mechanical-energy change is+1.09897e-5J. This is NOT a closed energy
balance: solved endpoint velocities/float32 positions do not expose TGS
position-correction work, and the inertia-frame discrepancy below remains.
Positive estimated friction work alone is not a causal injection proof.

| Hypothesis | What R143 actually establishes |
| --- | --- |
| Support motion drives the burst | Ruled out at the measured support velocity scale; top/body motion is negligible. |
| Autonomous free internal spin explains the whole failure | Insufficient: near-zero qdot is repeatedly re-excited on table impacts; body and jaw move too. No bearing-friction retuning justified. |
| Wrong contact filtering/empty GPU callback stream | Not the measurement explanation: detailed, pair, net and momentum checks agree, all active partners identified. |
| Source/native authoring mismatch | Mass, COM translations, inertia eigenvalues and joint limits/drive/friction values agree; principal-frame orientation needs separate verification. |
| Table SDF/contact solve or articulation response causes recurring impacts | Remains open. Contact timing is localized, but no single parameter or source defect has been causally isolated. |

An additional read-only source audit traverses instance proxies. Mesh local
transforms are identity. Source MassAPI principalAxes for jaw and knurl are
(wxyz)(.9880068,0,0,.15441042) and(.9890055,0,0,.14787865), whereas
native get_coms returns identity rotations and get_inertias diagonal matrices.
Their source diagonal inertias and COM translations match native values.
Under the documented rigid-prim-frame contract these rotated anisotropic
source tensors require checking more than eigenvalue equality. This is an
observed authoring/readback discrepancy, NOT proof of which layer is wrong
or of the contact failure's cause. Do not silently rotate/replace inertias.
Next bounded work should independently verify this frame interpretation
before adopting any correction. A matched analytic-support comparison, if
then needed, must remain a negative diagnostic with original material/height
matched; it cannot replace the ready bench in the product or waive acceptance.

Immutable source/launch snapshot: `/home/mmv/isaac_lab_arena/issue3-contact-r143/`.
`launch.sh` runs the pinned Python in remote tmux with900s bound,
OMP/BLAS2, scoped PID/log/exit artifacts. Reproduce its exact command with a
NEW prefix; do not overwrite original logs. Raw files stay outside Git:
`/home/mmv/isaac_lab_arena/logs/issue3-contact1-r143.*`:

- `.json` native/source metadata SHA256 `5fa6945c98f84144db843df157a20dc837b3cd03f8cedf535ad5f4f7c0ca2726`;
- `.json.jsonl` every-substep trace SHA256 `e5fe2fcdb4c69b22a07cbd193e5de7738f0c9de80dee776a3720633c927f8533`;
- `.json.audit.json` SHA256 `db1d38f0a2f7914c447a375e2382b4afe0190d171e1d910a8f43cb680d4d65dd`;
- `.json.events.json` SHA256 `01938fc3bcf62a50f4664c5104444c4e24e4a8aed26108b55886207df5a4a859`;
- `.source-frames-expanded.json`, `.match.json`, `.log/.exit/.start/.end`,
  `.timeout.pid/.json.native.pid` retain source frames, checkpoints and lifecycle.

Analysis helpers `audit-final.py`, `events.py`, `source-frames-expanded.py`
and `match.py` are retained in the snapshot with hashes. Energy estimates
are diagnostic, not acceptance gates. All owned processes957873/957874
are terminal/absent, exit0, own tmux gone. All earlier failures/caches remain.
Source107tests/9skips and syntax checks pass; no new scoring/reset/isolation
logic is changed. Self-review is inline without children. Full native
R134/R137 failures, independent QA/Review and scene/control AC remain open;
card3 returns Ready with Build claim released, not QA/Done. No physics cure
is claimed from this bounded observation.

## Principal-frame dynamics witness and source-preserving correction R146/R147

R143's discrepancy is now independently confirmed as a dynamics difference on
this installed PhysX path, not merely a tensor readback convention. This is a
bounded inertia test, not proof of the recurring-contact mechanism or scene AC.
No SDK/dependency upgrade, material, friction, solver or joint retuning follows.

Read the installed `omni.physics.tensors110.4.4` api.py again (SHA256
`f881469dff4723167fa84046472ca923210c02774dda43dfe0b0809f12211f05`).
Its `get_coms` contract is principal-frame pose in rigid-prim axes, xyzw;
`get_inertias` is a COM-centred full matrix in rigid-prim axes, column-major;
link velocities are world COM linear velocity and world angular velocity.
Pure torques with `is_global=True` are world torques; no force/application-point
moment enters this test. The [OpenUSD MassAPI contract](https://openusd.org/25.11/api/class_usd_physics_mass_a_p_i.html)
defines principalAxes in the local prim frame and diagonalInertia in those axes.
This is consistent with the [official tensor API](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/extensions/runtime/source/omni.physics.tensors/docs/api/python.html);
the installed source controls the exact version used here.

`scripts/diagnose_inertia_frames.py` builds 18 separated diagnostic bodies:
canonical positive anisotropic principal moments (2,3,4), source jaw moments,
and source knurl moments, each with MassAPI on the rigid prim or its identity
collision child, each under three independent world torque directions. Body
world orientation is Euler xyz(17,-13,23) degrees; canonical principal rotation
is z30 degrees. Source jaw/knurl use their actual COM, mass, moments and axes.
Canonical collision geometry is only a diagnostic carrier, not an accepted
SimReady replacement. Mass tensors are explicit, not inferred from this cube.
All start at rest by construction. Initial diagnostic gravity is zero; bodies
are separated, with no floor/support/contact. No pose/velocity writes occur
in measurement. One small physical torque is applied for one0.5ms step,
followed by20 unforced coasting steps. Canonical/isolated-body damping is zero;
the original wrench's existing damping/joints remain unchanged.

Let B be rigid-prim, P principal, W world. The independent source prediction is
`I_W = R_W_B R_B_P diag(I_P) R_B_P^T R_W_B^T`, with quaternions converted from
USD wxyz to xyzw exactly once and normalized by the rotation library.
At rest, `I_W delta(omega_W) = torque_W dt`. Small rotation during this step is
retained in the raw poses; its numerical effect is below the control residual.
COM offsets do not add a moment under pure torque. Column-major tensor
readbacks are transposed on reshape; no extra rotation by get_coms is applied
to the documented rigid-prim-frame matrix.

| Specimen | Source residual, mass on rigid prim | Source residual, mass on identity child | Native-tensor residual, child |
| --- | ---: | ---: | ---: |
| Canonical | 7.65e-7 | .235615 | 9.56e-7 |
| Actual jaw properties | 5.75e-7 | .253509 | 3.94e-7 |
| Actual knurl properties | 6.51e-7 | .00514030 | 4.58e-7 |

Residual means `norm(I_W delta(omega)-torque dt)/norm(torque dt)`, maximum of
three torque directions. Parent authoring preserves principal rotation;
child authoring returns identity COM rotation/diagonal inertia and actually
responds accordingly. Thus reinterpreting the same readback as a hidden
principal-frame representation does not explain these measurements. The
scope of the observation is this runtime and this identity-child authoring
path, not a claim about all PhysX releases or all hierarchy configurations.

The same process also loads the original source wrench articulation through
`make_scene`, with no bench/box/support, at an initial free-flight pose. It
applies a world torque(1e-6,2e-6,-1e-6)Nm to EACH native link, mapped by full
path in native body/knurl/jaw order. Independent angular momentum about the
instantaneous whole-wrench COM includes both each link's `I_W omega_W` and
`(COM_link-COM_system) cross (mass v_COM_W)`. This avoids treating coupled
joint response as independent-link acceleration or omitting orbital momentum.
Internal joint impulses cancel in the total. First-step source-tensor residual
before correction is .00721297; native-tensor residual is2.54047e-5.
This independent impulse witness agrees with the isolated-body finding.

The minimal correction is authoring-only: `factory_assets.author_wrench_mass_frames`
copies the SAME explicit mass/COM/diagonalInertia/principalAxes from each
jaw/knurl identity collision child onto its owning rigid prim in the prepared
reference layer. Original child properties and raw package files remain intact.
No inertia value is silently rotated or fitted. The helper requires SI units,
one direct identity child with complete valid explicit properties, no existing
parent MassAPI, and validates BOTH links before any write. Geometry, body
transforms, joints/limits/drives and numerical/material profile are unchanged.
Prepared source mass totals/dimensions remain identical; unsupported hierarchy
or transforms are rejected instead of generalized speculatively.

R147 runs the same native torque protocol with only this prepared-layer change.
Original wrench mass and COM translations are bit-identical. Principal moments
match within float32 precision; expected off-diagonal terms now appear, with
jaw max tensor-component change1.93606e-6kg*m2. Native knurl/jaw COM rotations
are xyzw(0,0,.14787865,.98900551)/(0,0,.15441044,.98800689), as authored.
Source/native first-step angular-momentum residuals are2.52862e-5/2.52944e-5;
maximum over21 steps is.000498233/.000498242. Existing wrench damping is
retained, so coasting is not claimed to conserve momentum exactly. A native
source-preservation regression (`max source residual < .001`) is red on R146
and green on R147, with all rigid-prim analytic controls below1e-5.
This proves the narrow source-fidelity correction, not a contact cure.

`tests/test_wrench_mass_frames.py` is red for missing rigid-prim authoring and
missing transform rejection with a no-op implementation, then green in the
installed USD runtime:2tests. It checks exact original properties/transforms
and joint values remain unchanged, and invalid second-link transform causes
no partial first-link writes. Native torque A/B exercises the real serialization,
source-spawner and backend rather than mocking their interpretation.
A fresh prepared-layer reconstruction matches SHA256
`78df6f7dbfef449e01f63c019bf9bf50e7d5ea1a4f3a6b0aaa304d7d5dd6116f`.
Current audit therefore selects the new cache
`/home/mmv/isaac_lab_arena/asset-cache/simready-7879e0e-inertia-r147`;
old r104 cache remains preserved and is rejected by current prepared hash.

Evidence stays outside Git. `/home/mmv/isaac_lab_arena/issue3-inertia-r146/`
and `issue3-inertia-r147/` retain executed code/config/launch snapshots;
`issue3-inertia-regression/` retains analysis/preparation helpers and red/green
source logs. R146 is a development diagnostic snapshot based on4389b5c,
identified by its executed script hash, not a claim that this new script was
already in that commit. R147 executes4d7e267 with exact source-file manifests.
Logs use `/home/mmv/isaac_lab_arena/logs/issue3-inertia-r{146,147}.*`, each
with scoped timeout/Python PIDs, start/end, log and exit0. Raw JSON hashes:

- R146 `.json`: `ede882a04d17297603e2c7cca255b4541f0d61473a46f089c58ec1995796981f`;
- R147 `.json`: `cd19ca3ab6dd0e1c88021584864946f8cee63bf7dffc41881a9d4dadeafbc009`;
- analysis helper: `5311a08d52c026932c15e9153f7eeb7e3893a9766a6239a9abab35ef460ea00f`;
- R146 analysis JSON: `ac5f87be851e517aa2df4469016175d4d69c36c77042078883c69eefbe7b6237`;
- R147 analysis JSON: `4a27ffa69221bb57e885c99f2ea452099dc0908d1f9894a60d4fd7e4ac6cfb6d`.

R144/R145 are preserved failed diagnostic setup runs (NumPy frontend is
unsupported with GPU pipelines); R146 switches only to Warp. R148's contact
observer ended before trace output; its snapshot lacked the profile file
needed by metadata hashing, which is sufficient to fail that path. Its
traceback was not retained, so no sole exception cause or contact result
is inferred. R149 repeats
with that file and explicit traceback reporting. SSH banner timeouts during
inspection were not treated as job exits and no duplicate jobs/tunnel changes
were made. Runtime root VERSION3.0.0, package28.0.0 and Sim6.2.0.0 remain.
The archive runtime lacks .git metadata, so revision verification is via the
existing pinned installation provenance, not a fabricated git rev-parse result.


### Source-faithful single-wrench contact follow-up R149

R149 executes fc70e6e57d463b99537312e530c774a9c6b2c6a5 on physicalGPU0,
using the original R143 one-wrench/bench scene, env0 origin(112.5,-112.5,0),
0.5ms/64-4/contact profile and the corrected R147 prepared layer. All8000
substeps/4s complete, exit0, `acceptance_pass=false`. Original native masses,
DOF limits/frictions/stiffness/damping/armature/max force/max velocity match
R143 exactly. COM translations remain unchanged; principal frames/full inertia
now agree with source. No bearing retuning, contact/solver changes or state
writes accompany this comparison.

Last3→4s raw peaks in native body/knurl/jaw order are respectively
v=(.0112649,.0121987,.0124743)m/s and
w=(.301614,1.573263,.301614)rad/s. Peak absolute knurl/jaw qdot is
1.6099565rad/s/.00906487m/s. The short scene still violates motion thresholds.
The source-fidelity correction changes the trajectory but does NOT cure the
contact failure; no100env batch or physics-acceptance claim follows. R134/R137
remain binding historical failures and eventual same-head/profile100env
24s/real-impulse/24s all-link/containment/support/ground/wake/reset/fidelity
acceptance remains mandatory. Further work needs a new causal contact test on
the source-faithful cache, not restored diagonal inertia or a friction grid.

Executed snapshot `/home/mmv/isaac_lab_arena/issue3-inertia-r149/` and logs
`/home/mmv/isaac_lab_arena/logs/issue3-inertia-r149.*` retain metadata,
8000-line trace, audit, source manifest, scoped PIDs/log/exit/start/end.
- `issue3-inertia-r149.json` SHA256 `fbfddced43ef9fac6502d9c71039e0afa99c701a923deb765386d2a1d6431b47`;
- `issue3-inertia-r149.json.jsonl` SHA256 `05d27089d8ae4700d23b8ea1ce4adf31854ac1dbd4f9a2d5798f49584d7c32ea`;
- `issue3-inertia-r149.json.audit.json` SHA256 `e9c2d1daa03e59a6c542daf60af4dba017f59b4323df1f6bc406b4f88b233d11`;

The independent analysis is also rerun in the installed runtime by
`issue3-inertia-regression/native-inertia-regression.py`: analytic controls
pass, R146 source-tensor criterion fails as expected, R147 passes. Local NumPy
and remote NumPy differ in last floating-point digits only; original local
analysis copies listed above remain in `issue3-inertia-regression/`. Remote
recomputed `.json.analysis.json` hashes and native regression helper hash:
- `issue3-inertia-r146.json.analysis.json` SHA256 `01f975b88985c617e370f6cbb2a4a11ae47a9547c1cf3279400f6c56ad13161b`;
- `issue3-inertia-r147.json.analysis.json` SHA256 `2cd4dd8e6622e541ca6c892199290b3f9b9b4a2165b0fd47e43af32c0bbc1d07`;
- `native-inertia-regression.py` SHA256 `65b18897b7d9667ae2913e0209bb82d09720f496b86e410a238222c88d89f923`;

Final lifecycle inspection: all owned R144/R145/R146/R147/R148/R149 timeout
and Python PIDs are absent; own tmux sessions are gone; R146/R147/R149 exit0,
failed setup artifacts retained. GPU0/1 memory282/431MiB,33GiB free. Source
109tests pass locally with11skips;2new USD tests pass on mlrig without skips.
All PR Python/JSON syntax, required launcher/prepare/config checks and diff
check pass. Inline self-review (no child agents): Standards finds no new
blocking defect; Spec confirms only the bounded inertia correction, with
factory acceptance still unfulfilled. No independent QA/Review is claimed.
Build remains WIP-PARTIAL, card3 returns Ready with claim released after
publication; not QA/Done. No other module's work or unrelated process/tunnel
was changed. Pinned Arena author-environment informed the composition/runtime
boundary; existing make_scene/spawner and native tensors were reused. A small
custom torque witness was necessary because placement/Object Control Runner
does not distinguish principal-frame readback semantics from inertial response.


## Matched support negative control R150/R152 (not an asset replacement)

The requested one-wrench support A/B now uses the corrected R147 cache,
physical GPU0 UUID60a2d9e3-3053-f72f-5467-c694faca4de3, world origin
(112.5,-112.5,0), original initial wrench pose, materials, joints and contact
profile, dt0.5ms,64/4 iterations,8000steps/4s. `make_scene` and the existing
`diagnose_wrench_contacts.py` observer are reused. Neither placement nor Object
Control Runner answers the contact-manifold question, so this is a small
extension of the existing observer, not a new simulation framework.
Pinned Arena AGENTS/README/author-environment and installed110.4.4 tensor and
USD schema sources were read before implementation. Native execution remains
in the existing authorized uv environment, without reinstall/SDK upgrades.

A is the original ready workbench. B disables ONLY its main table mesh collider
at initial construction and adds a diagnostic analytic cuboid under the SAME
fixed table rigid prim. All other bench colliders, articulation, visuals, scene
objects and source files remain. The cuboid's XY footprint comes from original
mesh face186824, the independently inspected planar tabletop; its bottom is20mm
below the top, away from the wrench. It inherits exactly the original physics
material (painted black metal, despite the top's wood visual), with identical
contact/rest offsets. B is NEVER the accepted bench, cache or product scene.

Independent source-triangle intersections at six footprint locations find top
z=.668312668800354m, bottom=.6402695178985596m and vertical top normal.
The actual native SDF is additionally queried on a5x5 grid covering the complete
initial wrench projection. All sampled gradients are(0,0,1); after four bounded
local-z corrections all sampled heights are.6683055758476257m. B is constructed
at that measured height, not an arbitrary plane pose. The final SDF distance
residual is about-4.05micrometres, so the measurement does NOT establish an exact
zero surface to submicrometre precision or certify the entire tabletop.
Initial full-visual minimum to measured-support gap is identical A/B:
.005007401108968912m. Native initial wrench poses and velocities are bit-identical.

The installed tensor api.py prose says SDF then gradient; its actual maintained
TACSL caller uses gradient xyz then distance. The measured vertical gradient,
distance sign and bounded surface query agree with that caller. Raw samples and
results are retained, rather than hiding this version-specific contract mismatch.
Scene queries are disabled by the unchanged production scene configuration:
all raycast requests return hit=false in BOTH runs. These raycasts are NOT a
collision-fidelity or no-contact proof, and scene-query settings were not changed.
The evidence for actual contact is the native contact stream; SDF queries and
analytic construction bound the independent initial surface match.

Both runs complete exit0 with `acceptance_pass=false`. R150 trace SHA256 equals
R149 exactly: added observation did not alter the original trajectory. A/B's
five executed runtime-file hashes match each other. A executes eec7f03; B
a01a3b3, whose only difference is a USD-wrapper comparison in the guard test.
Native wrench mass/full inertia/COM and every joint getter are identical.
Native bench mass/inertia/COM also remain identical. B's shape getters include
the disabled original shape plus the new same-material shape: seven entries
instead of six, NOT an unexplained changed coefficient. The added tuple is
(.5,.40000000596,.15000000596), with offsets(.002000000095,.001000000047).
Other shape properties match after accounting for that extra entry. Source
material attributes and physics scene settings are identical.

| Native last3–4s peak | A: authored support | B: analytic negative control |
| --- | ---: | ---: |
| Body v m/s | .011264887 | .034620028 |
| Knurl v m/s | .012198668 | .032290370 |
| Jaw v m/s | .012474291 | .055278770 |
| Body/jaw omega rad/s | .301613903 | 4.487506195 |
| Knurl omega rad/s | 1.573263179 | 4.631970244 |
| Knurl absolute qdot rad/s | 1.609956503 | 4.869231224 |
| Jaw absolute qdot m/s | .009064873 | .040896498 |

Only filter0 (the table rigid body) carries nonzero impulses in either run.
All other bench links/crate/ground filters are zero; net minus filtered impulse
is exactly zero. Detailed normal-plus-friction impulses agree with aggregates
within4.61e-9Ns(A)/1.07e-8Ns(B). Maximum bench-link velocity is3.76e-9m/s,
angular1.37e-8rad/s in BOTH. There is no observed moving/second support.
First nonzero contact impulse occurs at step48/.024s in BOTH, on knurl.
Normal impulse sums are(0,0,.125948791)Ns(A)/(0,0,.125666718)Ns(B), but
friction resultants differ: (.000597740,.000440142,0)Ns(A) versus
(-.004269275,-.003467038,0)Ns(B). Knurl qdot immediately becomes
1.969541788 versus4.045036316rad/s. Thus even matched support height and first
impact time do not make the contact manifolds identical; raw contact points,
anchors, normals and first20 impact steps are retained in each support audit.
This comparison cannot attribute amplitude differences to only SDF interpolation.

Last-second reported contact separation ranges are positive:
.00198218→.00399172m(A), .00180932→.00453066m(B). They include inactive
zero-impulse contact records and contact skin, not visual mesh penetration.
A's normal z reaches.985525; B's.999590. The analytic top is geometrically flat,
but wrench SDFs/articulation and the contact law are still present in B.

| Hypothesis | Observation | Narrow conclusion |
| --- | --- | --- |
| Workbench SDF is necessary for the short contact failure | B still fails every link's angular threshold | Rejected as a necessary condition in this matched scene; bench SDF effects elsewhere remain possible |
| Initial support penetration explains A/B | Same independent initial gap and first impulse step | No initial-penetration difference observed at measured precision; manifold difference remains |
| A moving or hidden second support drives B | Bench nearly stationary; only table filter active; net/filter/detail agree | Not observed |
| Material-pair/contact-articulation response remains relevant | Similar first normal impulse, different tangential impulses and knurl response | Motivates one separate pair-mixing diagnostic; not proof of a material defect |

The guard `test_diagnostic_support.py` checks disabling only the selected
collider, unchanged other collider/body properties, same inherited material and
offsets, measured top height, and no new rigid body or MassAPI. Its no-op
mutation fails at the collider-disable assertion; corrected implementation
passes in native USD with no skip. The first unit attempt R151 had an incorrect
comparison of two USD Material wrappers pointing to the same prim; it failed
before B launch and is preserved. R152 compares their paths and passes red/green.
This test protects diagnostic construction; it is not factory physics acceptance.

Evidence remains outside Git: immutable `/home/mmv/isaac_lab_arena/issue3-support-r150/`
and `issue3-support-r152/` source/launch/manifest snapshots;
`issue3-support-r151/analyze-v2.py` is the streaming independent audit, and
`logs/issue3-support-r{150,152}.*` contain metadata,8000line traces, audit,
scoped timeout/native PIDs, start/end/log/exit. `issue3-support-comparison.json`
records exact matching conditions and native shape arrays.


### Single-factor material mixing follow-up R153

Because the matched analytic support also failed, the next bounded experiment
keeps that SAME analytic case and changes exactly one contact-law selection:
`physxMaterial:frictionCombineMode` on its bound bench material, average→min.
This is diagnostic-only; no product/cache material or coefficient is changed.
No continuous values are fitted, no grid follows. The pre-launch reason is the
nearly identical first normal impulse versus different tangential impulse and
knurl response in R150/R152. This motivates testing pair-mixing sensitivity,
not asserting tangential friction is defective or that min is more physical.

Read installed PhysxSchema110.4.4 schema.usda SHA256
`eaef57fc794f6114d3641c00bbc3f3141abc9f8bfe8480d61d4bafc4a33a1904`:
frictionCombineMode defaults to average and accepts average/min/multiply/max.
The [official material schema](https://docs.omniverse.nvidia.com/kit/docs/omni_usd_schema_physics/latest/physxschema/class_physx_schema_physx_material_a_p_i.html)
and [PhysX pair-mode rule](https://nvidia-omniverse.github.io/PhysX/physx/5.4.0/_api_build/struct_px_combine_mode.html)
confirm that min overrides average for this pair. This does not identify the
actual hardware's empirical pair coefficient. The same source coefficients
remain(.5,.4) for the support,(.4,.4) for body and(.3,.3) for jaw/knurl.
Consequently nominal effective body static friction changes.45→.4 (dynamic
stays.4), jaw/knurl static.4→.3/dynamic.35→.3. Restitution, contact/rest offsets,
geometry, inertia, passive joints and source bearing coefficients stay unchanged.
The installed schema does not expose a disableStrongFriction attribute; no
unsupported USD attribute or speculative low-level material setter is used.

R153 executes e71e4aa with a nine-line optional diagnostic switch added to the
same observer. The switch requires analytic support and asserts the original
combine default before changing it at initial construction. B's unchanged
path has no new physics writes. Native shape material coefficients/offsets,
all masses/COM/full inertias, wrench joint properties and scene readbacks match
R152. Only the bound support material adds PhysxMaterialAPI with min mixing;
its other newly exposed fields read default zero compliance and average
restitution/damping modes. The tensor material getter returns coefficients,
not a native pair-combine enum; the composed attribute readback must not be
misreported as direct native enum readback.


R153 completes8000steps/4s, exit0, `acceptance_pass=false`. Last-second native
body/knurl/jaw v peaks are(.000236874,.000301467,.000237903)m/s; omega peaks
(.018793171,.018793173,.018793171)rad/s. Absolute qdot peaks are
2.2034e-8rad/s for knurl and.000281205m/s for jaw. This bounded window meets
the motion limits, but is NOT the accepted scene or full physics protocol.
Only table filter0 is active; net/filter residual0, detailed/aggregate residual
<=1.077e-8Ns; bench motion is unchanged. B/C metadata verifies identical
initial full visual bounds/gap/native poses/velocities, analytic height,
collider-enabled map, bound material path, native shape getters, all wrench
joint/mass/inertia properties, GPU and scene settings.

The complete B/C traces are bit-identical through step47. The first difference
is contact step48, with knurl qdot4.045036316→1.793347478rad/s and first normal
impulse.125666718→.125901471Ns. First friction resultant becomes
(-.004434609,-.000246657,0)Ns. This supports a causal effect of the one selected
mixing rule on this diagnostic trajectory, not a source-material authoring
error. Long-horizon robustness, original-bench response, actual empirical pair
friction and robot pickup/release are not established. The setting is therefore
NOT adopted in `make_scene`, the prepared cache or contact profile. No new100env
batch is justified by this result.

| Additional hypothesis | Observation | Decision |
| --- | --- | --- |
| Average pair mixing is required for this analytic-case short failure | Min case meets last-second motion bounds, first47steps identical | Contact response is mixing-sensitive; no claim that source average is defective |
| Min is a source-faithful product correction | Source defaults to average; no empirical pair measurement supports min | Rejected as a product change; retain original profile |

Reproduce from the immutable source snapshots using each `launch.sh` in remote
tmux after inspecting existing processes/resources. A uses `--support authored`;
B adds `--support analytic --matched-surface <R150 metadata>`; C additionally
adds `--diagnostic-min-friction-mix`. Cache remains R147, prepared wrench
SHA256 `78df6f7dbfef449e01f63c019bf9bf50e7d5ea1a4f3a6b0aaa304d7d5dd6116f`.
Streaming audit command in the pinned runtime is
`python issue3-support-r151/analyze-v2.py issue3-support-r150 issue3-support-r152`;
C is audited separately to preserve the A/B comparison artifact. Supplemental
`logs/issue3-support-mixing-comparison.json` records the B/C condition match and
first divergent step. Raw assets, traces and snapshots stay outside Git.

| Run | Metadata SHA256 | Trace SHA256 |
| --- | --- | --- |
| R150 | ed4c9b15b8f7f8bbb0506f774dce63f1f283386c1b4709c9b0f2edd9482008e9 | 05d27089d8ae4700d23b8ea1ce4adf31854ac1dbd4f9a2d5798f49584d7c32ea |
| R152 | 2c9ad7e8041557a5dd80faff624706ad8bb3beab387a3ee35a3204a3c5e64db1 | b21831a6ea44be070658dc77c233c738ead50c16b94ab239c9091b756c5d02f3 |
| R153 | b7e87a5ada342ed4357a8bf7ec672012ac0fdf61e80f5c5cc088ae94b3088cf9 | ebff86cbdb0d59815c088d9663dac028df31ebcee6fe395026ad53a9481f71b2 |

Independent audit helper SHA256:
`ada922dc7c3a3785085a45bd2e1fbac588ddf8f7a1ecd37eac60eb615c3acf5c`.
Per-run `.json.support-audit.json` SHA256s are
`edbec3cea933f09acc45308a95ad2a2e413990e4d4441643dedf93f61ee6ee6f`(A),
`5fd5468c2dc7c868f6864ac38b8d9cd3afc2b2a18564fd53602440832b259520`(B),
`fd886fe10158892ce78d5e8dc0cb6bbebdc9ada99c551b82450327971cf065b5`(C).

Source checks:110 unittest cases OK with12skips locally (no USD/PhysX schema);
the new guard separately passes native USD red/green without skips. All PR
Python/shell/JSON syntax, required setup/prepare/config commands and diff check
pass. Inline self-review without children: Standards finds no new blocking
finding in the diagnostic delta; Spec confirms the A/B and one categorical
follow-up are complete while full physical AC remain unfulfilled. Independent
exact-head QA/Review are pending, not replaced by this self-review. The actual
root board config is auto/auto_max_lines0, not an inferred400-line approval.
No merge, Done or watch follows.

All owned R150/R151-unit/R152-unit/R152/R153 jobs are terminal with exit
artifacts, their identified timeout/native processes absent and own tmux
sessions gone. GPU0/1 read282/437MiB;33GiB free. No foreign process,
reverse tunnel, package, model or runtime installation changed. R134 whole-
wrench post failure and R137 table209 failures remain binding. Final100env
24s/real-impulse/24s all-link continuous1s/whole-visual containment/live box
bounds/signed support/ground/wake/reset/native-fidelity gates are still required
on one head/profile. Card3 returns Ready and claim releases for bounded WIP
continuation; not QA/Done and not an external/human access blocker.

## Scoped min contact model on the original ready workbench: R156/R157

Supervising clarification authorizes a standard pair-mixing assumption for this
simulation without empirical hardware identification. This is not an upstream
material-authoring defect claim. No coefficient fitting, parameter grid or new
hardware gate is introduced. The analytic R153 result remains diagnostic only.

The shared scene now accepts `contact_model='support-min-candidate'`, also exposed
as `--contact-model support-min-candidate` in both native witnesses. The executable
config's `runtime.support_contact_model` remains `baseline`; that value or
`--contact-model baseline` opts out. This is a reusable scene spawner, not a launch
patch. Its private material references the resolved original physics material and
overrides only `physxMaterial:frictionCombineMode`. It never edits the original
material. Source coefficients, source geometry/full inertia/mass/COM, joints and
limits, R147 prepared layers and all previous numerical settings remain unchanged.

Scope is explicit: only the main table mesh
`/workbench/Geometry/table_01_obj_00/table_01_mesh_00` and the one cardboard-box
mesh `/crate/Geometry/sm_box_a01_obj_00/sm_box_a01_mesh_00` are rebound. Each
original material has exactly one collider user in this scene; the scope report
also enumerates shared users before changing bindings. Other bench colliders
retain their bindings. All surfaces within each selected mesh are affected,
including any bench/floor contact on that main mesh, box walls/floor and box/ground
contacts. This does not validate every such pair. Robot contacts are not tested.

The installed pinned `spawn_from_usd` and Arena `Object.spawn_cfg_addon` contracts
were inspected; the custom spawner delegates original geometry construction to
that existing function and applies bindings to every matched instance before
physics reset. Upstream Arena AGENTS/README/author-environment and placement
instructions were reread. The authorized native uv runtime is retained; Arena
source12dd2bd and Lab root VERSION3.0.0/package28.0.0 were confirmed. Official
[PhysX material schema](https://docs.omniverse.nvidia.com/kit/docs/omni_usd_schema_physics/latest/physxschema/class_physx_schema_physx_material_a_p_i.html),
[pair-mode priority](https://nvidia-omniverse.github.io/PhysX/physx/5.4.0/_api_build/struct_px_combine_mode.html)
and [USD binding API](https://openusd.org/release/api/class_usd_shade_material_binding_a_p_i.html)
settle enum support, min-over-average priority and resolved physics bindings.
Native tensor getters do not expose the enum: composed USD and behavioral
readback are deliberately distinguished.

Both matched runs execute head `5dba9de234ef9e3fa24ab85c9a3265a6fd26a3c8`
from immutable `/home/mmv/isaac_lab_arena/issue3-mix-r155/`, manifest.json included.
R156=baseline, R157=min, both **original ready bench**, corrected cache
`simready-7879e0e-inertia-r147`, GPU0 UUID60a2d9e3-3053-f72f-5467-c694faca4de3,
same origin(112.5,-112.5,0), native initial poses/velocities, dt0.5ms,64/4,
all source coefficients/offsets and full contacts at every substep,8000steps/4s.
Both exit0, both `acceptance_pass=false`, both fail the last-second motion window.

| Native maximum over every step in3–4s | R156 baseline v(m/s),omega(rad/s) | R157 min v(m/s),omega(rad/s) |
| --- | --- | --- |
| Wrench body | .011264887, .301613903 | .010984232, .197570162 |
| Knurl | .012198668, 1.573263179 | .011495658, 1.447313801 |
| Jaw | .012474291, .301613903 | .012115080, .197570162 |

All three links in env0 fail BOTH strict limits(.01m/s,.05rad/s) in R157.
The other three tools are omitted from this one-wrench diagnostic, so there is
no new mallet/pliers/PH2 outcome. Two-env full tests and100env tests were **not
launched** because the original-support candidate failed this prerequisite.
No new container tool-pair acceptance is claimed. R134/R137 failures still bind.
The calm analytic R153 result does not establish a cure on ready geometry.

R156 trace SHA256 is identical to R150/R149, establishing unchanged baseline
behavior. R156/R157 native wrench properties, bench/wrench shape coefficients,
offsets, masses/inertias/COM, scene settings and executed runtime hashes match.
All original composed physics attributes match; exactly the two selected bindings
change. Both measured initial full-visual gaps equal .005007401108968912m.
First impact is step48 in both; the first50 entire trace rows are bit-identical,
and first divergence is step51. Thus the new rule affects native contact behavior,
but is insufficient to settle the real bench case. Only table-body filter0 has
nonzero tool impulses; net-minus-filtered residual is zero and detailed contact
sums agree with aggregate impulses within4.61e-9Ns. Bench peak v/w remains
3.7562e-9m/s /1.3609e-8rad/s in both. This is body-filter evidence, not collider-face
attribution. No moving/second support is observed.

Reproduce using `bash issue3-mix-r155/scene3-launch156.sh` and
`scene3-launch157.sh` on mlrig after assigning new unique log prefixes (their
existing-log guards intentionally reject replay over evidence). Both scripts
record source head, timeout/native PIDs, start/end, log and exit. Full metadata,
8000-line contact traces and `.mix-audit.json` files are under
`/home/mmv/isaac_lab_arena/logs/issue3-mix-r{156,157}.*`.
`issue3-mix-r155/compare_min.py` streams the independent comparison into
`logs/issue3-mix-comparison-r156-r157.json` and asserts the matched conditions.
Raw assets and simulation outputs remain outside Git.

USD regression R155: deliberately wrong average mode RED, real implementation
GREEN,2tests with no skip. It checks resolved mixing, unchanged source attributes,
coefficients, original shared material/other collider bindings, mass and original
prim properties, plus rejection before writes for a missing collider. R154 exited2
before Kit because its unit.py transfer failed during an SSH banner timeout;
that failure is preserved and was not treated as a running simulation or retried
under the same log prefix. R155 ran only after inspection of the previous job.

The candidate remains opt-in and **rejected for promotion**. The next causal
question is why the same mixing selection has different sustained contact motion
on authored versus analytic support; existing points/anchors/impulses can first
bound that support/contact-law interaction. This is not evidence for any new
coefficient, damping, bearing or geometry retune. No speculative grid follows.

| Evidence | SHA256 |
| --- | --- |
| R156 metadata | 6e46140d59eab1192e89f57b780cad1e161ee4f1ee0e932254ae201b409d1d89 |
| R156 trace | 05d27089d8ae4700d23b8ea1ce4adf31854ac1dbd4f9a2d5798f49584d7c32ea |
| R157 metadata | b441e17696f531a63a5659431763842e3076e0e75d05b63c31e78e15307d0e38 |
| R157 trace | 440b1aab9cf5151444cdc4935c8c599676154aab3870e5b34d70d5c5c8c52fc3 |
| Independent comparison | 88d5c5b26de455d28e3cac6e93f2c812382c40004c713d4bdf2c5e4036d67118 |
| Comparison helper | 53780972e68762ec65617de405fdfd12c2223ed5413b5a15dc58a5353e4c919e |
| Executed source manifest | 571644137ad6d814823f2e452a32652fd5878c84d6acb96888b39f2f1b2787e1 |

Fresh source verification:112 unittest cases OK,14local skips; the two new
PhysX USD tests separately pass native RED/GREEN without skips. All changed
PR Python/shell/JSON syntax, required setup/prepare/config commands and diff
checks pass. Inline two-axis self-review without children uses origin/main's
merge-base: Standards finds no new blocking issue in this delta; Spec confirms
the requested opt-in experiment and preservation checks, while physical scene
AC remain incomplete. This is not independent QA/Review or a merge approval.

R154/R155-unit/R156/R157 all have terminal exit artifacts; simulation timeout/
native processes are absent and owned tmux sessions have ended. GPU0/1 return
to282/431MiB,33GiB free. No foreign process, reverse tunnel, SDK, package or
model changed. Final publication changes docs only after the experiment and
verifies executed runtime-file hashes against the published head. Card3
returns Ready with claim released for bounded WIP continuation, not QA/Done;
there is no external blocker or new human/empirical-calibration gate.
