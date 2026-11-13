#!/usr/bin/env bash
# Run on ml-rig inside a dedicated remote tmux session.
set -euo pipefail
root="$HOME/isaac_lab_arena/runtime/IsaacLab-Arena-main"
log_dir="$HOME/isaac_lab_arena/logs"
mkdir -p "$log_dir"
# Refuse overlapping installers, including after an SSH reconnect.
exec 9>"$log_dir/setup.lock"
if ! flock -n 9; then
    echo 'An Arena installer already holds setup.lock; inspect its tmux session and log.' >&2
    exit 75
fi
run_name="setup-$(date -u +%Y%m%dT%H%M%SZ)-$$"
log_file="$log_dir/$run_name.log"
exit_file="$log_dir/$run_name.exit"
printf '%s\n' "$log_file" > "$log_dir/setup.latest"
exec > >(tee -a "$log_file") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$exit_file"; exit "$status"' EXIT
printf 'STARTED_UTC=%s\nWORKING_DIRECTORY=%s\nPID=%s\n' "$(date -u +%FT%TZ)" "$root" "$$"
cd "$root"
export PATH="$HOME/.local/bin:/snap/bin:/usr/bin:$PATH"
command -v uv
uv --version
command -v cmake
cmake --version
sha256sum --check --quiet SOURCE_SHA256SUMS
cat SOURCE_REVISIONS
sha256sum uv.lock
printf 'COMMAND=uv sync --frozen --extra dev --no-group gr00t-client\n'
for path in pyproject.toml uv.lock submodules/IsaacLab/pyproject.toml submodules/IsaacLab/VERSION submodules/Isaac-GR00T/pyproject.toml; do
    test -s "$path" || { echo "Incomplete source checkout: $path" >&2; exit 1; }
done
if [[ "$(tr -d '\r\n' < submodules/IsaacLab/VERSION)" != '3.0.0' ]]; then
    echo 'Expected the pinned Isaac Lab 3.0.0 source.' >&2
    exit 1
fi
df -h "$root"
nvidia-smi --query-gpu=name,memory.total,memory.used,driver_version --format=csv
# Scope the observed HTTP/2 transport recovery to this installer and its children.
# Append to caller-provided Git config; do not change ~/.gitconfig or TLS checks.
git_config_slot="${GIT_CONFIG_COUNT:-0}"
[[ "$git_config_slot" =~ ^[0-9]+$ ]] || { echo 'Invalid GIT_CONFIG_COUNT' >&2; exit 1; }
export "GIT_CONFIG_KEY_${git_config_slot}=http.version" "GIT_CONFIG_VALUE_${git_config_slot}=HTTP/1.1"
export GIT_CONFIG_COUNT="$((git_config_slot + 1))"
export UV_HTTP_TIMEOUT=600 UV_HTTP_RETRIES=8
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
# Upstream gr00t dependency-metadata omits unused dev/tensorrt extras.
# --locked re-resolves that metadata; --frozen preserves the original lock.
# SOURCE_SHA256SUMS above verifies the original archive, including uv.lock.
uv sync --frozen --extra dev --no-group gr00t-client
sha256sum uv.lock
.venv/bin/python - <<'PY'
import importlib.metadata as metadata
import sys
import tomllib
from pathlib import Path
import isaaclab_arena

print('PYTHON', sys.executable, sys.version)
arena_path = Path(isaaclab_arena.__file__).resolve()
assert arena_path.is_relative_to(Path.cwd()), arena_path
lab_project = tomllib.loads(Path('submodules/IsaacLab/source/isaaclab/pyproject.toml').read_text())
assert metadata.version('isaaclab') == lab_project['project']['version'], metadata.version('isaaclab')
print('ISAACLAB_SOURCE_VERSION', Path('submodules/IsaacLab/VERSION').read_text().strip())
assert metadata.version('isaacsim') == '6.2.0.0', metadata.version('isaacsim')
print('ARENA_IMPORT', arena_path)
print('ISAACLAB', metadata.version('isaaclab'))
print('ISAACSIM', metadata.version('isaacsim'))
PY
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
