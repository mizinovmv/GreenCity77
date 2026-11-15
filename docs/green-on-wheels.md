# Green On Wheels — #28 model and motor bench

This is a **simulation-derived Green**, not stock hardware or an Atlas replica.
No factory configuration, original USD/URDF, WBC code or weights are modified.
No training, hardware command or sim-to-real claim belongs to this stage.

| Published by Boston Dynamics | Known about Green | Our simulation assumption | Unverified |
|---|---|---|---|
| Atlas uses an adapter and scooter wheel on its ankle actuator; ankle is modelled continuous | Green source ankle_pitch is revolute Y, [-1.221,.872] rad; ankle_roll is revolute X, [-.436,.436] rad; feet and crank/linkages are fixed | Two **additional powered continuous Y hubs**, attached by fixed adapters before physics | Mechanical packaging, motor selection, wiring and feasibility on real Green |
| Motor characterization informed the simulation | URDF effort/velocity 1e7 are placeholders, not ratings | Finite torque-speed model below, explicit software clamp dispatched at every physics step | Actual motor curves, current/thermal/battery limits, transmission efficiency |
| Whole-body RL produced rolling after reward/command/posture changes | Accepted main contains Green WBC and physical source conversion | Static original-joint PD references for this diagnostic only | Balance/rolling policy on the modified plant (#29) |
| Human mocap trajectory tracking produced side dashes and a jump 360 | No matching licensed Green mocap/checkpoint is established | #30 will select licensed motions and train a Green tracker after #29 | Private Atlas rewards, code, mocap library, checkpoints and exact parameters |

Source: [Atlas On a Roll](https://bostondynamics.com/blog/atlas-on-a-roll/),
read 2026-11-15. These are paraphrases of published claims, not independent
verification of Atlas results. Full reproduction of unpublished parameters is
not possible from the article. The article's RL implementation mentions MuJoCo;
this project deliberately uses the requested pinned Isaac Lab/PhysX runtime.

## Construction and provenance

Base: `green_arena.inputs` validates audited-v6 USD, converted URDF, conversion
report and all recorded input/output hashes. Original robot-only input directory:
`/home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source`.
Original URDF SHA256: `c6068977d0701eb9a1fdd5c8e4344d92b26f136737ac6f87e15787e88d2e8852`.
Its source license and mesh ownership remain unchanged; meshes are never copied
to Git. New wheel/adapter primitives and code are authored for this project;
no Atlas/G1 assets or third-party wheel meshes are used.

`green_wheels.model.spawn_wheels` composes additions in the live stage only:
106 original bodies / 53 DOFs / 12 mimics become **110 bodies / 55 DOFs**.
Every original mass, COM, full inertia tensor and positional limit is audited
against the pinned converted URDF. Original foot geometry/colliders are retained,
visible **above** the new wheel support plane. Axles are below each ankle frame;
the wheel top is25 mm below the original sole collider, so rotating wheels do
not intersect the preserved feet. There is no foot hidden below a wheel,
collider removal or root fixture. Two
fixed adapters connect ankle_roll links to separate hubs. The profile guard reserves at least10 mm below the audited sole z=-.0451 m;
the chosen geometry leaves25 mm. Fixed joints are
mechanical construction, never runtime pickup/attachment. The separate visible
`Bench/BenchWorldFixture` is only an unloaded fixed-axle impulse test; it has
no connection to Green and provides no evidence of Green balance.

All values in `configs/green_wheels.json` are **simulation assumptions**:

| Parameter | Value / units / purpose |
|---|---|
| Radius / width | .18 / .06 m; cylinder axis Y |
| Wheel mass / inertia | 2 kg; Iy = mr²/2 = .0324 kg m²; Ix=Iz=m(3r²+w²)/12=.0168 kg m² |
| Adapter | .5 kg; .04×.07×.25 m box; COM at its centre; diagonal box inertia |
| Axle offset | (0,0,-.25) m in original ankle_roll frame; adapter centre halfway |
| Wheel friction / restitution | .8 static and dynamic / 0 |
| Hub drive | ±30 Nm at zero speed; no-load 20 rad/s; joint solver cap 30 Nm / 20 rad/s |
| Other joints | Original leaders held at initial pose; 30 Nm / 6 rad/s general; hip/knee 120 Nm, ankle 60 Nm; leg kp1000, kd50; mimics passive |
| Timing / initial root | Nonreplicated physics, Fabric cloning disabled; .001 s physics and control; 32/4 solver iterations; root z1.28 m (about3 mm initial clearance), reset only |

For speed w, torque lies between `-30*clip(1+w/20,0,1)` and
`30*clip(1-w/20,0,1)` Nm. Overspeed removes driving torque while retaining
bounded braking. Mechanical motoring peak is 150 W per hub; braking is bounded
by torque and speed. Signed work is integrated from applied torque and measured
pre-step speed; it is **not electrical energy**. There is no thermal or battery
model. Units are rad, rad/s, Nm, W, J throughout; positive Y rotation rolls +X
when the axle is aligned with world Y. The diagnostic interface holds 41 original leader position targets and separately
dispatches two hub effort commands; #29 must explicitly own all43 channels.
Future observations use sin(q), cos(q),
dq; the continuous physical coordinate is not wrapped or teleported.

## Reproduce in stages

1. Inspect remote tmux, PIDs, previous attempt log/exit, GPU and disk via
   `ml-rig-ssh`. Never infer exit from SSH timeout; never replace the tunnel.
2. Copy this checkout's `green_wheels`, unchanged `green_arena`,
   `green_diagnostic`, `green_presentation`, configs and launcher to a dedicated
   `/home/mmv/isaac_lab_arena/issue28/code` directory. Keep raw output outside Git.
3. In remote tmux run a **fresh** output path, first with 2 env, then 1 env:

```bash
tmux new-session -d -s green-wheels-28-NEW \
 'GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue28/runs/NEW bash /home/mmv/isaac_lab_arena/issue28/code/scripts/run_green_wheels.sh --num_envs 2 --steps 2400 --native_video --visualizer kit --device cuda:0 --kit_args=--/renderer/multiGpu/enabled=false'
```

Pinned runtime: Arena12dd2bd, Lab e3f7d9ff, Lab root VERSION3.0.0/package28.0.0,
Sim6.2.0.0. Launcher checks runtime source hashes, snapshots executed files and
profile, writes SHA256, command, PID, logs, start/end and exit.status, and limits
each attempt to 900 seconds. Failed attempts must remain intact.

4. Inspect native-model.json, colliders.json, trace.jsonl and result.json.
   Native fixture's 0.1 Nm×20 ms impulse must match tau*dt/I within 5%; subsequent
   ±999 Nm commands must saturate and reverse within the envelope. The freebase
   Green is driven through axle torque only. Readback must match the checked
   clamp at every substep. Finite-state, reset isolation and conservative actual
   collider envelopes guard both environments. Loaded wheel rolling requires
   vertical normal force >5 N, wheel-centre speed >.02 m/s and bottom-point slip <50% of
   speed for >10 samples on each wheel in every environment, with axle tilt |axis_z|<.1. The
   lowest-cylinder-point offset uses native wheel orientation; trace includes
   the axis, contact offset and both linear/angular velocities. Translation alone never passes.
   A fall is an untrained diagnostic outcome, not learned balance; no reset
   occurs inside measurement. Stop on the first observed fall before extreme
   untrained states contaminate the diagnostic, retaining each environment’s
   `untrained_fall` or `peer_fall_stop` outcome. Reset audit snapshots include
   both articulations, actions, clocks, rolling counters and signed motor work. Video prefix says DIAGNOSTIC-NOT-RL.
5. Model acceptance requires independent QA and Review of the exact head and
   matching executed source/profile hashes. Both acceptance flags remain false
   in Builder output. Only then #29 trains rolling, #30 trains mocap side-dash/
   jump360, #31 evaluates100 environments and robustness/video. Factory work
   remains preserved and incomplete.

The diagnostic uses the pinned Lab `GroundPlaneCfg` and the already-cached
checker plane at `ISAACSIM_ASSET_ROOT/Isaac/IsaacLab/Environments/Grid/
default_ground_plane_checker_v1/default_ground_plane.usda` (one continuous
physical floor and its visible mesh). No robot support fixtures are introduced.
`--ground box` retains the failed 200 m cuboid contact counterexample;
`--initial_x +/-12.5 --num_envs 1` reproduces the two clone world positions
through initial configuration only, before physics. The default plane preserves
the wheel parameters, commands, 3 mm initial clearance and original joint targets.

Official implementation references read before integration: pinned Arena
`skills/developer/author-environment/SKILL.md` (reuse composition and diagnostics),
[pinned Lab explicit actuator](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/actuators/actuator_pd.py)
(explicit compute returns applied efforts; implicit telemetry alone is insufficient).
The small WheelMotor extension enforces nonfinite rejection and the documented
zero-drive overspeed rule; no SDK or dependency upgrade is introduced.

## Current evidence and limit

See `docs/super-board/runs/issue-28-build-v1/REPORT.md`. Matched single runs at
+12.5 and -12.5 m reproduce each old two-env trajectory exactly through749 ms:
this was world-position-dependent contact with the large cuboid, not clone count,
COM velocity or different initial targets. The native plane removes that contact
asymmetry. The low-level solver mechanism is not identified beyond this controlled
contact-geometry counterexample.

Final one/two-env native diagnostics v16-final-one/v15-final-two exit0:659/659 loaded rolling
samples per environment, measured normal loads and slip, original model/motor,
finite states and expanded selected-reset isolation all pass. Both freebase robots
then lose .300 m height at683 ms; this is explicitly untrained motion, not an RL
policy or sustained balance. Independent QA/Review remain mandatory before #29
can treat the model as accepted. Source tests cannot replace those reviews.
