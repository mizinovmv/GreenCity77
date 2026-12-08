"""Record the contents of a generated pack, including its composed scenery."""
import hashlib
import json

from pxr import Usd, UsdShade
from green_city.street_slice import LAYOUT_PATH, reviewed_inventory


def write_inventory(root, layout):
    inventory = reviewed_inventory(layout)
    ids = {}
    coast = 'green_city/assets/coast.py'
    finishes = 'green_city/assets/finishes.py'
    stage = Usd.Stage.Open(str(root/'surroundings.usda'))
    for prim in stage.GetDefaultPrim().GetChildren():
        name = prim.GetName()
        source = coast
        for prefixes, generator in (
            (('CycleGarden_',),'scripts/build_quay_furniture.py'),
            (('StonePine_',),'scripts/build_coastal_pine.py'),
            (('Tug_',),'scripts/build_harbour_tug.py'),
            (('Service_','Insulator_','Corner_','SlatX_','SlatY_','Curb_'),'green_city/assets/street_details.py'),
            (('Ridge_','Groves_','Wharf','Pile_','Fender_','Gantry_','Cargo_','Coaster_'),
             'green_city/assets/harbour.py'),
            (('Town_',),'green_city/assets/headland.py'),
            (('Gantry_0','Gantry_2'),'green_city/assets/dockyard.py'),
            (('Gallery_','Footing_','Downpipe_','Collar_','Sunshade_','Runoff_','Shop_','Arch_','Condenser_'),'green_city/assets/frontage.py'),
            (('Sea','WharfFoam'),'green_city/assets/sea.py')):
            if name.startswith(prefixes):
                source = generator
        ids['scenery/'+name] = source
    for path in root.glob('*.usda'):
        layer = Usd.Stage.Open(str(path))
        ids['model/'+path.stem] = coast if path.stem.startswith(('house_','palm_')) else {
            'palm':coast,'terrace':'green_city/assets/terrace.py'}.get(path.stem,'green_city/assets/pack.py')
        for prim in layer.Traverse():
            if prim.IsA(UsdShade.Material):
                ids['material/'+prim.GetName()] = finishes
    recipes = json.loads((root/'maps/manifest.json').read_text())
    from .dockyard import COATINGS
    for name in recipes:
        ids['map/'+name] = ('green_city/assets/dockyard.py' if name.removesuffix('_color.png') in COATINGS else finishes)
        if name.startswith('green_shell_'):
            ids['map/'+name]='green_city/robot_finish.py'
    manifest = LAYOUT_PATH.with_name('green_city_textures.json')
    for texture in json.loads(manifest.read_text()).values():
        path = root.parent/'originals'/texture['file']
        if path.is_file():
            if hashlib.sha256(path.read_bytes()).hexdigest() != texture['sha256']:
                raise ValueError(f'Unexpected original texture: {path.name}')
            ids['original/'+path.name] = 'configs/'+manifest.name
    from green_diagnostic.license_registry import REGISTRY_PATH, file_sha256, check_record
    records = {r['id']:r for r in json.loads(REGISTRY_PATH.read_text())['records']}
    for key,relative in (('brise-concrete-diffuse','cc0/concrete.jpg'),
                         ('mistral-asphalt','surfaces/asphalt.jpg'),
                         ('mistral-rocky_terrain_02','surfaces/rocky_terrain_02.jpg'),
                         ('mistral-palm_bark','surfaces/palm_bark.jpg')):
        path = root.parent/relative
        if path.is_file():
            if check_record(key,records,'internal-simulation',{key:{'sha256':file_sha256(path)}}):
                raise ValueError(f'Texture failed admission: {relative}')
            inventory['items'].append(dict(id='texture/'+path.stem,origin='registered',
                                           record=key,path='../'+relative))
    for preset in ('sunset','twilight','rain_night'):
        ids['environment/'+preset]='green_city/lighting.py'
    inventory['items'].extend(dict(id=name,path=source+'#'+name,origin='original',
                                   author=layout['author'],source=source,generator=source)
                              for name,source in sorted(ids.items()))
    (root/'scene_inventory.json').write_text(json.dumps(inventory,indent=2)+'\n')
