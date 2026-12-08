# Arena pre-flight

Follow AGENTS.md and configs/green_runtime.json. Use the actual GreenChallenge
robot and Isaac Lab 3.0. Only robot assets may come from the old project.

Check SSH with a bounded noninteractive probe before depending on mlrig.
Inspect current remote sessions, PIDs and output before resuming any job.
Treat observed SSH failure as an external blocker; continue independent work.

Source syntax checks are only a baseline. Every runtime-related acceptance
criterion requires simulator output on mlrig. Do not count passive stepping,
random actions, attachment hacks or teleportation as success. Record failures
and success rates honestly.
