# Green task adapter — partial #4, no policy success

`CollectionRuntime` owns one pinned Arena `ProgressTracker`/temporal runner. Construct after native reset, call `step()` once after each native control step before reset, then `reset(ids)` after resetting exactly those scene IDs. `report()` never advances time. Actual `env.step_dt`=.033 s requires 16 collection samples. Use no other task tracker or automatic replacement episodes: native TaskBase termination/reset wiring remains gated. Replay tests are not policies.

`LiveGeometry` must be constructed before physics changes authored poses. It covers every backend body by explicit names and all visual/collision boundable corners, baking USD units/nested/inherited scale into body-frame metres. Only noncollision guide annotations are excluded by effective USD purpose, never by name/visibility. Hidden colliders remain included. Live PhysX body/box poses and independent all-link linear/angular maxima feed predicates. Immutable uniform clones are required. Interior bounds belong to PR8 `box_cardboard_open_a01`.

No default release/forbidden assertion exists. A future verified guard must scope initialization/reset writes by exact env IDs; wrap robot/object pose, velocity and joint-state writers plus low-level PhysX setters; observe USD edits and native constraints/grasp creation; forbid gravity/kinematic/support changes; restrict policy access to joint commands. Release combines native constraint/grasp state and hand/tool contacts, never finger opening alone. Uncovered writes, missed substeps and unknown grasp state must fail closed. Fallen uses live root height < .45 m or tilt > 60 degrees; thresholds still need physical Green fall/nonfall validation.

Pinned source inputs (explicit isolated PYTHONPATH copies, SHA256SUMS beside remote snapshots):
- Arena `12dd2bd73077ac3dd842202c74b152596a806014`.
- Green PR16 `8ecb3f412aef953595d284d567f1756751c7d9e2`.
- Scene PR8 `4e0a399c26527364ef7d5dec65ec02d8d99d420b`.
- Evaluator PR13 `0a8f70d9b9ce5ba03144ad85551af8ae9afcc4a9`, test oracle only.

r1 real runtime: replay/oracle/temporal/reset cases passed; sampler rejected unmapped nonphysical SimReady guide curve and exited 1, no result. Preserve `/home/mmv/isaac_lab_arena/issue4/r1/{run.log,run.exit,SHA256SUMS}`. This is a retained failure, not physical task acceptance.

Open gates: corrected Scene3 settling; sampler fidelity; verified guard and real forbidden/fallen/release negatives; TaskBase wiring; physical walking/pickup/release; 100-env reset/isolation and per-env outcomes. No QA/Done or merge from source/replay checks.
