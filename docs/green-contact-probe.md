# Issue 19: candidate physical contact diagnostic

This new bounded controller/probe is an implementation candidate, not an accepted
walking or collection policy. All literal issue19 acceptance criteria remain open
until both tools in both environments complete physical contact, withdrawal and
release for ≥.5 s, with genuine video/frames and independent QA/Review. The full
objective remains a 10 m walk, collection of the actual rubber mallet, combination
pliers, Phillips screwdriver and adjustable wrench into the open crate, and 100
complete parallel episodes with all four released and settled.

Use the pinned Arena/Lab/Sim runtime and immutable PR16 `8ecb3f4`, PR8 `4e0a399`
and PR18 `90b434d` sources. Dataset revision is
`7879e0e50423290300ac20ecd6e727325f680b60`. No dependency files, shared asset cache,
body masses/inertias, original geometry or DOFs are changed. Green remains a
106-body, 53-DOF freebase articulation with 41 leader actions and 12 mimics;
PhysX dt=.001, decimation=33, solver32/4, seed19, two environments.

The existing real SimReady workbench supports tools naturally. Its translation,
tool placement and robot initial joint pose happen before physics and are labelled
diagnostic setup, never walking/pickup success. No robot support/fixation, root or
object pose/velocity writes during rollout, attachment, suction, proxy or old
policy is used. The palm branch starts with neutral legs, root z=.905 and bent
arms; its existing bench translation is (.45,0,.32). Actual hand-base links have
colliders; convenience palm frames do not. Initial all-hand/tool AABB gap must
exceed 10 mm. Conservative bounds do not prove mesh penetration or native contact.

## Controller and evidence boundary

`SealedMLPPort` owns a frozen linear phase/balance map with tensor inputs only.
The additional **candidate** `SealedIKPort` owns pure numerical differential IK:
current joint state, preceding desired joints, world link pose, world goal and world link-origin Jacobian
are copied tensors; no simulator handles or callbacks enter the controller.
It uses pinned Lab DLS, λ=.05, bounded desired-joint increments .005 rad per .033 s tick, recursive feasible
leader bounds and ankle feedback .8×gravity-x + .15×body-angular-velocity-y.
Freebase Jacobian columns are native joint IDs +6; body indices are unchanged.
Both poses and Jacobian remain in WORLD coordinates. Rotating both together is
covered by a numerical regression. A contact-triggered retreat reacts to any
hand/tool contact, including an unplanned tool. Numerical tests are not physics
validation. Fingers remain physically driven and open in the palm branch.

`OwnedJointDriver` is the sole rollout controller port. Original PR18 guard and
contact implementation remain unchanged. Candidate manifest pins owned source,
controller fingerprint, callback/extension inventory, native body/DOF/action and
joint maps, hand descendants including empty frames, actual colliders, tools,
grippers and guard hooks. It explicitly says
`EXPLICIT_CANDIDATE_SELF_AUDIT_ONLY`, `independent_review=False`.
PR18's mandatory legacy `contact_reporting_reviewed=True` field records builder
self-audit only. Trust is pinned vendor solver and immutable files; arbitrary
plugins/new native handles outside the owned guard are unsupported. This is no
universal Python/C++ sandbox or complete SDK enumerator.

The diagnostic positive gate additionally requires a nonzero raw point-impulse
field (>1e-8) after the deliberate approach starts. Proximity-only reports still
conservatively prevent release. A hold or setup-induced collision cannot earn
positive contact acceptance. Every physics substep retains contacts including point, normal, impulse,
separation and joint velocities. Release requires complete 33-substep coverage,
all visual and native collider-envelope hand-descendant geometry gaps >5 mm, no known native hold and valid scope;
unknown evidence remains unknown. The offline diagnostic assessor requires prior
actual contact with released=False, finite/upright bodies, then continuous
released=True for ≥.5 s. It cannot score full collection. Repeated reports cannot
increase dwell; selected reset must preserve the neighboring environment.
Forbidden native root/rigid writes are denied before mutation; transient USD
attachment and an unknown callback invalidate the certificate.

Own spawn expands instance proxies because the current upstream geometry sampler
otherwise misses Green meshes; this is a targeted upstream traversal handoff,
not a geometry replacement. Native contact processing is explicitly enabled and
checked every substep. CUDA suppressed readback did not provide positive native
coverage in these runs, so current physical diagnostics use CPU PhysX. Inventory
profiling measured 39 calls/1.75 s versus 13 driver steps/12.56 s in r12; no cache
or weakened scope/contact checks were introduced.

## Declared drive assumptions

All values are simulation choices, **not hardware ratings**. Original URDF
1e7 effort/velocity values are placeholders. Effort Nm / speed rad/s / kp / kd:

| Group | Values |
|---|---|
| Hip/knee | 120 / 6 / 1000 / 60 |
| Ankle | 60 / 6 / 1000 / 50 |
| Torso | 80 / 4 / 300 / 20 |
| Shoulder/elbow | 20 / 2 / 40 / 3 |
| Wrist | 2 / 2 / 20 / 1 |
| Finger leaders | .2 / 1 / 2 / .2 baseline |

Palm branch limits arm/wrist speed to .15. Passive mimic drives retain zero
stiffness/damping; follower speed caps follow absolute mimic multipliers. Actual
native gains, caps, armatures, public/backend ordering, actuator classes, USD
drive attributes and mass-matrix diagonal are recorded. Native velocity caps did
**not** bound the observed runaway; they are not presented as a stability proof.
All followers recursively narrow leader command bounds, including offsets and
negative multipliers; thumb pitch upper=.44554345162511977 and other finger
leaders upper=1.5088957602984991. Float32 bounds round inward. Native asset limits
are not rewritten. These bounds do not explain failures at small finger angles.

