#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 2
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y CUDA_VISIBLE_DEVICES=""
q=/home/mmv/isaac_lab_arena/issue14/qa-v2
src=/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf
old=/home/mmv/isaac_lab_arena/issue14/audited-v6/green_arena/green_arena.usda
fresh=/home/mmv/isaac_lab_arena/issue14/rebuild-v2/fresh/green_arena/green_arena.usda
.venv/bin/python -u "$q/probe.py" "$q/red-import14.py" "$src" "$old" "$q/red-summary.json" > "$q/red.log" 2>&1
printf '%s\n' "$?" > "$q/red.exit"
.venv/bin/python -u "$q/probe.py" "$q/import_green_robot.py" "$src" "$old" "$q/green-v6-summary.json" > "$q/green-v6.log" 2>&1
printf '%s\n' "$?" > "$q/green-v6.exit"
.venv/bin/python -u "$q/probe.py" "$q/import_green_robot.py" "$src" "$fresh" "$q/green-fresh-summary.json" > "$q/green-fresh.log" 2>&1
printf '%s\n' "$?" > "$q/green-fresh.exit"
.venv/bin/python -u "$q/edge_probe.py" "$q/import_green_robot.py" "$src" "$fresh" "$q/edges-summary.json" > "$q/edges.log" 2>&1
printf '%s\n' "$?" > "$q/edges.exit"
