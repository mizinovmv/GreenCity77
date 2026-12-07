"""Showcase cameras and lighting for the Port Lazurny neighborhood."""

from math import ceil, floor
from pathlib import Path

import numpy as np

from .green_city_77_cinematography import FPS, HeadShot, Shot


def plan_showcase(take):
    report = take.report
    if (report.get('layout') != 'neighborhood' or report['robots'] != 6
            or not report.get('shared_motor_sha256')):
        raise ValueError('The showcase requires the six-resident shared-motor neighborhood')

    residents = {mission['route']: (i, mission) for i, mission in enumerate(report['missions'])}
    duties = {mission['duty']: (i, mission) for i, mission in residents.values()}

    def window(at, duration):
        first = ceil(take.first_s * FPS)
        last = floor(take.last_s * FPS + 1e-6) - round(duration * FPS) + 1
        if last < first:
            raise ValueError('The recording is too short for the showcase')
        return min(max(round(at * FPS), first), last) / FPS

    cross, crossing = duties['crosswalk']
    permission = take.signal_times[int(crossing['route'].split('_')[1])]
    direction = np.sign(crossing['checkpoint_xy'][0][1] - crossing['start_xy'][1])
    cross_duration = 6.2
    cross_start = window(permission - .35, cross_duration)
    cx, cy = take.smoothed_xy(cross_start, cross)

    first, reply = report['conversation']['turns']
    market_start = window(first['start_s'] - .32, 6.4)
    speaker = residents[first['route']][0]
    mx, my = np.mean([take.smoothed_xy(first['start_s'] + 1., residents[turn['route']][0])
                      for turn in (first, reply)], axis=0)

    striker, football = duties['football']
    ball = take.ball_names.index(football['route'])
    contact = football['ball']['first_contact_s']
    goal = football['ball']['goal_s']
    kick_start = window(contact - 1.48, 3.9)
    fx, fy = take.smoothed_xy(contact, ball, ball=True)

    runner, run = duties['quay_run']
    steady_start, steady_end = run['running']['window_s']
    run_start = ceil((steady_start + .65) * FPS) / FPS
    if run_start + (round(5. * FPS) - 1) / FPS > steady_end:
        raise ValueError('The courier shot needs five seconds of measured running')
    rx, ry = take.smoothed_xy(run_start, runner)
    forward = np.sign(run['checkpoint_xy'][-1][0] - run['start_xy'][0])

    signaler, attendant = residents['quay_2_0']
    signal = attendant['harbor_signal']
    signal_start = window(signal['start_s'] - .40, 5.1)
    sx, sy = take.smoothed_xy(signal_start, signaler)

    shots = (
        HeadShot('green-portrait', 'sunset', window(first['start_s'] - 4., 2.9), 2.9, 1.5,
                 (), (), (), (), 64., 4.5, speaker),
        Shot('port-arrival', 'sunset', window(2., 4.1), 4.1, 2.3,
             (-65.8, 43.8, 10.50), (5.8, -6.1, -1.60),
             (-39.7, -1.7, 5.65), (1.8, -.3, -.27), 25., 9.),
        Shot('crossing-release', 'sunset', cross_start, cross_duration, 3.5,
             (cx - 2.80, cy + 3.4 * direction, 1.35), (-.25, .28 * direction, .16),
             (cx - .10, cy + .38 * direction, .94), (.06, .23 * direction, .08),
             27., 6.3, cross, tracking=(.8, .70)),
        Shot('market-check-in', 'sunset', market_start, 6.4, 2.65,
             (mx - 1.22, my + 2.57, 1.36), (.20, -.09, .06),
             (mx - .59, my + .05, .91), (.04, -.04, .03), 17., 7.1),
        Shot('court-strike', 'sunset', kick_start, 3.9, contact - kick_start + .08,
             (fx - 1.54, fy - 2.81, 2.42), (.55, .10, -.12),
             (fx - .45, fy -.11, .59), (.60, -.10, -.08), 22., 8.5, striker, ball, (.03, .03)),
        Shot('quay-courier', 'twilight', run_start, 5., 2.5,
             (rx + 3.85 * forward, ry - 1.42, 1.33), (.30 * forward, -.16, .16),
             (rx - .12 * forward, ry - .02, .88), (.18 * forward, -.08, .06),
             28., 6.3, runner),
        Shot('ferry-signal', 'twilight', signal_start, 5.1, 2.35,
             (sx + 3.52, sy - 2.75, 1.48), (-.28, -.27, .15),
             (sx + .13, sy + .05, .92), (.10, .11, .15), 29., 6.3, signaler),
        Shot('port-afterglow', 'twilight', window(18.2, 5.2), 5.2, 2.6,
             (-17.2, 39.4, 11.4), (-6.5, 3.6, 2.6),
             (-37.5, -2.4, 5.1), (-1.65, -.2, .55), 26., 9.),
    )
    for shot, events in (
        (shots[2], (permission, crossing['depart_at_s'])),
        (shots[3], (first['start_s'], reply['start_s'] + reply['duration_s'])),
        (shots[4], (contact, goal)),
        (shots[6], (signal['start_s'], signal['start_s'] + signal['duration_s'])),
    ):
        if not all(shot.time(0) <= time <= shot.time(shot.frames - 1) for time in events):
            raise ValueError(f'The recorded action falls outside {shot.name}')
    return shots


