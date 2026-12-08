"""Render a green_city_77_ cinematic from a verified physics recording using Kit RTX."""

import argparse
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
import traceback

import numpy as np

from .green_city_77_cinematography import FPS, RESOLUTION, plan_shots
from .green_city_77_recording import RecordedTake, file_sha256
from .green_city_77_sport import add_ball_cover
from .green_head_finish import apply_green_head_finish
from .showcase import dress_green_shells, light_showcase, plan_showcase


CAMERA = '/World/CinematicCamera'
DLSS = {'performance': 0, 'balanced': 1, 'quality': 2}


def open_replay(path, take):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics

    from green_arena.inputs import USD

    identity = {'observations_sha256': take.observations_sha256, 'fleet_result_sha256': take.report_sha256,
                'replay_schema': 2}
    if path.is_file():
        stage = Usd.Stage.Open(str(path))
        legacy = identity | {'replay_schema': 1}
        if stage is None or stage.GetRootLayer().customLayerData not in (identity, legacy):
            raise ValueError('The cached replay belongs to a different fleet recording')
        if not stage.GetPrimAtPath('/World/green_city_77_'):
            raise ValueError('Build a new pose replay for the renamed district by omitting --scene')
        return
    coast = Path(take.report['coast'])
    district = take.directory / 'green_city_77_.usda'
    if not district.is_file():
        # Earlier recordings save the district as the only USD layer in the run directory.
        exported_layers = list(take.directory.glob('*.usda'))
        if len(exported_layers) == 1:
            district, = exported_layers
    surrounds = coast / 'surroundings.usda'
    if 'waterfront_coast_sha256' in take.report:
        surrounds = take.directory / 'waterfront-coast.usda'
    if not all(source.is_file() for source in (district, surrounds, USD)):
        raise FileNotFoundError('The recorded district, coast and audited Green assets are required')

    model = Usd.Stage.Open(str(USD))
    model_root = model.GetDefaultPrim().GetPath()
    links = {prim.GetName(): prim.GetPath() for prim in model.Traverse() if prim.HasAPI(UsdPhysics.RigidBodyAPI)}
    if set(take.body_names) != links.keys() or len(take.body_names) != len(links):
        raise ValueError('Audited Green link names do not match the recording')

    stage = Usd.Stage.CreateNew(str(path))
    # The native observations use the stage clock. The encoder samples that clock at 30 fps.
    stage.SetTimeCodesPerSecond(1. / take.period)
    stage.SetFramesPerSecond(1. / take.period)
    stage.SetStartTimeCode(0.)
    stage.SetEndTimeCode(len(take.times))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    stage.DefinePrim('/World/green_city_77_', 'Xform').GetReferences().AddReference(str(district))
    stage.DefinePrim('/World/Coast', 'Xform').GetReferences().AddReference(str(surrounds))
    layer = stage.GetRootLayer()

    robot_ops = []
    for index in range(take.report['robots']):
        prefix = Sdf.Path(f'/World/Fleet/Green_{index}')
        root = stage.DefinePrim(prefix, 'Xform')
        root.GetReferences().AddReference(str(USD))
        if not root.GetVariantSets().GetVariantSet('Physics').SetVariantSelection('none'):
            raise RuntimeError('The audited Green USD needs its passive Physics=none variant')
        ops = []
        for name in take.body_names:
            link = UsdGeom.Xformable(stage.GetPrimAtPath(links[name].ReplacePrefix(model_root, prefix)))
            translate = link.AddTranslateOp(UsdGeom.XformOp.PrecisionFloat, 'observed')
            orient = link.AddOrientOp(UsdGeom.XformOp.PrecisionFloat, 'observed')
            link.SetXformOpOrder([translate, orient], resetXformStack=True)
            ops.append((translate.GetAttr().GetPath(), orient.GetAttr().GetPath()))
        robot_ops.append(ops)

    ball_ops = []
    for name in take.ball_names:
        ball = UsdGeom.Xform.Define(stage, '/World/Balls/' + name)
        add_ball_cover(ball.GetPrim())
        translate = ball.AddTranslateOp(UsdGeom.XformOp.PrecisionFloat)
        orient = ball.AddOrientOp(UsdGeom.XformOp.PrecisionFloat) if take.ball_orientations is not None else None
        ball_ops.append((translate.GetAttr().GetPath(), orient.GetAttr().GetPath() if orient else None))

    print(f'Authoring {len(take.times)} native observations in {path}', flush=True)
    # Integer time codes 1..N correspond to one physics control step each.
    with Sdf.ChangeBlock():
        for index, (models, ball_states) in enumerate(zip(take.body_poses, take.ball_positions), start=1):
            for links_for_actor, poses in zip(robot_ops, models):
                for (position, rotation), pose in zip(links_for_actor, poses):
                    x, y, z, qx, qy, qz, qw = pose
                    layer.SetTimeSample(position, index, Gf.Vec3f(float(x), float(y), float(z)))
                    layer.SetTimeSample(rotation, index, Gf.Quatf(float(qw), Gf.Vec3f(float(qx), float(qy), float(qz))))
            for ball_index, ((position, rotation), (x, y, z)) in enumerate(zip(ball_ops, ball_states)):
                layer.SetTimeSample(position, index, Gf.Vec3f(float(x), float(y), float(z)))
                if rotation is not None:
                    qx, qy, qz, qw = take.ball_orientations[index - 1, ball_index]
                    layer.SetTimeSample(rotation, index, Gf.Quatf(float(qw), Gf.Vec3f(float(qx), float(qy), float(qz))))

    for signal, opens_at in enumerate(take.signal_times):
        for side in range(2):
            pole = f'/World/green_city_77_/Signals/Cross_{signal}_{side}'
            for color, before, after in (('Red', 'inherited', 'invisible'), ('Green', 'invisible', 'inherited')):
                # The color groups are untyped USD prims; only their physical lenses are imageable.
                for lens in stage.GetPrimAtPath(f'{pole}/{color}').GetChildren():
                    visible = UsdGeom.Imageable(lens).CreateVisibilityAttr()
                    visible.Set(before, Usd.TimeCode(0.))
                    visible.Set(after, Usd.TimeCode(opens_at / take.period))

    layer.customLayerData = identity
    layer.Save()


