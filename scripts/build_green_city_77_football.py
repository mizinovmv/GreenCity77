"""Fit the CC0 Innerscene soccer ball to Green City in Blender 4.5."""
import argparse
from hashlib import file_digest
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


SOURCE = 'https://www.innerscene.com/tools/library/3d-parts/soccer-ball-f39dfd50'
SOURCE_SHA256 = '723db35c55b0e0b92ded1e9fd60fc0d0be46cbb50b8dd88e100f9fceed8688ba'


def import_cover(source, radius):
    with source.open('rb') as glb:
        if file_digest(glb, 'sha256').hexdigest() != SOURCE_SHA256:
            raise ValueError('Expected the pinned Innerscene soccer ball GLB')
    bpy.ops.import_scene.gltf(filepath=str(source))
    cover, = (obj for obj in bpy.context.scene.objects if obj.type == 'MESH')
    source_objects = list(bpy.context.scene.objects)
    world = cover.matrix_world.copy()
    corners = [world @ Vector(point) for point in cover.bound_box]
    center = (corners[0] + corners[6]) / 2
    source_radius = max((world @ vertex.co - center).length for vertex in cover.data.vertices)
    cover.parent = None
    cover.matrix_world = Matrix.Identity(4)
    cover.data.transform(Matrix.Scale(radius / source_radius, 4) @ Matrix.Translation(-center) @ world)
    for obj in source_objects:
        if obj != cover:
            bpy.data.objects.remove(obj, do_unlink=True)
    cover.name = 'FootballCover'
    cover.data.name = 'StitchedPanels'
    cover['source'] = SOURCE
    cover['license'] = 'CC0-1.0'
    surface = cover.active_material.node_tree.nodes.get('Principled BSDF')
    surface.inputs['Roughness'].default_value = .49
    surface.inputs['Coat Weight'].default_value = .08
    cover.asset_mark()
    cover.asset_data.description = 'Classic black-and-white stitched football with a centered pivot'
    bpy.context.view_layer.update()
    return cover


def add_studio(scene, radius):
    studio = bpy.data.collections.new('Studio')
    scene.collection.children.link(studio)

    def place(name, data, location, target=(0., 0., 0.)):
        obj = bpy.data.objects.new(name, data)
        studio.objects.link(obj)
        obj.location = Vector(location) * radius
        obj.rotation_euler = (Vector(target) * radius - obj.location).to_track_quat('-Z', 'Y').to_euler()
        return obj

    floor = bpy.data.meshes.new('Studio Floor')
    floor.from_pydata([Vector((x, y, -1.)) * radius for x, y in
                      ((-200, -200), (200, -200), (200, 200), (-200, 200))], [], [(0, 1, 2, 3)])
    material = bpy.data.materials.new('Slate')
    material.use_nodes = True
    surface = material.node_tree.nodes.get('Principled BSDF')
    surface.inputs['Base Color'].default_value = (.038, .052, .059, 1.)
    surface.inputs['Roughness'].default_value = .79
    floor.materials.append(material)
    studio.objects.link(bpy.data.objects.new('Studio Floor', floor))

    camera = bpy.data.cameras.new('Product Camera')
    camera.lens = 89.
    scene.camera = place(camera.name, camera, (4.7, -6.4, 2.8), (0., 0., -.10))
    for name, position, size, power, color in (
        ('Key', (-3.8, -4.1, 6.5), 5., 2850., (1., .94, .86)),
        ('Fill', (4.6, -1.8, 3.0), 4., 1150., (.80, .89, 1.)),
        ('Rim', (1.6, 5.2, 4.8), 3.2, 3400., (.89, .94, 1.)),
    ):
        light = bpy.data.lights.new(name, 'AREA')
        light.shape = 'DISK'
        light.size = size * radius
        light.energy = power * radius**2
        light.color = color
        place(name, light, position)

    scene.world = bpy.data.worlds.new('Studio World')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .22
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Innerscene soccer-ball.glb')
    parser.add_argument('output', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    radius = .12  # Match BALL_RADIUS in the Green City 77 court.
    cover = import_cover(args.source.resolve(), radius)
    bpy.context.view_layer.objects.active = cover
    cover.select_set(True)
    bpy.ops.wm.usd_export(filepath=str(output / 'classic_football.usdz'), root_prim_path='/Football',
                          selected_objects_only=True, export_lights=False, export_cameras=False,
                          export_animation=False, export_custom_properties=True)

    add_studio(scene, radius)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.shading.color_type = 'TEXTURE'
    scene.render.filepath = '//classic_football.png'
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(output / 'classic_football.blend'))
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
