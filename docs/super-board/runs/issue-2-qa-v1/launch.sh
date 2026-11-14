#!/usr/bin/env bash
set -uo pipefail
root=/home/mmv/isaac_lab_arena/issue2/qa-independent-v1
exec > "$root/native.log" 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$root/native.exit"' EXIT
printf 'TESTED_HEAD=872927d58a1d9f999674f9ce037f0a22ed22cac1\n'
date -u
sha256sum "$root"/source/green_arena/*.py "$root"/source/scripts/*.py
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y CUDA_VISIBLE_DEVICES=0
export ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
export PYTHONUNBUFFERED=1 PYTHONFAULTHANDLER=1 ISAACLAB_ARENA_FORCE_EXIT_ON_COMPLETE=1
export PYTHONPATH="$root/source${PYTHONPATH:+:$PYTHONPATH}"
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 1
timeout --signal=TERM --kill-after=15s 600s .venv/bin/python -u "$root/source/scripts/native_probe.py" --visualizer none --device cuda:0 --kit_args=--/renderer/multiGpu/enabled=false
