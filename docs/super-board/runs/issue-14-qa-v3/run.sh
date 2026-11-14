#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 2
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y CUDA_VISIBLE_DEVICES=""
export GREEN_IMPORT_URDF=/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf
export GREEN_IMPORT_USD=/home/mmv/isaac_lab_arena/issue14/audited-v6/green_arena/green_arena.usda
q=/home/mmv/isaac_lab_arena/issue14/qa-v3-independent
run() {
  local name="$1"
  shift
  .venv/bin/python -u "$@" > "$q/$name.log" 2>&1
  printf '%s\n' "$?" > "$q/$name.exit"
}
run red-tests "$q/tests/test_import_green_robot.py" UsdAuditTests.test_qa_mutations_are_rejected_including_proxy_and_mimic_data
cp "$q/fixed.py" "$q/scripts/import_green_robot.py"
run green-tests "$q/tests/test_import_green_robot.py"
run original-red "$q/probe.py" "$q/original.py" "$GREEN_IMPORT_URDF" "$GREEN_IMPORT_USD" "$q/original-red.json"
run original-green "$q/probe.py" "$q/fixed.py" "$GREEN_IMPORT_URDF" "$GREEN_IMPORT_USD" "$q/original-green.json"
run edges "$q/edge_probe.py" "$q/fixed.py" "$GREEN_IMPORT_URDF" "$GREEN_IMPORT_USD" "$q/edges.json"
run fresh "$q/fixed.py" "$GREEN_IMPORT_URDF" "$q/fresh"
for kind in fixed revolute; do
  run "old-$kind" "$q/full_converter_probe.py" "$q/prior.py" "$GREEN_IMPORT_URDF" "$q/old-$kind" "$kind"
  run "new-$kind" "$q/full_converter_probe.py" "$q/fixed.py" "$GREEN_IMPORT_URDF" "$q/new-$kind" "$kind"
done
printf 'finished\n' > "$q/done"
