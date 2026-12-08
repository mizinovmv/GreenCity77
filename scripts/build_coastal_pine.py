"""Original windswept stone pine for the hillside terraces. Blender 4.5."""
import math
import random
import sys

import bpy
from mathutils import Vector

rng = random.Random(405)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
vertices, faces, slots = [], [], []


def rings(sections, slot):
    offset = len(vertices)
    count = len(sections[0])
    for level, ring in enumerate(sections):
        vertices.extend(ring)
        if level:
            for j in range(count):
                a = offset+(level-1)*count
                b = (j+1) % count
                faces.append((a+j, a+b, a+b+count, a+j+count))
                slots.append(slot)
    faces.append(tuple(range(len(vertices)-count, len(vertices))))
    slots.append(slot)


def limb(points, radii):
    sections = []
    for i, (point, radius) in enumerate(zip(points, radii)):
        along = Vector(points[min(i+1,len(points)-1)])-Vector(points[max(i-1,0)])
        rotation = along.to_track_quat('Z','Y')
        sections.append([Vector(point)+rotation @ Vector((radius*math.cos(j*math.tau/8),
                         radius*math.sin(j*math.tau/8),0)) for j in range(8)])
    rings(sections, 0)


def needles(x, y, z, size, slot):
    sections = []
    for level, (spread, height) in enumerate(((.12,-.26),(.93,-.08),(1,.14),(.68,.38),(.13,.51))):
        ring = []
        for i in range(11):
            angle = (i+.12*level)*math.tau/11
            rad = spread*size*rng.uniform(.8,1.2)
            ring.append((x+rad*math.cos(angle),y+.80*rad*math.sin(angle),
                         z+size*(height+rng.uniform(-.10,.10))))
        sections.append(ring)
    rings(sections,slot)


limb([(0,0,-.4),(.12,-.16,1.6),(.03,.08,3.0),(.51,.13,4.65)],[.26,.23,.19,.08])
for b in range(12):
    angle = b*2.4
    dx,dy = math.cos(angle),math.sin(angle)
    height = rng.uniform(2,3.7)
    span = rng.uniform(1.45,2.85)
    fork = (.45+span*dx*.64,span*dy*.64,height+.67)
    crown = (.55+span*dx,span*dy,height+1.62)
    limb([(.18,.06,height),fork,crown],[.14,.105,.046])
    for side in (-1,1):
        tip = (crown[0]-side*dy*.65,crown[1]+side*dx*.65,crown[2]+rng.uniform(-.22,.38))
        limb([fork,tip],[.074,.025])
        needles(*tip,rng.uniform(.85,1.35),rng.choice((1,1,2,3)))

mesh = bpy.data.meshes.new("CrownAndLimbs")
mesh.from_pydata(vertices,[],faces)
tree = bpy.data.objects.new("WindwardPine",mesh)
bpy.context.collection.objects.link(tree)
for name,color in (("FissuredBark",(.105,.067,.038)),("MatureNeedles",(.033,.086,.057)),
                   ("SunwardTips",(.088,.14,.071)),("ShadedSprays",(.027,.058,.042))):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*color,1)
    mesh.materials.append(mat)
for face,slot in zip(mesh.polygons,slots):
    face.material_index=slot
    face.use_smooth=slot!=0
bpy.ops.wm.usd_export(filepath=sys.argv[-1],root_prim_path='/Pine',export_lights=False,export_cameras=False)
