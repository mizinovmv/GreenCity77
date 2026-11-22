#!/usr/bin/env bash
# Run the street slice on mlrig. Usage: GREEN_RUN_ROOT=<new dir> run_green_city.sh <simplified|base|detailed> [--checks]
set -uo pipefail
: "${GREEN_RUN_ROOT:?fresh external run directory required}"
[ ! -e "$GREEN_RUN_ROOT" ] || exit 73
RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$GREEN_RUN_ROOT"
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id="${GREEN_CITY_GPU:-1}" --query-gpu=uuid --format=csv,noheader)
export PYTHONPATH="$repo:$RUNTIME" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
cd "$GREEN_RUN_ROOT"
timeout --signal=TERM --kill-after=15s 600s "$RUNTIME/.venv/bin/python" -u -m "${GREEN_CITY_MODULE:-green_city.run_slice}" --profile "$1" "${@:2}" --visualizer none --device cpu --kit_args=--/persistent/physics/numThreads=2 > run.log 2>&1
code=$?
printf '%s\n' "$code" > exit.status
exit "$code"
