"""Build the Green City parked vehicles with Blender 4.5. See the traffic asset credits."""
import argparse
from collections import defaultdict
from hashlib import file_digest
from math import cos, radians
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import bmesh
import bpy
from mathutils import Matrix, Vector


SU7_SHA256 = '086634cf44101edc3e605f4288ac1eaee1d4fdbd0878dc40f79c10f9f54a73ee'
SU7_SOURCE = 'https://sketchfab.com/3d-models/su7-7296a91633d74c6eb113010e2ed75eda'
TAD_REVISION = 'b3252cdc8de4730b65c3ec6852ac2862c9d5ecc1'
TAD_MODELS = 'simapp/scene-editor/src/models-manager/assets/models'
TAD_RAW = f'https://raw.githubusercontent.com/Tencent/TAD_Sim/{TAD_REVISION}/{TAD_MODELS}'
TAD_BROWSE = f'https://github.com/Tencent/TAD_Sim/tree/{TAD_REVISION}/{TAD_MODELS}'
TAD_CREDIT = 'TAD Sim, Copyright (C) 2024 THL A29 Limited, a Tencent company. Adapted in Blender.'
ASSETS = Path(__file__).resolve().parents[1] / 'green_city' / 'assets'

# The source FBXs have one UV atlas per material. Keep their relative texture names for import.
STREET_CARS = (
    ('Shell', 'Roewe Marvel X', 'suv001/suv001.fbx',
     ('suv001_bc_a', 'suv001_bc_b', 'suv001_bc_c', 'suv001_bc_d')),
    ('Oxblood', 'Haval H7', 'suv/sm_suv.fbx',
     ('suv', 'h7_detail_bc', 'h7_glass_bc', 'h7_int_bc', 'h7_ld02_bc', 'h7_light_bc',
      'h7_logo_bc', 'h7_wheel_bc')),
    ('MarinaWagon', 'Hongqi H7', 'sedan003/jiaoche003.fbx',
     ('jiaoche003_a', 'jiaoche003_b', 'suv_005_a', 'suv_005_b', 'suv_005_c', 'suv_005_e')),
    ('MarketTruck', 'Wuling Hongguang S', 'wlhg/m_wlhg.fbx',
     ('t_v_wlhg_d', 't_v_wlhg_glass_d', 't_v_wlhg_light_d')),
)


def fetch_source(cache, relative):
    relative = Path(relative)
    path = cache / relative
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / path.name
            with urlopen(f'{TAD_RAW}/{relative.as_posix()}', timeout=60) as response:
                staged.write_bytes(response.read())
            staged.replace(path)
    return path


def set_input(shader, name, value):
    socket = shader.inputs[name]
    for link in list(socket.links):
        shader.id_data.links.remove(link)
    socket.default_value = value


def finish(material, *, metal, roughness, coat=0., color=None, opacity=None):
    """Use inputs supported by the USD Preview Surface exporter and Isaac's RTX renderer."""
    shader = material.node_tree.nodes.get('Principled BSDF')
    set_input(shader, 'Metallic', metal)
    set_input(shader, 'Roughness', roughness)
    set_input(shader, 'Coat Weight', coat)
    set_input(shader, 'Coat Roughness', .10)
    if color is not None:
        set_input(shader, 'Base Color', (*color, 1.))
    if opacity is not None:
        set_input(shader, 'Alpha', opacity)
        set_input(shader, 'Transmission Weight', 0.)
        set_input(shader, 'IOR', 1.5)


def glazing(material):
    finish(material, metal=.06, roughness=.065, color=(.095, .15, .17), opacity=.20)


