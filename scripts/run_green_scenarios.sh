#!/usr/bin/env bash
# Run Green load scenarios on mlrig strictly one at a time. A fall is a result.
# Usage: GREEN_RUN_ROOT=<new dir> run_green_scenarios.sh <case>...
set -uo pipefail
: "${GREEN_RUN_ROOT:?fresh external run directory required}"
[ "$#" -gt 0 ] || { echo 'at least one scenario case required' >&2; exit 64; }
[ ! -e "$GREEN_RUN_ROOT" ] || exit 73
RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$GREEN_RUN_ROOT"
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
export PYTHONPATH="$repo:$RUNTIME" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
status=0
for item in "$@"; do
  run="$GREEN_RUN_ROOT/$item"
  mkdir -p "$run"
  (cd "$run" && timeout --signal=TERM --kill-after=15s 420s "$RUNTIME/.venv/bin/python" -u -m green_diagnostic.scenarios \
    --case "$item" --visualizer none --device cpu > run.log 2>&1)
  code=$?
  printf '%s\n' "$code" > "$run/exit.status"
  if [ "$code" -ne 0 ] || ! python3 -c "import json,sys; sys.exit(bool(json.load(open(sys.argv[1]))['execution_error']))" "$run/result.json"; then
    status=1
    break
  fi
done
printf '%s\n' "$status" > "$GREEN_RUN_ROOT/exit.status"
exit "$status"