Isolation flags permit finger damping .01/.005 and speed4. r23 confirmed actual
native kd≈.01 but still failed; speed4 alone also failed. Optional rotor experiments
use `--finger-armature-scale 1` or `4` and `--drive-reference` pointing to immutable
r21 drive-audit JSON, SHA256
`4ae047fb6983c6857760874fa702f2d99d91c48e3babe2511e4859b404b74bff`.
Each finger joint receives scale×its measured native mass-matrix diagonal, with
native armature readback asserted in both environments. This is a declared new
actuator inertia assumption, not identified motor hardware, not a coupled mimic
inertia estimate and not a modification to immutable body inertia. It remains a
diagnostic hypothesis until sensitivity and real physical transitions pass.
`--passive-finger-leaders` instead sets only finger leader effort/kp/kd to zero
before physics, with native readback assertions. It retains every body, collider,
joint, limit and mimic relation and leaves fingers freely moving. This causal
diagnostic is neither an acceptance waiver nor a fixed/frozen-finger grasp.

## Runtime procedure and retained failures

Use `scripts/probe_green_contact.py --candidate --mode palm --tool rubber_mallet
--steps 90 --cache CACHE --output NEW_DIR --visualizer none --device cpu` in a
new immutable snapshot with dependency PYTHONPATH. `--hold --steps 20` isolates
pre-shaped standing without IK; absence of positive contact makes it fail the
physical acceptance gate even if standing stays finite. Use combination_pliers
for the articulated-tool case. No larger job/video is implied by this command.

Inspect exact previous PID/exit, tmux sessions and GPU memory before each launch.
One own two-env renderer-none diagnostic at a time, thread caps2, ≤285 s plus
15 s termination grace, ≤6 GB estimated VRAM, GPU0 used+estimate≤20 GB. GPU1 is
reserved for Scene3. Preserve source manifest, command/launcher, tests, log,
exit, JSON and JSONL hashes outside Git. Never retry a timeout without inspecting
the exact process. Never touch training, other jobs, packages or reverse tunnel.

Native property queries cache local bounds for primitive, convex and SDF shapes;
convex vertices are retained for convex meshes. SDF meshes legitimately return
no convex hull representation. Bounds are conservative envelopes, not exact SDF
distance or proof of penetration. Read-only queries finish during paused setup,
then play/reset completes before the rollout guard. Initial combined gap must
exceed the robot/tool native contact-offset sum plus5 mm (and at least10 mm).
Raw baseline collision schemas, SDF settings, native offsets and support-surface
raycasts are retained. No alternate collider candidate is adopted.

All artifacts remain under `/home/mmv/isaac_lab_arena/issue19/`:

- r1–r5: geometry/API/setup and numerical failures; no positive proof.
- r6: 52 finite/upright frames, timeout124 at 1.716 simulated seconds; not PASS.
- r7/r8: small arm/finger isolation; r8 passed its negative checks, not physical AC.
- r9/r10: absent native coverage / timeout, respectively; not release evidence.
- r11: native CPU contacts worked, then a physical backward fall without hand contact.
- r12: real mallet contact in both env while finite/upright, then numerical failure.
- r13: GPU timing diagnostic; no accepted transition.
- r14: 90 finite/upright steps but no hand contact; initial tool/tool overlap confounded setup.
- r15/r16: separated tools, real contact followed by finger-chain runaway; no accepted transition.
- r17/r18: palm IK and frozen pre-shape hold both failed before intended approach.
- r19: softer arm hold failed; finger runaway preceded hand/tool and robot/bench contacts.
- r20: prephysics audit API failure; not a runtime PASS.
- r21: native audit succeeded for one frame; no physical contact transition.
- r22: speed4 alone failed; r23: damping .01 alone failed with native gains verified.
- r24/r25: rotor scales1/4 suppressed the first floor-support finger explosion,
  but both failed at step2; env1 in r25 encountered the mallet before arm runaway.
- r26: rotor4, tool y=.37 instead of .22, 20 finite/upright steps in both env.
  Raw ledger includes proximity reports, including zero-impulse hand-base/mallet
  points; these are conservatively contacts for release, not physical-force proof.
  Terminal exit1 at the unchanged positive-transition gate.
- r27: zero native finger-leader motor gains/effort, armature0; same early runaway.
  Motor PD effort is therefore not necessary for this failure, without establishing
  which articulation/constraint response causes it.
- r28: passive leaders plus rotor4 also failed; motor effort is not a sufficient
  explanation of the contact-associated failure either.
- r29/r30: retained prephysics audit failures (SDF has no convex hulls / Warp conversion).
- r31: native bounds audit succeeded, 39 colliders, initial mallet gap66 mm,
  robot contact offsets .16–5.2 mm versus tool2 mm; no positive physical transition.
- r32: 90 finite/upright steps in both env, terminal exit1. Initial mallet
  motion/contact preceded planned approach and caused retreat; no accepted transition.
  Support-surface placement audit follows before material tuning.

In r19 left index proximal speed grew 6.42→48.92→393.19→2957.56→20576.80 rad/s
on step1 substeps20–24. Foot/floor contacts preceded this; hand/tool contacts
appeared only after preceding-substep25, robot/bench after27. Callback ordering is
not exact pre/post-solve timing. r23 retained comparable growth. The uncoupled
critical-damping estimate from r21 (index I=1.42058e-5 kg m²) is a scale estimate,
not proof of an explicit integrator or a vendor defect. Input inertia realizability
checks passed but cannot establish native contact stability. No vendor patch,
body inertia fabrication, finite masking or acceptance-gate relaxation is used.

No video/frames proving contact/release exist yet. Independent review is pending.
The proposed IK boundary, native positive path and rotor assumption require review.
