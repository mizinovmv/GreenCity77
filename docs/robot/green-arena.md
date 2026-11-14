# GreenChallenge Arena embodiment — Build #2

Import `green_arena.embodiment` after AppLauncher; instantiate registered
`green_challenge_joint` through AssetRegistry, then ArenaEnvBuilder.make_registered.
Only the diagnostic Scene adds ground/light. Robot inputs remain immutable v6:
`inputs.py` pins URDF/USD/report, verifies audit.pass and all reported inputs,
outputs and robot-only provenance. Old scenes/policies/runtime are not reused.

Sim6.2 / installed PhysX110.4.4 natively implements NewtonMimicAPI as hard
constraints; installed generatedSchema marks the duplicate legacy API deprecated.
Eight URDF offsets -0.04545 rad are USD -2.604093 degrees. No second degree
conversion or duplicate legacy API is needed. Bindings log axes, frames and signs.
All 106 bodies, 53 DOFs, native masses/COM/full tensors and limits are checked.
URDF effort/velocity values (including leg placeholders 1e7) are preserved, NOT
verified hardware ratings. Controller #5 must declare its simulation caps separately.

Inspect jobs first, then `bash scripts/run_green_robot_smoke.sh` in remote tmux.
Existing pinned runtime, GPU0, unique log/exit/executed-source snapshots under
`/home/mmv/isaac_lab_arena/issue2/logs`; SHA256 is logged before Python starts.
Controller integration must preserve validated dt=0.001, decimation=33,
render_interval=33 and solver iterations=32/4, or revalidate changed settings.
Smoke samples every control step: gravity, contact force, selective reset and
per-joint timed mimic residuals, with unchanged peak threshold <0.05 rad.
PASS: `green-20261114T000149Z-100032.exit=0`, peak0.00989873rad, leader0.04997rad; same-stem `.result.json` stores compact evidence.
Executed snapshot hashes match this checkout:
- embodiment `d32cce0b30db15b7537379eb1c7bd60ea8072735829b2ec47d5987d91aa92954`;
- inputs `94589a92877c512e603310890862fa2db078807aad7fe4f6304d9d37d0956192`;
- smoke `33481a9b7a9f0ebc573bbc9ab812f7da887edb342bf3dacb8d6fea01b31d6c5c`;
- launcher `8fbd3e5b56c5afa36e5ca707daa30506536ffd1a0abaa37938c980a2359cfa78`.
Prior passing r8 `green-20261113T235447Z-94179.exit=0`: dt1/480, solver128/32,
peak0.006227rad; archived source differs from final code. Prior head21b730b
`green-20261113T234512Z-85930.exit=1` peak0.067922rad at dt1/240. All logs retained.
Native gravity drop1.09082m; reset isolation PASS; contact/finite states PASS.
Local: 3 tests; degree/corruption guard mutations fail then pass restored.
This is robot physics evidence; no walking, collection or 100-env claim.
