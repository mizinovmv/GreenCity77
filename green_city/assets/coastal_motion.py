"""Slow waterfront wind in the palms and the water's short surface waves."""

from math import cos, sin, tau

from pxr import Gf, Sdf, UsdGeom


MOTION_SECONDS = 120


def sway_palms(stage, variant):
    """Bend each frond about its attachment to the trunk."""
    rate = stage.GetTimeCodesPerSecond()
    for prim in stage.GetDefaultPrim().GetChildren():
        stem, _, number = prim.GetName().partition('Frond_')
        if stem or not number.isdigit():
            continue
        index = int(number)
        points = UsdGeom.Mesh(prim).GetPointsAttr().Get()
        root = Gf.Vec3d((points[0] + points[1]) * .5)
        frond = UsdGeom.Xformable(prim)
        frond.AddTranslateOp(opSuffix='breezePivot').Set(root)
        rotation = frond.AddRotateXYZOp(opSuffix='breeze')
        frond.AddTranslateOp(opSuffix='breezePivot', isInverseOp=True)
        rotation.Set(Gf.Vec3f(0.))
        heading = index * 2.39996
        flexibility = .68 + .32 * cos(heading - .4)
        for frame in range(MOTION_SECONDS * 5 + 1):
            t = frame / 5
            gust = .68 * sin(tau * t / 5.4 + .72 * variant) + .32 * sin(tau * t / 2.8 - .4 * variant)
            tremor = sin(tau * t / 1.35 + .84 * index)
            bend = flexibility * (1.35 + 2.60 * gust) + .35 * tremor
            yaw = .57 * sin(tau * t / 3.7 - heading + variant)
            rotation.Set(Gf.Vec3f(-.43 * bend + .22 * tremor, bend, yaw), t * rate)


def drift_ripples(stage, texture_transform):
    """Advance the shared normal and roughness texture coordinates together."""
    rate = stage.GetTimeCodesPerSecond()
    translation = texture_transform.CreateInput('translation', Sdf.ValueTypeNames.Float2)
    translation.Set(Gf.Vec2f(0.))
    translation.Set(Gf.Vec2f(0.), 0.)
    translation.Set(Gf.Vec2f(-.069, .092) * MOTION_SECONDS, MOTION_SECONDS * rate)
