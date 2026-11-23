"""Build the parked fleet as OpenUSD in Blender 4.5 background mode.

blender -b --factory-startup --python-exit-code 1 --python scripts/build_green_city_77_cars.py \
    -- green_city/assets/green_city_77_traffic.usdz /path/to/xiaomi-su7.glb

See green_city/assets/green_city_77_traffic.md for the SU7 source and license.
The exported models use metres, with noses towards +X and tires at Z = 0.
"""
import argparse
from collections import defaultdict
from hashlib import file_digest
from math import ceil, cos, pi, sin, sqrt, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


SU7_SHA256 = '086634cf44101edc3e605f4288ac1eaee1d4fdbd0878dc40f79c10f9f54a73ee'
SU7_SOURCE = 'https://sketchfab.com/3d-models/su7-7296a91633d74c6eb113010e2ed75eda'


def material(name, rgb, roughness, metal=0., *, coat=0., emission=0.):
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    result.diffuse_color = (*rgb, 1.)
    shader = result.node_tree.nodes['Principled BSDF']
    for key, value in (
        ('Base Color', (*rgb, 1.)), ('Roughness', roughness), ('Metallic', metal),
        ('Coat Weight', coat), ('Coat Roughness', .22),
        ('Emission Color', (*rgb, 1.)), ('Emission Strength', emission),
    ):
        shader.inputs[key].default_value = value
    return result


def apply(obj, modifier):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def mesh(parent, name, points, faces, surface, *, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    data.materials.append(surface)
    data.polygons.foreach_set('use_smooth', [smooth] * len(data.polygons))
    return obj


def box(parent, name, center, size, surface, bevel=.014):
    bpy.ops.mesh.primitive_cube_add(size=1., location=center)
    obj = bpy.context.object
    obj.name, obj.parent, obj.dimensions = name, parent, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(surface)
    rounding = obj.modifiers.new('Edge radii', 'BEVEL')
    rounding.width, rounding.segments = bevel, 3
    rounding.harden_normals = True
    apply(obj, rounding)
    return obj


def revolve(parent, name, axle, offset, center_z, side, rings, surface):
    """Profile rings give the wheels a tread shoulder, dish and recessed hub."""
    n = 36
    points = [(axle + radius*cos(tau*i/n), side*(offset + depth), center_z + radius*sin(tau*i/n))
              for depth, radius in rings for i in range(n)]
    faces = [(j*n+i, (j+1)%len(rings)*n+i, (j+1)%len(rings)*n+(i+1)%n, j*n+(i+1)%n)
             for j in range(len(rings)) for i in range(n)]
    if side < 0:
        faces = [tuple(reversed(face)) for face in faces]
    return mesh(parent, name, points, faces, surface, smooth=True)


def wheel(parent, axle, offset, radius, half_width, side, spokes, materials):
    face = half_width * .81
    rim = radius * (.65 if spokes == 8 else .72)
    tire = ((-half_width, rim), (-half_width, radius*.83), (-half_width*.82, radius*.96),
            (-half_width*.53, radius), (half_width*.53, radius),
            (half_width*.82, radius*.97), (half_width, radius*.83), (face, rim))
    revolve(parent, 'Tire', axle, offset, radius, side, tire, materials['rubber'])
    for name, surface, outline in (
        ('Brake', 'trim', ((face-.053, .004), (face-.054, rim*.94), (face-.029, rim*.94), (face-.029, .004))),
        ('Rim', 'alloy', ((face-.045, rim*.93), (face-.043, rim*1.015),
                          (face+.004, rim*1.015), (face+.010, rim*.94))),
        ('Hub', 'alloy', ((face-.026, .004), (face-.026, rim*.29),
                          (face+.006, rim*.27), (face+.014, .004))),
    ):
        revolve(parent, name, axle, offset, radius, side, outline, materials[surface])
    for i in range(spokes):
        a = i*tau/spokes + .14
        shape = ((.22, -.23), (.94, -.11), (.96, .03), (.54, .17), (.24, .23))
        vertices = [(axle+r*rim*cos(a+side*t), side*(offset+face+dy), radius+r*rim*sin(a+side*t))
                    for dy in (-.028, .006) for r, t in shape]
        faces = [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)]
        faces += [(j, j+5, (j+1)%5+5, (j+1)%5) for j in range(5)]
        mesh(parent, 'Spoke', vertices, faces, materials['alloy'])


