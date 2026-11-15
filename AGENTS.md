# GreenChallenge factory arena

Communicate with the user in Russian. The task is to install and use Isaac Lab 3.0
on mlrig, add the actual GreenChallenge humanoid, and run 100 parallel factory
simulations: walk 10 metres, then collect a rubber mallet, combination pliers, Phillips
screwdriver and adjustable wrench into an open collection crate. Collection order is unrestricted. All four must remain
released and settled inside the crate at completion.

Robot assets (geometry, joints, inertial properties) may be reused from
`/home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source`.
The user also authorizes the existing Green WBC controller, weights, configuration
and joint/observation mappings. Do not reuse old scenes, runtimes or other policies. Do not substitute another robot,
a combination wrench, random actions, root teleportation, object teleportation,
or scripted attachment for the requested physical walking and collection.

Use the `ml-rig-ssh` skill. Inspect the existing jobs before launches. Long jobs
run in remote tmux with logs and an exit-status artifact. Never interrupt
unrelated processes or change the reverse tunnel. SSH timeout alone is not
proof of a job's exit. Inspect a previously launched process before restarting.

Arena source revision: `12dd2bd73077ac3dd842202c74b152596a806014`.
Isaac Lab revision: `e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4`.
That source's root VERSION is 3.0.0; its Python package metadata version is
28.0.0. Do not confuse these versions or upgrade dependencies arbitrarily.
The pinned Arena lockfile uses Isaac Sim 6.2.0.0. Read upstream instructions
and author-environment skill before implementing Arena integrations.

## Current SimReady task (user update)

The user changed the task to use ready-made assets from
https://huggingface.co/datasets/nvidia/simready-assets . Use revision
`7879e0e50423290300ac20ecd6e727325f680b60`. Exact chosen package/root IDs
and acceptance criteria are in `docs/task-spec.md`. This supersedes the old
banana/apple/drill/YCB asset set. Keep GreenChallenge, Lab 3.0, the 10-metre walk,
real physical pickup/release, and 100 parallel environments. Scene Build #3 owns
updating configs/green_factory_collect.json to this new specification; other
workers must not restore the old object set while that PR is pending.

## Super Board

Project: https://github.com/users/mizinovmv/projects/5
Configuration: `.claude/super-board/configs/isaac-arena.json`.
Use the installed super-board skills for orchestration, Build, QA and Review.
The supervising session coordinates work; workers implement product changes.
Use T3 delegate_task with isolation worktree for separate issue checkouts;
use native agents for shared-checkout tasks. Do not launch agent CLIs.
Workers do not spawn children unless explicitly tasked to do so.

Use the board's dependency graph. A runtime-dependent card stays incomplete
without real mlrig evidence. Source checks cannot satisfy runtime acceptance.
Record an access failure as Blocked and continue independent source work.
Do not mark the overall goal complete when the board merely has no runnable
cards. Runtime, robot, scene, control and 100-environment evidence are required.

Check syntax of shell launchers, Python files and JSON changed by a PR. Add
behavioral tests for scoring, resets and environment isolation. Run the relevant
simulator checks on mlrig. Do not claim physics validation from static checks.
Keep credentials, robot meshes, model weights and simulation outputs out of Git.
Use small focused PRs. Merge only after current-head validation and review via
the Super Board merge gate; link every created/pushed PR using T3's PR tools.
Ticket format: `docs/agents/issue-tracker.md`.
