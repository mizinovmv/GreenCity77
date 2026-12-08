"""Showcase cameras and lighting for the Port Lazurny neighborhood."""

from math import ceil, floor
from pathlib import Path

import numpy as np

from .green_city_77_cinematography import FPS, Shot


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
    speaker, walker = residents[first['route']]
    opening_duration = 2.9
    opening_at = first['start_s'] - 4.
    walking = walker.get('walking') or {}
    if report.get('motion_refinement', {}).get('market_swing_dorsiflexion_rad') and walking.get('measured'):
        start, end = walking['window_s']
        earliest = ceil(start * FPS - 1e-6)
        latest = floor(end * FPS + 1e-6) - round(opening_duration * FPS) + 1
        if earliest <= latest:
            opening_at = np.clip(round(opening_at * FPS), earliest, latest) / FPS
    opening_start = window(opening_at, opening_duration)
    px, py = take.smoothed_xy(opening_start, speaker)
    market_start = window(first['start_s'] - .32, 6.4)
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
        Shot('green-approach', 'sunset', opening_start, opening_duration, 1.5,
             (px + 3.22, py + .62, 1.34), (.15, -.06, .04),
             (px + .04, py - .46, .91), (.05, .02, .01), 29., 7.1, speaker),
        Shot('port-arrival', 'sunset', window(2., 4.1), 4.1, 2.3,
             (-65.8, 43.8, 10.50), (5.8, -6.1, -1.60),
             (-39.7, -1.7, 5.65), (1.8, -.3, -.27), 25., 9.),
        Shot('crossing-release', 'sunset', cross_start, cross_duration, 3.5,
             (cx - 2.80, cy + 3.4 * direction, 1.35), (-.25, .28 * direction, .16),
             (cx - .10, cy + .38 * direction, .94), (.06, .23 * direction, .08),
             27., 6.3, cross, tracking=(.8, .70)),
        Shot('market-check-in', 'sunset', market_start, 6.4, 2.65,
             (mx + 1.93, my + 1.86, 1.54), (.24, -.10, .06),
             (mx + .12, my - .06, .99), (.05, -.055, .01), 19., 8.),
        # Pan slowly along the court so the strike and the ball travel read at native speed.
        Shot('court-strike', 'sunset', kick_start, 3.9, contact - kick_start + .08,
             (fx - 1.21, fy - 1.79, 1.39), (.33, -.045, -.08),
             (fx - 1.27, fy + .06, .80), (2.33, -.22, -.08), 14., 9., striker, tracking=(.08, .025)),
        Shot('quay-courier', 'twilight', run_start, 5., 2.5,
             (rx + 2.25 * forward, ry - 3.62, 1.35), (.33 * forward, -.14, .20),
             (rx - .04 * forward, ry - .01, .83), (.19 * forward, -.07, .09),
             30., 7.1, runner),
        Shot('ferry-signal', 'twilight', signal_start, 5.1, 2.35,
             (sx + 3.60, sy - 2.28, 1.43), (-.28, -.19, .13),
             (sx + .10, sy + .10, .93), (.10, .13, .10), 29., 7.1, signaler),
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
    from pxr import Sdf, UsdLux

    from .green_city_77_camera import stage_lights

    stage_lights(stage, Path(take.report['coast']), preset)
    twilight = preset == 'twilight'
    sun = UsdLux.DistantLight.Get(stage, '/World/Sun')
    sky = UsdLux.DomeLight.Get(stage, '/World/Sky')
    sun.GetColorAttr().Set((1., .75, .62) if twilight else (1., .81, .60))
    sun.GetIntensityAttr().Set(430. if twilight else 1970.)
    sky.GetColorAttr().Set((.79, .87, 1.) if twilight else (.93, .96, 1.))
    sky.GetIntensityAttr().Set(1060. if twilight else 1210.)

    # Turn the warm twilight fill toward the front of Green along the quay.
    fill = UsdLux.DistantLight.Define(stage, '/World/ShowcaseLights/WaterfrontBounce')
    fill.GetPrim().CreateAttribute('visibleInPrimaryRay', Sdf.ValueTypeNames.Bool).Set(False)
    if not fill.GetOrderedXformOps():
        fill.AddRotateXYZOp()
    fill.GetOrderedXformOps()[0].Set((53., 34., -10.) if twilight else (48., -23., -33.))
    fill.CreateAngleAttr().Set(35. if twilight else 31.)
    fill.CreateColorAttr().Set((1., .86, .72) if twilight else (.82, .92, 1.))
    fill.CreateSpecularAttr().Set(.58 if twilight else .38)
    fill.CreateIntensityAttr().Set(620. if twilight else 600.)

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
