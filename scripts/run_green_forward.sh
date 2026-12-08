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
cp "${BASH_SOURCE[0]}" "$GREEN_RUN_ROOT/source/run_green_forward.sh"
sha256sum "$GREEN_RUN_ROOT/source/run_green_forward.sh" "$GREEN_RUN_ROOT/resume-manifest.json" "$GREEN_RUN_ROOT/physics-handoff.json" >> "$GREEN_RUN_ROOT/source.sha256"
date -u +%FT%TZ > "$GREEN_RUN_ROOT/start.utc"
cd "$GREEN_RUN_ROOT"
export PYTHONPATH="$GREEN_RUN_ROOT/source:$ARENA_RUNTIME${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
module=green_locomotion.resume_forward
if [[ ${GREEN_FORWARD_MODE:-train} == eval ]]; then
    module=green_locomotion.eval_forward
elif [[ ${GREEN_FORWARD_MODE:-train} != train ]]; then
    exit 64
fi
args=(--resume_manifest "$GREEN_RUN_ROOT/resume-manifest.json" "$@")
printf '%q ' "$ARENA_RUNTIME/.venv/bin/python" -m "$module" "${args[@]}" > command.txt
set +e
"$ARENA_RUNTIME/.venv/bin/python" -u -m "$module" "${args[@]}" > run.log 2>&1 &
job=$!
printf '%s\n' "$job" > pid
wait "$job"
result=$?
date -u +%FT%TZ > end.utc
printf '%s\n' "$result" > exit.status
exit "$result"
