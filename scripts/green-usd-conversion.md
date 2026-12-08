# Green URDF to USD

Use the existing mlrig virtual environment. The importer verifies the input URDF and adjacent provenance and mesh files. Choose a new output directory outside Git for each run. Inspect active jobs and GPU use before starting.

Substitute absolute paths in the launcher below. Check it with `bash -n`, then run it with `tmux new-session -d -s green-import-<run> 'bash /absolute/launch.sh'`.

```bash
#!/bin/bash
cd /home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main || exit 1
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y
out=/home/mmv/isaac_lab_arena/issue14/NEW_RUN
.venv/bin/python /absolute/scripts/import_green_robot.py /home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf "$out" > "$out.log" 2>&1
status=$?
if [ "$status" -eq 0 ]; then
  (cd "$out" && test -s conversion.json && test -s audit.pass && python3 -c 'import hashlib,json,pathlib,re,sys; r=pathlib.Path("conversion.json").read_bytes(); d=pathlib.Path("audit.pass").read_text().strip(); sys.exit(0 if re.fullmatch("[0-9a-f]{64}", d) and hashlib.sha256(r).hexdigest()==d and json.loads(r)["audit"]["status"]=="passed" else 1)') || status=1
fi
printf '%s\n' "$status" > "$out.exit"
```

Success requires an exit code of 0, a complete `conversion.json` with `audit.status=passed`, and an `audit.pass` file containing the report's SHA-256 digest.

Run the USD audit tests on mlrig with `GREEN_IMPORT_USD` and `GREEN_IMPORT_URDF` set to the converted USD and prepared URDF. Use the pinned interpreter to run `tests/test_import_green_robot.py` and capture the log and exit code in a dedicated tmux session.
