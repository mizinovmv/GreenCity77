# Scene3 contact calibration after upstream integration

Build #3 / PR #8 remains incomplete. These are scene diagnostics, not Green
walking, grasping, release-ledger or full-episode acceptance. Runtime outputs,
source mesh exports and immutable harnesses stay outside Git on mlrig.
The existing branch incorporates main `b4b2e70a67877ffe739ef24b090d7a2b803eb54a`
through merge `c8bde7f0fe4b800027eb1d5071c1651c43fc7d4b`.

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
