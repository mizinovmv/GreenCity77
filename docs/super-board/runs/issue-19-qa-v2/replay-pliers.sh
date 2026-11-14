#!/usr/bin/env bash
set -euo pipefail
snapshot=/home/mmv/isaac_lab_arena/issue19/qa-v2-2dd9435-pliers
exec > "$snapshot/run.log" 2>&1
trap 'status=$?; echo "$status" > "$snapshot/run.exit"; sha256sum "$snapshot/run.log" "$snapshot"/output/*.json "$snapshot"/output/*.jsonl > "$snapshot/result.sha256" 2>/dev/null || true' EXIT
echo $$ > "$snapshot/launcher.pid"
export HEADLESS=1 CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
export PYTHONPATH="$snapshot/source:/home/mmv/isaac_lab_arena/issue4/r12/source:/home/mmv/isaac_lab_arena/issue4/r12/deps/robot:/home/mmv/isaac_lab_arena/issue4/r12/deps/scene:/home/mmv/isaac_lab_arena/issue4/r12/deps/oracle"
cd "$snapshot"
find source -name '*.py' -type f -exec sha256sum {} + > SOURCE_SHA256SUMS
runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
"$runtime/.venv/bin/python" -m unittest discover -s "$snapshot/source/tests" -p "test_green*.py" -v > "$snapshot/tests.log" 2>&1
cd "$runtime"
timeout --signal=TERM --kill-after=15 585 .venv/bin/python -u "$snapshot/source/scripts/probe_green_contact.py" --candidate --mode palm --steps 200 --bench-clear-setup --tool-y .22 --finger-damping .01 --finger-armature-scale 4 --drive-reference /home/mmv/isaac_lab_arena/issue19/r21-drive-audit/output/drive-audit.json --tool combination_pliers --lowest-hand-contact --hand-preshape palm_low_near --capture-video --cache /home/mmv/isaac_lab_arena/issue4/r12/cache --output "$snapshot/output" --visualizer kit --device cpu --kit_args=--/renderer/multiGpu/enabled=false &
echo $! > "$snapshot/timeout.pid"
wait "$!"