def clean_marvel_glass(car):
    # The FBX supplies coincident inward and outward faces. RTX renders both sides
    # of a single pane, so overlapping copies break windshield reflections.
    bm = bmesh.new()
    bm.from_mesh(car.data)
    glass = car.data.materials.find('Mat_glass')
    panes = defaultdict(list)
    for face in bm.faces:
        if face.material_index == glass:
            key = tuple(sorted(tuple(round(x, 5) for x in v.co) for v in face.verts))
            panes[key].append(face)
    normal_matrix = car.matrix_world.to_3x3().inverted().transposed()
    eye = Vector((-.25, 0., 1.1))
    discard = []
    for faces in panes.values():
        if len(faces) > 1:
            outward = car.matrix_world @ faces[0].calc_center_median() - eye
            keep = max(faces, key=lambda face: (normal_matrix @ face.normal).dot(outward))
            discard.extend(face for face in faces if face != keep)
    bmesh.ops.delete(bm, geom=discard, context='FACES')
    bm.to_mesh(car.data)
    bm.free()


def smooth_panels(car, surfaces):
    """Average corner normals across UV seams, retaining hard body creases and panel gaps."""
    mesh = car.data
    slots = {mesh.materials.find(name) for name in surfaces}
    panels = [face for face in mesh.polygons if face.material_index in slots]
    by_position = defaultdict(list)
    positions = [tuple(round(x, 5) for x in v.co) for v in mesh.vertices]
    for face in panels:
        for i in face.vertices:
            by_position[face.material_index, positions[i]].append(face.normal.copy())
    normals = [n.vector.copy() for n in mesh.corner_normals]
    cutoff = cos(radians(38))
    for face in panels:
        face.use_smooth = True
        for index in face.loop_indices:
            key = face.material_index, positions[mesh.loops[index].vertex_index]
            nearby = (n for n in by_position[key] if n.dot(face.normal) > cutoff)
            normals[index] = sum(nearby, Vector((0., 0., 0.))).normalized()
    mesh.normals_split_custom_set(normals)


def wheel_finishes(car, wheel_material, *, cut_faces=False):
    """Separate the tread, sidewall and rim on the source wheels without disturbing their UVs."""
    slots = car.data.materials
    axle_material = slots.find(wheel_material.name)
    rubber = wheel_material.copy()
    rubber.name = car.name + '_Tire'
    finish(rubber, metal=0., roughness=.70)
    slots.append(rubber)
    rubber_slot = len(slots) - 1
    finish(wheel_material, metal=.64, roughness=.29)
    if cut_faces:
        alloy = wheel_material.copy()
        alloy.name = 'SU7_MachinedFaces'
        finish(alloy, metal=.82, roughness=.26, color=(.47,.51,.56))
        slots.append(alloy)
        alloy_slot = len(slots) - 1

    points = [car.matrix_world @ v.co for v in car.data.vertices]
    normal_matrix = car.matrix_world.to_3x3().inverted().transposed()
    wheels = defaultdict(list)
    for face in car.data.polygons:
        if face.material_index == axle_material:
            center = car.matrix_world @ face.center
            wheels[center.x > 0., 1 if center.y > 0. else -1].append((face, center))
    for (_, side), faces in wheels.items():
        vertices = [points[i] for face, _ in faces for i in face.vertices]
        hub_x = (min(p.x for p in vertices) + max(p.x for p in vertices)) / 2
        low, high = min(p.z for p in vertices), max(p.z for p in vertices)
        radius, hub_z = (high-low)/2, (high+low)/2
        outside = max(side*p.y for p in vertices)
        for face, p in faces:
            distance = ((p.x-hub_x)**2 + (p.z-hub_z)**2)**.5 / radius
            if distance > .77:
                face.material_index = rubber_slot
            elif cut_faces and distance > .24 and side*p.y > outside-.06:
                if side*(normal_matrix @ face.normal).normalized().y > .63:
                    face.material_index = alloy_slot


def wuling_surfaces(car):
    # Wuling packs the body, upholstery, tire sidewalls and hubcaps on one sheet.
    slots = car.data.materials
    atlas = slots['Mat_t_v_wlhg_d']
    base = slots.find(atlas.name)
    uv = car.data.uv_layers.active.data
    variants = {}
    for label, metal, roughness in (('Cabin', .025, .63), ('Hubcap', .68, .31), ('Tire', 0., .72)):
        surface = atlas.copy()
        surface.name = 'Wuling_' + label
        finish(surface, metal=metal, roughness=roughness)
        slots.append(surface)
        variants[label] = len(slots)-1
    for face in car.data.polygons:
        if face.material_index == base:
            u, v = sum((uv[i].uv for i in face.loop_indices), Vector((0., 0.))) / len(face.vertices)
            if u > .5 and v > .5:
                face.material_index = variants['Cabin']
            elif u < .25 and .25 < v < .5:
                face.material_index = variants['Tire'] if u < .09 else variants['Hubcap']


