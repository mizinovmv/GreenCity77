# Episode observation contract (#12)

`green_factory/episode.py` is an engine-independent reference evaluator, not an
Arena task or a physical controller. Run `python3 -m unittest discover -s tests -v`.
The simulator adapter, real contact/grasp evidence, robot walking and the
100-environment rollout remain **unverified in #4**. This code imports no Arena,
Isaac Sim, model weights or assets and changes no runtime/scene configuration.

Call `reset(env_id, start_xy_E)` after the simulator resets that environment.
The monitor stores that finite start position; callers cannot change it per step.
Then call `update(env_id, Observation(...))` exactly once per control step in
simulation order. Unknown env IDs raise KeyError. Independent env IDs may advance
at different rates. Reset clears only the chosen origin, phase, dt and dwell.

- E is the environment frame; `base_xy_E` is the current horizontal base position
  in metres in the same frame as the reset origin. The walk milestone is net
  horizontal displacement >= 10 m, not accumulated path length or vertical motion.
- `fallen` and `forbidden_motion` must be explicit booleans from the adapter.
  True fails the episode, including after success; None/missing evidence fails.
  Forbidden motion includes robot/root or object teleportation and scripted
  attachment. **False is an adapter assertion, not proof inferred from samples.**
  The monitor cannot discover a teleport between samples, verify footsteps or
  establish real pickup from poses. #4 must supply independent violation evidence
  and physically validated release/contact observations; never infer absence of
  teleportation merely from bounded sampled displacements.
- `tools` must contain exactly the four SimReady package IDs in `TOOL_IDS`, in any
  order. Every tool supplies `min_C`, `max_C`: the bounds of its **entire geometry**
  expressed in the crate frame C, in metres. The adapter must transform the full
  tool geometry (or all corners of a conservative bounding volume) through
  T_C_T, including rotation, scale and USD units, before taking extrema. Transforming
  only the tool origin or just two unrotated corners is insufficient.
- `crate_min_C`, `crate_max_C` bound a validated unobstructed interior volume above
  the solid floor and below the rim, excluding wall thickness. They are explicit
  constructor inputs from measured crate geometry, never inferred from tool poses.
  All full tool bounds must fit inclusively on all three axes. For irregular
  interiors use a conservative inscribed volume. Crate world translation/rotation
  must not affect this test; the adapter owns world-to-crate conversion.
- `released` must affirm no hand constraint/grasp/attachment remains; an open
  gripper alone is insufficient. `linear_velocity_W` and `angular_velocity_W` are
  finite tool velocity vectors in m/s and rad/s. Their Euclidean magnitudes must
  be strictly below explicit positive `linear_limit` and `angular_limit` inputs.
- `dt_s` is finite positive simulation control dt, fixed within an episode.
  A dt change, malformed bounds, missing tool/flag, or nonfinite input fails
  closed until reset. Constructor limits and reset origins reject invalid values.

Phases are `walk`, `collect`, `failed`. The walk milestone latches until reset;
its transition sample receives zero dwell, so early placement cannot bypass the
walk or pre-accumulate collection time. In `collect`, all four instantaneous
conditions must hold together for `ceil(dwell_s / dt_s)` consecutive updates.
`dwell_s` is an explicit positive input (tests use 0.5 s). A failed condition
clears the whole streak, including after success. Success is current truth, not
latched collection history. Discrete observations cannot prove substep continuity;
the adapter must guarantee fresh, consecutive simulation samples and validate
physics. Repeated/stale callbacks must not earn additional dwell.

## Arena discovery and future integration

Inspected pinned Arena `12dd2bd73077ac3dd842202c74b152596a806014`:
`tasks/predicates/temporal.py` provides `TrueForConsecutiveStepsCfg` with saturating
counts, reset on false and per-env reset owned by `CompletionCriteriaRunner`.
`tasks/predicates/object_settling.py` provides strict linear/angular speed checks.
`ProgressTracker` requires consecutive per-env step indices and supports current
final conditions (`desired_subtask_success_state`), unlike latched milestones.
These require torch/Isaac Lab runtime imports; they cannot be imported here.

The reference uses those same count and speed semantics without importing or
copying runtime classes. #4 should reuse the Arena temporal runner with
`required_steps=ceil(dwell_s / dt_s)` around one simultaneous tool predicate,
keep the walk milestone and current final conditions, and reset predicates and
runner state for the same env IDs. Do not run this reference counter alongside
Arena's counter as a second runtime authority. Add adapter equivalence tests
(including the zero-credit phase transition and fallout) in the supported runtime.
