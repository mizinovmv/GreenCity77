# Green walking controller — issue #5 (WIP)

Fresh PPO uses full Green, 41 leaders and 12 passive mimics. Standing passes5.016s; OWN model150 fails3 seeded10m trials. Learning continues in256env resume-r30 from OWN model250 (optimizer5040→5060); only reset events initialize poses/velocities.
PhysX dt=.001 and articulation solver32/4 match the parent's native PASS. Separate256env3-update benchmarks report207/211/212envsteps/s, finite96controls; these are not walking proof.

PR16 commit872927d58a1d9f999674f9ce037f0a22ed22cac1 matches immutable
external dependency: issue2/logs/green-20261114T000149Z-100032.source.
Exact embodiment/inputs hashes are pinned in handoff.py and the external handoff.
The handoff records source/log hashes, exit status, residual, backend, solver, dt and GPU0 release.

Simulation actuator assumptions (Nm, rad/s, Kp, Kd): hip/knee120/6/1000/60,
ankle60/6/1000/50, torso80/4/300/20, shoulder/elbow35/6/20/1,
wrist8/6/5/.3, neck/fingers3/4/20/1. Passive mimic gains remain zero.
These intentionally restrict the URDF's placeholder1e7 bounds; mass~81kg suggests
leg support moments of tens of Nm. They are conservative simulation hypotheses,
not measured hardware ratings. Retune only with retained torque/contact evidence.
Articulation root starts .905m; fixed root→pelvis offset is (.006,.00005,.149122)m. Actual contacts are measured; IK includes this fixed joint. Finger action scale=.02, others=.25; all41 leader channels remain.

Inspect tmux/PIDs/GPU first. Set GREEN_PHYSICS_HANDOFF, GREEN_CODE_ROOT and a new
external GREEN_RUN_ROOT. In a unique remote tmux run `bash scripts/run_green_walk_fresh.sh
train --num_envs 64 --max_iterations 5000 --seed 17 --visualizer none --device cuda:0
--rl_library rsl_rl --kit_args=--/renderer/multiGpu/enabled=false`.
The launcher saves source hashes, handoff, command, run.log and exit.status.
Weights/configs remain under external logs/rsl_rl/green_walk_fresh_physx.
After training use the same launcher with `eval --checkpoint /absolute/model.pt --output /external/rollouts.json --seeds 17 43 91 --visualizer none --device cuda:0`.
Evaluation freezes each first-episode outcome, captures pre-reset physics, requires
10m forward displacement and repeated contacts on both actual ankle-roll bodies.
Report/digest and rejection precede Kit teardown. External r31 falls11.484s; r33 holds16.005s but lifts only3.75mm and correctly fails. Strict simultaneous airborne-support gate rejects both; r35 contact-gated stepping is experimental. Native play needs --train_env_cfg (terrain-free task); video preflight is not walking proof.
