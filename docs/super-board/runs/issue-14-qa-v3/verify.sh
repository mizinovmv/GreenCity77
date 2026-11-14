#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 2
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y CUDA_VISIBLE_DEVICES=""
q=/home/mmv/isaac_lab_arena/issue14/qa-v3-independent
.venv/bin/python -u "$q/probe.py" "$q/fixed.py" /home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf "$q/fresh/green_arena/green_arena.usda" "$q/own-fresh.json" > "$q/own-fresh.log" 2>&1
printf '%s\n' "$?" > "$q/own-fresh.exit"
.venv/bin/python -u "$q/manifest.py" "$q" > "$q/manifest.log" 2>&1
printf '%s\n' "$?" > "$q/manifest.exit"
