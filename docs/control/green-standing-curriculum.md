# Standing curriculum component — issue #5 remains open

Depends on PR17 at e421a5e1d7f4f2c037478d2941713f64ce15343d. Standing is not10m walking.
This version freezes the executed full-Green configuration as a separate task:
106bodies/53DOF/41actions, unchanged immutable assets, PhysX, PD and simulation caps.
All joints remain physical. Twelve leg targets scale.05; the other29 leader targets
hold their default posture through bounded PD. Existing reward terms remain;
alive+1 and non-timeout termination-200 are added for a zero-command,12s survival stage.
Reward changes alone are not convergence evidence. Initial episode lengths are not randomized.

Component AC: distinct reproducible standing task; OWN manifest/digest and CLI override
checks; native build, finite full-model state and neutral upper targets; independent seeded
standing evidence. Full issue5 still requires physical10m on multiple seeds and QA/Review.
The copied task intentionally freezes the measured experiment; changes need native revalidation.

In a new remote tmux, inspect GPU0 jobs first. Export GREEN_CODE_ROOT, a fresh external
GREEN_RUN_ROOT, GREEN_PHYSICS_HANDOFF and GREEN_RESUME_MANIFEST; invoke
`bash scripts/run_green_standing.sh --num_envs 256 --max_iterations 10 --seed 17 --visualizer none --device cuda:0 --rl_library rsl_rl --kit_args=--/renderer/multiGpu/enabled=false`.
The manifest declares origin_run beginning `OWN fresh`, full_model=[106,53,41],
own_checkpoint and checkpoint_sha256. Ownership is declared; actual lineage evidence remains
in external run logs. Native loading and model assertions supplement the digest guard.
The launcher snapshots code/manifest/handoff, logs PID/command/exit and uses physicalGPU0.
More than256env requires a new measured resource plan. Read-only telemetry fails closed and
never claims walking. Weights, robot geometry and runtime outputs remain outside Git.