def coachwork(parent, sections, axles, wheel_offset, radius, sill, surface):
    # Section data is X, half width, shoulder height and hood/deck crown.
    sections = (sections[0], tuple(.82*a+.18*b for a, b in zip(*sections[:2])), *sections[1:-1],
                tuple(.18*a+.82*b for a, b in zip(*sections[-2:])), sections[-1])
    points = []
    for x, width, belt, crown in sections:
        rounded_top = [(width*y, crown-(crown-belt)*z) for y, z in (
            (0., 0.), (.34, .023), (.66, .15), (.86, .44), (.97, .79), (1., 1.))]
        skirts = [(width*y, sill+(belt-sill)*z) for y, z in (
            (1.01, .79), (1., .43), (.96, .14), (.9, .02), (.68, 0.))]
        half = rounded_top + skirts
        ring = [(-y, z) for y, z in reversed(half[1:])] + half
        points.extend((x, y, z) for y, z in ring)
    n = len(ring)
    faces = [(j*n+i, (j+1)*n+i, (j+1)*n+(i+1)%n, j*n+(i+1)%n)
             for j in range(len(sections)-1) for i in range(n)]
    faces += [tuple(range(n)), tuple(range(len(points)-1, len(points)-n-1, -1))]
    body = mesh(parent, 'Coachwork', points, faces, surface, smooth=True)
    subdiv = body.modifiers.new('Curved shoulder and bumpers', 'SUBSURF')
    subdiv.levels = 2
    apply(body, subdiv)
    for x in axles:
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=radius+.037, depth=1.05,
                                               location=(x, side*(wheel_offset+.26), radius),
                                               rotation=(pi/2, 0., 0.))
            cutter = bpy.context.object
            opening = body.modifiers.new('Wheel opening', 'BOOLEAN')
            opening.object = cutter
            apply(body, opening)
            bpy.data.objects.remove(cutter, do_unlink=True)
    return body


def grid(parent, name, surface, point, *, reverse=False, steps=(8, 8)):
    n, m = steps
    vertices = [point(i/n, j/m) for i in range(n+1) for j in range(m+1)]
    faces = [(a, a+m+1, a+m+2, a+1) for i in range(n) for j in range(m) for a in (i*(m+1)+j,)]
    if reverse:
        faces = [tuple(reversed(face)) for face in faces]
    mesh(parent, name, vertices, faces, surface, smooth=True)


def greenhouse(parent, sections, paint, glass, trim, roof):
    # Each side starts at the beltline and tapers inwards to the roof edge.
    edges = [(Vector(sill), Vector(top)) for sill, top in sections]

    def pillar(edge, v):
        sill, top = edge
        curve = 1-sqrt(max(0., 1-v*v))
        x = sill.x + (top.x-sill.x)*(.72*v+.28*curve)
        y = sill.y + (top.y-sill.y)*(.30*v+.70*curve) + .021*sin(pi*v)
        return Vector((x, y, sill.z+(top.z-sill.z)*v))

    def inset(u, v, left, right, lower, upper):
        # Ease the corners of each pane into the surrounding trim.
        du = .035*abs(2*v-1)**5
        dv = .022*abs(2*u-1)**5
        return left+du+(right-left-2*du)*u, lower+dv+(upper-lower-2*dv)*v

    for index, (a, b) in enumerate(zip(edges, edges[1:])):
        for side in (-1, 1):
            def window(u, v, offset=0.):
                x, y, z = pillar(a, v).lerp(pillar(b, v), u)
                return x, (y+offset)*side, z

            grid(parent, 'Pillars', trim, window, reverse=side > 0, steps=(8, 14))
            left, right = (.22 if index == 0 else .025), (.94 if index == len(edges)-2 else .965)
            grid(parent, 'DoorGlass', glass, lambda u, v: window(*inset(u,v,left,right,.035,.953), .005),
                 reverse=side > 0, steps=(8, 14))

        def roof_skin(u, v, lift=0.):
            x, width, z = a[1].lerp(b[1], u)
            cross = 2*v-1
            return x, width*cross, z+.041*(1-cross*cross)+lift

        grid(parent, 'Roof', paint, roof_skin)
        if roof != paint:
            start = .09 if index == 0 else 0.
            end = .90 if index == len(edges)-2 else 1.
            grid(parent, 'RoofPanel', roof, lambda u, v: roof_skin(start+(end-start)*u, .072+.856*v, .003))

    for edge, end in ((edges[0], -1), (edges[-1], 1)):
        def windscreen(u, v, offset=0.):
            x, width, z = pillar(edge, v)
            cross = 2*u-1
            bulge = 1-cross*cross
            return x+end*(.081*sin(pi*v)*bulge+offset), width*cross, z+.041*bulge*v

        grid(parent, 'WindscreenFrame', trim, windscreen, reverse=end < 0, steps=(12, 14))
        grid(parent, 'Windscreen', glass, lambda u, v: windscreen(*inset(u,v,.042,.958,.044,.954), .007),
             reverse=end < 0, steps=(12, 14))


