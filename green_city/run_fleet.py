"""Drive several physical Green robots through one Sirocco stage."""
import argparse
import json
import math
import os
from pathlib import Path
import time

from .street_slice import PROFILES, apply_city_scene, load_layout
from .terrain import apply_terrain, load_terrain

FLEET_SIZES = (4, 8, 12, 16)


def formation(size):
    if size not in FLEET_SIZES:
        raise ValueError(f"Expected a fleet size from {FLEET_SIZES}")
    sidewalk = [(x, y, 0., 0.) for x in (-5., -1.5, 2., 5.5) for y in (-2.25, 0., 2.25)]
    quay = [(0.65, 15.9, 0., 0.), (6.9, 17., 0., 0.),
            (6.9, 21., 0., 0.), (4.3, 18.1, .05, math.pi)]
    return (sidewalk[:8] + quay[:2] + sidewalk[8:] + quay[2:])[:size]


def spawn_reset(env, env_ids, starts):
    from green_locomotion.standing_task import reset_green
    import torch
    from isaaclab.utils.math import quat_from_euler_xyz

    reset_green(env, env_ids)
    robot = env.scene["robot"]
    starts = torch.as_tensor(starts, device=env.device)[env_ids]
    pose = robot.data.default_root_pose.torch[env_ids].clone()
    pose[:, :3] += starts[:, :3]
    zero = torch.zeros_like(starts[:, 3])
    pose[:, 3:] = quat_from_euler_xyz(zero, zero, starts[:, 3])
    robot.write_root_pose_to_sim_index(root_pose=pose, env_ids=env_ids)


def shared_geometry(cfg, layout, profile, assets, visuals):
    import isaaclab.sim as sim
    from isaaclab.assets import AssetBaseCfg
    from isaaclab.sensors import SensorBaseCfg
    from .courtyard import apply_courtyard

    apply_city_scene(cfg, layout, profile, assets, visuals=visuals)
    cfg.scene.city_probe = cfg.scene.city_probe_contact = None
    terrain = load_terrain()
    apply_terrain(cfg, terrain, terrain["city_origin_xy"])
    apply_courtyard(cfg)
    colours = {
        "floor": (.15, .24, .19), "football": (.82, .83, .77),
        "basketball": (.78, .26, .06), "parcel": (.45, .27, .13),
        "ramp": (.40, .44, .44), "landing": (.40, .44, .44),
        "receiver": (.12, .41, .32), "backboard": (.65, .71, .68),
        "rim": (.66, .14, .06), "pickup": (.28, .20, .14),
    }
    deck = sim.PreviewSurfaceCfg(diffuse_color=(.42, .40, .34), roughness=.84)
    cfg.scene.quay_approach = AssetBaseCfg(
        prim_path="/World/Shared/Quay_Approach", collision_group=-1,
        spawn=sim.CuboidCfg(size=(2.25, 10., .3), collision_props=sim.CollisionPropertiesCfg(),
                            visual_material=deck),
        init_state=AssetBaseCfg.InitialStateCfg(pos=(-5.875, 10., -.15)))
    cfg.scene.quay_crossing = AssetBaseCfg(
        prim_path="/World/Shared/Quay_Crossing", collision_group=-1,
        spawn=sim.CuboidCfg(size=(18.5, 1.9, .3), collision_props=sim.CollisionPropertiesCfg(),
                            visual_material=deck),
        init_state=AssetBaseCfg.InitialStateCfg(pos=(2.75, 14.05, -.15)))
    # Register each prop as a single world asset. No cloned walls, doors,
    # terrain or court. The articulation batch consists of robots only.
    for name, asset in tuple(vars(cfg.scene).items()):
        if isinstance(asset, SensorBaseCfg) and name.startswith("touch_"):
            setattr(cfg.scene, name, None)
        elif isinstance(asset, AssetBaseCfg) and asset.prim_path.startswith("{ENV_REGEX_NS}/"):
            if name == "robot":
                continue
            path = "/World/Shared/" + asset.prim_path.split("/", 1)[1]
            if name.startswith("terrain_"):
                palette = ((.36, .31, .24), (.44, .38, .28))
                asset.spawn.visual_material = sim.PreviewSurfaceCfg(
                    diffuse_color=palette[int(name.rsplit("_", 1)[1]) % 2], roughness=.85)
            if name.startswith("quay_"):
                suffix = name.removeprefix("quay_")
                key = suffix.removeprefix("access_").split("_", 1)[0]
                asset.spawn.visual_material = sim.PreviewSurfaceCfg(
                    diffuse_color=colours.get(key, (.64, .64, .56)), roughness=.66)
            setattr(cfg.scene, name, AssetBaseCfg(
                prim_path=path, collision_group=-1, spawn=asset.spawn,
                init_state=AssetBaseCfg.InitialStateCfg(pos=asset.init_state.pos, rot=asset.init_state.rot)))


def configure_show(env, assets):
    import carb
    import omni.ui as ui
    import omni.usd
    from omni.kit.viewport.utility import get_active_viewport_window
    from .lighting import lights

    stage = omni.usd.get_context().get_stage()
    window = get_active_viewport_window()
    if window is not None:
        ui.Workspace.get_window(window.name).undock()
        window.flags |= ui.WINDOW_FLAGS_NO_DOCKING | ui.WINDOW_FLAGS_NO_TITLE_BAR
        window.position_x = window.position_y = 0
        window.width = ui.Workspace.get_main_window_width()
        window.height = ui.Workspace.get_main_window_height()
        window.padding_x = window.padding_y = 0
        window.viewport_api.resolution = (2560, 1440)
    settings = carb.settings.get_settings()
    settings.set("/app/viewport/grid/enabled", False)
    settings.set("/rtx/post/dlss/execMode", 0)
    settings.set("/rtx/rtpt/maxBounces", 2)
    shots = (
        ("sunset", (-8., -12., 6.0), (2.5, 2., 1.2)),
        ("twilight", (4., 9.5, 7.2), (5.5, 20., .7)),
        ("sunset", (28., -15., 15.), (4., 11., 1.)),
    )

    def select(index):
        preset, eye, target = shots[index % len(shots)]
        if (assets / (preset + ".jpg")).is_file():
            lights(stage, assets, preset)
        env.sim.set_camera_view(eye, target)
        print("CITY VIEW", preset, eye, target, flush=True)

    return select


