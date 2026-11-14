# Disabled-joint audit fix

The auditor now rejects an effectively disabled joint before checking its frames or joint type, including fixed joints. No source asset or physics property was rewritten.

On mlrig, `/home/mmv/isaac_lab_arena/issue14/parent-v3/run.sh` ran the actual audited-v6 USD against the pinned runtime. The new fixed/revolute regression produced two failures with the old source (red.exit=1); the corrected auditor passed all four USD tests, including the expanded mutation matrix (green.exit=0). The original QA full-converter corruption witness now exits 1 with `USD audit disabled joint: left_thumb_intermediate_joint`; neither conversion.json nor audit.pass exists in its output. Logs and explicit exits remain beside run.sh.

Local input/gate tests: 3 passed, 4 runtime tests skipped locally and executed on mlrig above. Python syntax and git diff checks passed. Independent QA is still required. This verifies conversion auditing, not robot dynamics or locomotion.
