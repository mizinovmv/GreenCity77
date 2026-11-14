#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"
exec > run.log 2>&1
trap 'result=$?; printf "%s\n" "$result" > run.exit' EXIT
set -e
python3 prepare_green_robot.py /home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source "$PWD/fresh"
python3 audit_remote.py /home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source "$PWD/fresh" "$PWD/prepare_green_robot.py" > fresh-audit.json
cmp fresh/provenance.json /home/mmv/isaac_lab_arena/robot_assets/green/provenance.json
printf 'Fresh preparation and independent audit PASS\n'
