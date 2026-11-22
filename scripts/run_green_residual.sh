#!/usr/bin/env bash
# Train the Green residual on mlrig GPU0. Usage: GREEN_RUN_ROOT=<new dir> run_green_residual.sh --iterations N [args]
set -uo pipefail
: "${GREEN_RUN_ROOT:?fresh external run directory required}"
[ ! -e "$GREEN_RUN_ROOT" ] || exit 73
RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$GREEN_RUN_ROOT"
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
export PYTHONPATH="$repo:$RUNTIME" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
cd "$GREEN_RUN_ROOT"
"$RUNTIME/.venv/bin/python" -u -m green_locomotion.train_residual --output "$GREEN_RUN_ROOT/model" --visualizer none --device cuda:0 \
  --kit_args=--/renderer/multiGpu/enabled=false "$@" > train.log 2>&1
code=$?
printf '%s\n' "$code" > exit.status
exit "$code"