def sedan_cabin(sedan, suv):
    # The Hongqi source has molded window panes and an empty cabin. The Haval has
    # a complete mapped cockpit, including the wheel, dash, console and both rows.
    mesh = suv.data.copy()
    inside = mesh.materials['Mat_h7_int_bc']
    interior_slot = mesh.materials.find(inside.name)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    remove = []
    def outside_sedan(v):
        p = suv.matrix_world @ v.co
        return p.z > 1.53 or (p.x < -1.47 and p.z > .90) or (abs(p.y) > .72 and p.z > 1.23)

    for face in bm.faces:
        if face.material_index != interior_slot or any(outside_sedan(v) for v in face.verts):
            remove.append(face)
    bmesh.ops.delete(bm, geom=remove, context='FACES')
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.clear()
    mesh.materials.append(inside)
    cabin = bpy.data.objects.new('HongqiCockpit', mesh)
    bpy.context.collection.objects.link(cabin)
    cabin.parent = sedan.parent
    cabin.matrix_world = Matrix.Diagonal((.94,.96,.84,1.)) @ suv.matrix_world

    slots = sedan.data.materials
    trim = slots.find('Mat_suv_005_b')
    window = bpy.data.materials.new('HongqiGlazing')
    window.use_nodes = True
    glazing(window)
    slots.append(window)
    for face in sedan.data.polygons:
        if face.material_index == trim and (sedan.matrix_world @ face.center).z > .96:
            face.material_index = len(slots)-1


def registration_uv(plate, row):
    uv = plate.data.uv_layers.new(name='Registration')
    uv.active_render = True
    plate.data.uv_layers.active = uv
    points = [plate.matrix_world @ v.co for v in plate.data.vertices]
    for side in (-1, 1):
        panel = [p for p in points if p.x*side > 0.]
        left, right = min(p.y for p in panel), max(p.y for p in panel)
        base, top = min(p.z for p in panel), max(p.z for p in panel)
        for loop in plate.data.loops:
            p = points[loop.vertex_index]
            if p.x*side > 0.:
                u = (p.y-left)/(right-left)
                v = (p.z-base)/(top-base)
                uv.data[loop.index].uv = (u if side > 0 else 1-u, (4-row+v)/5)


def fit_plates(car, row, front_height, rear_height):
    # Sample each bumper at the plate corners so the rigid plate clears the grille
    # and follows the bumper's rake. Source FBXs use different object transforms.
    inverse = car.matrix_world.inverted()
    points, faces = [], []
    for side, z in ((1, front_height), (-1, rear_height)):
        half_width = .238 if row == 1 else .220
        profile = []
        for sample in range(15):
            height = z+.067*(sample/7-1)
            for y in (-half_width, 0., half_width):
                start = inverse @ Vector((side*6., y, height))
                direction = inverse.to_3x3() @ Vector((-side, 0., 0.))
                hit, point, _, _ = car.ray_cast(start, direction)
                if hit:
                    profile.append((height-z, side*(car.matrix_world @ point).x))
        if not profile:
            raise ValueError(f'No plate mount on {car.name} at height {z}')
        slope = max(-.2, min(.2, (profile[-1][1]-profile[0][1])/.134))
        mount = max(depth-slope*offset for offset, depth in profile)
        for height in (z-.067, z+.067):
            x = side*(mount+slope*(height-z)+.009)
            points.extend(((x,-half_width,height), (x,half_width,height)))
        a = len(points)-4
        faces.append((a,a+1,a+3,a+2) if side > 0 else (a+1,a,a+2,a+3))
    mesh = bpy.data.meshes.new('Registration')
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(bpy.data.materials['M_ChePai.004'])
    plate = bpy.data.objects.new(car.name+'_Registration', mesh)
    bpy.context.collection.objects.link(plate)
    plate.parent = car.parent
    registration_uv(plate, row)


