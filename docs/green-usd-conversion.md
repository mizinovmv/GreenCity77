# Green URDF → USD, issue #14

Run with the existing mlrig venv; install nothing. Input URDF and sibling provenance/meshes are immutable and fingerprinted by the command. Choose a **new**, external output directory on every run. Inspect jobs/GPU use first; never stop issue #1's smoke.

Create a dedicated remote launch script, substitute absolute paths, check `bash -n`, then launch it with `tmux new-session -d -s green-import-<run> 'bash /absolute/launch.sh'`:

```bash
#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
out=/home/mmv/isaac_lab_arena/issue14/NEW_RUN
.venv/bin/python /absolute/scripts/import_green_robot.py /home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf "$out" > "$out.log" 2>&1
status=$?
if [ "$status" -eq 0 ]; then
  (cd "$out" && test -s conversion.json && test -s audit.pass && python3 -c 'import hashlib,json,pathlib,re,sys; r=pathlib.Path("conversion.json").read_bytes(); d=pathlib.Path("audit.pass").read_text().strip(); sys.exit(0 if re.fullmatch("[0-9a-f]{64}", d) and hashlib.sha256(r).hexdigest()==d and json.loads(r)["audit"]["status"]=="passed" else 1)') || status=1
fi
printf '%s\n' "$status" > "$out.exit"
```

Success requires **all three**: exit 0, complete `conversion.json` with `audit.status=passed`, and matching `audit.pass` report digest. Kit shutdown previously masked exceptions: v3 exited 0 with a collision audit traceback and no report. The command now prints failures and exits 1 before Kit teardown; v4 proves this on a genuine joint-frame audit failure.

Historical v6 conversion (data independently confirmed; audit gaps repaired below): `/home/mmv/isaac_lab_arena/issue14/audited-v6/green_arena/green_arena.usda`; own tmux `green-audited-v6-issue14`, launcher `run14v6.sh`, log `audited-v6.log`, exit `audited-v6.exit=0`. Report SHA256: `88c43ea6434dd6b9f38616a603a62c25375a22d4ed17f3b3ce1023494ebd2e59`; interface USD SHA256: `a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88`. Full input/output hashes, command, script hash, package versions and importer options remain in that report, outside Git.

Importer `isaacsim.asset.importer.urdf` **3.11.12**, Sim **6.2.0.0**, Lab package **28.0.0** (source VERSION **3.0.0**), Arena **0.3.0**, Torch **2.11.0+cu130**. Minimal Kit loads importer dependencies with renderer/window/registry disabled. No fixed-joint/mesh merging, density override, world fixation, visual-derived collisions or drive overrides. The importer emits layered USD; we explicitly select neutral `Physics=physics` (otherwise geometry alone is composed).

Audit: **106 links, 105 joints, 132 meshes, 58 enabled collisions, 12 authored mimic relations**, all dependencies resolved; root is dynamic and free. Mass/COM/full inertia reconstructed from principal axes, joint body/frame/axis/position/effort/velocity/position limits and collision type/bounds are compared to URDF. Effective collision enablement, active/defined/loaded geometry and mesh topology are required, including proxies. Authored mass/length/up-axis metadata must be present (kg=1, metres=1, Z-up). Mimic schema, exact target, multiplier and offset are compared for every joint; unexpected mimics are rejected, and angular offsets convert radians to degrees. Float32 tolerance: relative `2e-5`, inertia absolute `2e-6 × max tensor component`, floor `1e-15`; joint rotation `5e-6`; collision bounds `5e-6 m`. No physical parameters are rewritten to meet tolerances.

The v3 collision failure was an incomplete traversal, not decomposition or missing geometry: `left_ankle_roll_link` retains its box plus STL mesh inside an instance proxy. Strict counts remain; the report maps each source collision index/type/geometry to the actual USD prim and both bounds in link coordinates. For that mesh both bounds are `[-0.0858066753,-0.0537858866,-0.0450653322]` to `[0.1972936988,0.0530805290,0.0296969805]` metres.

Local checks: `python3 -m py_compile scripts/import_green_robot.py tests/test_import_green_robot.py`; `python3 -m unittest discover -s tests -p test_import_green_robot.py`. Actual USD corruption tests run with `GREEN_IMPORT_USD=<USD>` and `GREEN_IMPORT_URDF=<URDF>` using the pinned venv and `python tests/test_import_green_robot.py` in own remote tmux/log/exit. The rebuild retains disabled/proxy collision, invalid topology, missing/changed physical units, missing/extra/changed mimic fields and radian-to-degree offset regressions, plus the original tests. All mutations use copies. The shell gate rejects missing-both, empty files, malformed digests/JSON and a matching digest for a failed audit. See [rebuild evidence](super-board/runs/issue-14-build-v2/REPORT.md) for fresh conversion, red/green probes and current runtime results.

This is authored-asset conversion evidence. Importer warnings about missing drive gains are retained, not filled with guessed controls. PhysX/Newton runtime behavior, mimic dynamics, Arena embodiment/registration, reset, locomotion, collection and 100 environments remain untested and belong to #2/other cards. PR #11 remains open; this work does not approve its merge.

Upstream consulted: [pinned Lab converter](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/sim/converters/urdf_converter.py) (exact importer API), installed 3.11.12 `config.py`/`converter.py` (tri-state base/options), [official importer docs](https://docs.isaacsim.omniverse.nvidia.com/latest/importer_exporter/ext_isaacsim_asset_importer_urdf.html) (extension identity), pinned Arena `AGENTS.md` and `skills/developer/author-environment/SKILL.md` (integration validation belongs to its runtime).