def stamp(body, name, outline, surface, *, side=1, axis=0, offset=.009):
    """Fit a lens or trim panel to the actual subdivided body surface."""
    plane = [(1, 2), (0, 2), (0, 1)][axis]
    direction = Vector((0., 0., 0.))
    direction[axis] = side

    def project(uv):
        origin = direction * 6.
        origin[plane[0]], origin[plane[1]] = uv
        hit, point, normal, _ = body.ray_cast(origin, -direction)
        if not hit:
            raise ValueError(f'{body.parent.name} {name} misses the body at {tuple(uv)}')
        return point + normal*offset

    polygon = [Vector(p) for p in outline]
    perimeter = []
    for a, b in zip(polygon, polygon[1:]+polygon[:1]):
        count = max(1, ceil((a-b).length/.075))
        perimeter.extend(a.lerp(b, i/count) for i in range(count))
    center = sum(polygon, Vector((0., 0.)))/len(polygon)
    n = len(perimeter)
    rings = 4
    vertices = [project(center)] + [project(center.lerp(p, k/rings))
                                    for k in range(1, rings+1) for p in perimeter]
    faces = [(0, i+1, (i+1)%n+1) for i in range(n)]
    faces += [(i+a, i+a+n, (i+1)%n+a+n, (i+1)%n+a)
              for a in range(1, (rings-1)*n+1, n) for i in range(n)]
    normal = (vertices[faces[0][1]]-vertices[0]).cross(vertices[faces[0][2]]-vertices[0])
    if normal.dot(direction) < 0.:
        faces = [tuple(reversed(face)) for face in faces]
    return mesh(body.parent, name, vertices, faces, surface, smooth=True)


def stripe(body, name, points, width, surface, **projection):
    line = [Vector(p) for p in points]
    edges = []
    for i, point in enumerate(line):
        tangent = (line[min(i+1, len(line)-1)]-line[max(i-1, 0)]).normalized()
        edges.append(Vector((-tangent.y, tangent.x))*width*.5)
    for a, b, left, right in zip(line, line[1:], edges, edges[1:]):
        stamp(body, name, (a-left, b-right, b+right, a+left), surface, **projection)


def mirrors_and_doors(body, sections, paint, materials):
    parent = body.parent
    front_x, front_y, front_z = sections[-1][0]
    for side in (-1, 1):
        x, y, z = front_x-.19, side*(front_y+.16), front_z+.09
        box(parent, 'MirrorBase', (x+.03, y-side*.095, z-.024), (.115, .18, .045), materials['trim'])
        box(parent, 'MirrorShell', (x, y, z), (.21, .15, .103), paint, .042)
        box(parent, 'MirrorGlass', (x-.099, y, z), (.013, .116, .067), materials['alloy'], .005)
        for sill, _ in sections[1:-1]:
            x, _, z = sill
            stripe(body, 'DoorShutline', ((x+.045, z-.035), (x+.012, z-.18), (x-.029, .36)),
                   .009, materials['trim'], axis=1, side=side, offset=.004)
            stamp(body, 'FlushHandle', ((x+.10, z-.075), (x+.26, z-.066), (x+.254, z-.099), (x+.103, z-.105)),
                  materials['trim'], axis=1, side=side, offset=.009)


