#!/usr/bin/env bash
# Use a unique remote tmux session after inspecting existing GPU0 jobs.
set -euo pipefail
: "${GREEN_PHYSICS_HANDOFF:?validated immutable physics handoff required}"
: "${GREEN_RUN_ROOT:?new external output directory required}"
: "${GREEN_CODE_ROOT:?isolated controller source directory required}"
: "${GREEN_RESUME_MANIFEST:?OWN full-Green checkpoint manifest required}"
ARENA_RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
test ! -e "$GREEN_RUN_ROOT" || exit 73
used=$(nvidia-smi --id=0 --query-gpu=memory.used --format=csv,noheader,nounits)
(( used + 4096 <= 20480 )) || exit 75
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
mkdir -p "$GREEN_RUN_ROOT/source"
cp -a "$GREEN_CODE_ROOT/green_locomotion" "$GREEN_RUN_ROOT/source/"
cp "$GREEN_RESUME_MANIFEST" "$GREEN_RUN_ROOT/resume-manifest.json"
cp "$GREEN_PHYSICS_HANDOFF" "$GREEN_RUN_ROOT/physics-handoff.json"
export GREEN_PHYSICS_HANDOFF="$GREEN_RUN_ROOT/physics-handoff.json"
find "$GREEN_RUN_ROOT/source" -name '*.py' -exec sha256sum {} + > "$GREEN_RUN_ROOT/source.sha256"
cd "$GREEN_RUN_ROOT"
export PYTHONPATH="$GREEN_RUN_ROOT/source:$ARENA_RUNTIME${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
args=(--resume_manifest "$GREEN_RUN_ROOT/resume-manifest.json" "$@")
printf '%q ' "$ARENA_RUNTIME/.venv/bin/python" -m green_locomotion.resume_standing "${args[@]}" > command.txt
set +e
"$ARENA_RUNTIME/.venv/bin/python" -u -m green_locomotion.resume_standing "${args[@]}" > run.log 2>&1 &
job=$!
printf '%s\n' "$job" > pid
wait "$job"
result=$?
printf '%s\n' "$result" > exit.status
exit "$result"