def run(env, policy, args, report, show):
    import numpy as np
    import torch

    robot = env.scene["robot"]
    sensors = env.scene.sensors["contact_forces"]
    feet = sensors.find_bodies(["left_ankle_roll_link", "right_ankle_roll_link"], preserve_order=True)[0]
    controls = round(args.seconds / env.step_dt)
    warmup = round(2. / env.step_dt)
    speeds = np.linspace(.28, .39, args.robots)
    with torch.inference_mode():
        env.reset(seed=args.seed)
        policy.reset()
        drive = robot.actuators["green_wbc"]
        if hasattr(drive, "delayed_targets"):
            drive.delayed_targets.clear()
        if show:
            show(report["episodes"] % 3)
        initial = robot.data.root_pos_w.torch.clone()
        maximum = torch.zeros(args.robots, device=env.device)
        supported = torch.zeros_like(maximum)
        falls = torch.zeros(args.robots, dtype=torch.bool, device=env.device)
        wall = time.monotonic()
        for step in range(controls):
            policy.command({"lin_vel_x": speeds * (~falls.cpu().numpy()) if step >= warmup else 0.})
            env.step(policy.action(env))
            pos = robot.data.root_pos_w.torch
            falls |= (pos[:, 2] - initial[:, 2] < -.35) | (robot.data.projected_gravity_b.torch[:, 2] > -.6)
            maximum = torch.maximum(maximum, (pos[:, :2] - initial[:, :2]).norm(dim=1))
            contact = sensors.data.net_normal_forces_w_history.torch[:, :, feet].norm(dim=-1)
            supported += (contact > 5.).any(dim=(1, 2))
        duration = time.monotonic() - wall
        report.update(
            robots=robot.num_instances, requested_robots=args.robots, seed=args.seed,
            joints_per_robot=robot.num_joints, controls=controls, simulation_seconds=controls * env.step_dt,
            wall_seconds=duration, realtime_factor=controls * env.step_dt / duration,
            shared_world=not env.scene.cfg.filter_collisions,
            episodes=report["episodes"] + 1,
            start_xyz=initial.cpu().tolist(), max_planar_travel_m=maximum.cpu().tolist(),
            foot_contact_fraction=(supported / controls).cpu().tolist(), falls=falls.cpu().tolist(),
        )
        Path("fleet-result.json").write_text(json.dumps(report, indent=2) + "\n")
        print("FLEET", report["episodes"], report["robots"], "robots; falls", int(falls.sum()), flush=True)
        if show:
            for _ in range(args.hold_frames):
                env.sim.render()


def main():
    from isaaclab.app import add_launcher_args, launch_simulation

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True, help="Prepared city USD pack")
    parser.add_argument("--robots", type=int, choices=FLEET_SIZES, default=12)
    parser.add_argument("--seconds", type=float, default=8.)
    parser.add_argument("--profile", choices=PROFILES, default="base")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--show", action="store_true", help="Use the live Kit viewport and city lighting")
    parser.add_argument("--hold-frames", type=int, default=60)
    parser.add_argument("--repeat", action="store_true", help="Restart at episode boundaries on display")
    add_launcher_args(parser)
    parser.set_defaults(device="cpu")
    args = parser.parse_args()
    if args.repeat and not args.show:
        parser.error("--repeat requires --show")
    if not 2.5 <= args.seconds <= 12.:
        parser.error("--seconds must be within 2.5–12.0 for the initial walking routes")
    assets = args.assets.resolve()
    if not ((assets / "road.usda").is_file() and (assets / "surroundings.usda").is_file()):
        parser.error("--assets must contain road.usda and surroundings.usda")

    from green_locomotion import wbc_task
    from green_locomotion.actuator_profile import enable_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile
    from green_locomotion.wbc_policy import NativeGreenWBC

    layout = load_layout()
    profile = layout["profiles"][args.profile]["sim_profile"]
    enable_profile(wbc_task, "real-v1", load_sim_profile(profile)["dt"])
    cfg = wbc_task.GreenWBCCfg()
    apply_sim_profile(cfg, profile)
    cfg.scene.num_envs = args.robots
    cfg.scene.filter_collisions = False
    cfg.episode_length_s = args.seconds + 5.
    cfg.seed = args.seed
    cfg.events.reset.func = spawn_reset
    cfg.events.reset.params = {"starts": formation(args.robots)}
    report = {"asset_root": str(assets), "profile": args.profile, "episodes": 0}
    with launch_simulation(cfg, args):
        shared_geometry(cfg, layout, args.profile, assets, visuals=True)
        env = wbc_task.make_env(cfg, shared_world=True)
        try:
            policy = NativeGreenWBC(env, os.environ["GREEN_WBC_FREEZE"])
            show = configure_show(env, assets) if args.show else None
            run(env, policy, args, report, show)
            if args.repeat:
                import omni.kit.app
                app = omni.kit.app.get_app()
                while app.is_running():
                    run(env, policy, args, report, show)
        finally:
            env.close()
            Path("fleet-result.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
