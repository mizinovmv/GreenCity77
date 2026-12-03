"""Train one Green policy on every skill at once, starting from the original network."""
import argparse
import copy
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np

from green_locomotion.phase_gait import AIRBORNE_APEX_PHASE, PhaseGait, RUN_SPEED, WALK_COMMAND

from .policy import HIDDEN_DIMS, WBC_ACTIONS, WBC_OBS, build_actor, extract_mlp, widen_input
from .metrics import SkillMetrics, foot_clearance, per_step, readiness
from .rewards import MOVING_COMMAND, SWING_HEIGHT_M, reward_terms, slow_swing_timing
from .reward_dashboard import RewardDashboard
from .skills import SKILL_NAMES, SKILLS, AdaptiveSkillSampler, sample_commands
from .terrain import SCAN_POINTS, height_above_ground, is_step_column, normalized_scan, relief_ahead, stair_height
from .trailer_motion import EXERCISES, ORIGINAL_GREEN_SHA256, TrailerMotion

ACTOR_OBS = WBC_OBS + SCAN_POINTS
PUSH_IMPULSE_NS = (20., 60.)
PUSH_CONTROLS = 5
ARM_JOINTS = (('shoulder_pitch', .8, 1.), ('elbow_pitch', .5, 1.), ('shoulder_roll', .3, -1.))
STEPS_SKILL = SKILL_NAMES.index('steps')
WALK_SKILL, STAND_SKILL = SKILL_NAMES.index('walk'), SKILL_NAMES.index('stand')
LEG_JOINTS = ('hip', 'knee', 'ankle')
METRICS_EVERY_CONTROLS = 240


def write_metrics(path, metrics, controls, steps_per_iteration):
    """Write the per-skill summary and city readiness atomically, so a monitor never reads a partial file."""
    checks = readiness(metrics.summary, metrics.episodes)
    report = {'updated_unix': time.time(), 'controls': controls, 'iteration': controls // steps_per_iteration,
              'episodes': metrics.episodes, 'skills': metrics.summary, 'checks': checks,
              'ready': sum(check['status'] == 'pass' for check in checks), 'total': len(checks)}
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(report, indent=1))
    temporary.replace(path)
    return report


def arm_references(names, defaults, blend):
    """Mirror one arm command to both sides as named joint references."""
    output = {}
    for joint, span, right_sign in ARM_JOINTS:
        for side, sign in (('left', 1.), ('right', right_sign)):
            name = f'{side}_{joint}_joint'
            if name in names:
                output[name] = float(defaults[name]) + sign * span * blend
    return output


