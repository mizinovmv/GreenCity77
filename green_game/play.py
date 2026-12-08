"""Play Last Parcel with a real Green, the city curb and native gamepad input."""
import argparse
import json
from math import isfinite
import os
from pathlib import Path
import time

from green_city.curb import APPROACH_SPEED_M_S, curb_ground, curb_start, guard_root_writes
from green_city.episode import EPISODE, feet_on_top
from green_city.street_slice import apply_city_scene, load_layout, world_center
from .gamepad import CommandFilter, Gamepad, find_gamepad

ANKLES = ['left_ankle_roll_link', 'right_ankle_roll_link']
LABELS = {'approach': 'Walk to the curb', 'climb': 'Climb onto the plaza',
          'entrance': 'Walk to the entrance', 'arrived': 'Entrance reached',
          'fall': 'Green fell', 'timeout': 'Time expired', 'invalid_state': 'Invalid simulation state'}


class GameEpisode:
    def __init__(self, layout, seconds):
        self.layout, self.seconds = layout, seconds
        self.phase = 'approach'
        self.curb_x = world_center(layout, [layout['boxes'][layout['route']['curb']][0], 0., 0.])[0]
        door = layout['door']
        self.entrance = world_center(layout, [layout['route']['finish_x_m'], door['hinge_xy'][1] + door['width'] / 2, .1])
        self.entrance_half_width = door['width'] / 2
        self.transitions = []

    @property
    def finished(self):
        return self.phase in ('arrived', 'fall', 'timeout', 'invalid_state')

    def update(self, elapsed, base, foot_pos, loads, fallen):
        if self.finished:
            return
        phase = self.phase
        if not all(map(isfinite, (elapsed, *base, *foot_pos, *loads))):
            self.phase = 'invalid_state'
        elif fallen:
            self.phase = 'fall'
        elif elapsed >= self.seconds:
            self.phase = 'timeout'
        elif phase == 'approach' and base[0] >= self.curb_x - .5 and abs(base[1]) <= EPISODE['corridor_half_width_m']:
            self.phase = 'climb'
        elif phase in ('climb', 'entrance'):
            on_plaza = all(feet_on_top({'foot_pos': foot_pos, 'contact_force': loads}, self.layout))
            if on_plaza and phase == 'climb':
                self.phase = 'entrance'
            elif on_plaza and base[0] >= self.entrance[0] and abs(base[1] - self.entrance[1]) <= self.entrance_half_width:
                self.phase = 'arrived'
        if phase != self.phase:
            self.transitions.append({'phase': self.phase, 'sim_time_s': elapsed})
            print(LABELS[self.phase], flush=True)


def play(env, pad, task, checkpoint, seed, show=None):
    import torch
    from green_locomotion.actuator_profile import attach_sensor_noise, load_profile
    from green_locomotion.terrain_residual import attach_terrain_residual
    from green_locomotion.wbc_policy import NativeGreenWBC

    env.reset(seed=seed)
    robot = env.scene['robot']
    if robot.is_fixed_base or env.cfg.sim.gravity[2] >= 0.:
        raise ValueError('Last Parcel requires a free base and gravity')
    guard_root_writes(robot)
    sensor = env.scene.sensors['contact_forces']
    ankles = robot.find_bodies(ANKLES, preserve_order=True)[0]
    feet = sensor.find_bodies(ANKLES, preserve_order=True)[0]
    policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
    attach_terrain_residual(env, policy, checkpoint, curb_ground(task.layout, missing=0.))
    attach_sensor_noise(policy, load_profile('real-v1'), seed)
    commands = CommandFilter(max_forward=APPROACH_SPEED_M_S)
    dt = env.step_dt
    peak_command = 0.
    start = time.monotonic()
    elapsed = 0.
    with torch.inference_mode():
        for step in range(1, round(task.seconds / dt) + 2):
            state = pad.poll()
            if elapsed >= 2.:
                target = commands.update(state, pad.connected, time.monotonic(), dt)
                policy.command(target)
                peak_command = max(peak_command, target['lin_vel_x'])
            _, _, terminated, _, _ = env.step(policy.action(env))
            elapsed = round(step * dt, 6)
            base = robot.data.root_pos_w.torch[0].tolist()
            positions = robot.data.body_link_pos_w.torch[0, ankles].flatten().tolist()
            loads = sensor.data.net_normal_forces_w_history.torch[0, 0, feet].norm(dim=-1).tolist()
            fallen = bool(terminated[0]) or env.green_forward_runs[0].fallen
            task.update(elapsed, base, positions, loads, fallen)
            if show:
                show(task.phase, elapsed)
            if task.finished:
                break
            time.sleep(max(0., start + elapsed - time.monotonic()))
    return {'phase': task.phase, 'success': task.phase == 'arrived', 'sim_time_s': elapsed,
            'transitions': task.transitions, 'peak_command_m_s': peak_command,
            'controller_connected': pad.connected, 'final_base_xyz': base}


