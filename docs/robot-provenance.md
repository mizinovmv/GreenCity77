# Green robot asset preparation — issue #10

Real mlrig run, 2026-11-13 UTC; remote host clock displayed 2026-11-14.
Source: `/home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source`.
Artifact for #2: `/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf`.
Full audit: sibling `provenance.json` (all source/mesh hashes, exact 105 joint names/types,
106 link inertial XML records including origins, total mass and semantic comparison).
Its SHA-256 is `a61fd824cc386906c4e1fed7128309a6382a83f365df5924707af600ded26335`.
Source URDF SHA-256: `c6068977d0701eb9a1fdd5c8e4344d92b26f136737ac6f87e15787e88d2e8852`.
Prepared URDF SHA-256: `f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2`.

105 retained joints: 53 revolute, 52 fixed; 103 unique meshes; 106 links/inertials.
Total mass 80.82813888 kg; all masses finite and positive; no nonfinite or
non-positive-definite inertia tensors found. This does not establish physical realism.
All XML semantics were compared after exactly these allowed changes: resolve mesh
filenames relative to the copied asset; remove empty `world` and identity
`floating_base_joint` from world to root. The remaining unique root is `root`.
Axes, limits, mimic, inertial origins/tensors, collision and visual geometry remain intact.
The source's `pelvis_fixed` remains; it joins robot links and does not fix root to the floor.

Commands (run from `/home/mmv/isaac_lab_arena/issue10-scripts` on mlrig):
```bash
python3 prepare_green_robot.py /home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source /home/mmv/isaac_lab_arena/robot_assets/green
cat prepare.exit prepare.log
```
The executed script SHA-256 matches local: `fe1f63725c04c6cbf4538c4bbbfe6b7b7e34e61169b2a5f50145092d89ee8092`.
The run used remote tmux `green-assets-issue10`; `prepare.exit` is **0**.
An independent second full source SHA-256 inventory matched `source_files_sha256`.
Only the script and launcher crossed SSH; meshes were copied locally, never committed.
Only original URDF and referenced meshes are copied, excluding unrelated old code.
Linux `renameat2(RENAME_NOREPLACE)` publishes the verified staging directory atomically.

Local checks: `python3 -m unittest discover -s tests -v` (7 tests), `python3 -m py_compile scripts/prepare_green_robot.py tests/test_prepare_green_robot.py`.
The old script failed copy-error cleanup, unsafe-path/symlink and asset-only-copy cases.
Missing meshes, unexpected world joints, existing/racing destinations also have coverage.
This is standalone structural preparation. Isaac Sim import, gravity/contact, walking,
collection and isolation of 100 environments remain unverified here and belong to #2/#5.