def lamps(body, name, materials):
    housing = materials['lens']
    white, red = materials['drl'], materials['tail']

    def pair(label, shape, surface, z_offset=.010):
        for side in (-1, 1):
            stamp(body, label, [(y*side, z) for y, z in shape], surface, offset=z_offset)

    # Each lamp graphic is fit to its own fascia, in lateral/vertical metres.
    if name == 'Shell':
        pair('SweptLens', ((.385,.64),(.59,.714),(.79,.805),(.773,.705),(.61,.612)), housing)
        pair('AngularDRL', ((.41,.644),(.75,.783),(.745,.749),(.505,.635)), white, .020)
        rear = ((-.75,.806),(-.63,.846),(0.,.83),(.63,.846),(.75,.806))
    elif name == 'Oxblood':
        pair('TwinCluster', ((.37,.766),(.57,.819),(.83,.881),(.865,.813),(.70,.74),(.43,.735)), housing)
        for shift in (0., .145):
            for side in (-1, 1):
                stripe(body, 'DoubleUDRL', tuple((side*(y+shift),z+shift*.25)
                       for y,z in ((.455,.780),(.475,.752),(.541,.764),(.59,.796))),
                       .021, white, offset=.019)
        rear = ((-.86,.748),(-.71,.799),(-.53,.766),(0.,.755),(.53,.766),(.71,.799),(.86,.748))
    elif name == 'MarinaWagon':
        pair('FenderDark', ((.54,.695),(.66,.765),(.80,.858),(.864,.827),(.78,.707),(.65,.66)), housing)
        pair('FenderDRL', ((.57,.707),(.755,.812),(.813,.833),(.83,.816),(.735,.752),(.60,.685)), white, .018)
        pair('LowerProjectors', ((.485,.49),(.83,.485),(.848,.591),(.58,.583)), housing)
        pair('LowBeam', ((.52,.53),(.76,.545),(.798,.565),(.54,.556)), white, .018)
        rear = ((-.88,.721),(-.71,.765),(0.,.765),(.71,.765),(.88,.721))
    else:
        pair('WorkLamp', ((.35,.67),(.63,.686),(.73,.798),(.61,.824),(.465,.754)), housing)
        pair('Reflector', ((.38,.693),(.62,.71),(.69,.780),(.60,.795),(.47,.734)), white, .018)
        pair('TurnSignal', ((.54,.717),(.615,.725),(.664,.774),(.615,.773)), materials['amber'], .027)
        for side in (-1, 1):
            stamp(body, 'BedTaillamp', tuple((y*side,z) for y,z in ((.49,.48),(.685,.48),(.685,.62),(.49,.62))),
                  red, side=-1)
        return
    stripe(body, 'RearSignature', rear, .032, red, side=-1, offset=.017)


def fascia(body, name, materials):
    trim, satin = materials['trim'], materials['satin']
    opening = {
        'Shell': (.69, .29, .527), 'Oxblood': (.69, .36, .695),
        'MarinaWagon': (.68, .30, .47), 'MarketTruck': (.53, .36, .616),
    }
    w, low, high = opening[name]
    stamp(body, 'Intake', ((-w*.83,low),(w*.83,low),(w,high-.025),
                         (w*.74,high),(-w*.74,high),(-w,high-.025)), trim)
    for i in range(4 if name in ('Oxblood', 'MarketTruck') else 2):
        z = low+.038+i*(high-low)*.18
        stripe(body, 'GrilleSlat', ((-w*.77,z),(0.,z-.012),(w*.77,z)), .013, satin, offset=.016)
    for end, z in ((1, low+.071), (-1, .50)):
        plate = ((-.162,z-.046),(.162,z-.046),(.162,z+.046),(-.162,z+.046))
        stamp(body, 'Plate', plate, materials['plate'], side=end, offset=.028)
        for i in range(5):
            y = (i-2)*.05
            stamp(body, 'PlateMark', ((y-.012,z-.024),(y+.012,z-.024),(y+.012,z+.024),(y-.012,z+.024)),
                  trim, side=end, offset=.033)


