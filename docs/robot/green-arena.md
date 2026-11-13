# GreenChallenge embodiment — Build #2

`green_arena.embodiment` registers `green_challenge_joint` using Arena's
`register_asset` / `EmbodimentBase`. Import after AppLauncher startup, then
instantiate via `AssetRegistry` and compose with `IsaacLabArenaEnvironment` /
`ArenaEnvBuilder`. Ground and light belong only to the diagnostic scene.

Inputs are immutable audited-v6 from issue #14. `green_arena/inputs.py` pins
URDF, interface USD and conversion report SHA256; before spawn it verifies
`audit.pass`, every original input/mesh and every converted output in the
pinned report. Provenance is its checked input `provenance.json`, originating
only from GreenChallenge robot assets in the old project's `green_open_source`.
No scene, policy, runtime, mesh or simulation output is committed here.

PhysX receives 12 native mimic constraints in the transient stage; the source
USD is unchanged. URDF coefficients become negative gearing and degree-valued
negative offset. Passive dependent joints have no PD drive. The 41 leader
position actions preserve the configured joint order. Source effort/velocity
limits remain finite; no joint, mass, inertia, gravity or free base is removed.
The minimal smoke uses dt=1/240, decimation=8, solver iterations=128/32.

On mlrig, copy this checkout to an isolated directory, inspect tmux/PIDs first,
then run `bash scripts/run_green_robot_smoke.sh` in its own remote tmux session.
It uses the existing pinned runtime, GPU1, EULA flags, unbuffered faulthandler,
a 600-second deadline and unique `/home/mmv/isaac_lab_arena/issue2/logs/green-*`
`.log`/`.exit` artifacts. Read `logs/latest`, its exit artifact and process state
before any retry. No installation or version change is performed.

Actual current-code run: `green-20261113T234512Z-85930`.
Arena builds and resets two independent environments with 106 native bodies
and all 53 movable DOFs. Native mass, COM, full inertia tensors, position and
effort limits match URDF within Float32 tolerances. Both free roots drop
1.1079 m under gravity. Reset of environment 0 restores its default root and
leaves environment 1's root and joint state unchanged.

**Physics acceptance remains failing.** Current run's `.exit=1`: finger
leader moves 0.05001/0.04971 rad, but peak native mimic residual is 0.06792 rad
(required <0.05), after contact. Final pelvis heights 0.11092/0.08875 m
indicate ground support but cannot waive the mimic failure. At 32/8 iterations,
`green-20261113T234321Z-84990.exit=1` had 0.1501 rad error; default-rate
smoke had 0.3235 rad. Keep #2 in Building; no QA/Done, walking or
factory/100-environment claim. Further native solver/contact convergence is
needed before accepting mimic dynamics; the residual threshold is unchanged.

Executed source SHA256 matches this checkout:
- embodiment: `8c4712096f09a689f03c5a91ef311b80b30aeea4cb2bf688a004473b1acea266`;
- smoke: `9042ab6aa1e29eae92e0981f18e5d08cfa1a329b5cd556c7473533d78b810f5b`.

Local checks: Python compilation, shell syntax, two behavioral unit tests;
hash corruption test also fails when its guard is removed and passes restored.
Reference: maintained Arena `gr1t2` joint embodiment; reused Arena registration,
builder and Lab reset event, with a PhysX spawn extension for missing mimics.