def build_vec_env(env, policy, frozen, mean, std, noise, seed, metrics_path=None, steps_per_iteration=24,
                  *, slow_gait=False, phase_gait=False, run_propulsion=False, walk_rhythm=False,
                  walk_pauses=False, run_airborne=False, dashboard=None, trace_path=None):
    import torch
    from green_locomotion.actuator_profile import resample_delay
    from rsl_rl.env import VecEnv
    from tensordict import TensorDict

    track_swing_timing = slow_gait or walk_rhythm

    class UnifiedVecEnv(VecEnv):
        def __init__(self):
            self.env, self.policy, self.num_envs, self.device = env, policy, env.num_envs, env.device
            self.num_actions, self.cfg, self.max_episode_length = WBC_ACTIONS, env.cfg, env.max_episode_length
            self.rng, self.sampler = np.random.default_rng(seed), AdaptiveSkillSampler()
            self.robot, self.drive, self.controller = env.scene['robot'], env.scene['robot'].actuators['green_wbc'], policy.controller
            self.sensor, self.scanner = env.scene.sensors['contact_forces'], env.scene.sensors['height_scanner']
            names = ['left_ankle_roll_link', 'right_ankle_roll_link']
            self.sensor_feet, self.feet = self.sensor.find_bodies(names, preserve_order=True)[0], self.robot.find_bodies(names, preserve_order=True)[0]
            self.wrists = [self.robot.body_names.index(n) for n in ('left_wrist_roll_link', 'right_wrist_roll_link')]
            self.torso = self.robot.body_names.index('torso')
            self.upper = [i for i, n in enumerate(self.controller.joint_names) if any(k in n for k in ('shoulder', 'elbow'))]
            self.ids = torch.as_tensor(policy.joint_ids, device=self.device, dtype=torch.long)
            self.skill = np.zeros(self.num_envs, int)
            self.running = np.zeros(self.num_envs, bool)
            self.phase_gait = (PhaseGait(self.controller, env.step_dt, propulsion=run_propulsion,
                                        walk_rhythm=walk_rhythm, airborne=run_airborne)
                               if phase_gait else None)
            if walk_rhythm:
                self.rhythm_joints = [self.controller.joint_names.index(name) for name in self.phase_gait.names]
            self.timer, self.push_timer = np.zeros(self.num_envs, int), np.zeros(self.num_envs, int)
            self.push_until = np.full(self.num_envs, -1, dtype=int)
            self.previous = torch.zeros((self.num_envs, WBC_ACTIONS), device=self.device)
            self.previous_air = torch.zeros((self.num_envs, 2), device=self.device) if track_swing_timing else None
            self.defaults = self.controller.cfg['commands']['defaults']
            legs = [any(key in name for key in LEG_JOINTS) for name in self.controller.joint_names]
            self.upper_weight = torch.as_tensor([0. if leg else 1. for leg in legs], device=self.device)
            self.metrics, self.metrics_path, self.controls = SkillMetrics(SKILL_NAMES, self.num_envs, self.device), metrics_path, 0
            self.steps_per_iteration = steps_per_iteration
            self.start_level = np.zeros(self.num_envs, int)
            self.motion = TrailerMotion(torch, self, self.controller, dashboard, seed, trace_path) if dashboard else None
            env.reset(seed=seed)
            self._assign(np.arange(self.num_envs))
            env.green_terrain_ready = True
            self.obs = self._measure()

        @property
        def episode_length_buf(self):
            return self.env.episode_length_buf

        @episode_length_buf.setter
        def episode_length_buf(self, value):
            self.env.episode_length_buf = value

        def _assign(self, ids):
            if self.motion is not None:
                self.motion.reset(ids)
                self.skill[ids] = np.where(self.motion.schedule.exercise[ids] < 2, WALK_SKILL, SKILL_NAMES.index('arms_stand'))
                return
            if slow_gait or phase_gait:
                chosen = self.rng.choice((WALK_SKILL, STAND_SKILL), len(ids), p=(.88, .12))
            else:
                columns = self.env.scene.terrain.terrain_types[torch.as_tensor(ids, device=self.device)].cpu().numpy()
                chosen = self.sampler.sample(self.rng, len(ids))
                steps = is_step_column(columns)
                chosen[steps] = STEPS_SKILL
                chosen[(~steps) & (chosen == STEPS_SKILL)] = WALK_SKILL
            self.skill[ids] = chosen
            if phase_gait:
                run_share = 0. if walk_rhythm else (.70 if run_propulsion else .32)
                self.running[ids] = (chosen == WALK_SKILL) & (self.rng.random(len(ids)) < run_share)
                self.phase_gait.reset(ids)
            self.start_level[ids] = self.env.scene.terrain.terrain_levels[torch.as_tensor(ids, device=self.device)].cpu().numpy()
            self._command(ids)
            self._payload(ids)

        def _command(self, ids):
            for index in np.unique(self.skill[ids]):
                group = ids[self.skill[ids] == index]
                values = sample_commands(SKILLS[index], self.rng, len(group))
                if slow_gait and index == WALK_SKILL:
                    values['lin_vel_x'] = self.rng.uniform(.40, .65, len(group)).astype(np.float32)
                if phase_gait and index == WALK_SKILL:
                    walks = self.rng.uniform(*WALK_COMMAND, len(group))
                    runs = self.rng.uniform(RUN_SPEED - .15, RUN_SPEED + .12, len(group))
                    values['lin_vel_x'] = np.where(self.running[group], runs, walks).astype(np.float32)
                    values['pitch'] = np.where(self.running[group], .09, .03).astype(np.float32)
                    values['ang_vel_z'] = self.rng.uniform(-.18, .18, len(group)).astype(np.float32)
                    if walk_pauses:
                        paused = self.rng.random(len(group)) < .16
                        for name in ('lin_vel_x', 'ang_vel_z', 'pitch'):
                            values[name][paused] = 0.
                blend = values.pop('arm_blend')
                joints = {name: float(self.defaults[name]) for name in self.controller.command_names if name in self.defaults and any(k in name for k in ('shoulder', 'elbow'))}
                refs = {name: np.full(len(group), start, np.float32) for name, start in joints.items()}
                for row, amount in enumerate(blend):
                    for name, value in arm_references(self.controller.command_names, self.defaults, float(amount)).items():
                        refs[name][row] = value
                self.controller.command({**values, **refs}, group)
            self.timer[ids] = self.rng.integers(200, 400, len(ids))
            self.push_timer[ids] = self.rng.integers(100, 250, len(ids))

        def _payload(self, ids):
            forces = torch.zeros((len(ids), 2, 3), device=self.device)
            for row, env_id in enumerate(ids):
                low, high = SKILLS[self.skill[env_id]].payload_kg
                if high > 0.:
                    forces[row, :, 2] = -9.81 * float(self.rng.uniform(low, high)) / 2.
            self.robot.permanent_wrench_composer.set_forces_and_torques_index(forces=forces, torques=torch.zeros_like(forces),
                body_ids=self.wrists, env_ids=torch.as_tensor(ids, device=self.device), is_global=True)

        def _contacts(self):
            return self.sensor.data.net_normal_forces_w_history.torch[:, :, self.sensor_feet].norm(dim=-1).amax(1) > 5.

        def _measure(self):
            if self.motion is not None:
                self.motion.command()
            if phase_gait:
                vx = self.controller.commands[:, self.controller.command_names.index('lin_vel_x')]
                refs, stance, blend, run = self.phase_gait.advance(vx, self.running)
                self.phase_target = stance, blend, run
                self.controller.command(refs)
            data = self.robot.data
            measured = {'dof_pos': data.joint_pos.torch[:, self.ids].cpu().numpy(), 'dof_vel': data.joint_vel.torch[:, self.ids].cpu().numpy(),
                        'projected_gravity': data.projected_gravity_b.torch.cpu().numpy(), 'base_ang_vel': data.root_ang_vel_b.torch.cpu().numpy()}
            for name, value in noise.items():
                key = {'base_ang_vel': 'base_ang_vel', 'projected_gravity': 'projected_gravity'}.get(name, name)
                measured[key] = measured[key] + self.rng.normal(0., value, measured[key].shape)
            return self.controller.observe(measured)

        def get_observations(self):
            wbc = torch.as_tensor(self.obs, device=self.device)
            scan = normalized_scan(self.scanner)
            actor = torch.cat(((wbc - mean) / std, scan), dim=1)
            self.original_input = torch.cat((wbc, scan), dim=1)
            data = self.robot.data
            skill = torch.nn.functional.one_hot(torch.as_tensor(self.skill, device=self.device), len(SKILLS)).float()
            privileged = torch.cat((data.root_lin_vel_b.torch, data.root_pos_w.torch[:, 2:3], self._contacts().float(), skill), dim=1)
            return TensorDict({'policy': actor, 'critic': torch.cat((actor, privileged), dim=1)}, batch_size=[self.num_envs])

        def _pushes(self):
            expired = np.flatnonzero(self.push_until == self.controls)
            self._push_force(expired, np.zeros((len(expired), 2)))
            self.push_timer -= 1
            ids = np.flatnonzero((self.push_timer <= 0) & np.array([SKILLS[s].push for s in self.skill]))
            if len(ids):
                angle = self.rng.uniform(-np.pi, np.pi, len(ids))
                direction = np.column_stack((np.cos(angle), np.sin(angle)))
                impulse = self.rng.uniform(*PUSH_IMPULSE_NS, size=(len(ids), 1))
                self._push_force(ids, direction * impulse / (PUSH_CONTROLS * self.env.step_dt))
                self.push_until[ids] = self.controls + PUSH_CONTROLS
                self.push_timer[ids] = self.rng.integers(150, 300, len(ids))

        def _push_force(self, ids, xy):
            if len(ids):
                force = torch.zeros((len(ids), 1, 3), device=self.device)
                force[:, 0, :2] = torch.as_tensor(xy, device=self.device)
                self.robot.permanent_wrench_composer.set_forces_and_torques_index(forces=force,
                    torques=torch.zeros_like(force), body_ids=[self.torso],
                    env_ids=torch.as_tensor(ids, device=self.device), is_global=True)

        def _state(self, action, original):
            data, names = self.robot.data, self.controller.command_names
            commands = torch.as_tensor(self.controller.commands, device=self.device)
            pick = lambda name: commands[:, names.index(name)]
            roll, pitch = pick('roll'), pick('pitch')
            scan = self.scanner.data.ray_hits_w.torch
            hits = scan[:, SCAN_POINTS // 2, 2]
            references = torch.as_tensor(self.controller.reference(), device=self.device)
            limits = self.drive.actuator_effort_limit
            velocity = self.drive.joint_vel if hasattr(self.drive, 'joint_vel') else data.joint_vel.torch[:, self.drive.joint_indices]
            feet_speed = data.body_link_vel_w.torch[:, self.feet, :2].norm(dim=-1)
            force = self.sensor.data.net_forces_w.torch[:, self.sensor_feet]
            command_xy = torch.stack((pick('lin_vel_x'), pick('lin_vel_y')), dim=1)
            flat = torch.as_tensor(self.skill != STEPS_SKILL, device=self.device, dtype=torch.float32).unsqueeze(-1)
            moving = (command_xy.norm(dim=-1) > MOVING_COMMAND).unsqueeze(-1)
            # Walking may change the leg rhythm; the upper body and every non-walking skill stay near the original.
            anchor = flat * torch.where(moving, self.upper_weight.expand(self.num_envs, -1), torch.ones_like(action))
            return dict(command_xy=command_xy, velocity_xy=data.root_lin_vel_b.torch[:, :2],
                        command_yaw=pick('ang_vel_z'), yaw_rate=data.root_ang_vel_b.torch[:, 2],
                        height=height_above_ground(data.root_pos_w.torch[:, 2], hits, self.env.scene.env_origins[:, 2]), target_height=pick('root_height'),
                        gravity_xy=data.projected_gravity_b.torch[:, :2], target_gravity_xy=torch.stack((torch.sin(pitch), -torch.sin(roll) * torch.cos(pitch)), dim=1),
                        upper_joints=data.joint_pos.torch[:, self.ids[self.upper]], upper_targets=references[:, self.upper], velocity_z=data.root_lin_vel_b.torch[:, 2],
                        angular_xy=data.root_ang_vel_b.torch[:, :2], action=action, previous_action=self.previous, torque=self.drive.applied_effort,
                        torque_ratio=self.drive.applied_effort / limits, joint_velocity=velocity, foot_slip=(self._contacts().float() * feet_speed ** 2).sum(1),
                        stumble=(force[..., :2].norm(dim=-1) > 2. * force[..., 2].abs().clamp(min=20.)).float().sum(1),
                        contact_time=self.sensor.data.current_contact_time.torch[:, self.sensor_feet],
                        air_time=self.sensor.data.current_air_time.torch[:, self.sensor_feet],
                        foot_clearance=foot_clearance(torch, data.body_link_pos_w.torch[:, self.feet], scan),
                        swing_height_target=SWING_HEIGHT_M + .8 * relief_ahead(scan[..., 2]),
                        anchor_weight=anchor, original_action=original)

        def step(self, actions):
            with torch.no_grad():
                original = frozen(self.original_input)
            raw = actions.clamp(-10., 10.)
            body = self.controller.apply(self.obs, raw.detach().cpu().numpy())
            targets = self.policy.direct.copy()
            targets[:, self.policy.action_ids] = body
            targets = np.clip(targets, self.policy.limits[:, :, 0], self.policy.limits[:, :, 1])
            if self.motion is None:
                self._pushes()
            _, _, terminated, truncated, _ = self.env.step(torch.as_tensor(targets, device=self.device, dtype=torch.float32))
            state = self._state(raw, original)
            terms = reward_terms(torch, state)
            if phase_gait:
                stance, blend, run = (torch.as_tensor(x, device=self.device) for x in self.phase_target)
                contact = state['contact_time'] > 0.
                match = (contact == stance).float().mean(dim=1)
                terms['phase_contact'] = 3. * blend.float() * (2. * match - 1.)
                terms['run_flight'] = (8. if run_propulsion else 2.) * (blend * run).float() * (~stance.any(dim=1) & ~contact.any(dim=1))
                if run_airborne:
                    # Reward observed flight, with the strongest incentive in the intended flight phase.
                    flight_weight = torch.where(stance.any(dim=1), 3., 15.)
                    terms['run_flight'] = flight_weight * (blend * run).float() * ~contact.any(dim=1)
                if walk_rhythm:
                    indices = self.rhythm_joints
                    target = self.controller.reference()[:, indices] + self.controller.act_default[indices]
                    actual = self.robot.data.joint_pos.torch[:, self.ids[indices]]
                    error = (actual - torch.as_tensor(target, device=self.device)) ** 2
                    terms['phase_contact'] *= 2.
                    terms['rhythm_tracking'] = 2. * blend.float() * torch.exp(-12. * error.mean(dim=1))
                terms['track_linear'] *= 1.7
                terms['single_stance'] *= 1. - run.float()
                if run_propulsion:
                    phase = torch.as_tensor(self.phase_gait.phase, device=self.device, dtype=torch.float32)
                    peak, offset = (.70, AIRBORNE_APEX_PHASE) if run_airborne else (.52, .16)
                    vz = peak * torch.sin(4. * torch.pi * (phase - offset))
                    terms['vertical_speed'] *= 1. - run.float()
                    weight = 2.5 if run_airborne else 1.
                    terms['run_push_off'] = weight * (blend * run).float() * torch.exp(-4. * (state['velocity_z'] - vz) ** 2)
            if track_swing_timing:
                timing_weight = 3. if walk_rhythm else 1.
                terms['slow_swing_timing'] = timing_weight * slow_swing_timing(
                    torch, state['contact_time'], state['air_time'], self.previous_air, state['command_xy'][:, 0])
                self.previous_air.copy_(state['air_time'])
            if self.motion is not None:
                reward = self.motion.observe(self, terms, state, terminated, truncated)
            else:
                reward = sum(terms.values()) - 50. * terminated.float()
            self.previous = raw.detach().clone()
            dones = terminated | truncated
            self.timer -= 1
            done = dones.nonzero().flatten().cpu().numpy()
            log = {f'Reward/{name}': value.mean() for name, value in terms.items()}
            log['Metrics/fall_rate'] = terminated.float().mean()
            log['Metrics/terrain_level'] = self.env.scene.terrain.terrain_levels.float().mean()
            moving = state['command_xy'].norm(dim=-1) > .1
            if bool(moving.any()):
                both = (state['contact_time'][moving] > 0.).all(dim=-1).float()
                log['Gait/double_support'] = both.mean()
                log['Gait/airborne_foot'] = (state['contact_time'][moving] <= 0.).float().mean()
            self.controls += 1
            if self.motion is None:
                self.metrics.update(per_step(torch, state))
            if len(done):
                ids = torch.as_tensor(done, device=self.device)
                self.policy.reset(done)
                if self.motion is None:
                    fallen = terminated[ids].cpu().numpy()
                    self.metrics.finish(done, self.skill[done], fallen, stair_height(self.start_level[done]))
                    self.sampler.update(self.skill[done], fallen.astype(float))
                    self._push_force(done, np.zeros((len(done), 2)))
                    self.push_until[done] = -1
                resample_delay(self.drive, ids)
                self.previous[ids] = 0.
                if track_swing_timing:
                    self.previous_air[ids] = 0.
                self._assign(done)
            if self.motion is None:
                for index, name in enumerate(SKILL_NAMES):
                    log[f'Skill/fail_{name}'] = torch.tensor(float(self.sampler.failure[index]))
                if self.controls % METRICS_EVERY_CONTROLS == 0:
                    log.update({name: torch.tensor(float(value)) for name, value in self.metrics.log().items()})
                    if self.metrics_path is not None:
                        report = write_metrics(self.metrics_path, self.metrics, self.controls, self.steps_per_iteration)
                        log['City/ready_checks'] = torch.tensor(float(report['ready']))
                again = np.flatnonzero(self.timer <= 0)
                if len(again):
                    self._command(again)
            else:
                self.motion.dashboard.flush()
            self.obs = self._measure()
            return self.get_observations(), reward, dones.long(), {'time_outs': truncated, 'log': log}

    return UnifiedVecEnv()


def load_original_weights(actor, layers):
    """Copy the original network into the rsl_rl actor."""
    import torch
    modules = [module for module in actor.mlp if isinstance(module, torch.nn.Linear)]
    if len(modules) != len(layers):
        raise ValueError('Actor layout differs from the original network')
    for index, (module, (weight, bias)) in enumerate(zip(modules, layers)):
        source = widen_input(weight, SCAN_POINTS) if index == 0 else weight
        if tuple(module.weight.shape) != source.shape:
            raise ValueError('Actor layer shape differs from the original network')
        module.weight.data.copy_(torch.as_tensor(source, device=module.weight.device, dtype=torch.float32))
        module.bias.data.copy_(torch.as_tensor(bias, device=module.bias.device, dtype=torch.float32))


def export_policy(actor, mean, std, path):
    """Save a CPU TorchScript policy that takes raw WBC observations plus the height scan."""
    import torch

    class Exported(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.mlp = copy.deepcopy(actor.mlp).cpu()
            self.register_buffer('mean', mean.cpu())
            self.register_buffer('std', std.cpu())

        def forward(self, obs):
            return self.mlp(torch.cat(((obs[..., :WBC_OBS] - self.mean) / self.std, obs[..., WBC_OBS:]), dim=-1))

    torch.jit.trace(Exported().eval(), torch.zeros(1, ACTOR_OBS)).save(str(path))


def evaluate(runner, vec_env, args, output, steps_per_iteration):
    """Roll out the deterministic policy on the training scene and record the same per-skill metrics."""
    import torch
    policy = runner.get_inference_policy(device=vec_env.device)
    obs = vec_env.get_observations()
    with torch.inference_mode():
        for _ in range(args.evaluate):
            obs, _, _, _ = vec_env.step(policy(obs))
    report = {'controls': vec_env.controls, 'num_envs': args.num_envs, 'seed': args.seed,
              'policy': args.resume or 'original body_latest.onnx',
              'profile': 'real-v1', 'sim_profile': 'balanced', 'delay_range_ms': [0, 40]}
    if vec_env.motion is None:
        metrics = write_metrics(output / 'metrics.json', vec_env.metrics, vec_env.controls, steps_per_iteration)
        report.update(ready=metrics['ready'], total=metrics['total'])
    else:
        vec_env.motion.save_trace()
        report.update(exercises=EXERCISES, traces='traces/robot-motion.npz')
    (output / 'evaluation.json').write_text(json.dumps(report, indent=1))


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--num_envs', type=int, default=2048)
    parser.add_argument('--iterations', type=int)
    parser.add_argument('--evaluate', type=int, metavar='CONTROLS',
                        help='run the deterministic policy for this many controls without learning and write metrics.json')
    parser.add_argument('--seed', type=int, default=17)
    parser.add_argument('--output', required=True)
    parser.add_argument('--resume')
    parser.add_argument('--slow-gait', action='store_true',
                        help='Fine-tune on flat ground for longer slow-walking swing phases')
    parser.add_argument('--phase-gait', action='store_true',
                        help='Fine-tune a phase-conditioned walk and jog on flat ground')
    parser.add_argument('--run-propulsion', action='store_true',
                        help='Emphasize a physical toe-off and airborne running phase')
    parser.add_argument('--run-airborne', action='store_true', help='Fine-tune the extended flight and push-off schedule')
    parser.add_argument('--walk-rhythm', action='store_true',
                        help='Emphasize longer steps and lateral balance in walking-only training')
    parser.add_argument('--walk-pauses', action='store_true',
                        help='Include stationary commands between walking intervals')
    parser.add_argument('--trailer-motion', action='store_true',
                        help='Train isolated trailer motion exercises from the audited original Green actor')
    add_launcher_args(parser)
    args = parser.parse_args()
    if (args.iterations is None) == (args.evaluate is None):
        parser.error('give exactly one of --iterations or --evaluate')
    if args.trailer_motion and (args.slow_gait or args.phase_gait):
        parser.error('--trailer-motion selects its own command schedule')
    if args.trailer_motion and args.iterations is not None and args.resume:
        parser.error('--trailer-motion training starts from the original Green actor; --resume is for evaluation')
    if args.trailer_motion and args.num_envs < len(EXERCISES):
        parser.error('--trailer-motion requires enough environments for all four exercises (use 100 or more)')
    if args.walk_rhythm and (not args.phase_gait or args.run_propulsion):
        parser.error('--walk-rhythm needs --phase-gait and a walking-only training run')
    if args.walk_pauses and not args.walk_rhythm:
        parser.error('--walk-pauses requires --walk-rhythm')
    if args.run_propulsion and not args.phase_gait:
        parser.error('--run-propulsion requires --phase-gait')
    if args.run_airborne and not args.run_propulsion:
        parser.error('--run-airborne requires --run-propulsion')
    if args.slow_gait and args.phase_gait:
        parser.error('choose one gait-training mode')
    if (args.slow_gait or args.phase_gait) and not args.resume and args.evaluate is None:
        parser.error('gait fine-tuning requires --resume')
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    import green_locomotion.wbc_task as wbc_task
    from green_locomotion.actuator_profile import enable_profile, load_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile
    from green_locomotion.standing_task import GreenPPOCfg, sample_fall
    from green_locomotion.wbc_policy import NativeGreenWBC
    from green_train.terrain import apply_terrain_scene
    import isaaclab.envs.mdp as mdp
    import onnx
    import torch
    from isaaclab.managers import EventTermCfg, SceneEntityCfg
    from isaaclab.utils import configclass
    from isaaclab_rl.rsl_rl import RslRlMLPModelCfg, check_rsl_rl_version, create_rsl_rl_runner, handle_deprecated_rsl_rl_cfg
    enable_profile(wbc_task, 'real-v1', load_sim_profile('balanced')['dt'], delay_range_s=(0., .04))
    noise = load_profile('real-v1')['sensor_noise']
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs, cfg.scene.env_spacing, cfg.seed, cfg.episode_length_s = args.num_envs, 4., args.seed, 16.
    apply_sim_profile(cfg, 'balanced')
    for name in list(vars(cfg.rewards)):
        setattr(cfg.rewards, name, None)
    cfg.events.material = EventTermCfg(func=mdp.randomize_rigid_body_material, mode='startup', params={
        'asset_cfg': SceneEntityCfg('robot', body_names='.*'), 'static_friction_range': (.4, 1.2),
        'dynamic_friction_range': (.4, 1.), 'restitution_range': (0., .2), 'num_buckets': 64})
    cfg.events.mass = EventTermCfg(func=mdp.randomize_rigid_body_mass, mode='startup', params={
        'asset_cfg': SceneEntityCfg('robot', body_names='.*'), 'mass_distribution_params': (.9, 1.1), 'operation': 'scale'})
    cfg.events.com = EventTermCfg(func=mdp.randomize_rigid_body_com, mode='startup', params={
        'asset_cfg': SceneEntityCfg('robot', body_names='torso'), 'com_range': {'x': (-.03, .03), 'y': (-.03, .03), 'z': (-.03, .03)}})
    apply_terrain_scene(cfg, flat_only=args.slow_gait or args.phase_gait or args.trailer_motion)
    if args.trailer_motion:
        cfg.terminations.fall.func = sample_fall

    @configclass
    class UnifiedPPOCfg(GreenPPOCfg):
        num_steps_per_env = 24
        max_iterations = args.iterations or 1
        save_interval = 25
        experiment_name = 'green_unified'
        obs_groups = {'actor': ['policy'], 'critic': ['critic']}
        actor = RslRlMLPModelCfg(hidden_dims=list(HIDDEN_DIMS), activation='elu', obs_normalization=False,
                                 distribution_cfg=RslRlMLPModelCfg.GaussianDistributionCfg(init_std=.08))
        critic = RslRlMLPModelCfg(hidden_dims=[1024, 512, 256], activation='elu', obs_normalization=True)

    agent = handle_deprecated_rsl_rl_cfg(UnifiedPPOCfg(), check_rsl_rl_version())
    agent.algorithm.entropy_coef, agent.algorithm.learning_rate, agent.algorithm.desired_kl = .001, 1e-4, .005
    if args.trailer_motion:
        agent.algorithm.learning_rate = 3e-5
        agent.algorithm.desired_kl = .002
        agent.algorithm.schedule = 'fixed'
        agent.algorithm.num_learning_epochs = 3
    graph_path = Path(os.environ['GREEN_WBC_FREEZE']) / 'body_latest.onnx'
    sha256 = hashlib.sha256(graph_path.read_bytes()).hexdigest()
    if args.trailer_motion and sha256 != ORIGINAL_GREEN_SHA256:
        raise ValueError(f'Original Green actor digest mismatch: {sha256}')
    with launch_simulation(cfg, args):
        env = wbc_task.make_env(cfg)
        dashboard = None
        try:
            graph = onnx.load(graph_path).graph
            raw_mean, raw_std, layers = extract_mlp(graph)
            mean, std = (torch.as_tensor(item, device=env.device, dtype=torch.float32) for item in (raw_mean, raw_std))
            frozen = build_actor(graph, SCAN_POINTS).to(env.device).eval()
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            trace_path = None
            if args.trailer_motion:
                dashboard = RewardDashboard(output, {'original_actor_sha256': sha256, 'seed': args.seed,
                    'exercises': EXERCISES, 'num_envs': args.num_envs, 'episode_s': cfg.episode_length_s,
                    'control_period_s': env.step_dt, 'actuators': 'real-v1 simulated limits',
                    'evaluation_checkpoint': args.resume, 'training': args.iterations is not None})
                if args.evaluate is not None:
                    trace_path = output / 'traces/robot-motion.npz'
            vec_env = build_vec_env(env, policy, frozen, mean, std, noise, args.seed, output / 'metrics.json',
                                    agent.num_steps_per_env, slow_gait=args.slow_gait, phase_gait=args.phase_gait,
                                    run_propulsion=args.run_propulsion, walk_rhythm=args.walk_rhythm,
                                    walk_pauses=args.walk_pauses, run_airborne=args.run_airborne,
                                    dashboard=dashboard, trace_path=trace_path)
            runner = create_rsl_rl_runner(vec_env, agent, str(output))
            load_original_weights(runner.alg.actor, layers)
            if args.trailer_motion:
                with torch.inference_mode():
                    obs = vec_env.get_observations()
                    error = (runner.alg.actor.mlp(obs['policy']) - frozen(vec_env.original_input)).abs().max().item()
                if error > 1e-5:
                    raise ValueError(f'Initial actor differs from original Green by {error}')
                provenance = {'original_actor': str(graph_path), 'original_actor_sha256': sha256,
                              'original_actor_max_action_error': error, 'evaluation_checkpoint': args.resume}
                (output / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
            if args.resume:
                runner.load(args.resume)
            if args.evaluate is not None:
                evaluate(runner, vec_env, args, output, agent.num_steps_per_env)
                return
            runner.learn(args.iterations, init_at_random_ep_len=False)
            runner.save(str(output / 'final.pt'))
            export_policy(runner.alg.actor, mean, std, output / 'unified.pt')
            if vec_env.motion is None:
                write_metrics(output / 'metrics.json', vec_env.metrics, vec_env.controls, agent.num_steps_per_env)
            (output / 'training.json').write_text(json.dumps({'iterations': args.iterations, 'num_envs': args.num_envs, 'seed': args.seed,
                'actor_obs': ACTOR_OBS, 'skills': list(SKILL_NAMES), 'skill_failure': vec_env.sampler.failure.tolist(),
                'profile': 'real-v1', 'sim_profile': 'balanced', 'delay_range_ms': [0, 40],
                'slow_gait': args.slow_gait, 'phase_gait': args.phase_gait, 'run_propulsion': args.run_propulsion,
                'walk_rhythm': args.walk_rhythm, 'walk_pauses': args.walk_pauses,
                'run_airborne': args.run_airborne, 'resume': args.resume,
                'trailer_exercises': EXERCISES if args.trailer_motion else None}, indent=1))
        finally:
            try:
                if dashboard is not None:
                    dashboard.close()
            finally:
                env.close()


if __name__ == '__main__':
    main()