def tune_street_material(material):
    name = material.name.removeprefix('Mat_')
    if name == 'suv':
        finish(material, metal=.52, roughness=.24, coat=.85, color=(.29,.031,.048))
    elif name == 'suv_005_e':  # Hongqi's black body panels, separate from the grille and wheels.
        finish(material, metal=.54, roughness=.22, coat=.85, color=(.082,.098,.135))
    elif name in ('suv001_bc_a', 't_v_wlhg_d'):
        finish(material, metal=.29, roughness=.27, coat=.66)
    elif name == 'glass':
        glazing(material)
    elif name in ('h7_glass_bc', 't_v_wlhg_glass_d'):
        # The same UV sheet also tints the red and amber lamp covers.
        finish(material, metal=.04, roughness=.075, opacity=.23)
    elif name in ('h7_light_bc', 'suv001_bc_d', 't_v_wlhg_light_d'):
        finish(material, metal=.31, roughness=.19, coat=.40)
        if name == 'suv001_bc_d':  # Dedicated LED atlas; the other lamp maps also contain reflectors.
            shader = material.node_tree.nodes['Principled BSDF']
            color = shader.inputs['Base Color'].links[0].from_socket
            material.node_tree.links.new(color, shader.inputs['Emission Color'])
            set_input(shader, 'Emission Strength', .14)
    elif name == 'suv_005_c':
        finish(material, metal=.66, roughness=.30)
    elif name in ('suv_005_a', 'h7_logo_bc'):
        finish(material, metal=.84, roughness=.22)
    elif name in ('h7_int_bc', 'suv001_bc_b'):
        finish(material, metal=.02, roughness=.67)
    else:
        finish(material, metal=.13, roughness=.43)


def place_model(objects, name, reference, credit, source, license_url, length=None):
    """All sources face +X. Ground the tires and retain the native FBX vehicle dimensions."""
    corners = [obj.matrix_world @ Vector(p) for obj in objects for p in obj.bound_box]
    low = Vector([min(p[i] for p in corners) for i in range(3)])
    high = Vector([max(p[i] for p in corners) for i in range(3)])
    center = Vector(((low.x + high.x)/2, (low.y + high.y)/2, low.z))
    scale = length/(high.x - low.x) if length else 1.
    normalize = Matrix.Scale(scale, 4) @ Matrix.Translation(-center)
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root['design_reference'] = reference
    root['source_credit'] = credit
    root['source_url'] = source
    root['source_license'] = license_url
    for obj in objects:
        transform = normalize @ obj.matrix_world
        obj.parent = root
        obj.matrix_world = transform
    bpy.context.view_layer.update()
    return root


def import_street_car(cache, name, reference, fbx, textures):
    folder = Path(fbx).parent
    for texture in textures:
        fetch_source(cache, folder / (texture + '.png'))
    source = fetch_source(cache, fbx)
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(source), use_anim=False, use_image_search=True)
    imported = set(bpy.context.scene.objects) - before
    car, = [obj for obj in imported if obj.type == 'MESH']
    root = place_model([car], name, reference, TAD_CREDIT, f'{TAD_BROWSE}/{folder.as_posix()}',
                       'https://www.apache.org/licenses/LICENSE-2.0')
    root['source_notice'] = (ASSETS / 'licenses' / 'TAD_Sim.txt').read_text()
    car.name = reference.replace(' ', '')
    for material in car.data.materials:
        tune_street_material(material)
    for obj in imported - {car}:
        bpy.data.objects.remove(obj, do_unlink=True)
    return car


