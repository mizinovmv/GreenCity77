# Arena pre-flight

Follow AGENTS.md and configs/green_factory_collect.json. Use the actual
GreenChallenge robot, Isaac Lab 3.0, a 10-metre factory walk and the exact four
objects. Only robot assets may come from the old project.

Check SSH with a bounded noninteractive probe before depending on mlrig.
Inspect current remote sessions, PIDs and output before resuming any job.
Treat observed SSH failure as an external blocker; continue independent work.

Source syntax checks are only a baseline. Every runtime-related acceptance
criterion requires simulator output on mlrig. The final run requires exactly
100 active environments, measured walking and physical collection evidence.
Do not count passive stepping, random actions, attachment hacks or teleportation
as successful walking and collection. Record failures and success rates honestly.

Current object-set specification: docs/task-spec.md (SimReady tool kitting).
