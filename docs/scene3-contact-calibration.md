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
No lower-damping candidate is adopted. The next A/B keeps k=10000 and
restores c=300 to isolate stiffness from the unsuccessful damping reduction.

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
