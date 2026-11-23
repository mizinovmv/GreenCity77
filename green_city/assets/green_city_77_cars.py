"""Place the Blender-authored traffic models in their Green City parking bays."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from pxr import Sdf, Usd, UsdGeom


TRAFFIC_MODELS = Path(__file__).with_name('green_city_77_traffic.usdz').resolve()


def street_traffic(asset):
    # Bundle the models alongside the generated district for portable replays.
    models = asset.path.parent.resolve() / TRAFFIC_MODELS.name
    if models != TRAFFIC_MODELS:
        models.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=models.parent) as directory:
            staged = Path(directory) / models.name
            copyfile(TRAFFIC_MODELS, staged)
            staged.replace(models)

    traffic = asset.xform('/Asset/Traffic')
    # Kit cannot anchor ./ paths to the district until its anonymous layer is exported.
    # The session opinion composes the same package while the district is being built.
    references = traffic.GetReferences()
    with Usd.EditContext(asset.stage, asset.stage.GetSessionLayer()):
        references.SetReferences([Sdf.Reference(str(models), '/Traffic')])
    references.SetReferences([Sdf.Reference(f'./{models.name}', '/Traffic')])
    for name, x, y, heading, collision in (
        ('Lagoon', -45.6, -4.15, 0, True),
        ('Oxblood', -23.4, 3.88, 180, True),
        ('Shell', -5.9, -4.15, 0, True),
        ('MarketTruck', -51.21, -4.19, 0, False),
        ('MarinaWagon', -30.35, 3.92, 180, False),
    ):
        path = f'/Asset/Traffic/{name}'
        root = UsdGeom.Xform.Get(asset.stage, path)
        if not root:
            raise ValueError(f'Missing parked vehicle {name} in {models}')
        translate = root.AddTranslateOp(opSuffix='parking')
        translate.Set((x, y, 0.))
        rotate = root.AddRotateZOp(opSuffix='parking')
        rotate.Set(heading)
        root.SetXformOpOrder([translate, rotate])
        if collision:
            asset.box(f'{path}/Collider', (0., 0., .51), (4.18, 1.83, .98))
