"""Fine-tune a shared motor checkpoint in contact simulation using clipped PPO."""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path

import numpy as np
import torch
from torch import nn


class BalanceMotor(nn.Module):
    def __init__(self, base, residual_only=False):
        super().__init__()
        self.base = base
        self.stance_feedback = not residual_only
        if residual_only:
            backbone = base.actor.base.actor
        else:
            backbone = base.actor
        self.register_buffer("input_mean", backbone.mean.detach().clone())
        self.register_buffer("input_std", backbone.std.detach().clone())
        self.balance = nn.Sequential(
            nn.Linear(167, 128), nn.Tanh(), nn.Linear(128, 96), nn.Tanh(), nn.Linear(96, 25)
        )
        nn.init.zeros_(self.balance[-1].weight)
        nn.init.zeros_(self.balance[-1].bias)
        # Bias the initial running pose toward the measured sagittal arm angles.
        posture = torch.zeros(25)
        posture[[13, 18]] = 0.38
        posture[[16, 21]] = -1.05
        self.register_buffer('posture', posture * float(not residual_only))

    def features(self, x, feedback):
        normalized = ((x[:, :116] - self.input_mean) / self.input_std).clamp(-5.0, 5.0)
        return torch.cat((normalized, x[:, 116:117], feedback), 1)

    def gate(self, feedback):
        return feedback[:, 25:26] * ((feedback[:, 42:43] - 0.5) / 1.1).clamp(0.0, 1.0)

    def balance_targets(self, feedback):
        # Rotate the support hip against the requested body turn. Move the
        # swing foot across the capture point to correct lateral drift.
        contact = (feedback[:, 48:50] / 0.055).clamp(0.0, 1.0)
        travel = feedback[:, 46:47]
        turn = feedback[:, 47:48]
        roll = travel * (0.68 - 2.2 * contact)
        yaw = turn * (0.30 - 1.8 * contact)
        zero = torch.zeros_like(feedback[:, :1])
        left = torch.cat((zero, roll[:, :1], yaw[:, :1], zero, zero, zero), 1)
        right = torch.cat((zero, roll[:, 1:], yaw[:, 1:], zero, zero, zero), 1)
        return torch.cat((left, right, torch.zeros_like(feedback[:, :13])), 1) * float(
            self.stance_feedback
        )

    def forward(self, x, command, feedback):
        correction = self.balance(self.features(x, feedback)).tanh()
        return self.base(x, command, feedback) + self.gate(feedback) * (
            self.posture + self.balance_targets(feedback) + correction
        )


def advantages(reward, value, alive, bootstrap):
    gae = torch.zeros_like(bootstrap)
    values = []
    for r, v, continuation in zip(reward.flip(0), value.flip(0), alive.flip(0)):
        delta = r + 0.985 * bootstrap * continuation - v
        gae = delta + 0.985 * 0.95 * continuation * gae
        values.append(gae)
        bootstrap = v
    return torch.stack(values[::-1])


