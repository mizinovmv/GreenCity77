"""Native pre-reset traces and selected-reset isolation for the wheel RL task."""
import json
from pathlib import Path
import torch
from .run import audit_model
from green_diagnostic.run import NativePhysicsAudit
from green_diagnostic.evidence import compare_neighbors


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, default=str)+'\n')


class LearningAudit:
    def __init__(self, env, trace_stride=1):
        self.trace_stride = trace_stride
        self.env = env
        self.robot = env.scene['robot']
        self.wheels, _ = self.robot.find_joints(['left_wheel_joint', 'right_wheel_joint'], preserve_order=True)
        self.bodies, _ = self.robot.find_bodies(['left_wheel', 'right_wheel'], preserve_order=True)
        self.mimics = [(self.robot.joint_names.index(j.get('name')),
            self.robot.joint_names.index(j.find('mimic').get('joint')),
            float(j.find('mimic').get('multiplier', 1)), float(j.find('mimic').get('offset', 0)))
            for j in env.green_embodiment.source.findall('joint') if j.find('mimic') is not None]
        audit_model(self.robot, env.green_embodiment.source, env.green_profile)
        self.physics = NativePhysicsAudit(env)
        self.trace = Path('physics.jsonl').open('w')
        self.controls = 0
        self.falls = [0]*env.num_envs
        self.timeouts = [0]*env.num_envs
        self.failure_counts = [0]*env.num_envs
        self.motor_calls = 0
        self.motor_error = 0.
        self.max_power = 0.
        self.peak_mimic = 0.
        self.episodes = []
        self.speed_peak = torch.zeros(self.robot.num_joints, device=env.device)
        self.speed_exceedances = torch.zeros_like(self.speed_peak, dtype=torch.long)
        self.maps = []
        import warp as wp
        for side, body in zip(('left', 'right'), self.bodies):
            sensor = env.scene[side+'_contact']
            assert sensor.body_names == [side+'_wheel']
            poses = sensor.body_physx_view.get_transforms()
            poses = poses if isinstance(poses, torch.Tensor) else wp.to_torch(poses)
            from .learning import contact_mapping
            positions = self.robot.data.body_link_pos_w.torch[:, body]
            mapping = contact_mapping(positions, poses[:, :3])
            save(side+'-contact-position-check.json', dict(
                body_positions=positions.cpu().tolist(), sensor_positions=poses[:, :3].cpu().tolist(),
                mapping=mapping.cpu().tolist(), tolerance_m=1e-4,
                direct_error_m=(positions-poses[mapping, :3]).norm(dim=-1).cpu().tolist(),
                legacy_cdist_error_m=torch.cdist(positions, poses[:, :3]).min(-1).values.cpu().tolist()))
            self.maps.append(mapping)
        env.green_contact_maps = self.maps
        save('mappings.json', {'joint_names': self.robot.joint_names,
            'body_names': self.robot.body_names, 'wheel_ids': self.wheels, 'wheel_body_ids': self.bodies,
            'mimics': self.mimics, 'contact_maps': [m.cpu().tolist() for m in self.maps],
            'action_names': env.green_embodiment.action_config.joints.joint_names + ['left_wheel_joint', 'right_wheel_joint']})
        motor = self.robot.actuators['wheel_motor']
        self.original_clip = motor._clip_effort
        def checked_clip(effort, speed):
            if self.env.green_wheel_control == 'velocity-v1':
                from .velocity import speed_reference, velocity_effort
                expected_request = velocity_effort(speed_reference(self.env.action_manager.action[:, -2:]), speed)
                assert torch.allclose(effort, expected_request, atol=1e-5), '1ms servo dispatch mismatch'
            result = self.original_clip(effort, speed)
            # Independent signed scalar contract, vectorized to avoid CPU synchronization per wheel.
            expected = torch.where(effort >= 0,
                torch.minimum(effort, 30.*(1.-speed/20.).clamp(0., 1.)),
                torch.maximum(effort, -30.*(1.+speed/20.).clamp(0., 1.)))
            error = float((result-expected).abs().max())
            assert error < 1e-5
            self.motor_calls += 1
            self.motor_error = max(self.motor_error, error)
            self.max_power = max(self.max_power, float((result*speed).max()))
            assert self.max_power <= 150.001
            self.last_applied = result.detach().clone()
            self.last_motor_tensors = dict(command=effort.detach().clone(), speed=speed.detach().clone(),
                                           applied=result.detach().clone())
            return result
        motor._clip_effort = checked_clip
        env.green_audit = self

    @property
    def last_motor(self):
        return {k: v.cpu().tolist() for k, v in self.last_motor_tensors.items()}

    def sample(self, fallen):
        from isaaclab.utils.math import quat_apply
        r = self.robot
        state = torch.cat((r.data.root_state_w.torch, r.data.joint_pos.torch, r.data.joint_vel.torch), -1)
        assert bool(torch.isfinite(state).all())
        speed = r.data.joint_vel.torch.abs()
        self.speed_peak = torch.maximum(self.speed_peak, speed.amax(0))
        self.speed_exceedances += (speed > r.data.joint_vel_limits.torch + .001).sum(0)
        assert torch.allclose(r.data.applied_torque.torch[:, self.wheels], self.last_applied, atol=1e-5), 'Native torque buffer differs from motor dispatch'
        if self.env.green_wheel_control == 'velocity-v1':
            from .velocity import speed_reference, velocity_effort
            reference = speed_reference(self.env.action_manager.action[:, -2:])
            expected = velocity_effort(reference, self.last_motor_tensors['speed'])
        else:
            expected = self.env.action_manager.action[:, -2:]*30.
        assert torch.allclose(self.last_motor_tensors['command'], expected, atol=1e-5), 'Wheel action path mismatch'
        q = r.data.joint_pos.torch
        mimic = max(float((q[:, f]-a*q[:, lead]-b).abs().max()) for f, lead, a, b in self.mimics)
        self.peak_mimic = max(self.peak_mimic, mimic)
        fault = getattr(self.env, 'green_failures', None)
        failed = fault.failed.clone() if fault is not None else torch.zeros_like(fallen)
        bad_mimic = torch.stack([(q[:, f]-a*q[:, lead]-b).abs() >= .05
                                 for f, lead, a, b in self.mimics]).any(0)
        if bool((bad_mimic & ~failed).any()):
            save('physics-fault.json', {'control': self.controls, 'mimic_error': mimic,
                'q': q.cpu().tolist(), 'dq': r.data.joint_vel.torch.cpu().tolist(),
                'root': r.data.root_state_w.torch.cpu().tolist(),
                'actions': self.env.action_manager.action.cpu().tolist(),
                'motor': getattr(self, 'last_motor', None)})
            raise AssertionError('Physical mimic divergence')
        velocity = r.data.body_link_vel_w.torch[:, self.bodies]
        axle_local = torch.zeros_like(velocity[:, :, :3]); axle_local[:, :, 1] = 1.
        axle = quat_apply(r.data.body_link_pose_w.torch[:, self.bodies, 3:], axle_local)
        down = torch.zeros_like(axle); down[:, :, 2] = -1.
        radial = down - (down*axle).sum(-1, keepdim=True)*axle
        offset = radial / radial.norm(dim=-1, keepdim=True).clamp_min(1e-8)*.18 - .03*torch.sign(axle[:, :, 2:])*axle
        slip = velocity[:, :, :3] + torch.cross(velocity[:, :, 3:], offset, dim=-1)
        force = torch.stack([self.env.scene[side+'_contact'].data.net_forces_w.torch[mapping, 0]
                            for side, mapping in zip(('left', 'right'), self.maps)], 1)
        assert bool(torch.isfinite(force).all() & torch.isfinite(slip).all()), 'Nonfinite contact data'
        self.physics.counts += (force[:, :, 2] > 5.).any(-1).cpu().numpy()
        self.record_outcomes(fallen, failed)
        def cpu(value):
            return value.detach().cpu().tolist()
        from .training_metrics import retain_trace
        if retain_trace(self.controls, self.trace_stride, getattr(self.env, 'green_phase', 'debug'),
                        terminal=bool((fallen | failed | self.env.termination_manager.get_term('timeout')).any())):
            self.trace.write(json.dumps({'phase': getattr(self.env, 'green_phase', 'debug'), 'control': self.controls, 'age': cpu(self.env.episode_length_buf),
                'root': cpu(r.data.root_state_w.torch), 'gravity': cpu(r.data.projected_gravity_b.torch),
                'q': cpu(q), 'dq': cpu(r.data.joint_vel.torch), 'torque': cpu(r.data.applied_torque.torch),
                'command': cpu(self.env.command_manager.get_command('velocity')), 'action': cpu(self.env.action_manager.action),
                'wheel_velocity': cpu(velocity), 'axle': cpu(axle), 'contact_offset': cpu(offset),
                'contact_force': cpu(force), 'slip': cpu(slip), 'fall': cpu(fallen), 'native_failure': cpu(failed),
                'motor_last_substep': getattr(self, 'last_motor', None), 'mimic_error': mimic})+'\n')
        self.controls += 1

    def record_outcomes(self, fallen, failed):
        # The timeout term runs before fall/sample; use its current native value.
        # Lab 3 expires at max_episode_length, not the former max-1 estimate.
        timeout = self.env.termination_manager.get_term('timeout')
        for i in range(self.env.num_envs):
            if bool(fallen[i] | timeout[i] | failed[i]):
                row = {'phase': getattr(self.env, 'green_phase', 'debug'), 'env': i, 'control': self.controls, 'age_s': float(self.env.episode_length_buf[i]*self.env.step_dt),
                       'fall': bool(fallen[i]), 'native_failure': bool(failed[i]), 'timeout': bool(timeout[i] & ~failed[i]),
                       'root': self.robot.data.root_state_w.torch[i].cpu().tolist(),
                       'gravity': self.robot.data.projected_gravity_b.torch[i].cpu().tolist()}
                self.episodes.append(row)
                self.failure_counts[i] += int(failed[i])
                self.falls[i] += int(fallen[i]); self.timeouts[i] += int(timeout[i] & ~fallen[i] & ~failed[i])

    def snapshot(self):
        env, r = self.env, self.robot
        result = {n: getattr(r.data, n).torch.cpu().numpy().copy() for n in ('root_state_w', 'joint_pos', 'joint_vel')}
        result.update(actions=env.action_manager.action.cpu().numpy().copy(),
            prev_actions=env.action_manager.prev_action.cpu().numpy().copy(),
            counts=env.episode_length_buf.cpu().numpy().copy(),
            command=env.command_manager.get_command('velocity').cpu().numpy().copy(), clock=env.common_step_counter)
        if hasattr(env, 'green_failures'):
            result.update(env.green_failures.snapshot())
        term = env.command_manager.get_term('velocity')
        result['command_time'] = term.time_left.cpu().numpy().copy()
        result['command_counter'] = term.command_counter.cpu().numpy().copy()
        result['observations'] = env.obs_buf['policy'].cpu().numpy().copy()
        if 'critic' in env.obs_buf:
            result['critic_observations'] = env.obs_buf['critic'].cpu().numpy().copy()
        for name, value in env.reward_manager._episode_sums.items():
            result['reward_'+name] = value.cpu().numpy().copy()
        return result

    def reset_check(self):
        before = self.snapshot()
        self.env.reset(env_ids=torch.tensor([0], device=self.env.device))
        after = self.snapshot()
        result = compare_neighbors(before, after, 0)
        if 'critic' in self.env.obs_buf:
            from .support_critic import native_support
            critic = self.env.obs_buf['critic']
            assert torch.equal(critic[:, :166], self.env.obs_buf['policy'])
            assert torch.equal(critic[:, 166:], native_support(self.env)), 'Stale/reset critic support row'
            result['critic_reset_feature_error'] = 0.
        result['before'] = {k: v.tolist() if hasattr(v, 'tolist') else v for k, v in before.items()}
        result['after'] = {k: v.tolist() if hasattr(v, 'tolist') else v for k, v in after.items()}
        save('reset-isolation.json', result)
        assert result['pass']
        assert self.env.episode_length_buf[0] == 0
        assert bool((self.env.action_manager.action[0] == 0).all())
        return result['pass']

    def close(self):
        self.trace.close()
        if hasattr(self.env, 'green_failure_log'):
            self.env.green_failure_log.close()
        self.physics.close()
        report = dict(controls=self.controls, full_trace_stride_training=self.trace_stride, falls=self.falls, timeouts=self.timeouts,
            native_failures=self.failure_counts, episodes=self.episodes, motor_calls=self.motor_calls, motor_error=self.motor_error,
            max_motoring_power_w=self.max_power, peak_mimic_rad=self.peak_mimic,
            speed_peak_rad_s=self.speed_peak.cpu().tolist(),
            speed_exceedance_samples=self.speed_exceedances.cpu().tolist(),
            isolation=self.physics.report())
        save('physics-summary.json', report)
        return report
