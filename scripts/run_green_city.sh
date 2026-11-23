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
module=${GREEN_CITY_MODULE:-green_city.run_slice}
timeout --signal=TERM --kill-after=15s 600s "$RUNTIME/.venv/bin/python" -u -m "$module" --profile "$1" "${@:2}" --visualizer "${GREEN_CITY_VISUALIZER:-none}" --device cpu --kit_args=--/persistent/physics/numThreads=2 > run.log 2>&1
code=$?
if [[ "$code" == 0 && "$module" == green_telemetry.run_trace ]]; then
    # Kit can exit with zero while shutting down, including after a Python error.
    "$RUNTIME/.venv/bin/python" -c '
import json
from pathlib import Path

report = json.loads(Path("result.json").read_text())
if report.get("execution_error") or report.get("valid") is not True:
    detail = report.get("execution_error") or report.get("errors")
    raise SystemExit(f"Trace failed: {detail}")
' >> run.log 2>&1
    code=$?
fi
if [[ "$code" == 0 && "$module" == green_game.play && ! -s result.json ]]; then
    printf 'No game episode result was recorded\n' >> run.log
    code=1
fi
printf '%s\n' "$code" > exit.status
exit "$code"