def train(a):
    from isaaclab.app import launch_simulation
    from isaaclab.utils.math import euler_xyz_from_quat
    from . import wbc_task
    from .actuator_profile import enable_profile
    from .old_wbc import load_controller_config
    from .sim_profile import apply_sim_profile, load_sim_profile
    from .human_motion import HumanMotionPolicy, anatomy
    from .wbc_policy import NativeGreenWBC
    from .phase_gait import PhaseGait
    from green_city.green_city_77_gait import ArmSwing
    from green_city.green_city_77_neighborhood import assign_residents

    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    cfg = wbc_task.GreenWBCCfg()
    apply_sim_profile(cfg, 'balanced')
    enable_profile(wbc_task, 'real-v1', load_sim_profile('balanced')['dt'])
    cfg.seed = a.seed
    cfg.scene.num_envs = a.num_envs
    cfg.scene.env_spacing = 5.0
    cfg.episode_length_s = 20.0
    cfg.terminations.fall = None
    conf = load_controller_config(os.environ['GREEN_WBC_FREEZE'])
    extra = {k: b'' for k in ('motions.npz', 'feedback.json', 'training.json', 'population.json')}
    with launch_simulation(cfg, a):
        env = wbc_task.make_env(cfg, controller_config=conf)
        try:
            base = torch.jit.load(str(a.actor), map_location=env.device, _extra_files=extra).eval()
            model = BalanceMotor(base, residual_only=a.residual_only).to(env.device)
            critic = nn.Sequential(
                nn.Linear(167, 128), nn.Tanh(), nn.Linear(128, 96), nn.Tanh(), nn.Linear(96, 1)
            ).to(env.device)
            optimizer = torch.optim.Adam(
                [
                    {'params': model.balance.parameters(), 'lr': 0.00022},
                    {'params': critic.parameters(), 'lr': 0.001},
                ]
            )
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'], controller_config=conf)
            robot = env.scene['robot']
            sensor = env.scene.sensors['contact_forces']
            ankles = ['left_ankle_roll_link', 'right_ankle_roll_link']
            feet = sensor.find_bodies(ankles, preserve_order=True)[0]
            joints = robot.find_bodies(ankles, preserve_order=True)[0]
            pelvis = robot.body_names.index('pelvis_link')
            n = a.num_envs
            roles = [next(r for r in assign_residents(i) if r.running) for i in range(n)]
            running = np.ones(n, bool)
            command = torch.tensor([[0.0, 1.0]], device=env.device).expand(n, 2)
            pitch = ['left_shoulder_pitch_joint', 'right_shoulder_pitch_joint']
            with np.load(BytesIO(extra['motions.npz'])) as library:
                lane_gain = float(library['lane_gain']) if 'lane_gain' in library else 1.0
            sd = 0.17
            history = []

            def features_for(obs, motion_feedback):
                x = torch.cat(
                    (
                        torch.as_tensor(obs, device=env.device),
                        (robot.data.body_link_pos_w.torch[:, pelvis, 2:3] - 0.9).clamp(-0.5, 0.5),
                    ),
                    1,
                )
                fb = torch.cat(
                    (
                        motion_feedback,
                        sensor.data.current_contact_time.torch[:, feet].clamp(0, 1),
                    ),
                    1,
                )
                return x, fb, model.features(x, fb)

            def infer(obs):
                feedback = torch.as_tensor(human.motor_feedback, device=env.device)
                x, fb, features = features_for(obs, feedback)
                mu = model.balance(features)
                sample = mu + sd * torch.randn_like(mu)
                prob = -0.5 * ((sample - mu) / sd).square().sum(1)
                value = critic(features).squeeze(1)
                gate = model.gate(fb)
                old.append((features, sample, prob, value, mask & (gate[:, 0] > 0.05)))
                output = base(x, command, fb) + gate * (
                    model.posture + model.balance_targets(fb) + sample.tanh()
                )
                return output.clamp(-10, 10).cpu().numpy()

            policy.controller.inference = infer
            for update in range(a.updates):
                if update % a.episode_updates == 0:
                    env.reset(seed=a.seed + update)
                    policy.reset()
                    human = HumanMotionPolicy(BytesIO(extra['motions.npz']), robot, 0.02)
                    gait = PhaseGait(
                        policy.controller, 0.02, propulsion=True, walk_rhythm=True, spring_run=True
                    )
                    swing = ArmSwing(n, 0.02)
                    start = robot.data.root_pos_w.torch[:, :2].clone()
                    delay = rng.uniform(1.6, 2.9, n)
                    mask = torch.ones(n, dtype=torch.bool, device=env.device)
                    neutral = policy.controller.commands[
                        :, [policy.controller.command_names.index(k) for k in pitch]
                    ].copy()
                    cruise_velocity = np.zeros(n)
                    time_step = 0
                old = []
                rewards = []
                continuations = []
                for j in range(40):
                    t = time_step * 0.02
                    time_step += 1
                    with torch.no_grad():
                        yaw = euler_xyz_from_quat(robot.data.root_quat_w.torch)[2].cpu().numpy()
                        drift = (robot.data.root_pos_w.torch[:, 1] - start[:, 1]).cpu().numpy()
                        v = robot.data.root_lin_vel_w.torch
                        vx = 2.42 * (t > delay)
                        if a.residual_only:
                            cruise_velocity += (1.0 - np.exp(-0.02 / 0.24)) * (
                                v[:, 0].cpu().numpy() - cruise_velocity
                            )
                            vx = np.where(
                                vx > 0.0,
                                np.maximum(0.3, vx - 1.8 * np.maximum(0.0, cruise_velocity - 1.80)),
                                0.0,
                            )
                        steering = np.clip(
                            -1.8 * (np.arctan2(drift, 1.5) + np.arctan2(np.sin(yaw), np.cos(yaw))),
                            -0.45,
                            0.45,
                        )
                        vy = lane_gain * np.clip(
                            -1.15 * drift - 0.38 * v[:, 1].cpu().numpy(), -0.22, 0.22
                        )
                        arm = neutral + swing.advance(
                            robot.data.body_link_pos_w.torch[:, joints, :2].cpu().numpy(), yaw, vx
                        )
                        refs, _, blend, run = gait.advance(
                            vx,
                            running,
                            contact_time=sensor.data.current_contact_time.torch[:, feet].cpu().numpy(),
                        )
                        cmd = dict(
                            refs,
                            lin_vel_x=vx,
                            lin_vel_y=vy,
                            ang_vel_z=steering,
                            pitch=(0.03 + 0.06 * run) * blend,
                            **dict(zip(pitch, arm.T)),
                        )
                        human.apply(cmd, robot, roles, running, None, None, {}, t, 0.75)
                        policy.command(cmd)
                        _, _, term, trunc, _ = env.step(policy.action(env))
                        if bool((term | trunc).any()):
                            raise RuntimeError('Unexpected reset during PPO rollout')
                        pos = robot.data.root_pos_w.torch
                        upright = -robot.data.projected_gravity_b.torch[:, 2]
                        v = robot.data.root_lin_vel_w.torch
                        fb = torch.as_tensor(human.motor_feedback, device=env.device)
                        measured, _, _ = anatomy(
                            robot.data.body_link_pos_w.torch[:, human.indices].cpu().numpy()
                        )
                        delta = measured - human.last_angles
                        delta = np.arctan2(np.sin(delta), np.cos(delta))
                        dq = human.omega + (1.0 - np.exp(-0.02 / 0.055)) * (delta / 0.02 - human.omega)
                        change = torch.as_tensor(delta, device=env.device, dtype=fb.dtype)
                        rate_change = torch.as_tensor(
                            dq - human.omega, device=env.device, dtype=fb.dtype
                        )
                        err = (fb[:, :12] - change).abs().mean(1)
                        rate_error = (fb[:, 12:24] - 0.1 * rate_change).abs().mean(1)
                        lateral = (pos[:, 1] - start[:, 1]).abs()
                        live = (pos[:, 2] > 0.58) & (upright > 0.65) & (lateral < 0.85)
                        reward = (
                            2.0 * torch.exp(-3.0 * err)
                            + 0.7 * torch.exp(-1.7 * rate_error)
                            + 1.2 * torch.exp(-2.0 * (v[:, 0] - 1.95).square())
                            + 1.5 * torch.exp(-5.0 * lateral)
                            - 1.1 * v[:, 1].abs()
                            + 0.5 * upright
                        ) * 0.2
                        if a.residual_only:
                            contacts = sensor.data.current_contact_time.torch[:, feet]
                            both_airborne = (contacts.max(1).values <= 0.0) & (v[:, 0] > 1.1)
                            reward += 0.18 * both_airborne + 0.35 * torch.exp(-5.0 * err)
                            reward -= (v[:, 0] - 2.5).clamp_min(0.0).square()
                            live &= v[:, 0].abs() < 3.0
                        reward = torch.where(live, reward, -3.0)
                        rewards.append(reward)
                        continuations.append(live & mask)
                        mask = mask & live
                f, act, logp, vs, valid = map(torch.stack, zip(*old))
                with torch.no_grad():
                    # Bootstrap truncations within an episode. Fall transitions terminate GAE.
                    tail = torch.zeros_like(vs[-1])
                    if (update + 1) % a.episode_updates:
                        # Evaluate the physical state reached by the last transition.
                        # The last task command is held between two command samples.
                        motion = fb.clone()
                        motion[:, :12] -= change
                        motion[:, 12:24] -= 0.1 * rate_change
                        motion[:, 30:42] += change
                        obs = policy.controller.observe(policy.measurements(env))
                        _, _, next_features = features_for(obs, motion)
                        tail = critic(next_features).squeeze(1)
                    adv = advantages(torch.stack(rewards), vs, torch.stack(continuations), tail)
                    ret = vs + adv
                    select = valid.flatten()
                    f = f.flatten(0, 1)[select]
                    act = act.flatten(0, 1)[select]
                    logp = logp.flatten()[select]
                    ret = ret.flatten()[select]
                    adv = adv.flatten()[select]
                    if len(adv) >= 64:
                        adv = (adv - adv.mean()) / (adv.std() + 1e-6)
                for epoch in range(4 if len(adv) >= 64 else 0):
                    for idx in torch.randperm(len(f), device=env.device).split(512):
                        mu = model.balance(f[idx])
                        p = -0.5 * ((act[idx] - mu) / sd).square().sum(1)
                        ratio = (p - logp[idx]).clamp(-8.0, 8.0).exp()
                        surrogate = torch.minimum(ratio * adv[idx], ratio.clamp(0.85, 1.15) * adv[idx])
                        loss = (
                            -surrogate.mean()
                            + 0.25 * (critic(f[idx])[:, 0] - ret[idx]).square().mean()
                            + 0.015 * mu.square().mean()
                        )
                        optimizer.zero_grad()
                        loss.backward()
                        torch.nn.utils.clip_grad_norm_(
                            list(model.balance.parameters()) + list(critic.parameters()), 0.6
                        )
                        optimizer.step()
                record = dict(
                    update=update + 1,
                    transitions=len(f),
                    alive=float(mask.float().mean()),
                    reward=float(torch.stack(rewards)[valid].mean()) if len(adv) else None,
                )
                history.append(record)
                print(json.dumps(record), flush=True)
                if (update + 1) % 8 == 0 or update + 1 == a.updates:
                    extra['ppo.json'] = json.dumps(dict(seed=a.seed, num_envs=n, history=history))
                    torch.jit.save(
                        torch.jit.script(model.eval()),
                        str(a.output / f'motor-{update+1}.pt'),
                        _extra_files=extra,
                    )
                    (a.output / 'history.json').write_text(json.dumps(history, indent=2))
        finally:
            env.close()


if __name__ == '__main__':
    from isaaclab.app import add_launcher_args

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--actor', type=Path, required=True)
    p.add_argument(
        '--residual-only',
        action='store_true',
        help='Fit an additional correction around a contact-trained actor',
    )
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--episode-updates', type=int, default=16, choices=(8, 16))
    p.add_argument('--updates', type=int, default=64)
    p.add_argument('--num-envs', type=int, default=100, choices=(100, 512))
    p.add_argument('--seed', type=int, default=8127)
    add_launcher_args(p)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    train(args)