def dress_green_shells(stage, robot_paths):
    from pxr import Sdf, Usd, UsdGeom, UsdShade

    # Neutral black enamel with a soft clearcoat makes the armour readable
    # against the street while keeping the green emission on the visor.
    panels = ('torso_yaw_link', 'pelvis_link_covers', 'shoulder_roll_link',
              'forearm_link', 'knee_pitch_link_covers', 'elbow_pitch_link_covers')
    base = '/World/GreenHeadFinishes'
    material = UsdShade.Material.Define(stage, base + '/BodyEnamel')
    shader = UsdShade.Shader.Define(stage, base + '/BodyEnamel/Surface')
    shader.CreateIdAttr('UsdPreviewSurface')
    names = Sdf.ValueTypeNames
    shader.CreateInput('diffuseColor', names.Color3f).Set((.023, .025, .028))
    for name, value in (('roughness', .36), ('metallic', .20), ('clearcoat', .42),
                        ('clearcoatRoughness', .26)):
        shader.CreateInput(name, names.Float).Set(value)
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), 'surface')

    for path in robot_paths:
        root = stage.GetPrimAtPath(path)
        meshes = [prim.GetPath() for prim in Usd.PrimRange(root, Usd.TraverseInstanceProxies())
                  if prim.IsA(UsdGeom.Mesh) and prim.GetName().endswith(panels)]
        for mesh in meshes:
            prim = stage.GetPrimAtPath(mesh)
            if prim.IsInstanceProxy():
                stage.GetPrimAtPath(mesh.GetParentPath()).SetInstanceable(False)
            UsdShade.MaterialBindingAPI.Apply(stage.GetPrimAtPath(mesh)).Bind(material)
        if not meshes:
            raise ValueError(f'Green armour meshes are missing on {path}')


def light_showcase(stage, take, preset):
    from pxr import UsdLux

    from .green_city_77_camera import stage_lights

    stage_lights(stage, Path(take.report['coast']), preset)
    twilight = preset == 'twilight'
    sun = UsdLux.DistantLight.Get(stage, '/World/Sun')
    sky = UsdLux.DomeLight.Get(stage, '/World/Sky')
    sun.GetColorAttr().Set((1., .75, .62) if twilight else (1., .81, .60))
    sun.GetIntensityAttr().Set(430. if twilight else 1970.)
    sky.GetColorAttr().Set((.79, .87, 1.) if twilight else (.93, .96, 1.))
    sky.GetIntensityAttr().Set(1060. if twilight else 1210.)

    # Soft street-side bounce keeps the actors legible against the waterfront.
    fill = UsdLux.DistantLight.Define(stage, '/World/ShowcaseLights/WaterfrontBounce')
    if not fill.GetOrderedXformOps():
        fill.AddRotateXYZOp().Set((48., -23., -33.))
    fill.CreateAngleAttr(31.)
    fill.CreateColorAttr((.82, .92, 1.))
    fill.CreateSpecularAttr(.38)
    fill.CreateIntensityAttr().Set(420. if twilight else 600.)

    for name, position, color, radius, intensity in (
        ('MarketLantern', (-47.72, -5.80, 3.25), (1., .84, .63), .62, 2400.),
        ('QuayWestLantern', (-53.6, 8.25, 3.65), (1., .87, .69), .88, 4800.),
        ('QuayLantern', (-44.4, 7.30, 3.85), (1., .84, .64), .85, 4200.),
        ('FerryLantern', (-11.50, 4.85, 3.78), (1., .82, .65), .90, 4800.),
    ):
        lamp = UsdLux.SphereLight.Define(stage, '/World/ShowcaseLights/' + name)
        if not lamp.GetOrderedXformOps():
            lamp.AddTranslateOp().Set(position)
        lamp.CreateRadiusAttr(radius)
        lamp.CreateColorAttr(color)
        lamp.CreateSpecularAttr(.25)
        lamp.CreateIntensityAttr().Set(intensity if twilight else intensity * .18)
