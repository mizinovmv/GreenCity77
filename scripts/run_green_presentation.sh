#!/usr/bin/env bash
# Launch inside a dedicated remote tmux; never reuse another worker's run directory.
set -euo pipefail
: "${GREEN_RUN_ROOT:?fresh external output directory required}"
ARENA_RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
source_root=${GREEN_WBC_SOURCE:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/source}
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ ! -e "$GREEN_RUN_ROOT" ]] || exit 73
used=$(nvidia-smi --id=0 --query-gpu=memory.used --format=csv,noheader,nounits)
(( used + 8192 < 20480 )) || exit 75
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
mkdir -p "$GREEN_RUN_ROOT/source"
cp -a "$source_root/green_locomotion" "$GREEN_RUN_ROOT/source/"
cp -a "$repo/green_presentation" "$GREEN_RUN_ROOT/source/"
cp "$repo/configs/green_presentation.json" "$GREEN_RUN_ROOT/profile.json"
cp "$GREEN_PHYSICS_HANDOFF" "$GREEN_RUN_ROOT/physics-handoff.json"
cp "${BASH_SOURCE[0]}" "$GREEN_RUN_ROOT/source/run_green_presentation.sh"
cp "$GREEN_WBC_FREEZE/provenance.json" "$GREEN_RUN_ROOT/wbc-provenance.json"
export GREEN_PHYSICS_HANDOFF="$GREEN_RUN_ROOT/physics-handoff.json"
export GREEN_PRESENTATION_PROFILE="$GREEN_RUN_ROOT/profile.json"
find "$GREEN_RUN_ROOT/source" -type f -name '*.py' -exec sha256sum {} + > "$GREEN_RUN_ROOT/source.sha256"
sha256sum "$GREEN_RUN_ROOT/profile.json" "$GREEN_RUN_ROOT/physics-handoff.json" "$GREEN_RUN_ROOT/wbc-provenance.json" >> "$GREEN_RUN_ROOT/source.sha256"
export PYTHONPATH="$GREEN_RUN_ROOT/source:$ARENA_RUNTIME"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
cd "$GREEN_RUN_ROOT"
date -u +%FT%TZ > start.utc
args=(--num_envs 2 --zero_seconds 2 --motion_seconds 5 --velocity .5 --native_video --visualizer kit --device cuda:0 --kit_args=--/renderer/multiGpu/enabled=false)
printf '%q ' "$ARENA_RUNTIME/.venv/bin/python" -m green_presentation.capture "${args[@]}" > command.txt
set +e
timeout --signal=TERM --kill-after=15s 1800s "$ARENA_RUNTIME/.venv/bin/python" -u -m green_presentation.capture "${args[@]}" > run.log 2>&1 &
job=$!
printf '%s\n' "$job" > pid
wait "$job"
result=$?
printf '%s\n' "$result" > exit.status
date -u +%FT%TZ > end.utc
exit "$result"
