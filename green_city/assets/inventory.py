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
        ids['scenery/'+prim.GetName()] = coast
    for path in root.glob('*.usda'):
        layer = Usd.Stage.Open(str(path))
        ids['model/'+path.stem] = coast if path.stem.startswith('house_') else {
            'palm':coast,'terrace':'green_city/assets/terrace.py'}.get(path.stem,'green_city/assets/pack.py')
        for prim in layer.Traverse():
            if prim.IsA(UsdShade.Material):
                ids['material/'+prim.GetName()] = finishes
    recipes = json.loads((root/'maps/manifest.json').read_text())
    ids.update(('map/'+name, finishes) for name in recipes)
    manifest = LAYOUT_PATH.with_name('green_city_textures.json')
    for texture in json.loads(manifest.read_text()).values():
        path = root.parent/'originals'/texture['file']
        if path.is_file():
            if hashlib.sha256(path.read_bytes()).hexdigest() != texture['sha256']:
                raise ValueError(f'Unexpected original texture: {path.name}')
            ids['original/'+path.name] = 'configs/'+manifest.name
    for key in ('shell','cover','joint'):
        ids['preview/'+key]='green_city/view_city.py'
    for preset in ('sunset','twilight','rain_night'):
        ids['environment/'+preset]='green_city/lighting.py'
    inventory['items'].extend(dict(id=name,path=source+'#'+name,origin='original',
                                   author=layout['author'],source=source,generator=source)
                              for name,source in sorted(ids.items()))
    (root/'scene_inventory.json').write_text(json.dumps(inventory,indent=2)+'\n')
