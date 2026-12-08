#!/usr/bin/env bash
# Invoke inside a unique remote tmux session, after inspecting existing jobs.
set -euo pipefail
: "${GREEN_PHYSICS_HANDOFF:?parent validated immutable handoff JSON required}"
: "${GREEN_RUN_ROOT:?external output directory required}"
: "${GREEN_CODE_ROOT:?isolated controller source directory required}"
ARENA_RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
mkdir -p "$GREEN_RUN_ROOT"
mkdir -p "$GREEN_RUN_ROOT/source"
cp -a "$GREEN_CODE_ROOT/green_locomotion" "$GREEN_RUN_ROOT/source/green_locomotion"
cp "$GREEN_PHYSICS_HANDOFF" "$GREEN_RUN_ROOT/physics-handoff.json"
find "$GREEN_RUN_ROOT/source/green_locomotion" -name "*.py" -exec sha256sum {} + > "$GREEN_RUN_ROOT/source.sha256"
cd "$GREEN_RUN_ROOT"
export CUDA_VISIBLE_DEVICES=0
export PYTHONUNBUFFERED=1
export PYTHONPATH="$GREEN_RUN_ROOT/source:$ARENA_RUNTIME${PYTHONPATH:+:$PYTHONPATH}"
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
export ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
printf '%q ' "$ARENA_RUNTIME/.venv/bin/python" -m green_locomotion.run "$@" > command.txt
set +e
"$ARENA_RUNTIME/.venv/bin/python" -u -m green_locomotion.run "$@" > run.log 2>&1
result=$?
printf '%s\n' "$result" > exit.status
exit "$result"
