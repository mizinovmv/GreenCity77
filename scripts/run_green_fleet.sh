#!/usr/bin/env bash
# Usage: GREEN_RUN_ROOT=<fresh directory> scripts/run_green_fleet.sh [arguments]
set -uo pipefail
: "${GREEN_RUN_ROOT:?fresh external run directory required}"
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
assets=/home/mmv/isaac_lab_arena/city-assets/port-lazurny-alize/view-9
visualizer=none
gpu=0
time_limit=(timeout --signal=TERM --kill-after=15s 600s)
for arg in "$@"; do
    if [[ $arg == --show ]]; then
        visualizer=kit
        gpu=1
    elif [[ $arg == --repeat ]]; then
        time_limit=()
    fi
done
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
export CUDA_VISIBLE_DEVICES=$(nvidia-smi -i "$gpu" --query-gpu=uuid --format=csv,noheader)
export PYTHONPATH="$repo:$runtime" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
mkdir "$GREEN_RUN_ROOT" || exit 73
cd "$GREEN_RUN_ROOT" || exit 73
kit_args="--/persistent/physics/numThreads=4"
if [[ $visualizer == kit ]]; then
    export DISPLAY=${DISPLAY:-:1} XAUTHORITY=${XAUTHORITY:-/run/user/1000/gdm/Xauthority}
    portable=${GREEN_FLEET_KIT_ROOT:-$PWD/kit}
    kit_args+=" --portable-root $portable --/renderer/multiGpu/enabled=false --/renderer/activeGpu=1"
    kit_args+=" --/app/window/fullscreen=true --/persistent/app/viewport/noPadding=true"
fi
"${time_limit[@]}" "$runtime/.venv/bin/python" -u -m green_city.run_fleet \
    --assets "$assets" --visualizer "$visualizer" --device cpu --kit_args="$kit_args" "$@" >run.log 2>&1
code=$?
printf '%s\n' "$code" > exit.status
exit "$code"
