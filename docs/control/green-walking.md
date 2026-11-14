# Green walking controller — issue #5

New random-weight PPO uses generic pinned Lab velocity MDP terms, with the full
Green robot, 41 leader actions and 12 native passive mimics. No old policy enters
this task. Reset events alone initialize poses/velocities; no interval pushes.
PhysX dt=.001 and articulation solver32/4 match the parent's executed native PASS.
Control period=.020s is a new controller choice, distinct from diagnostic33ms.

PR16 commit872927d58a1d9f999674f9ce037f0a22ed22cac1 matches immutable
external dependency: issue2/logs/green-20261114T000149Z-100032.source.
embodiment.py SHA256 d32cce0b30db15b7537379eb1c7bd60ea8072735829b2ec47d5987d91aa92954.
inputs.py SHA256 94589a92877c512e603310890862fa2db078807aad7fe4f6304d9d37d0956192.
The external handoff JSON records copied source paths/hashes, log/hash, exit file,
peak residual, two-env count, backend, solver iterations, dt and GPU0 release.
Never consume the changing #2 work directory. `load_handoff` checks artifacts.

Simulation actuator assumptions (Nm, rad/s, Kp, Kd): hip/knee120/6/60/4,
ankle60/6/40/3, torso80/4/60/4, shoulder/elbow35/6/20/1,
wrist8/6/5/.3, remaining fingers3/4/1/.05. Passive mimic gains remain zero.
These intentionally restrict the URDF's placeholder1e7 bounds; mass~81kg suggests
leg support moments of tens of Nm. They are conservative simulation hypotheses,
not measured hardware ratings. Retune only with retained torque/contact evidence.
Initial pelvis .905m follows sole-box FK; real mesh contact still requires runtime.

Inspect tmux/PIDs/GPU first. Set GREEN_PHYSICS_HANDOFF, GREEN_CODE_ROOT and a new
external GREEN_RUN_ROOT. In a unique remote tmux run `bash scripts/run_green_training.sh
train --num_envs 64 --max_iterations 5000 --seed 17 --visualizer none --device cuda:0
--rl_library rsl_rl --kit_args=--/renderer/multiGpu/enabled=false`.
The launcher saves source hashes, handoff, command, run.log and exit.status.
Weights/configs remain under external logs/rsl_rl/green_walk_fresh_physx.
After training use the same launcher with `eval --checkpoint /absolute/model.pt
--output /external/rollouts.json --seeds 17 43 91 --visualizer none --device cuda:0`.
Evaluation freezes each first-episode outcome, captures pre-reset physics, requires
10m forward displacement and repeated contacts on both actual ankle-roll bodies.
Report time, displacement, foot contacts and fall/timeout/success per seed.
Starting training or writing weights alone does not satisfy walking acceptance.