def configure_rtx(settings, dlss):
    for name, value in {
        '/app/viewport/grid/enabled': False,
        '/rtx/post/aa/op': 3,
        '/rtx/post/dlss/execMode': DLSS[dlss],
        '/rtx-transient/dlssg/enabled': False,
        '/rtx/hydra/readTransformsFromFabricInRenderDelegate': False,
        '/rtx/directLighting/sampledLighting/enabled': True,
        '/rtx/directLighting/sampledLighting/irradiance/denoiser/enabled': True,
        '/rtx/rtpt/maxBounces': 2,
        '/rtx/post/dof/enabled': True,
        '/rtx/post/motionblur/enabled': True,
        '/rtx/post/motionblur/exposureFraction': .5,
        '/rtx/post/lensFlares/enabled': True,
        '/rtx/post/lensFlares/flareScale': .012,
        '/rtx/post/tvNoise/enabled': False,
    }.items():
        settings.set(name, value)


def set_shot(stage, camera, shot, take, *, showcase=False):
    from .green_city_77_camera import stage_lights

    if showcase:
        light_showcase(stage, take, shot.light)
    else:
        stage_lights(stage, Path(take.report['coast']), shot.light)
    set_shot_optics(camera, shot)


def set_shot_optics(camera, shot):
    from pxr import UsdGeom

    # USD sensor dimensions and focal lengths use tenths of a scene unit.
    mm_to_camera_units = .01 / UsdGeom.GetStageMetersPerUnit(camera.GetPrim().GetStage())
    camera.GetFocalLengthAttr().Set(shot.lens_mm * mm_to_camera_units)
    camera.GetFStopAttr().Set(shot.f_stop)


