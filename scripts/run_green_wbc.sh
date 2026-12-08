#!/usr/bin/env bash
set -euo pipefail
: "${GREEN_PHYSICS_HANDOFF:?validated external physics handoff required}"
: "${GREEN_RUN_ROOT:?fresh external output directory required}"
: "${GREEN_CODE_ROOT:?snapshot source directory required}"
: "${GREEN_WBC_FREEZE:?frozen authorized original WBC bundle required}"
wall_seconds=${GREEN_WBC_WALL_SECONDS:-600}
[[ "$wall_seconds" =~ ^[0-9]+$ ]] && (( wall_seconds >= 1 && wall_seconds <= 7200 )) || exit 76
ARENA_RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
test ! -e "$GREEN_RUN_ROOT" || exit 73
used=$(nvidia-smi --id=0 --query-gpu=memory.used --format=csv,noheader,nounits)
(( used + 6144 < 20480 )) || exit 75
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
mkdir -p "$GREEN_RUN_ROOT/source"
cp -a "$GREEN_CODE_ROOT/green_locomotion" "$GREEN_RUN_ROOT/source/"
cp "$GREEN_PHYSICS_HANDOFF" "$GREEN_RUN_ROOT/physics-handoff.json"
export GREEN_PHYSICS_HANDOFF="$GREEN_RUN_ROOT/physics-handoff.json"
cp "${BASH_SOURCE[0]}" "$GREEN_RUN_ROOT/source/run_green_wbc.sh"
cp "$GREEN_WBC_FREEZE/provenance.json" "$GREEN_RUN_ROOT/wbc-provenance.json"
find "$GREEN_RUN_ROOT/source" -type f -name '*.py' -exec sha256sum {} + > "$GREEN_RUN_ROOT/source.sha256"
sha256sum "$GREEN_RUN_ROOT/source/run_green_wbc.sh" "$GREEN_RUN_ROOT/physics-handoff.json" "$GREEN_RUN_ROOT/wbc-provenance.json" >> "$GREEN_RUN_ROOT/source.sha256"
date -u +%FT%TZ > "$GREEN_RUN_ROOT/start.utc"
cd "$GREEN_RUN_ROOT"
export PYTHONPATH="$GREEN_RUN_ROOT/source:$ARENA_RUNTIME${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
printf '%q ' "$ARENA_RUNTIME/.venv/bin/python" -m green_locomotion.probe_wbc "$@" > command.txt
set +e
timeout --signal=TERM --kill-after=15s "${wall_seconds}s" "$ARENA_RUNTIME/.venv/bin/python" -u -m green_locomotion.probe_wbc "$@" > run.log 2>&1 &
job=$!
printf '%s\n' "$job" > pid
wait "$job"
result=$?
date -u +%FT%TZ > end.utc
printf '%s\n' "$result" > exit.status
exit "$result"
