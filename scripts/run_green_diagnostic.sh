#!/usr/bin/env bash
# Use a dedicated remote tmux. Every run gets an immutable source snapshot.
set -euo pipefail
: "${GREEN_RUN_ROOT:?fresh external run directory required}"
ARENA_RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
[[ ! -e "$GREEN_RUN_ROOT" ]] || exit 73
used=$(nvidia-smi --id=0 --query-gpu=memory.used --format=csv,noheader,nounits)
(( used + 12288 < 22528 )) || exit 75
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
mkdir -p "$GREEN_RUN_ROOT/source"
exec > "$GREEN_RUN_ROOT/launcher.log" 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$GREEN_RUN_ROOT/exit.status"; date -u +%FT%TZ > "$GREEN_RUN_ROOT/end.utc"' EXIT
cp -a "$repo/green_locomotion" "$repo/green_presentation" "$repo/green_diagnostic" "$GREEN_RUN_ROOT/source/"
cp "$repo/configs/green_presentation.json" "$GREEN_RUN_ROOT/profile.json"
cp "$GREEN_PHYSICS_HANDOFF" "$GREEN_RUN_ROOT/physics-handoff.json"
cp "$GREEN_WBC_FREEZE/provenance.json" "$GREEN_RUN_ROOT/wbc-provenance.json"
cp "${BASH_SOURCE[0]}" "$GREEN_RUN_ROOT/source/run_green_diagnostic.sh"
(cd "$ARENA_RUNTIME" && sha256sum -c SOURCE_SHA256SUMS) > "$GREEN_RUN_ROOT/runtime-source-check.log"
if [[ -f "$repo/source-revision.txt" ]]; then cp "$repo/source-revision.txt" "$GREEN_RUN_ROOT/"; fi
cp "$ARENA_RUNTIME/SOURCE_REVISIONS" "$ARENA_RUNTIME/SOURCE_SHA256SUMS" "$GREEN_RUN_ROOT/"
export GREEN_PHYSICS_HANDOFF="$GREEN_RUN_ROOT/physics-handoff.json"
export GREEN_DIAGNOSTIC_PROFILE="$GREEN_RUN_ROOT/profile.json"
find "$GREEN_RUN_ROOT/source" -type f -name '*.py' -exec sha256sum {} + > "$GREEN_RUN_ROOT/source.sha256"
sha256sum "$GREEN_RUN_ROOT/profile.json" "$GREEN_RUN_ROOT/source/run_green_diagnostic.sh" "$GREEN_RUN_ROOT/physics-handoff.json" "$GREEN_RUN_ROOT/wbc-provenance.json" >> "$GREEN_RUN_ROOT/source.sha256"
export PYTHONPATH="$GREEN_RUN_ROOT/source:$ARENA_RUNTIME"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
cd "$GREEN_RUN_ROOT"
date -u +%FT%TZ > start.utc
module=green_diagnostic.run
[[ ${GREEN_DIAGNOSTIC_MODE:-green} != reference ]] || module=green_diagnostic.reference
printf '%q ' "$ARENA_RUNTIME/.venv/bin/python" -m "$module" "$@" > command.txt
nvidia-smi --query-gpu=timestamp,uuid,memory.used,utilization.gpu --format=csv -l 5 > gpu.csv &
monitor_pid=$!
set +e
timeout --signal=TERM --kill-after=15s 2400s "$ARENA_RUNTIME/.venv/bin/python" -u -m "$module" "$@" > run.log 2>&1 &
job=$!
printf '%s\n' "$job" > pid
wait "$job"
result=$?
kill "$monitor_pid"
wait "$monitor_pid" 2>/dev/null
printf '%s\n' "$result" > exit.status
date -u +%FT%TZ > end.utc
exit "$result"
