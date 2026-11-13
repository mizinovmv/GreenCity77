"""Generate original factory fixtures and a textured YCB wrench outside Git.

The YCB scan has a FIXED jaw. Articulation remains an explicit issue #3 gap.
Only the fixtures use boxes; the requested wrench uses its actual scanned mesh.
"""
import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'configs/factory_asset_sources.json'


def basket_boxes():
    """55 x 50 x 24 cm open basket, 2 cm walls/floor; local bottom z=0."""
    return [('bottom', (0, 0, .01), (.55, .50, .02)),
            ('left', (-.265, 0, .13), (.02, .50, .22)),
            ('right', (.265, 0, .13), (.02, .50, .22)),
            ('front', (0, -.24, .13), (.51, .02, .22)),
            ('back', (0, .24, .13), (.51, .02, .22))]


def factory_boxes():
    """Clear route (0,0) -> (10,0); worktop top z=.90, near edge x=10.4."""
    boxes = [('floor', (6, 0, -.05), (15, 5, .10)),
             ('wall_left', (6, -2.4, 1.25), (15, .12, 2.5)),
             ('wall_right', (6, 2.4, 1.25), (15, .12, 2.5)),
             ('worktop', (11.1, 0, .86), (1.4, 2.2, .08))]
    for i, (x, y) in enumerate([(10.5, -.95), (10.5, .95), (11.7, -.95), (11.7, .95)]):
        boxes.append((f'leg_{i}', (x, y, .41), (.08, .08, .82)))
    return boxes


def _stage(body, dynamic=False, mass=1.0):
    physics = ''
    if dynamic:
        physics = ' (prepend apiSchemas = ["PhysicsRigidBodyAPI", "PhysicsMassAPI"])'
        body = f'float physics:mass = {mass}\n' + body
    return ('#usda 1.0\n(defaultPrim = "Asset"\nmetersPerUnit = 1\nupAxis = "Z")\n'
            f'def Xform "Asset"{physics}\n{{\n{body}\n}}\n')


def _boxes_usda(boxes, dynamic=False):
    body = ''
    for name, position, size in boxes:
        body += f'''def Cube "{name}" (prepend apiSchemas = ["PhysicsCollisionAPI"]) {{
double size = 1
double3 xformOp:translate = {position}
double3 xformOp:scale = {size}
uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
color3f[] primvars:displayColor = [(0.35, 0.38, 0.40)]
}}
'''
    return _stage(body, dynamic)


def _wrench_usda(obj):
    vertices, uv, faces, uv_indices = [], [], [], []
    for line in obj.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == 'v':
            vertices.append(tuple(map(float, fields[1:4])))
        elif fields[0] == 'vt':
            uv.append(tuple(map(float, fields[1:3])))
        elif fields[0] == 'f':
            face = [x.split('/') for x in fields[1:]]
            faces.append([int(x[0]) - 1 for x in face])
            uv_indices.extend(int(x[1]) - 1 for x in face)
    # Centre XY and place the lowest scanned point on z=0. No scale change.
    lower = [min(p[i] for p in vertices) for i in range(3)]
    upper = [max(p[i] for p in vertices) for i in range(3)]
    offset = [(lower[i] + upper[i]) / 2 for i in range(2)] + [lower[2]]
    points = [tuple(p[i] - offset[i] for i in range(3)) for p in vertices]
    body = f'''def Mesh "scan" (prepend apiSchemas = ["PhysicsCollisionAPI", "PhysicsMeshCollisionAPI", "MaterialBindingAPI"]) {{
point3f[] points = {points}
int[] faceVertexCounts = {[len(f) for f in faces]}
int[] faceVertexIndices = {[i for f in faces for i in f]}
uniform token subdivisionScheme = "none"
token physics:approximation = "convexDecomposition"
texCoord2f[] primvars:st = {uv} (interpolation = "faceVarying")
int[] primvars:st:indices = {uv_indices}
rel material:binding = </Asset/material>
}}
def Material "material" {{
token outputs:surface.connect = </Asset/material/surface.outputs:surface>
def Shader "surface" {{
uniform token info:id = "UsdPreviewSurface"
color3f inputs:diffuseColor.connect = </Asset/material/texture.outputs:rgb>
float inputs:roughness = 0.4
token outputs:surface
}}
def Shader "texture" {{
uniform token info:id = "UsdUVTexture"
asset inputs:file = @ycb042/texture_map.png@
float2 inputs:st.connect = </Asset/material/uv.outputs:result>
float3 outputs:rgb
}}
def Shader "uv" {{
uniform token info:id = "UsdPrimvarReader_float2"
token inputs:varname = "st"
float2 outputs:result
}}
}}
'''
    return _stage(body, True, .252)


def prepare(output, fetch=None):
    output = Path(output).resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError('Asset output must be outside the Git checkout')
    source = json.loads(MANIFEST.read_text())['wrench']
    if fetch is None:
        def fetch(url):
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
    downloaded = {}
    for name, digest in source['sha256'].items():
        cached = output / 'ycb042' / name
        data = cached.read_bytes() if cached.exists() else fetch(source['url'] + name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'SHA256 mismatch: {name}')
        downloaded[name] = data
    (output / 'ycb042').mkdir(parents=True, exist_ok=True)
    for name, data in downloaded.items():
        (output / 'ycb042' / name).write_bytes(data)
    for name, text in [('factory', _boxes_usda(factory_boxes())),
                       ('basket', _boxes_usda(basket_boxes(), True)),
                       ('adjustable_wrench', _wrench_usda(downloaded['textured.obj'].decode()))]:
        (output / f'{name}.usda').write_text(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    prepare(parser.parse_args().output)