def import_su7(source):
    with source.open('rb') as stream:
        if file_digest(stream, 'sha256').hexdigest() != SU7_SHA256:
            raise ValueError(f'{source} differs from the credited SU7 GLB')
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(source))
    imported = set(bpy.context.scene.objects) - before
    parts = sorted((obj for obj in imported if obj.type == 'MESH'), key=lambda obj: obj.name)
    place_model(parts, 'Lagoon', 'Xiaomi SU7', 'SU7 by s1657270997, adapted in Blender', SU7_SOURCE,
                'https://creativecommons.org/licenses/by/4.0/', length=4.997)
    for obj in imported - set(parts):
        bpy.data.objects.remove(obj, do_unlink=True)
    materials = bpy.data.materials
    glazing(materials['Car_window'])
    finish(materials['Car_lightglass'], metal=.08, roughness=.065, opacity=.15)
    finish(materials['Car_body'], metal=.41, roughness=.22, coat=.86, color=(.031,.36,.43))
    finish(materials['M_BODY_black.004'], metal=.18, roughness=.28, color=(.018,.021,.025))
    for name in ('interior1.001', 'interior3.001', 'interior4.001'):
        finish(materials[name], metal=.015, roughness=.62)
    wheel = next(obj for obj in parts if obj.data.materials[0].name == 'M_Wheel_ALL.002')
    wheel_finishes(wheel, wheel.data.materials[0], cut_faces=True)
    plate = next(obj for obj in parts if obj.data.materials[0].name == 'M_ChePai.004')
    enamel = plate.data.materials[0]
    finish(enamel, metal=.10, roughness=.38)
    texture = enamel.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image = bpy.data.images.load(str(ASSETS / 'green_city_77_plate.png'))
    shader = enamel.node_tree.nodes['Principled BSDF']
    enamel.node_tree.links.new(texture.outputs['Color'], shader.inputs['Base Color'])
    registration_uv(plate, 0)

    # Keep the cabin, lamp optics and exterior contours. Simplify the upholstery hidden by the dash.
    groups = defaultdict(list)
    for obj in parts:
        surface = obj.data.materials[0]
        if surface.name.startswith('interior') and len(obj.data.polygons) > 2500:
            bpy.context.view_layer.objects.active = obj
            simplify = obj.modifiers.new('Upholstery', 'DECIMATE')
            simplify.ratio = .52
            bpy.ops.object.modifier_apply(modifier=simplify.name)
        groups[surface.name].append(obj)
    for surface, pieces in groups.items():
        bpy.ops.object.select_all(action='DESELECT')
        for obj in pieces:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = pieces[0]
        if len(pieces) > 1:
            bpy.ops.object.join()
        pieces[0].name = 'SU7_' + surface


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('su7_glb', type=Path)
    parser.add_argument('--source-cache', type=Path, help='Keep the pinned TAD Sim FBXs and PNGs for offline rebuilds')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import_su7(args.su7_glb.resolve())
    with TemporaryDirectory() as temporary:
        cache = (args.source_cache or Path(temporary)).resolve() / TAD_REVISION
        cars = {name: import_street_car(cache, name, *data) for name, *data in STREET_CARS}
        clean_marvel_glass(cars['Shell'])
        sedan_cabin(cars['MarinaWagon'], cars['Oxblood'])
        wuling_surfaces(cars['MarketTruck'])
        wheel_finishes(cars['Oxblood'], bpy.data.materials['Mat_h7_wheel_bc'])
        wheel_finishes(cars['Shell'], bpy.data.materials['Mat_suv001_bc_c'])
        for row, (key, surfaces, front_z, rear_z) in enumerate((
            ('Shell', ('Mat_suv001_bc_a','Mat_glass'), .54, .61),
            ('Oxblood', ('Mat_suv','Mat_h7_glass_bc'), .56, .70),
            ('MarinaWagon', ('Mat_suv_005_e','HongqiGlazing'), .415, .66),
            ('MarketTruck', ('Mat_t_v_wlhg_d','Mat_t_v_wlhg_glass_d'), .49, .75),
        ), start=1):
            smooth_panels(cars[key], surfaces)
            fit_plates(cars[key], row, front_z, rear_z)
        bpy.ops.wm.usd_export(filepath=str(args.output.resolve()), root_prim_path='/Traffic',
                              export_lights=False, export_cameras=False, export_animation=False,
                              export_custom_properties=True)
