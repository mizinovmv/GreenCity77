# Super Board — Isaac arena

Project: https://github.com/users/mizinovmv/projects/5

First wave: #1 runtime and #3 factory scene. Codex host; T3 delegate_task worktrees
provide the lane workers, replacing the skill's CLI dispatcher to honor host
orchestration instructions. No agent CLIs are launched.

Preflight sequencing override: both cards mention configs/green_factory_collect.json
as read-only specification. #1 owns runtime setup/deployment; #3 owns new scene/asset
files. No shared product writes. Physical validation of #3 waits for #1's runtime.

| Issue | Lane | Status | Evidence |
| --- | --- | --- | --- |
| #1 | Build | dispatched | SSH ACCESS_OK; runtime not installed yet |
| #3 | Build | dispatched | source work independent; simulator evidence still required |

Scene Build returned partial PR #8 at b760dbef6afb4ae41097783dcc971b9eb68eec36.
Implementation was resumed on that same worktree to finish independent provenance
work. The orchestrator corrected a self-added movable-jaw requirement: the user
requested collection of an adjustable wrench, not actuating its jaw. A real scan
at fixed aperture remains within the original task; physics is still mandatory.

Added #10 to prepare/audit the actual Green robot asset independently of runtime
installation. #2 consumes that prepared asset and #1's runtime for USD/Arena
integration and physics. Worker capacity raised from 2 to 3 for this independent
source task; no existing job was replaced or restarted.

User changed the task to ready-made assets from nvidia/simready-assets.
New scope is tool kitting: 10-metre Green walk, rubber mallet, combination pliers,
Phillips screwdriver and adjustable wrench into an open crate. Selected six
package/root IDs at revision 7879e0e50423290300ac20ecd6e727325f680b60 are in
docs/task-spec.md. Prior fruit/drill/YCB task is superseded. PR #8's Scene Builder
owns adapting the executable task config and implementation. Runtime and robot
preparation remain required and their scopes do not change.