def define_camera(stage, path):
    from pxr import UsdGeom

    camera = UsdGeom.Camera.Define(stage, path)
    sensor_width = .36 / UsdGeom.GetStageMetersPerUnit(stage)
    camera.CreateHorizontalApertureAttr(sensor_width)
    camera.CreateVerticalApertureAttr(sensor_width * RESOLUTION[1] / RESOLUTION[0])
    camera.CreateClippingRangeAttr((.045, 5000.))
    return camera, camera.AddTransformOp().GetAttr()


def set_camera_frame(camera, transform, shot, index, take, time_code=None):
    from pxr import Gf, Usd

    eye, target = (Gf.Vec3d(*vector.tolist()) for vector in shot.framing(index / FPS, take))
    matrix = Gf.Matrix4d().SetLookAt(eye, target, Gf.Vec3d.ZAxis()).GetInverse()
    time = Usd.TimeCode.Default() if time_code is None else Usd.TimeCode(time_code)
    if not transform.Set(matrix, time) or not camera.GetFocusDistanceAttr().Set((target - eye).GetLength(), time):
        raise RuntimeError(f'Could not position the camera for {shot.name} frame {index}')


def set_package_presentation(layer, overview_path, take):
    from pxr import Gf, Usd, UsdGeom, UsdRender

    stage = Usd.Stage.Open(layer)
    start = Usd.TimeCode(stage.GetStartTimeCode())
    # Default-time clients show the same world as a viewer at timeline start.
    # Author these values in the flattened layer alongside the recorded samples.
    for prim in stage.Traverse():
        for attr in prim.GetAuthoredAttributes():
            if attr.GetNumTimeSamples() and (value := attr.Get(start)) is not None:
                attr.Set(value)

    stage.RemovePrim(CAMERA)
    # Existing replay lights would override opinions inside the packaged variants.
    for name in ('Sun', 'Sky', 'ShowcaseLights', 'green_city_77_lights', 'green_city_77_Practical'):
        stage.RemovePrim('/World/' + name)
    lighting = stage.GetDefaultPrim().GetVariantSets().AddVariantSet('lighting')
    for preset in ('Sunset', 'Twilight'):
        lighting.AddVariant(preset)
        lighting.SetVariantSelection(preset)
        with lighting.GetVariantEditContext():
            light_showcase(stage, take, preset.lower())
    lighting.SetVariantSelection('Sunset')

    overview = UsdGeom.Camera.Get(stage, overview_path)
    settings = UsdRender.Settings.Define(stage, '/Render/Showcase')
    settings.CreateCameraRel().SetTargets([overview_path])
    settings.CreateResolutionAttr(Gf.Vec2i(*RESOLUTION))
    stage.SetMetadata('renderSettingsPrimPath', settings.GetPath().pathString)

    # Kit may open on its built-in perspective camera. Aim that editable view
    # at the same scene as the authored overview camera.
    perspective = UsdGeom.Camera.Get(stage, '/OmniverseKit_Persp')
    if perspective:
        vectors = UsdGeom.XformCommonAPI(overview).GetXformVectorsByAccumulation(Usd.TimeCode.Default())
        UsdGeom.XformCommonAPI(perspective).SetXformVectors(*vectors, Usd.TimeCode.Default())
        for name in ('clippingRange', 'focalLength', 'horizontalAperture', 'verticalAperture',
                     'focusDistance', 'fStop'):
            value = overview.GetPrim().GetAttribute(name).Get()
            perspective.GetPrim().GetAttribute(name).Set(value)
        pivot = perspective.GetPrim().GetAttribute('omni:kit:centerOfInterest')
        if pivot:
            pivot.Set(Gf.Vec3d(0., 0., -overview.GetFocusDistanceAttr().Get()))


