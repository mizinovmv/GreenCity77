#!/usr/bin/env bash
# From a dedicated mlrig tmux session, pass trainer options after the fresh run directory.
set -euo pipefail
run_root=${1:?fresh external run directory required}
shift
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
gpu=${GREEN_TRAIN_GPU:-0}
mkdir -- "$run_root"
cd -- "$run_root"
trap 'printf "%s\n" "$?" > exit.status' EXIT
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
export CUDA_VISIBLE_DEVICES
CUDA_VISIBLE_DEVICES=$(nvidia-smi --id="$gpu" --query-gpu=uuid --format=csv,noheader)
export PYTHONPATH="$repo:$runtime" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
cp -- "$runtime/SOURCE_REVISIONS" runtime-revisions.txt
(cd "$repo" && find green_city green_locomotion green_arena configs scripts/run_green_courier.sh -type f \
  \( -name '*.py' -o -name '*.json' -o -name '*.sh' \) -print0 | sort -z | xargs -0 sha256sum) > source.sha256
kit_args="--portable-root $PWD/kit --/renderer/multiGpu/enabled=false --/renderer/activeGpu=$gpu"
cmd=("$runtime/.venv/bin/python" -u -m green_locomotion.train_courier --visualizer none
     --device cuda:0 "--kit_args=$kit_args" --output "$PWD/model" "$@")
printf '%q ' "${cmd[@]}" > command.txt
printf '\n' >> command.txt
"${cmd[@]}" > train.log 2>&1
