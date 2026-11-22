"""Capture the same city layout from several RTX cameras without a physics step."""
import argparse
from pathlib import Path

from .pack import placements
from ..street_slice import load_layout, world_center


CAMERAS = {
    'overview': ((-17., -19., 23.), (1., 0., 1.), 19.),
    'street': ((-7.5, -4., 2.85), (10.2, .8, 2.), 23.),
    'entry': ((6.5, -2., 2.15), (12.8, .75, 1.8), 25.),
    'waterfront': ((-10., 8.8, 5.), (5., 13.1, -.05), 23.),
}


def compose(root, layout):
    from pxr import Gf, Usd, UsdGeom, UsdLux

    path = root / 'scene.usda'
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    stage.SetDefaultPrim(UsdGeom.Xform.Define(stage, '/World').GetPrim())
    for name, asset, center in placements(layout):
        xform = UsdGeom.Xform.Define(stage, f'/World/City/{name}')
        xform.GetPrim().GetReferences().AddReference(f'./{asset}.usda')
        xform.AddTranslateOp().Set(Gf.Vec3d(*center))
    sky = UsdLux.DomeLight.Define(stage, '/World/Sky')
    sky.CreateIntensityAttr(380.)
    sky.CreateColorAttr(Gf.Vec3f(.61, .76, 1.))
    sun = UsdLux.DistantLight.Define(stage, '/World/Sun')
    sun.CreateIntensityAttr(2350.)
    sun.CreateColorAttr(Gf.Vec3f(1., .81, .62))
    sun.CreateAngleAttr(2.)
    sun.AddRotateXYZOp().Set(Gf.Vec3f(24., -56., -17.))
    for name, (eye, target, focal) in CAMERAS.items():
        origin, look = (Gf.Vec3d(*world_center(layout, point)) for point in (eye, target))
        matrix = Gf.Matrix4d(1).SetLookAt(origin, look, Gf.Vec3d.ZAxis()).GetInverse()
        camera = UsdGeom.Camera.Define(stage, f'/World/Cameras/{name}')
        camera.AddTransformOp().Set(matrix)
        camera.CreateFocalLengthAttr(focal)
        camera.CreateClippingRangeAttr(Gf.Vec2f(.05, 180.))
    stage.GetRootLayer().Save()
    return path


def render(root, layout, gpu):
    from isaacsim import SimulationApp

    app = SimulationApp({'headless': True, 'active_gpu': gpu, 'multi_gpu': False,
                         'renderer': 'RayTracedLighting', 'width': 1280, 'height': 720})
    try:
        import omni.replicator.core as rep
        import omni.usd
        from PIL import Image

        scene = compose(root, layout)
        output = root / 'previews'
        if not omni.usd.get_context().open_stage(str(scene)):
            raise RuntimeError(f'Could not open {scene}')
        output.mkdir(parents=True, exist_ok=True)
        rep.orchestrator.set_capture_on_play(False)
        for name in CAMERAS:
            product = rep.create.render_product(f'/World/Cameras/{name}', (1280, 720))
            rgb = rep.AnnotatorRegistry.get_annotator('rgb')
            rgb.attach([product])
            rep.orchestrator.step(rt_subframes=32, pause_timeline=True)
            frame = rgb.get_data()
            if frame.shape[:2] != (720, 1280) or not frame[:, :, :3].any():
                raise RuntimeError(f'Empty render from {name}')
            Image.fromarray(frame[:, :, :3]).save(output / f'{name}.png')
            rgb.detach([product])
            product.destroy()
    finally:
        app.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('--gpu', type=int, default=1)
    args = parser.parse_args()
    assets = args.assets.resolve()
    render(assets, load_layout(), args.gpu)