def package_showcase_scene(stage, take, shots, output):
    """Package the dressed stage with shot cameras at the original simulation times."""
    from pxr import Sdf, UsdGeom, UsdUtils

    group = UsdGeom.Scope.Define(stage, '/World/ShowcaseCameras')
    rate = stage.GetTimeCodesPerSecond()
    for shot in shots:
        path = group.GetPath().AppendChild(shot.name.replace('-', '_'))
        camera, transform = define_camera(stage, path)
        camera.GetPrim().SetDisplayName(shot.name.replace('-', ' ').title())
        camera.GetPrim().SetCustomDataByKey('sourceStartSeconds', shot.start_s)
        camera.GetPrim().SetCustomDataByKey('sourceEndSeconds', shot.time(shot.frames - 1))
        camera.GetPrim().SetCustomDataByKey('lightingPreset', shot.light.title())
        set_shot_optics(camera, shot)
        for index in range(shot.frames):
            set_camera_frame(camera, transform, shot, index, take, shot.time(index) * rate)

    layer = stage.Flatten(addSourceFileComment=False)
    layer.defaultPrim = 'World'
    set_package_presentation(layer, group.GetPath().AppendChild('port_arrival'), take)
    with TemporaryDirectory(prefix='.greencity77-', dir=output.parent) as temp:
        root = Path(temp) / 'GreenCity77.usdc'
        package = Path(temp) / output.name
        if not layer.Export(str(root)):
            raise RuntimeError('Could not export the showcase scene layer')
        _, _, missing = UsdUtils.ComputeAllDependencies(Sdf.AssetPath(str(root)))
        if missing:
            raise ValueError('Showcase scene has unresolved assets: ' + ', '.join(missing))
        if not UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(root)), str(package)):
            raise RuntimeError('Could not package the showcase scene')
        package.rename(output)


def sync_timeline_rate(timeline, stage):
    """Match the timeline clock to the stage time codes used by camera keys."""
    rate = stage.GetTimeCodesPerSecond()
    timeline.set_time_codes_per_second(rate)
    actual = timeline.get_time_codes_per_second()
    if abs(actual - rate) > 1e-6:
        raise RuntimeError(f'Timeline runs at {actual} time codes/s, stage needs {rate}')


def read_frame(rep, timeline, rgb, t, *, signal_time_codes=()):
    rate = timeline.get_time_codes_per_second()
    first, last = sorted((timeline.get_current_time() * rate, t * rate))
    timeline.set_current_time(t)
    timeline.commit()
    # Kit can still draw the previous signal on the first capture after a visibility key.
    # Render separately at the same time to avoid blending the two lenses within a capture.
    render_passes = 2 if any(first < key <= last for key in signal_time_codes) else 1
    for _ in range(render_passes):
        rep.orchestrator.step(rt_subframes=1, pause_timeline=True, delta_time=0., wait_for_render=True)
    if abs(timeline.get_current_time() - t) > 1e-6:
        raise RuntimeError(f'Kit moved the replay clock away from the requested {t:.6f}s')
    frame = rgb.get_data()
    width, height = RESOLUTION
    if frame.shape != (height, width, 4) or frame.dtype != np.uint8:
        raise RuntimeError(f'Expected {width}×{height} RGBA8 from Kit, got {frame.shape} {frame.dtype}')
    return frame