def pickup_bed(parent, paint, materials):
    box(parent, 'BedLiner', (-.88,0.,.769), (2.60,1.40,.071), materials['trim'])
    for side in (-1, 1):
        y = side*.738
        box(parent, 'DropSide', (-.88,y,.939), (2.63,.076,.32), paint)
        box(parent, 'BedRail', (-.88,y,1.098), (2.63,.10,.042), materials['satin'])
        for z in (.849, .930, 1.013):
            box(parent, 'PressedRib', (-.88,y+side*.033,z), (2.52,.022,.024), paint, .009)
        for x in (-2.06, -.89, .31):
            box(parent, 'BedLatch', (x,y+side*.051,1.021), (.095,.035,.078), materials['alloy'])
    box(parent, 'Tailgate', (-2.187,0.,.939), (.076,1.48,.32), paint)
    for x, y in ((-1.68,.32),(-.89,-.27),(-.30,.35)):
        box(parent, 'CrateBottom', (x,y,.827), (.55,.43,.064), materials['wood'])
        for z in (.89, .98, 1.067):
            for side in (-1, 1):
                box(parent, 'CrateSlat', (x,y+side*.208,z), (.55,.027,.069), materials['wood'], .006)
                box(parent, 'CrateEnd', (x+side*.263,y,z), (.028,.43,.069), materials['wood'], .006)


def batch(parent):
    """Bake fittings into a few drawables per car while retaining the four tires."""
    groups = defaultdict(list)
    for obj in parent.children:
        if not obj.name.startswith(('Coachwork', 'Tire')):
            groups[obj.data.materials[0]].append(obj)
    for surface, parts in groups.items():
        bpy.ops.object.select_all(action='DESELECT')
        for obj in parts:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        if len(parts) > 1:
            bpy.ops.object.join()
        parts[0].name = surface.name + '_Details'


def import_su7(source, materials):
    with source.open('rb') as stream:
        if file_digest(stream, 'sha256').hexdigest() != SU7_SHA256:
            raise ValueError(f'{source} differs from the credited SU7 GLB')
    bpy.ops.import_scene.gltf(filepath=str(source))
    imported = tuple(bpy.context.scene.objects)
    parts = [obj for obj in imported if obj.type == 'MESH'
             and not obj.data.materials[0].name.startswith('interior')]
    points = [obj.matrix_world @ Vector(corner) for obj in parts for corner in obj.bound_box]
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])
    center = Vector(((low.x+high.x)/2, (low.y+high.y)/2, low.z))
    normalize = Matrix.Scale(4.997/(high.x-low.x), 4) @ Matrix.Translation(-center)
    parent = bpy.data.objects.new('Lagoon', None)
    bpy.context.collection.objects.link(parent)
    parent['design_reference'] = 'Xiaomi SU7'
    parent['source_credit'] = 'SU7 by s1657270997, adapted from the SU7 Anatomy Studio GLB'
    parent['source_url'] = SU7_SOURCE
    parent['source_license'] = 'https://creativecommons.org/licenses/by/4.0/'
    for obj in parts:
        transform = normalize @ obj.matrix_world
        obj.parent = parent
        obj.matrix_world = transform
        for slot in obj.material_slots:
            if slot.material.name == 'Car_window':
                slot.material = materials['glass']
        if len(obj.data.polygons) > 1200:
            reduce = obj.modifiers.new('Street level of detail', 'DECIMATE')
            reduce.ratio = .58
            apply(obj, reduce)
    for obj in set(imported) - set(parts):
        bpy.data.objects.remove(obj, do_unlink=True)
    batch(parent)


