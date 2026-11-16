#!/usr/bin/env bash
# Dedicated remote tmux only. Never overwrite an earlier run.
set -euo pipefail
: "${GREEN_RUN_ROOT:?fresh external directory required}"
wall_seconds=${GREEN_WHEEL_WALL_SECONDS:-900}
[[ "$wall_seconds" =~ ^[0-9]+$ ]] && (( wall_seconds >= 60 && wall_seconds <= 2400 )) || exit 64
entrypoint=${GREEN_WHEEL_ENTRYPOINT:-green_wheels.train}
[[ "$entrypoint" == green_wheels.train || "$entrypoint" == green_wheels.diagnose || "$entrypoint" == green_wheels.velocity_bench ]] || exit 64
runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ ! -e "$GREEN_RUN_ROOT" ]] || exit 73
used=$(nvidia-smi --id=0 --query-gpu=memory.used --format=csv,noheader,nounits)
(( used + 12288 < 22528 )) || exit 75
mkdir -p "$GREEN_RUN_ROOT/source/configs" "$GREEN_RUN_ROOT/source/scripts"
exec > "$GREEN_RUN_ROOT/launcher.log" 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$GREEN_RUN_ROOT/exit.status"; date -u +%FT%TZ > "$GREEN_RUN_ROOT/end.utc"' EXIT
for package in green_wheels green_arena green_diagnostic green_presentation; do cp -a "$repo/$package" "$GREEN_RUN_ROOT/source/"; done
cp "$repo/configs/green_wheels.json" "$repo/configs/green_presentation.json" "$GREEN_RUN_ROOT/source/configs/"
cp "${BASH_SOURCE[0]}" "$GREEN_RUN_ROOT/source/scripts/"
(cd "$runtime" && sha256sum -c SOURCE_SHA256SUMS) > "$GREEN_RUN_ROOT/runtime-source-check.log"
cp "$runtime/SOURCE_REVISIONS" "$GREEN_RUN_ROOT/"
find "$GREEN_RUN_ROOT/source" -type f ! -path '*/__pycache__/*' -exec sha256sum {} + > "$GREEN_RUN_ROOT/source.sha256"
export GREEN_WHEEL_PROFILE="$GREEN_RUN_ROOT/source/configs/green_wheels.json"
export GREEN_VIDEO_PROFILE="$GREEN_RUN_ROOT/source/configs/green_presentation.json"
export PYTHONPATH="$GREEN_RUN_ROOT/source:$runtime"
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
cd "$GREEN_RUN_ROOT"
date -u +%FT%TZ > start.utc
printf '%q ' "$runtime/.venv/bin/python" -u -m "$entrypoint" "$@" > command.txt
timeout --signal=TERM --kill-after=15s "${wall_seconds}s" "$runtime/.venv/bin/python" -u -m "$entrypoint" "$@" > run.log 2>&1 &
job=$!
printf '%s\n' "$job" > pid
set +e
wait "$job"
status=$?
exit "$status"