def benchmark_shot(app, timeline, texture, settings, shot, aim_camera, still, selected):
    """Time the same moving 1440p camera without annotator readback or encoding."""
    count = 60
    first = min(max(0, still - count // 2), shot.frames - count)
    mode_setting = '/rtx/post/dlss/execMode'
    results = {}
    for dlss, value in DLSS.items():
        settings.set(mode_setting, value)
        aim_camera(first)
        timeline.set_current_time(shot.time(first))
        timeline.commit()
        for _ in range(18):
            app.update()
        begin = texture.get_frame_info()['frame_number']
        start = perf_counter()
        for index in range(first, first + count):
            aim_camera(index)
            timeline.set_current_time(shot.time(index))
            timeline.commit()
            app.update()
        elapsed = perf_counter() - start
        info = texture.get_frame_info()
        if tuple(info['resolution']) != RESOLUTION or info['frame_number'] - begin < count:
            raise RuntimeError(f'Expected an updating {RESOLUTION} RTX product, got {info}')
        # RTX can tick more than once per update. Count distinct requested source timestamps.
        results[dlss] = dict(frames=count, rtx_ticks=info['frame_number'] - begin, wall_s=elapsed, fps=count / elapsed,
                             source_rtf=(count / FPS) / elapsed)
    settings.set(mode_setting, DLSS[selected])
    return results


@contextmanager
def encode_video(output, threads):
    width, height = RESOLUTION
    grade = ('scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,'
             'setsar=1,eq=contrast=1.015:saturation=1.06:gamma=1.10:gamma_weight=0.75')
    pending = output.with_suffix('.partial.mp4')
    command = [
        'ffmpeg', '-nostdin', '-v', 'error', '-n', '-filter_threads', '2', '-f', 'rawvideo',
        '-pixel_format', 'rgba', '-video_size', f'{width}x{height}', '-framerate', str(FPS), '-i', '-',
        '-vf', grade, '-an', '-c:v', 'libx264', '-threads', str(threads), '-preset', 'veryfast',
        '-crf', '17', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
        '-movflags', '+faststart', str(pending),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            yield encoder.stdin
        finally:
            encoder.stdin.close()
    if encoder.returncode:
        raise RuntimeError(f'FFmpeg failed with exit status {encoder.returncode}')
    pending.rename(output)


def probe_video(video, expected_frames):
    output = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', ('stream=codec_name,width,height,pix_fmt,display_aspect_ratio,'
                          'r_frame_rate,avg_frame_rate,nb_frames:format=duration'),
        '-of', 'json', str(video),
    ])
    metadata = json.loads(output)
    stream, = metadata['streams']
    if (stream['codec_name'] != 'h264' or (stream['width'], stream['height']) != RESOLUTION
            or stream['display_aspect_ratio'] != '16:9' or stream['pix_fmt'] != 'yuv420p'
            or stream['avg_frame_rate'] != f'{FPS}/1' or stream['r_frame_rate'] != f'{FPS}/1'
            or int(stream['nb_frames']) != expected_frames
            or abs(float(metadata['format']['duration']) - expected_frames / FPS) > .001):
        raise ValueError(f'Encoded file does not match the requested frames, timing, or resolution: {stream}')
    return metadata


def extract_stills(video, directory, rows):
    for shot in rows:
        subprocess.run([
            'ffmpeg', '-nostdin', '-v', 'error', '-n', '-ss', f"{shot['still_reel_s']:.8f}",
            '-threads', '2', '-i', str(video), '-frames:v', '1', '-threads', '1',
            str(directory / f"{shot['shot']}.png"),
        ], check=True)


