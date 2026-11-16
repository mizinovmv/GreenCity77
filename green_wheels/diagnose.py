"""Bounded recorded-input experiment, never policy execution or learning evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path


def main():
    from isaaclab.app import AppLauncher
    parser = argparse.ArgumentParser(description=__doc__)
    AppLauncher.add_app_launcher_args(parser)
    parser.add_argument('--actions', type=Path, required=True)
    parser.add_argument('--safe_terminal', action='store_true')
    parser.add_argument('--contact_pairs', action='store_true')
    parser.add_argument('--ankle_factor', type=float, choices=(1., .1), default=1.)
    args = parser.parse_args()
    raw = args.actions.read_bytes()
    inputs = json.loads(raw)
    if not 1 <= len(inputs) <= 120:
        raise ValueError('Diagnostic budget is 1..120 controls')
    Path('native.pid').write_text(str(os.getpid()))
    from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
    with SimulationAppContext(args):
        import torch
        import warp as wp
        from .rl_task import make_env
        from .rl_audit import LearningAudit, save
        actions = torch.tensor(inputs, device=args.device)
        if actions.ndim != 3 or actions.shape[1:] != (2, 43) or not torch.isfinite(actions).all():
            raise ValueError('Requires finite [controls, 2, 43] recorded actions')
        actions = actions.clamp(-1., 1.)
        env = make_env(2, 20261116, safe_terminal=args.safe_terminal)
        audit = LearningAudit(env)
        robot = env.scene['robot']
        names = env.green_embodiment.action_config.joints.joint_names
        ankle_ids = [i for i, name in enumerate(names) if 'ankle' in name]
        assert len(ankle_ids) == 4
        actions[:, :, ankle_ids] *= args.ankle_factor
        ordering = robot.joint_ordering
        indices = list(ordering.user_to_backend_indices) if ordering else list(range(robot.num_joints))
        assert [robot.backend_joint_names[i] for i in indices] == list(robot.joint_names)
        result = dict(scope=__doc__, seed=20261116, optimizer_updates=0,
                      safe_terminal=args.safe_terminal, ankle_factor=args.ankle_factor, input_sha256=hashlib.sha256(raw).hexdigest(),
                      joint_user_to_backend=indices, execution_error=None,
                      actual_solver_joint_impulses='not measured; applied_torque is actuator telemetry')
        save('diagnostic-config.json', dict(result, env=env.cfg.to_dict()))
        from .contact_pairs import NativePairs
        pairs = NativePairs(env) if args.contact_pairs else None
        original_step = env.sim.step
        substeps = Path('substeps.jsonl').open('w', buffering=1)
        counter = 0

        def read(value):
            return value if isinstance(value, torch.Tensor) else wp.to_torch(value)

        def step(*a, **kw):
            nonlocal counter
            # Targets/telemetry are the commands for THIS physical step, before integration.
            target = robot.data.joint_pos_target.torch.detach().cpu().tolist()
            torque = robot.data.applied_torque.torch.detach().cpu().tolist()
            original_step(*a, **kw)
            q = read(robot.root_view.get_dof_positions())[:, indices]
            dq = read(robot.root_view.get_dof_velocities())[:, indices]
            force = {}
            for side, mapping in zip(('left', 'right'), audit.maps):
                view = env.scene[side+'_contact'].contact_view
                force[side] = {kind: read(getattr(view, 'get_net_'+kind+'_contact_forces')
                    (dt=env.physics_dt)).reshape(env.num_envs, 1, 3)[mapping, 0].cpu().tolist()
                    for kind in ('normal', 'friction')}
            mimic = max(float((q[:, f]-g*q[:, lead]-offset).abs().max())
                        for f, lead, g, offset in audit.mimics)
            row = dict(substep=counter, control=audit.controls, age_before=env.episode_length_buf.cpu().tolist(),
                       q=q.cpu().tolist(), dq=dq.cpu().tolist(), target=target,
                       actuator_torque_telemetry=torque, wheel_contact_force=force, mimic_error=mimic,
                       root_transform=read(robot.root_view.get_root_transforms()).cpu().tolist())
            if pairs is not None:
                row['contact_pairs'] = pairs.sample()
                row['link_transforms'] = read(robot.root_view.get_link_transforms()).cpu().tolist()
            substeps.write(json.dumps(row)+'\n')
            counter += 1
            if not bool(torch.isfinite(q).all() & torch.isfinite(dq).all()) or mimic >= .05:
                save('diagnostic-fault.json', row)
                raise RuntimeError('Native substep fault; state saved before guard')
        env.sim.step = step
        try:
            env.seed(20261116)
            env.reset()
            save('initial-state.json', {k: getattr(robot.data, k).torch.cpu().tolist()
                 for k in ('root_state_w', 'joint_pos', 'joint_vel')})
            save('initial-link-transforms.json', read(robot.root_view.get_link_transforms()).cpu().tolist())
            env.green_phase = 'recorded-input-diagnostic'
            with torch.inference_mode():
                for action in actions:
                    env.step(action)
            result['controls'] = len(actions)
        except Exception as error:
            result['execution_error'] = repr(error)
            raise
        finally:
            env.sim.step = original_step
            substeps.close()
            result['substeps'] = counter
            result['physics'] = audit.close()
            save('diagnostic-result.json', result)
            env.close()


if __name__ == '__main__':
    main()