def build(su7):
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    materials = {
        'rubber': material('TireRubber', (.019,.022,.024), .76),
        'trim': material('MoldedTrim', (.018,.023,.03), .43),
        'satin': material('SatinTrim', (.16,.18,.20), .38, .62),
        'alloy': material('MachinedAlloy', (.42,.45,.49), .26, .76),
        'glass': material('SolarGlass', (.028,.047,.065), .16, .09, coat=.53),
        'roof': material('PanoramicGlass', (.018,.031,.047), .19, .18, coat=.68),
        'lens': material('SmokedLampHousing', (.031,.045,.056), .22, .29, coat=.40),
        'drl': material('DaylightLens', (.69,.84,1.), .23, .17, emission=.28),
        'tail': material('RubyLens', (.63,.026,.031), .23, .10, emission=.31),
        'amber': material('AmberLens', (.81,.28,.026), .28, emission=.12),
        'plate': material('PlateEnamel', (.62,.68,.54), .45),
        'wood': material('SawnCrateWood', (.31,.16,.064), .83),
    }

    import_su7(su7, materials)

    # Paint, body stations, (sill point, roof-edge point), axles and tire dimensions.
    cars = {
        'Shell': ('BYD Seagull', (.344,.53,.072),
            ((-1.894,.665,.656,.85),(-1.78,.794,.751,.941),(-1.49,.859,.821,.994),
             (-1.15,.86,.795,.975),(.39,.823,.762,.982),(1.13,.858,.773,.932),
             (1.55,.816,.716,.85),(1.77,.743,.626,.773),(1.89,.633,.563,.705)),
            (((-1.76,.645,.881),(-1.50,.574,1.39)), ((-1.10,.743,.861),(-1.04,.653,1.493)),
             ((-.33,.744,.837),(-.46,.634,1.504)), ((.889,.623,.861),(.224,.533,1.407))),
            (-1.28,1.22), (.740,.289,.089), .183, 6, False),
        'Oxblood': ('BYD Song Plus', (.322,.047,.066),
            ((-2.376,.70,.696,.906),(-2.23,.855,.793,.973),(-1.81,.952,.866,1.012),
             (-1.27,.953,.873,1.033),(.64,.925,.857,1.051),(1.45,.957,.886,1.063),
             (1.88,.917,.851,1.026),(2.18,.841,.794,.974),(2.375,.702,.711,.881)),
            (((-2.10,.706,.904),(-1.84,.642,1.537)), ((-1.43,.811,.925),(-1.35,.708,1.629)),
             ((-.18,.814,.916),(-.27,.697,1.641)), ((1.039,.716,.952),(.382,.600,1.547))),
            (-1.378,1.388), (.824,.356,.109), .215, 6, False),
        'MarinaWagon': ('Zeekr 001', (.67,.205,.045),
            ((-2.46,.742,.607,.799),(-2.31,.884,.704,.897),(-1.90,.975,.774,.948),
             (-1.51,.998,.788,.946),(.39,.968,.753,.920),(1.51,.993,.747,.905),
             (1.97,.962,.700,.846),(2.27,.841,.614,.754),(2.46,.709,.553,.686)),
            (((-2.241,.733,.797),(-1.67,.620,1.378)), ((-1.43,.831,.832),(-1.25,.723,1.495)),
             ((-.139,.831,.808),(-.19,.714,1.513)), ((1.069,.731,.829),(.469,.621,1.409))),
            (-1.49,1.51), (.857,.365,.116), .165, 5, True),
        'MarketTruck': ('Wuling Rongguang', (.275,.411,.389),
            ((-2.24,.643,.589,.752),(-2.14,.754,.68,.777),(-1.70,.779,.709,.781),
             (-.37,.782,.709,.781),(.435,.784,.714,.803),(1.27,.792,.791,.947),
             (1.84,.783,.807,.995),(2.12,.733,.729,.935),(2.27,.657,.649,.821)),
            (((.452,.639,.756),(.445,.586,1.744)), ((.57,.658,.781),(.57,.631,1.813)),
             ((1.972,.672,.882),(1.526,.616,1.748))),
            (-1.29,1.51), (.667,.30,.089), .237, 8, False),
    }

    for name, (reference, rgb, sections, cabin, axles, tire, sill, spokes, panoramic) in cars.items():
        parent = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(parent)
        parent['design_reference'] = reference
        paint = material(name+'Paint', rgb, .25, .18, coat=.68)
        offset, radius, thickness = tire
        body = coachwork(parent, sections, axles, offset, radius, sill, paint)
        box(parent, 'Undertray', (0.,0.,sill+.008), ((sections[-1][0]-sections[0][0])*.79,offset*1.42,.119),
            materials['trim'])
        surround = paint if name == 'MarketTruck' else materials['trim']
        greenhouse(parent, cabin, paint, materials['glass'], surround,
                   materials['roof'] if panoramic else paint)
        for axle in axles:
            for side in (-1, 1):
                wheel(parent, axle, offset, radius, thickness, side, spokes, materials)
        mirrors_and_doors(body, cabin, paint, materials)
        lamps(body, name, materials)
        fascia(body, name, materials)
        if name == 'MarketTruck':
            pickup_bed(parent, paint, materials)
        batch(parent)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('su7_glb', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    build(args.su7_glb.resolve())
    bpy.ops.wm.usd_export(filepath=str(args.output.resolve()), root_prim_path='/Traffic', export_lights=False,
                          export_cameras=False, export_animation=False, export_custom_properties=True)
