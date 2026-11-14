#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
qa=/home/mmv/isaac_lab_arena/issue14/qa-v1
source=/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf
.venv/bin/python -u /home/mmv/isaac_lab_arena/issue14/import_green_robot.py "$source" "$qa/fresh" > "$qa/fresh.log" 2>&1
status=$?
if [ "$status" -eq 0 ]; then
  (cd "$qa/fresh" && test "$(sha256sum conversion.json | cut -d ' ' -f1)" = "$(cat audit.pass)") || status=1
fi
printf '%s\n' "$status" > "$qa/fresh.exit"
.venv/bin/python -u "$qa/failure.py" "$source" "$qa/failure" > "$qa/failure.log" 2>&1
printf '%s\n' "$?" > "$qa/failure.exit"
