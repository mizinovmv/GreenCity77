#!/usr/bin/env bash
set -uo pipefail
runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
logs=/home/mmv/isaac_lab_arena/issue2/logs
mkdir -p "$logs"
run="green-$(date -u +%Y%m%dT%H%M%SZ)-$$"
exec >"$logs/$run.log" 2>&1
printf '%s\n' "$run" > "$logs/latest"
mkdir -p "$logs/$run.source/green_arena" "$logs/$run.source/scripts"
cp "$repo/green_arena/"*.py "$logs/$run.source/green_arena/"
cp "$repo/scripts/smoke_green_arena.py" "$repo/scripts/run_green_robot_smoke.sh" "$logs/$run.source/scripts/"
repo="$logs/$run.source"
sha256sum "$repo/green_arena/"*.py "$repo/scripts/"*
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y CUDA_VISIBLE_DEVICES=0
export ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
export PYTHONUNBUFFERED=1 PYTHONFAULTHANDLER=1 ISAACLAB_ARENA_FORCE_EXIT_ON_COMPLETE=1
export PYTHONPATH="$repo${PYTHONPATH:+:$PYTHONPATH}"
cd "$runtime" || exit 1
timeout --signal=TERM --kill-after=15s 600s .venv/bin/python -u "$repo/scripts/smoke_green_arena.py" \
  --visualizer none --device cuda:0 "$@" --kit_args=--/renderer/multiGpu/enabled=false
status=$?
printf '%s\n' "$status" > "$logs/$run.exit"
exit "$status"
