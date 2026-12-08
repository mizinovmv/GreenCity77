#!/usr/bin/env bash
# Train the unified Green policy (#94) on mlrig, starting from the original Green network.
# Check running jobs first, then start it in a unique remote tmux session:
#   tmux new-session -d -s green-train-NEW \
#     'GREEN_RUN_ROOT=/home/mmv/isaac_lab_arena/issue94/train-NEW bash <repo>/scripts/run_green_training.sh --iterations 50'
# Trainer options: --iterations N or --evaluate CONTROLS (no learning), --num_envs 100|512|1024|2048, --seed S, --resume <checkpoint.pt>.
# Optional environment: GREEN_TRAIN_GPU_INDEX (default 0), GREEN_TRAIN_WALL_SECONDS (time limit), GREEN_TRAIN_GPU_MIB (expected GPU memory, default 16000),
# GREEN_TRAIN_MIN_DISK_GB (default 20), GREEN_PHYSICS_HANDOFF, GREEN_WBC_FREEZE.
# The run directory receives command.txt, source.sha256, start.utc, pid, train.log, end.utc and exit.status.
set -uo pipefail

usage() { sed -n '2,9p' "$0" >&2; }
fail() { echo "run_green_training: $2" >&2; exit "$1"; }

: "${GREEN_RUN_ROOT:?fresh external run directory required}"
[ "$#" -gt 0 ] || { usage; exit 64; }
for arg in "$@"; do
  case $arg in
    -h|--help) usage; exit 0 ;;
    --output|--output=*|--device|--device=*|--visualizer|--visualizer=*) fail 64 "$arg is set by the launcher" ;;
  esac
done
case " $* " in *' --iterations '*|*' --iterations='*|*' --evaluate '*|*' --evaluate='*) ;;
  *) fail 64 '--iterations N or --evaluate CONTROLS is required' ;; esac
[ ! -e "$GREEN_RUN_ROOT" ] || fail 73 "$GREEN_RUN_ROOT already exists; use a new directory"

RUNTIME=${GREEN_ARENA_RUNTIME:-/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main}
PYTHON=$RUNTIME/.venv/bin/python
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
[ -x "$PYTHON" ] || fail 69 "runtime python not found: $PYTHON"
[ -f "$GREEN_PHYSICS_HANDOFF" ] || fail 66 "physics handoff not found: $GREEN_PHYSICS_HANDOFF"
[ -f "$GREEN_WBC_FREEZE/body_latest.onnx" ] || fail 66 "original Green network not found in $GREEN_WBC_FREEZE"

# Check that the selected GPU has room for this job.
gpu_index=${GREEN_TRAIN_GPU_INDEX:-0}
[[ $gpu_index =~ ^[0-9]+$ ]] || fail 64 'GREEN_TRAIN_GPU_INDEX must be a GPU index'
read -r gpu_uuid gpu_used gpu_total < <(nvidia-smi --id="$gpu_index" --query-gpu=uuid,memory.used,memory.total \
  --format=csv,noheader,nounits | tr -d ',') || fail 69 'nvidia-smi failed'
need=${GREEN_TRAIN_GPU_MIB:-16000}
[ $((gpu_used + need)) -le "$gpu_total" ] || fail 75 "GPU$gpu_index busy: ${gpu_used}/${gpu_total} MiB used, ${need} MiB needed"
parent=$(dirname -- "$GREEN_RUN_ROOT")
mkdir -p "$parent"
free_gb=$(df -P -BG "$parent" | awk 'NR==2 {sub("G", "", $4); print $4}')
[ "$free_gb" -ge "${GREEN_TRAIN_MIN_DISK_GB:-20}" ] || fail 75 "only ${free_gb} GB free in $parent"

mkdir -p "$GREEN_RUN_ROOT" || fail 73 "cannot create $GREEN_RUN_ROOT"
cd "$GREEN_RUN_ROOT" || exit 73
(cd "$repo" && find green_train green_locomotion green_arena configs scripts/run_green_training.sh -type f \
  \( -name '*.py' -o -name '*.json' -o -name '*.sh' \) -print0 | sort -z | xargs -0 sha256sum) > source.sha256
git -C "$repo" rev-parse HEAD > source.commit 2>/dev/null || echo 'not a git checkout' > source.commit
cp "$GREEN_PHYSICS_HANDOFF" physics-handoff.json

export CUDA_VISIBLE_DEVICES=$gpu_uuid
export PYTHONPATH="$repo:$RUNTIME" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
command=("$PYTHON" -u -m green_train.train --output "$GREEN_RUN_ROOT/model" --visualizer none --device cuda:0
  --kit_args=--/renderer/multiGpu/enabled=false "$@")
if [ -n "${GREEN_TRAIN_WALL_SECONDS:-}" ]; then
  command=(timeout --signal=TERM --kill-after=60s "$GREEN_TRAIN_WALL_SECONDS" "${command[@]}")
fi
printf '%q ' "${command[@]}" > command.txt
date -u +%FT%TZ > start.utc
"${command[@]}" > train.log 2>&1 &
child=$!
printf '%s\n' "$child" > pid
trap 'kill -TERM "$child" 2>/dev/null' INT TERM
wait "$child"
code=$?
# A signal interrupts the first wait; wait again so exit.status holds the trainer's own result.
if kill -0 "$child" 2>/dev/null; then wait "$child"; code=$?; fi
date -u +%FT%TZ > end.utc
printf '%s\n' "$code" > exit.status
exit "$code"
