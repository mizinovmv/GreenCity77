#!/usr/bin/env bash
# Run in remote tmux; download pinned sources over the rig's own HTTPS connection.
set -euo pipefail
base="$HOME/isaac_lab_arena"
mkdir -p "$base/logs" "$base/runtime-https-archives"
exec 7>"$base/logs/bootstrap.lock"
flock -n 7 || exit 75
run="bootstrap-$(date -u +%Y%m%dT%H%M%SZ)-$$"
log="$base/logs/$run.log"
printf '%s\n' "$log" > "$base/logs/bootstrap.latest"
exec > >(tee -a "$log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$base/logs/$run.exit"; exit "$status"' EXIT
printf 'STARTED_UTC=%s\nPID=%s\n' "$(date -u +%FT%TZ)" "$$"
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$base/runtime-https-archives"
while read -r file url; do
    printf 'DOWNLOAD=%s\n' "$url"
    curl -fLsS --retry 5 --connect-timeout 30 --max-time 1800 "$url" -o "$file.partial"
    mv "$file.partial" "$file"
done <<'URLS'
IsaacLab-Arena-pinned.zip https://codeload.github.com/isaac-sim/IsaacLab-Arena/zip/12dd2bd73077ac3dd842202c74b152596a806014
IsaacLab-pinned.tar.gz https://codeload.github.com/isaac-sim/IsaacLab/tar.gz/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4
Isaac-GR00T-pinned.tar.gz https://codeload.github.com/NVIDIA/Isaac-GR00T/tar.gz/e29d8fc50b0e4745120ae3fb72447986fe638aa6
URLS
bash "$script_dir/provision_mlrig_sources.sh" "$PWD"
bash "$script_dir/setup_mlrig.sh"
