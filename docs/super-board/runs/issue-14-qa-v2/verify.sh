#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 2
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y CUDA_VISIBLE_DEVICES=""
q=/home/mmv/isaac_lab_arena/issue14/qa-v2
src=/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf
old=/home/mmv/isaac_lab_arena/issue14/audited-v6/green_arena/green_arena.usda
fresh=/home/mmv/isaac_lab_arena/issue14/rebuild-v2/fresh/green_arena/green_arena.usda
export GREEN_IMPORT_URDF="$src" GREEN_IMPORT_USD="$q/fresh/green_arena/green_arena.usda"
.venv/bin/python -u "$q/code/tests/test_import_green_robot.py" > "$q/runtime-tests.log" 2>&1
printf '%s\n' "$?" > "$q/runtime-tests.exit"
.venv/bin/python -u "$q/probe.py" "$q/import_green_robot.py" "$src" "$GREEN_IMPORT_USD" "$q/own-fresh-summary.json" > "$q/own-fresh.log" 2>&1
printf '%s\n' "$?" > "$q/own-fresh.exit"
.venv/bin/python -u "$q/witness_probe.py" "$q/import_green_robot.py" "$src" "$q/disabled-joint/green_arena/green_arena.usda" "$q/witness-summary.json" > "$q/witness.log" 2>&1
printf '%s\n' "$?" > "$q/witness.exit"
