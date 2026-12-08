"""Blender background recipe for a small original coastal workboat, in metres."""
import math
import sys
import random

import bpy
from mathutils import Vector

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()


def material(name, color, roughness, metal=0):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    for slot,value in [('Base Color',(*color,1)),('Roughness',roughness),('Metallic',metal)]:
        shader.inputs[slot].default_value=value
    return mat


hull=material('MarineEnamel',(.042,.125,.147),.37,.28)
rubber=material('UsedRubber',(.022,.024,.021),.72)
red=material('Waterline',(.26,.072,.031),.61)
cream=material('SaltedIvory',(.54,.49,.36),.49,.13)
glass=material('SmokedMarineGlass',(.043,.108,.13),.13,.47)
steel=material('Galvanised',(.26,.32,.34),.37,.76)
deck=material('DeckCoating',(.14,.15,.13),.73)


def box(name, pos, size, mat, bevel=.06):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    obj=bpy.context.object
    obj.name=name
    obj.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.data.materials.append(mat)
    mod=obj.modifiers.new('Rounded seams','BEVEL')
    mod.width=bevel
    mod.segments=3
    obj.modifiers.new('Normals','WEIGHTED_NORMAL')
    return obj


def rod(a,b,r,mat):
    delta=Vector(b)-Vector(a)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10,radius=r,depth=delta.length,
                                        location=(Vector(a)+Vector(b))*.5)
    obj=bpy.context.object
    obj.rotation_mode='QUATERNION'
    obj.rotation_quaternion=delta.to_track_quat('Z','Y')
    obj.data.materials.append(mat)


# Transverse frames flare above the bilge. Sheer rises towards the stem.
stations=[(-8.3,.24),(-8.05,1.71),(-7.4,2.46),(-5.6,2.84),(-2.6,2.96),
          (1.4,2.95),(4.4,2.75),(6.4,2.27),(7.9,1.48),(8.9,.67),(9.25,.06)]
bootstripe=material("BrackishPaint",(.14,.19,.155),.49,.17)
profile=[(0,-1.18),(.66,-.96),(.85,-.58),(.96,-.08),(.98,.14),(1,.36),(1,1.26),(.97,1.44)]
verts=[]; faces=[]; slots=[]
for x,width in stations:
    sheer=.46*(abs(x)/9)**3+.38*max(0,x/9)**3
    ring=profile+[(-u,z) for u,z in reversed(profile[1:])]
    for u,z in ring:
        pull=max(0,(x-5)/4)*max(0,1.45-z)*.35
        verts.append((x-pull,u*width,z+sheer))
n=len(ring)
for i in range(len(stations)-1):
    for j in range(n):
        k=i*n+j
        faces.append((k,i*n+(j+1)%n,(i+1)*n+(j+1)%n,k+n))
        slots.append(2 if j==7 else 3 if j in (3,11) else 1 if j in (0,1,2,12,13,14) else 0)
faces += [tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
slots += [0,0]
mesh=bpy.data.meshes.new('FlaredHull')
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new('Hull',mesh)
bpy.context.collection.objects.link(obj)
for m in (hull,red,deck,bootstripe):
    mesh.materials.append(m)
for f,slot in zip(mesh.polygons,slots):
    f.material_index=slot
    f.use_smooth=slot!=2
for side in (-1,1):
    for (x,w),(nx,nw) in zip(stations,stations[1:]):
        rod((x,side*w,1.14+.42*(abs(x)/9)**3),(nx,side*nw,1.14+.42*(abs(nx)/9)**3),.13,rubber)
    for j in range(5):
        x=-5.4+2.3*j
        bpy.ops.mesh.primitive_torus_add(major_radius=.41,minor_radius=.15,major_segments=28,minor_segments=10,
                                         location=(x,side*2.89,.91),rotation=(math.pi*.47,.14*j,0))
        bpy.context.object.data.materials.append(rubber)
        rod((x,side*2.86,1.61),(x+.12,side*2.92,1.23),.043,steel)
    for j in range(10):
        x=-6.5+j*1.25
        y=side*(2.49-.019*x*x)
        rod((x,y,1.62),(x,y,2.38),.038,cream)
        if j:
            rod(prev,(x,y,2.38),.051,cream)
        prev=(x,y,2.38)
box('Deckhouse',(1.15,0,2.31),(6.1,4,1.75),cream,.27)
box('BridgeWing',(1.72,0,3.24),(5.4,4.7,.21),hull,.16)
box('Wheelhouse',(1.62,0,3.93),(4.4,3.45,1.49),cream,.29)
for side in (-1,1):
    for j in range(4):
        box('SidePane',(.13+j,side*1.725,4.07),(.82,.055,.79),glass,.075)
    for j in range(5):
        box('EngineLouver',(-1.46+j*.26,side*2.01,2.46),(.15,.06,.76),steel,.045)
for j in range(3):
    box('ForwardPane',(3.82,(j-1)*.94,4.07),(.06,.8,.8),glass,.07)
box('Visor',(1.69,0,4.73),(5.06,4.03,.18),cream,.085)
for side in (-1,1):
    rod((-2.2,side*.85,2.54),(-2.78,side*.85,4.8),.37,hull)
    rod((-2.78,side*.85,4.8),(-2.86,side*.85,5.1),.38,rubber)
rod((.46,0,4.82),(.13,0,7.14),.09,steel)
rod((.18,-1.3,6.68),(.18,1.3,6.68),.066,cream)
# Aft towing arch straddling a horizontal fairlead drum.
for side in (-1,1):
    rod((-5.9,side*1.62,1.62),(-4.9,side*1.28,3.75),.16,hull)
    rod((-3.8,side*1.52,1.62),(-4.9,side*1.28,3.75),.11,steel)
rod((-4.9,-1.35,3.75),(-4.9,1.35,3.75),.18,cream)
rod((-5,-1.08,2.24),(-5,1.08,2.24),.42,rubber)
for x in (-6.3,6.15):
    box('DeckLocker',(x,0,1.88),(1.1,1.76,.64),deck)
# Enamel lettering and oxide trails below the scuppers.
rng=random.Random(187)
rust=material('IronOxide',(.205,.085,.044),.89)
for side in (-1,1):
    bpy.ops.object.text_add(location=(.1,side*2.016,2.14),
                            rotation=(math.pi/2,0,math.pi if side==1 else 0))
    label=bpy.context.object
    label.data.body='VELORI'
    label.data.align_x='CENTER'
    label.data.size=.53
    label.data.extrude=.002
    label.data.materials.append(hull)
    bpy.ops.object.convert(target='MESH')
    marks=[]
    for i in range(38):
        x=rng.uniform(-6,5.4)
        width=next(w+(v-w)*(x-a)/(b-a) for (a,w),(b,v) in zip(stations,stations[1:]) if a<=x<=b)
        y=side*(width+.012)
        z=1.11+.42*(abs(x)/9)**3
        span=rng.uniform(.012,.073)
        marks.extend(((x-span,y,z),(x+span,y,z),(x+.013,y,z-rng.uniform(.13,.68))))
    mesh=bpy.data.meshes.new('Runoff')
    mesh.from_pydata(marks,[],[tuple(range(j,j+3)) for j in range(0,len(marks),3)])
    streak=bpy.data.objects.new('ScupperOxide',mesh)
    bpy.context.collection.objects.link(streak)
    mesh.materials.append(rust)
bpy.ops.wm.usd_export(filepath=sys.argv[-1],root_prim_path='/Tug',export_lights=False,export_cameras=False)
