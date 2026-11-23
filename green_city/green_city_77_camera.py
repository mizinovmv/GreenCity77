"""Kit cameras and practical lights for the ongoing green_city_77_ simulation."""
from pathlib import Path

from .green_city_77_routes import CROSSINGS
from .green_head_finish import apply_green_head_finish, update_green_head_light

# Cut positions are fractions of the episode. Dolly offsets are metres per shot.
SHOTS = (
    (0., 'sunset', (-48.0,6.3,9.1), (-35.4,-5.3,4.8), (1.58,.54,-1.25), 25.),
    (.206, 'sunset', (-59.65,-5.85,3.16), (-60.88,.3,.86), (-.74,.37,-.36), 28.),
    (.414, 'sunset', (-30.4,3.60,2.85), (-38.7,-.70,1.57), (-2.80,-.20,-.36), 28.),
    (.572, 'sunset', (-41.65,-4.1,2.8), (-48.25,-7.93,1.93), (-1.03,.12,-.33), 29.),
    (.716, 'twilight', (-17.50,5.17,2.62), (-24.85,8.07,1.42), (-2.30,.15,-.12), 30.),
    (.857, 'twilight', (-4.8,5.4,7.8), (-27.9,-4.42,2.5), (-2.16,-.47,-.31), 25.),
)
VIDEO_NAME = 'green_city_77_0000.mp4'
VIDEO_OFFSET_CONTROLS = 20


def configure_video(cfg, args):
    from isaaclab.envs.utils.video_recorder_cfg import VideoRecorderCfg
    from isaaclab_visualizers.kit import KitVisualizerCfg

    args.enable_cameras = args.headless = args.video = True
    args.visualizer = 'kit'
    args.kit_args += ' --/rtx/hydra/readTransformsFromFabricInRenderDelegate=false'
    cfg.sim.use_fabric = False
    cfg.sim.visualizer_cfgs = [KitVisualizerCfg(headless=True, window_width=1920, window_height=1080,
                                                 eye=SHOTS[0][2], lookat=SHOTS[0][3])]
    cfg.sim.render_interval = 2 * cfg.decimation
    controls = round(args.seconds / (cfg.sim.dt * cfg.decimation))
    cfg.video_recorders = [VideoRecorderCfg(source='visualizer:kit', output_dir=str(Path.cwd()),
        output_filename_prefix='green_city_77_', fps=25, frame_stride=2, step_offset=VIDEO_OFFSET_CONTROLS,
        video_length=controls-VIDEO_OFFSET_CONTROLS)]


def stage_lights(stage, coast, preset):
    from pxr import UsdLux
    from .lighting import lights

    lights(stage, coast, preset)
    sun = UsdLux.DistantLight.Get(stage, '/World/Sun')
    sun.GetOrderedXformOps()[0].Set((-67., -17., -21.))
    sun.GetIntensityAttr().Set(2600. if preset == 'sunset' else 455.)
    UsdLux.DomeLight.Get(stage, '/World/Sky').GetIntensityAttr().Set(1280. if preset == 'sunset' else 950.)
    # Broad skylight opens the street-facing flanks in shade. The panorama and
    # waterfront supply the reflections across the paint and curved windshields.
    bounce = UsdLux.DistantLight.Define(stage, '/World/green_city_77_lights/StreetFill')
    bounce.CreateAngleAttr(42.)
    bounce.CreateColorAttr((.73,.84,1.))
    bounce.CreateIntensityAttr(390. if preset == 'sunset' else 85.)
    bounce.CreateSpecularAttr(0.)
    if not bounce.GetOrderedXformOps():
        bounce.AddRotateXYZOp().Set((58.,5.,24.))
    for i, x in enumerate((-49.,-38.,-29.,-19.,-8.)):
        for label, y, z, radius, color, power in (
            ('Window', -9.08, 3.06, .7, (1.,.72,.47), 6900.),
            ('Water', 5.18, 4.15, 1.48, (.66,.82,1.), 8900.),
        ):
            lamp = UsdLux.SphereLight.Define(stage, f'/World/green_city_77_lights/{label}_{i}')
            lamp.CreateRadiusAttr(radius)
            lamp.CreateColorAttr(color)
            lamp.CreateIntensityAttr(power*(1.15 if preset == 'twilight' else .7))
            lamp.CreateSpecularAttr(.065)
            if not lamp.GetOrderedXformOps():
                lamp.AddTranslateOp().Set((x,y,z))


class GreenCity77Camera:
    def __init__(self, env, coast, seconds):
        import carb

        self.env, self.coast, self.seconds = env, coast, seconds
        self.stage = env.scene.stage
        self.head_light = apply_green_head_finish(self.stage, (f'{path}/Robot' for path in env.scene.env_prim_paths))
        self.crosswalk_green = [False] * len(CROSSINGS)
        self.shot = None
        settings = carb.settings.get_settings()
        settings.set('/app/viewport/grid/enabled', False)
        settings.set('/rtx/post/dlss/execMode', 2)
        settings.set('/rtx/post/tvNoise/enabled', False)
        settings.set('/rtx/directLighting/sampledLighting/enabled', True)
        settings.set('/rtx/directLighting/sampledLighting/irradiance/denoiser/enabled', True)
        settings.set('/rtx/rtpt/maxBounces', 2)

    def before_step(self, t):
        from pxr import UsdGeom

        update_green_head_light(self.stage, self.head_light, t)
        for i, (_, opens_at) in enumerate(CROSSINGS):
            if t >= opens_at and not self.crosswalk_green[i]:
                for side in range(2):
                    path = f'/World/green_city_77_/Signals/Cross_{i}_{side}'
                    for color, visibility in (('Red', UsdGeom.Tokens.invisible), ('Green', UsdGeom.Tokens.inherited)):
                        for lens in self.stage.GetPrimAtPath(path+'/'+color).GetChildren():
                            UsdGeom.Imageable(lens).GetVisibilityAttr().Set(visibility)
                self.crosswalk_green[i] = True
        fraction = t/self.seconds
        index = max(i for i, shot in enumerate(SHOTS) if shot[0] <= fraction)
        start, preset, eye, target, offset, focal = SHOTS[index]
        if index != self.shot:
            stage_lights(self.stage, self.coast, preset)
            self.shot = index
            print(f'Camera {index+1}: {preset} at {t:.2f}s', flush=True)
        end = SHOTS[index+1][0] if index+1 < len(SHOTS) else 1.
        u = (fraction-start)/(end-start)
        self.env.sim.set_camera_view(tuple(a+b*u for a,b in zip(eye,offset)), target)
        camera = UsdGeom.Camera.Get(self.stage, '/OmniverseKit_Persp')
        if camera:
            camera.GetFocalLengthAttr().Set(focal)
