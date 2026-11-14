#!/usr/bin/env bash
set -euo pipefail
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
log=/home/mmv/isaac_lab_arena/logs/qa1-independent-20261113
exec > "$log.log" 2>&1
trap 'rc=$?; printf "%s\n" "$rc" > "$log.exit"' EXIT
printf 'QA_START_UTC=%s\n' "$(date -u +%FT%TZ)"
export ISAACSIM_ASSET_ROOT=/home/mmv/isaac_lab_arena/runtime-smoke-assets
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
sha256sum uv.lock
printf 'BASE_SMOKE_COMMAND=.venv/bin/python isaaclab_arena/evaluation/policy_runner.py --policy_type zero_action --num_steps 20 cube_goal_pose\n'
# Keep cold-start import/asset waits observable without changing simulation actions.
CUDA_VISIBLE_DEVICES=0 timeout --verbose --signal=TERM --kill-after=15s 600 .venv/bin/python -u -X importtime - \
    isaaclab_arena/evaluation/policy_runner.py --policy_type zero_action --num_steps 20 --device cuda:0 \
    "--kit_args=--/renderer/multiGpu/enabled=false --/renderer/multiGpu/activeCudaGpus=0," cube_goal_pose <<'SMOKE'
import faulthandler
import os
import runpy
import sys

faulthandler.enable()
faulthandler.dump_traceback_later(60, repeat=True)
sys.argv = sys.argv[1:]
print("SMOKE_ARGV", sys.argv, flush=True)
print("SMOKE_ASSET_ROOT", os.environ.get("ISAACSIM_ASSET_ROOT", "upstream-default"), flush=True)
print("SMOKE_GPU=0; deadline=600s; traceback-only interval=60s", flush=True)
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    faulthandler.cancel_dump_traceback_later()
SMOKE
printf 'RUNTIME_VALIDATED_UTC=%s\n' "$(date -u +%FT%TZ)"