def render(app, args, take, replay, shots):
    import carb.settings
    import omni.replicator.core as rep
    import omni.timeline
    import omni.usd
    from omni.kit.viewport.utility import get_active_viewport
    from PIL import Image
    viewport = get_active_viewport()
    if viewport:
        viewport.updates_enabled = False
    settings = carb.settings.get_settings()
    configure_rtx(settings, args.dlss)
    context = omni.usd.get_context()
    if not context.open_stage(str(replay)):
        raise RuntimeError(f'Kit could not open {replay}')
    stage = context.get_stage()
    # Render settings are session opinions. Keep the recorded replay layer intact.
    stage.SetEditTarget(stage.GetSessionLayer())
    if stage.GetRootLayer().customLayerData['replay_schema'] == 1:
        # A cached replay of a position-only take still has the original sphere prims.
        for name in take.ball_names:
            add_ball_cover(stage.DefinePrim('/World/Balls/' + name, 'Xform'))
    robot_paths = [f'/World/Fleet/Green_{i}' for i in range(take.report['robots'])]
    apply_green_head_finish(stage, robot_paths)
    if args.showcase:
        dress_green_shells(stage, robot_paths)
    stage.SetFramesPerSecond(1. / take.period)
    scene_package = args.output / 'GreenCity77.usdz'
    if args.package_scene:
        package_showcase_scene(stage, take, shots, scene_package)
    camera, transform = define_camera(stage, CAMERA)
    product = rep.create.render_product(CAMERA, RESOLUTION, name='green_city_77_cinematic')
    rgb = rep.AnnotatorRegistry.get_annotator('rgb', device='cpu')
    rep.orchestrator.set_capture_on_play(False)
    timeline = omni.timeline.get_timeline_interface()
    timeline.set_auto_update(False)
    timeline.pause()
    sync_timeline_rate(timeline, stage)

    signal_time_codes = tuple(opens_at / take.period for opens_at in take.signal_times)
    rows = []
    stills = args.output / 'stills'
    stills.mkdir()
    output = args.output / 'green_city_77_.mp4'
    frames = sum(shot.frames for shot in shots)
    reel_frame = 0
    stream = nullcontext() if args.preview else encode_video(output, args.encoder_threads)
    attached = False
    try:
        with stream as writer:
            for shot in shots:
                set_shot(stage, camera, shot, take, showcase=args.showcase)

                def aim_camera(index):
                    set_camera_frame(camera, transform, shot, index, take)

                still = min(shot.frames - 1, max(0, round(shot.still_s * FPS)))
                profiles = None
                if args.benchmark:
                    if attached:
                        rgb.detach([product])
                        attached = False
                    profiles = benchmark_shot(app, timeline, product.hydra_texture, settings,
                                              shot, aim_camera, still, args.dlss)
                if not attached:
                    rgb.attach([product])
                    attached = True
                warm_frame = still if args.preview else 0
                aim_camera(warm_frame)
                timeline.set_current_time(shot.time(warm_frame))
                timeline.commit()
                for _ in range(18):
                    app.update()
                print(f'Rendering {shot.name} at {shot.time(0):.3f}s', flush=True)
                shot_frames = [still] if args.preview else range(shot.frames)
                start = perf_counter()
                for index in shot_frames:
                    aim_camera(index)
                    frame = read_frame(rep, timeline, rgb, shot.time(index), signal_time_codes=signal_time_codes)
                    if writer is not None:
                        writer.write(memoryview(np.ascontiguousarray(frame)).cast('B'))
                    if args.preview:
                        Image.fromarray(frame[:, :, :3]).save(stills / f'{shot.name}.png')
                    elif (index + 1) % (FPS * 5) == 0:
                        print(f'{shot.name}: {index + 1}/{shot.frames} frames', flush=True)
                elapsed = perf_counter() - start
                mission = take.report['missions'][shot.actor]['route'] if shot.actor is not None else None
                rows.append(dict(shot=shot.name, light=shot.light, route=mission,
                                 source_start_s=shot.start_s, source_end_s=shot.time(shot.frames),
                                 reel_start_s=reel_frame / FPS, still_source_s=shot.time(still),
                                 still_reel_s=(reel_frame + still) / FPS,
                                 frames=len(shot_frames), capture_wall_s=elapsed,
                                 capture_fps=len(shot_frames) / elapsed,
                                 capture_rtf=(len(shot_frames) / FPS) / elapsed))
                if profiles is not None:
                    rows[-1]['render_only'] = profiles
                print(json.dumps(rows[-1]), flush=True)
                reel_frame += shot.frames
    finally:
        if attached:
            rgb.detach([product])
        product.destroy()

    evidence = dict(run=str(take.directory), seed=take.report['seed'], robots=take.report['robots'],
                    successful=take.report['successful'], checkpoint=take.report['checkpoint'],
                    checkpoint_sha256=take.report['checkpoint_sha256'],
                    fleet_result_sha256=take.report_sha256, observations_sha256=take.observations_sha256,
                    replay=str(replay), replay_sha256=file_sha256(replay), resolution=RESOLUTION, fps=FPS,
                    dlss=args.dlss, gpu=args.gpu, shots=rows)
    for key in ('shared_motor_sha256', 'phase_checkpoint_sha256', 'run_checkpoint_sha256',
                'human_motion_sha256', 'human_motion_gain', 'human_gait_gains'):
        if take.report.get(key):
            evidence[key] = take.report[key]
    if args.showcase:
        evidence['cut'] = 'greencity77-showcase'
    if args.package_scene:
        evidence['scene_sha256'] = file_sha256(scene_package)
    if not args.preview:
        probe = probe_video(output, frames)
        (args.output / 'ffprobe.json').write_text(json.dumps(probe, indent=2) + '\n')
        extract_stills(output, stills, rows)
        evidence['video_sha256'] = file_sha256(output)
    (args.output / 'cinematic.json').write_text(json.dumps(evidence, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path, help='Completed --record-poses physics run directory')
    parser.add_argument('output', type=Path, help='Fresh render output directory created by the launcher')
    parser.add_argument('--scene', type=Path, help='Reuse the pose-replay.usdc from a previous render of this run')
    parser.add_argument('--preview', action='store_true', help='Render stills instead of the MP4')
    parser.add_argument('--benchmark', action='store_true', help='Time all three DLSS modes per shot before capturing')
    parser.add_argument('--shot', action='append', help='Render selected shot names for review')
    parser.add_argument('--head-closeup', action='store_true', help='Include the tracked twilight visor shot')
    parser.add_argument('--harbor-reveal', action='store_true', help='Include the low sunset dolly over the boats')
    parser.add_argument('--traffic-closeups', action='store_true', help='Include low dolly shots of the parked cars')
    parser.add_argument('--third-person', action='store_true', help='Follow behind Green at the crossing, football court or group run')
    parser.add_argument('--showcase', action='store_true', help='Render the Port Lazurny showcase cut')
    parser.add_argument('--package-scene', action='store_true', help='Also write the complete showcase OpenUSD stage')
    parser.add_argument('--gpu', type=int, default=1)
    parser.add_argument('--dlss', choices=DLSS, default='performance')
    parser.add_argument('--encoder-threads', type=int, default=3)
    args = parser.parse_args()
    if args.gpu < 0:
        parser.error('--gpu must be a non-negative physical GPU index')
    if args.package_scene and (not args.showcase or args.shot):
        parser.error('--package-scene requires the full --showcase shot list')
    args.output = args.output.resolve()
    take = RecordedTake(args.run.resolve())
    selected = args.shot or ()
    traffic = args.traffic_closeups or bool({'10-traffic-sedan', '11-traffic-suv'}.intersection(selected))
    shots = (plan_showcase(take) if args.showcase else
             plan_shots(take, head_closeup=args.head_closeup or '08-head' in selected,
                        harbor_reveal=args.harbor_reveal or '20-harbor-reveal' in selected,
                        traffic_closeups=traffic,
                        third_person=args.third_person or any(shot.endswith('-follow') for shot in selected)))
    if args.shot:
        if set(args.shot) - {shot.name for shot in shots}:
            parser.error('--shot must be a shot name from the green_city_77_ cut')
        shots = tuple(shot for shot in shots if shot.name in args.shot)
    replay = args.scene.resolve() if args.scene else args.output / 'pose-replay.usdc'
    if args.scene and not replay.is_file():
        parser.error('--scene must be an existing pose-replay.usdc')
    # Use the same physical device for RTX and CUDA-backed Kit extensions. Kit's
    # default CUDA ordinal zero now refers to the selected GPU within this process.
    os.environ['CUDA_DEVICE_ORDER'] = 'PCI_BUS_ID'
    os.environ['CUDA_VISIBLE_DEVICES'] = str(args.gpu)
    from isaacsim import SimulationApp

    app = SimulationApp(dict(
        headless=True, active_cuda_gpus=[0], multi_gpu=False, renderer='RayTracedLighting',
        width=RESOLUTION[0], height=RESOLUTION[1],
        extra_args=['--portable-root', os.environ.get('GREEN_KIT_ROOT', str(args.output / 'kit')),
                    '--/renderer/multiGpu/enabled=false', '--/app/asyncRendering=false'],
    ))
    try:
        # Kit must load its OpenUSD libraries before any pxr imports.
        open_replay(replay, take)
        render(app, args, take, replay, shots)
    except BaseException:
        traceback.print_exc()
        app.close(exit_code=1)
        raise
    else:
        app.close()


if __name__ == '__main__':
    main()
