#!/usr/bin/env bash
# Run the Green capability matrix on mlrig. A fall is a result; a tool error is recorded per case.
# Usage: GREEN_RUN_ROOT=<new dir> run_green_capability.sh <real-v1|config> <workers> [case...]
set -uo pipefail
: "${GREEN_RUN_ROOT:?fresh external run directory required}"
[ "$#" -ge 2 ] || { echo 'usage: run_green_capability.sh <real-v1|config> <workers> [case...]' >&2; exit 64; }
[ ! -e "$GREEN_RUN_ROOT" ] || exit 73
PROFILE=$1 WORKERS=$2
shift 2
RUNTIME=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$GREEN_RUN_ROOT"
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114}
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --id=0 --query-gpu=uuid --format=csv,noheader)
export PYTHONPATH="$repo:$RUNTIME" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
export GREEN_RUN_ROOT PROFILE RUNTIME
[ "$#" -gt 0 ] || set -- $(python3 -c "import ast,math,sys; t=ast.parse(open(sys.argv[1]).read()); ns={'math':math}; [exec(compile(ast.Module([n],[]),'c','exec'),ns) for n in t.body if (isinstance(n,ast.Assign) and getattr(n.targets[0],'id','') in ('JOINT_GROUPS','LEG_LINK_M')) or (isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Tuple) and n.targets[0].elts[0].id=='LEG_LINK_M') or (isinstance(n,ast.FunctionDef) and n.name=='catalog')]; print(' '.join(ns['catalog']()))" "$repo/green_diagnostic/capability.py")
one() {
  run="$GREEN_RUN_ROOT/$1"
  mkdir -p "$run"
  (cd "$run" && timeout --signal=TERM --kill-after=15s 420s "$RUNTIME/.venv/bin/python" -u -m green_diagnostic.capability \
    --case "$1" --profile "$PROFILE" ${GREEN_CAPABILITY_ARGS:-} --visualizer none --device cpu > run.log 2>&1)
  printf '%s\n' "$?" > "$run/exit.status"
}
export -f one
printf '%s\n' "$@" | xargs -P "$WORKERS" -I{} bash -c 'one "$1"' _ {}
printf '0\n' > "$GREEN_RUN_ROOT/exit.status"
