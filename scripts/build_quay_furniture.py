"""Build original promenade furnishings in Blender background mode. Units are metres."""
import math
import random
import sys

import bpy
from mathutils import Vector

rng = random.Random(401)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def finish(name, rgb, metallic, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value = (*rgb, 1)
    node.inputs['Metallic'].default_value = metallic
    node.inputs['Roughness'].default_value = roughness
    return mat


bronze = finish('PatinatedBronze', (.098,.145,.127), .72,.38)
brass = finish('BrushedCollars', (.47,.30,.12), .74,.35)
stone = finish('FiredClay', (.42,.16,.091), .08,.58)
leaf = finish('WaxLeaf', (.052,.19,.062), 0,.43)
blossom = finish('Blossom', (.62,.11,.19), 0,.62)
slat = finish('OiledTimber', (.265,.13,.064), 0,.48)


def block(name, position, size, radius, material):
    bpy.ops.mesh.primitive_cube_add(size=1,location=position)
    obj=bpy.context.object
    obj.name=name
    obj.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    bevel=obj.modifiers.new('Cast edges','BEVEL')
    bevel.width=radius
    bevel.segments=4
    obj.modifiers.new('Face normals','WEIGHTED_NORMAL')
    obj.data.materials.append(material)
    return obj


def tube(name, coords, radius, mat):
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='3D'
    curve.resolution_u=8
    curve.bevel_depth=radius
    curve.bevel_resolution=3
    curve.use_fill_caps=True
    spline=curve.splines.new('BEZIER')
    spline.bezier_points.add(len(coords)-1)
    for point,co in zip(spline.bezier_points,coords):
        point.co=co
        point.handle_left_type=point.handle_right_type='AUTO'
    obj=bpy.data.objects.new(name,curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)


for station in range(4):
    x=station*.81
    tube('CycleStand',[(x,-.37,.05),(x,-.37,.71),(x,-.26,.89),
                        (x,.25,.89),(x,.37,.72),(x,.37,.05)],.032,bronze)
    for y in (-.37,.37):
        block('AnchorShoe',(x,y,.035),(.16,.19,.07),.025,brass)
for x in (3.55,5.8):
    # Turned clay bowl with a rolled rim and recessed soil.
    profile=((.29,.035),(.32,.065),(.34,.21),(.44,.57),(.45,.64),
             (.47,.66),(.47,.70),(.45,.72),(.405,.71),(.396,.65))
    verts=[(x+r*math.cos(j*math.tau/48),r*math.sin(j*math.tau/48),z)
           for r,z in profile for j in range(48)]
    faces=[(i*48+j,i*48+(j+1)%48,(i+1)*48+(j+1)%48,(i+1)*48+j)
           for i in range(len(profile)-1) for j in range(48)]
    mesh=bpy.data.meshes.new('WheelThrown')
    mesh.from_pydata(verts,[],faces)
    bowl=bpy.data.objects.new('Terracotta',mesh)
    bpy.context.collection.objects.link(bowl)
    mesh.materials.append(stone)
    for face in mesh.polygons:
        face.use_smooth=True
    bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.395,depth=.028,location=(x,0,.642))
    bpy.context.object.data.materials.append(finish('PottingMix',(.072,.043,.022),0,.9))
    for j in range(74):
        angle=rng.uniform(0,math.tau)
        r=rng.uniform(.02,.52)
        center=Vector((x+r*math.cos(angle),r*math.sin(angle),.67+.44*(1-r/.68)+rng.uniform(-.09,.12)))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1,location=center)
        obj=bpy.context.object
        obj.name='Flower' if j%5==0 else 'Leaf'
        obj.scale=(.053,.054,.049) if j%5==0 else (.132,.046,.025)
        obj.rotation_euler=(0,rng.uniform(-.7,.65),angle)
        obj.data.materials.append(blossom if j%5==0 else leaf)
for j in range(6):
    block('SeatSlat',(4.68,-.30+j*.12,.59),(1.8,.103,.077),.024,slat)
for x in (4.,5.36):
    tube('SeatFrame',[(x,-.30,.06),(x,-.30,.49),(x,-.22,.53),
                      (x,.21,.53),(x,.30,.49),(x,.30,.06)],.045,bronze)
bpy.ops.wm.usd_export(filepath=sys.argv[-1],root_prim_path='/Furnishings',
                      export_cameras=False,export_lights=False,generate_preview_surface=True)
