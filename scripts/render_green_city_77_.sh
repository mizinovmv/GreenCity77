#!/usr/bin/env bash
# Run on mlrig in a dedicated tmux session. Use a fresh external output directory.
set -euo pipefail
run=$(realpath -- "${1:?physics run directory required}")
output=${2:?fresh render directory required}
shift 2
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
mkdir -- "$output"
cd -- "$output"
trap 'printf "%s\n" "$?" > exit.status' EXIT
export PYTHONPATH="$repo:$runtime" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
cp -- "$runtime/SOURCE_REVISIONS" runtime-revisions.txt
cmd=("$runtime/.venv/bin/python" -u -m green_city.render_green_city_77_ "$run" "$PWD" "$@")
printf '%q ' "${cmd[@]}" > command.txt
printf '\n' >> command.txt
timeout --signal=TERM --kill-after=20s 3600s "${cmd[@]}" > run.log 2>&1
