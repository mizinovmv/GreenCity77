#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 2
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y CUDA_VISIBLE_DEVICES=""
q=/home/mmv/isaac_lab_arena/issue14/qa-v2
src=/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf
.venv/bin/python -u "$q/import_green_robot.py" "$src" "$q/fresh" > "$q/fresh.log" 2>&1
printf '%s\n' "$?" > "$q/fresh.exit"
.venv/bin/python -u "$q/failure.py" "$src" "$q/failure" > "$q/failure.log" 2>&1
printf '%s\n' "$?" > "$q/failure.exit"
.venv/bin/python -u "$q/disabled_joint.py" "$src" "$q/disabled-joint" > "$q/disabled-joint.log" 2>&1
printf '%s\n' "$?" > "$q/disabled-joint.exit"