def main():
    from isaaclab.app import add_launcher_args, launch_simulation

    parser = argparse.ArgumentParser(description='Play Last Parcel in Port Lazurny')
    parser.add_argument('--profile', choices=['detailed'], default='detailed')
    parser.add_argument('--terrain-residual', type=Path, required=True)
    parser.add_argument('--seconds', type=float, default=75.)
    parser.add_argument('--seed', type=int, default=17)
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    if not isfinite(args.seconds) or args.seconds <= 2.:
        parser.error('--seconds must leave time to walk after the 2 s warmup')
    checkpoint = args.terrain_residual.resolve()
    if not checkpoint.is_file():
        parser.error('--terrain-residual must point to an exported checkpoint')
    path, name, motion = find_gamepad()
    if not path:
        parser.error('A readable Sony controller is required')

    from green_locomotion import wbc_task
    from green_locomotion.actuator_profile import enable_profile

    enable_profile(wbc_task, 'real-v1')
    layout = curb_start(load_layout())
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs, cfg.seed, cfg.episode_length_s = 1, args.seed, args.seconds + 2.
    print(f'{name} at {path}. Left stick to walk, right stick to steer, Circle to stop.', flush=True)
    print(LABELS['approach'], flush=True)
    graphical = 'kit' in (args.visualizer or ())
    if graphical:
        from isaaclab_visualizers.kit import KitVisualizerCfg
        cfg.sim.visualizer_cfgs = [KitVisualizerCfg(headless=False, origin_type='asset',
            origin_env_index=0, origin_track_path='robot', eye=(-3.4, -3.6, 2.1), lookat=(1., 0., .75))]
        cfg.sim.render_interval = cfg.decimation
    with launch_simulation(cfg, args):
        from green_city.assets.pack import write_city_assets
        assets = Path('city-assets').resolve()
        write_city_assets(assets, layout)
        if graphical:
            from green_city.assets.coast import write_surroundings
            write_surroundings(assets, layout)
        apply_city_scene(cfg, layout, args.profile, assets, visuals=graphical)
        env = wbc_task.make_env(cfg)
        try:
            show, panel = None, None
            if graphical:
                import omni.ui as ui
                panel = ui.Window('Last Parcel', width=320, height=88)
                with panel.frame:
                    label = ui.Label(LABELS['approach'])

                def show(phase, elapsed):
                    label.text = f'{LABELS[phase]}  ·  {max(0., args.seconds - elapsed):.0f} s'

            pad = Gamepad(path, motion)
            try:
                result = play(env, pad, GameEpisode(layout, args.seconds), checkpoint, args.seed, show)
            finally:
                pad.close()
            result.update(seed=args.seed, controller=name, motion_node=motion)
            Path('result.json').write_text(json.dumps(result, indent=2) + '\n')
            if graphical:
                hold_until = time.monotonic() + 2.
                while time.monotonic() < hold_until:
                    env.sim.render()
        finally:
            env.close()
            if panel:
                panel.destroy()


if __name__ == '__main__':
    main()
