#!/usr/bin/env bash
# On mlrig, from a dedicated tmux session. Pass module options after the run directory.
set -euo pipefail
run_root=${1:?fresh external run directory required}
shift
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
base_freeze=/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114
checkpoint_args=()
shared_motor=false
for arg in "$@"; do
    case "$arg" in --shared-motor|--shared-motor=*) shared_motor=true ;; esac
done
if [[ -f ${GREEN_WBC_FREEZE:-} ]]; then
    if [[ "$shared_motor" == false ]]; then
        checkpoint_args=(--checkpoint "$(realpath -- "$GREEN_WBC_FREEZE")")
    fi
    # The native controller still reads its joint references and command limits from the bundle.
    export GREEN_WBC_FREEZE=${GREEN_WBC_BASE_FREEZE:-$base_freeze}
else
    export GREEN_WBC_FREEZE=${GREEN_WBC_FREEZE:-$base_freeze}
fi
mkdir -- "$run_root"
cd -- "$run_root"
trap 'printf "%s\n" "$?" > exit.status' EXIT
export GREEN_PHYSICS_HANDOFF=${GREEN_PHYSICS_HANDOFF:-/home/mmv/isaac_lab_arena/issue5/runs/original-wbc-proof-r69/physics-handoff.json}
export PYTHONPATH="$repo:$runtime" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONUNBUFFERED=1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
cp -- "$runtime/SOURCE_REVISIONS" runtime-revisions.txt
kit_args="--portable-root ${GREEN_KIT_ROOT:-$PWD/kit} --/persistent/physics/numThreads=4 --/renderer/multiGpu/enabled=false --/renderer/activeGpu=${GREEN_RENDER_GPU:-0}"
cmd=("$runtime/.venv/bin/python" -u -m green_city.run_green_city_77_ --visualizer none --device cpu "--kit_args=$kit_args" "${checkpoint_args[@]}" "$@")
printf '%q ' "${cmd[@]}" > command.txt
printf '\n' >> command.txt
timeout --signal=TERM --kill-after=20s 1800s "${cmd[@]}" > run.log 2>&1
