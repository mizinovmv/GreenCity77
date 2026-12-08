from pathlib import Path

import pytest


def test_potted_palms_keep_their_placement_and_compose_as_scenery(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Usd, UsdGeom, UsdPhysics, UsdShade

    from green_city.assets.geometry import Asset
    from green_city.assets.green_city_77_dressing import write_planters

    asset = Asset(tmp_path/'planters.usda', (62., 22., 4.), 'district', 0.)
    ordinary = asset.box('/Asset/OrdinaryLeaf', (0., 0., 0.), (.1, .1, .1), 'leaf')
    write_planters(asset)
    stage = Usd.Stage.Open(str(asset.save()))
    planters = list(stage.GetPrimAtPath('/Asset/Planters').GetChildren())
    placements = ((-54.62,-10.12,1.), (-41.64,-10.16,.77), (-27.12,-10.15,.94), (-13.83,-10.14,1.04),
                  (.48,-10.09,.89), (-42.34,11.38,.91), (-29.62,11.37,1.07), (-14.35,11.33,.77))
    assert len(planters) == len(placements)
    assert not any(prim.HasAPI(UsdPhysics.CollisionAPI) for prim in stage.Traverse())
    for i, (planter, (x, y, scale)) in enumerate(zip(planters, placements)):
        assert planter.GetName() == f'Palm_{i}'
        assert tuple(planter.GetAttribute('xformOp:translate').Get()) == (x, y, 0.)
        assert tuple(planter.GetAttribute('xformOp:scale').Get()) == pytest.approx((scale,)*3)
        for name, material_name, double_sided in (
            ('Clay', 'planter_terracotta', False), ('Trunk', 'planter_trunk', False),
            ('planter_frond', 'planter_frond', True), ('planter_frond_new', 'planter_frond_new', True),
        ):
            mesh = UsdGeom.Mesh(planter.GetChild(name))
            points, normals = mesh.GetPointsAttr().Get(), mesh.GetNormalsAttr().Get()
            assert len(points) == len(normals) and len(points) > 300
            assert mesh.GetDoubleSidedAttr().Get() is double_sided
            assert all(.98 <= normal.GetLength() <= 1.02 for normal in normals)
            assert UsdGeom.Mesh.ValidateTopology(mesh.GetFaceVertexIndicesAttr().Get(),
                                                 mesh.GetFaceVertexCountsAttr().Get(), len(points))[0]
            material, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
            assert material.GetPrim().GetName() == material_name
            source = material.ComputeSurfaceSource()[0].GetInput('diffuseColor').GetConnectedSource()
            assert source and source[0].GetPrim().GetName() == 'VertexColour'
    ordinary = stage.GetPrimAtPath(ordinary.GetPath())
    material, _ = UsdShade.MaterialBindingAPI(ordinary).ComputeBoundMaterial()
    assert not material.ComputeSurfaceSource()[0].GetInput('diffuseColor').GetConnectedSource()


def test_sea_keeps_its_depth_colour_and_adds_wind_wave_normals(tmp_path):
    pytest.importorskip('pxr')
    import numpy as np
    from PIL import Image
    from pxr import Usd, UsdGeom, UsdPhysics, UsdShade

    from green_city.assets.finishes import FINISHES, fields, finish, water_relief
    from green_city.assets.geometry import Asset
    from green_city.assets.sea import sea

    asset = Asset(tmp_path/'surroundings.usda', (320, 240, 45), 'coast', 0.)
    sea(asset)
    path = asset.save()
    finish(tmp_path)
    stage = Usd.Stage.Open(str(path))
    mesh = UsdGeom.Mesh.Get(stage, '/Asset/Sea')
    assert not mesh.GetPrim().HasAPI(UsdPhysics.CollisionAPI)
    assert len(mesh.GetNormalsAttr().Get()) == len(mesh.GetPointsAttr().Get())

    material, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
    surface = material.ComputeSurfaceSource()[0]
    assert surface.GetInput('diffuseColor').GetConnectedSource()[0].GetPrim().GetName() == 'Depth'
    assert surface.GetInput('metallic').Get() == 0.
    assert surface.GetInput('ior').Get() == pytest.approx(1.333)
    normal = UsdShade.Shader(surface.GetInput('normal').GetConnectedSource()[0].GetPrim())
    normal_path = normal.GetInput('file').Get().resolvedPath
    with Image.open(normal_path) as image:
        tangents = np.asarray(image, dtype=float) / 127.5 - 1.
    slopes = tangents[..., :2]
    assert .06 < np.sqrt(np.mean(slopes**2)) < .35
    assert np.mean(abs(slopes[0] - slopes[-1])) < .035
    assert np.mean(abs(slopes[:, 0] - slopes[:, -1])) < .035
    _, cloud, x, y = fields(271 + FINISHES.index('water'))
    relief, _ = water_relief(x, y, cloud)
    row_gradient = np.roll(relief, -1, axis=0) - np.roll(relief, 1, axis=0)
    assert np.mean(slopes[..., 1] * row_gradient) > 0.
    roughness = UsdShade.Shader(surface.GetInput('roughness').GetConnectedSource()[0].GetPrim())
    transform = normal.GetInput('st').GetConnectedSource()[0].GetPrim()
    assert transform == roughness.GetInput('st').GetConnectedSource()[0].GetPrim()
    translation = UsdShade.Shader(transform).GetInput('translation')
    assert tuple(translation.Get(Usd.TimeCode(0.))) == (0., 0.)
    assert tuple(translation.Get(Usd.TimeCode(2 * stage.GetTimeCodesPerSecond()))) == pytest.approx((-.138, .184))
    assert tuple(translation.Get(Usd.TimeCode(91 * stage.GetTimeCodesPerSecond()))) == pytest.approx((-6.279, 8.372))


def test_tall_palm_sways_about_the_crown_on_the_recording_clock(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Gf, Usd, UsdGeom, UsdPhysics
    from green_city.assets.coast import instance, palm

    palm(tmp_path, 0)
    recording = Usd.Stage.CreateNew(str(tmp_path / 'recording.usda'))
    recording.SetTimeCodesPerSecond(50.)
    instance(recording, '/World/Palm', 'palm_0', (3., 5., -.16), 28.)
    frond = UsdGeom.Mesh.Get(recording, '/World/Palm/Frond_0')
    assert frond.GetPrim().IsInstanceProxy() and not frond.GetPrim().HasAPI(UsdPhysics.CollisionAPI)
    points = frond.GetPointsAttr().Get()
    root = Gf.Vec3d((points[0] + points[1]) * .5)
    tip = Gf.Vec3d(points[-1])
    mesh = UsdGeom.Xformable(frond)
    matrices = [mesh.GetLocalTransformation(Usd.TimeCode(50. * t)) for t in (0., .85, 2.1, 3.25)]
    assert all((matrix.Transform(root) - root).GetLength() < 1e-6 for matrix in matrices)
    assert max((matrix.Transform(tip) - matrices[0].Transform(tip)).GetLength() for matrix in matrices) > .05
    assert not frond.GetPointsAttr().ValueMightBeTimeVarying()
    animated = frond.GetPrim().GetAttribute('xformOp:rotateXYZ:breeze')
    assert animated.GetTimeSamples()[-1] == pytest.approx(6000.)
    assert animated.Get(Usd.TimeCode(3600.)) != animated.Get(Usd.TimeCode(3700.))


def test_art_and_physical_deck_compose_with_resolved_textures(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Ar, Usd, UsdGeom, UsdPhysics
    from green_city.assets.green_city_77_ import write_district

    stage = Usd.Stage.Open(str(write_district(tmp_path/'green_city_77_.usda')))
    assert stage.GetDefaultPrim().GetPath().pathString == '/Asset'
    assert UsdGeom.GetStageMetersPerUnit(stage) == 1.
    deck = stage.GetPrimAtPath('/Asset/Collision/Deck')
    assert deck.HasAPI(UsdPhysics.CollisionAPI)
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['guide']).ComputeWorldBound(deck).ComputeAlignedBox()
    assert bounds.GetMax()[2] == pytest.approx(0., abs=1e-6)
    assert not any(prim.HasAPI(UsdPhysics.RigidBodyAPI) for prim in stage.Traverse())
    signal = '/Asset/Signals/Cross_0_0'
    assert UsdGeom.Imageable.Get(stage, signal+'/Red/Lens_0').ComputeVisibility() == UsdGeom.Tokens.inherited
    assert UsdGeom.Imageable.Get(stage, signal+'/Green/Lens_0').ComputeVisibility() == UsdGeom.Tokens.invisible
    textures = [prim.GetAttribute('inputs:file').Get() for prim in stage.Traverse()
                if prim.HasAttribute('inputs:file')]
    assert len(textures) >= 15
    resolver = Ar.GetResolver()
    assert all(texture.resolvedPath and resolver.OpenAsset(Ar.ResolvedPath(texture.resolvedPath))
               for texture in textures)
    maps = {Path(texture.resolvedPath).name for texture in textures}
    assert {'art_marquee_nacre.png', 'art_marquee_marche.png', 'art_stallsign_0.png',
            'art_ferry.png', 'art_marina.png', 'art_quayposter_0.png',
            'art_clubboard.png', 'art_courtposter.png'} <= maps


def test_side_nets_enclose_the_goal_beyond_the_scoring_line(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Usd, UsdGeom, UsdPhysics
    from green_city.assets.green_city_77_court import NET_BACK_HEIGHT, NET_DEPTH
    from green_city.assets.green_city_77_ import write_district
    from green_city.green_city_77_routes import BALL_RADIUS, COURT_Y, GOAL_HALF_WIDTH, GOAL_X

    stage = Usd.Stage.Open(str(write_district(tmp_path / 'court.usda')))
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['guide'])
    for goal, y in enumerate(COURT_Y):
        path = f'/Asset/Court/Goal_{goal}'
        for index, side in enumerate((-1, 1)):
            prim = stage.GetPrimAtPath(f'{path}/SideNet_{index}/Collision')
            assert prim.HasAPI(UsdPhysics.CollisionAPI)
            assert not prim.HasAPI(UsdPhysics.RigidBodyAPI)
            box = bounds.ComputeWorldBound(prim).ComputeAlignedBox()
            low, high = box.GetMin(), box.GetMax()
            assert low[0] == pytest.approx(GOAL_X + .16)
            assert low[0] > GOAL_X + BALL_RADIUS
            assert high[0] == pytest.approx(GOAL_X + NET_DEPTH)
            assert (high if side < 0 else low)[1] == pytest.approx(y + side * GOAL_HALF_WIDTH)
            assert high[2] == pytest.approx(NET_BACK_HEIGHT)


def test_crossings_keep_existing_collision_and_emissive_signal_states(tmp_path):
    pytest.importorskip('pxr')
    import numpy as np
    from PIL import Image
    from pxr import Usd, UsdGeom, UsdPhysics, UsdShade
    from green_city.assets.green_city_77_ import DRAIN_GRATES, DRAIN_LENGTH, write_district
    from green_city.green_city_77_routes import CROSSINGS

    stage = Usd.Stage.Open(str(write_district(tmp_path/'green_city_77_.usda')))
    paint = UsdGeom.Mesh.Get(stage, '/Asset/Markings/CrosswalkPaint')
    assert len(paint.GetFaceVertexCountsAttr().Get()) == 11 * len(CROSSINGS)
    assert not paint.GetPrim().HasAPI(UsdPhysics.CollisionAPI)
    surface = UsdShade.MaterialBindingAPI(paint).ComputeBoundMaterial()[0].ComputeSurfaceSource()[0]
    source, channel, _ = surface.GetInput('opacity').GetConnectedSource()
    assert channel == 'a' and surface.GetInput('opacityThreshold').Get() == .5
    image_path = UsdShade.Shader(source.GetPrim()).GetInput('file').Get().resolvedPath
    with Image.open(image_path) as image:
        paint_opacity = np.asarray(image.getchannel('A'))
    assert .75 < (paint_opacity == 255).mean() < .97
    assert not paint_opacity[:, 0].any() and not paint_opacity[:, -1].any()
    curb = stage.GetPrimAtPath('/Asset/Markings/CurbStones')
    for material in curb.GetChildren():
        stones = np.asarray(UsdGeom.Mesh(material).GetPointsAttr().Get()).reshape(-1, 8, 3)
        sides = stones[:, :, 1].mean(axis=1)
        starts, ends = stones[:, :, 0].min(axis=1), stones[:, :, 0].max(axis=1)
        for x, y in DRAIN_GRATES:
            covered = (sides * y > 0) & (starts < x + DRAIN_LENGTH / 2) & (ends > x - DRAIN_LENGTH / 2)
            assert not covered.any()
    signals = stage.GetPrimAtPath('/Asset/Signals')
    collision = {str(p.GetPath()) for p in Usd.PrimRange(signals) if p.HasAPI(UsdPhysics.CollisionAPI)}
    expected = set()
    for i, (x, _) in enumerate(CROSSINGS):
        ramp = stage.GetPrimAtPath(f'/Asset/Markings/Tactile_{i}')
        assert ramp
        for material in ('tactile_ochre', 'tactile_ochre_pale'):
            geometry = UsdGeom.Mesh.Get(stage, ramp.GetPath().AppendChild(material))
            assert max(p[2] for p in geometry.GetPointsAttr().Get()) == pytest.approx(.016)
            assert tuple(geometry.GetFaceVertexCountsAttr().Get()).count(8) >= 400
            assert not geometry.GetPrim().HasAPI(UsdPhysics.CollisionAPI)
        for j, side in enumerate((-1, 1)):
            prefix = f'/Asset/Signals/Cross_{i}_{j}'
            expected.add(prefix + '/PoleCollision')
            pole = UsdGeom.Cylinder.Get(stage, prefix + '/PoleCollision')
            assert pole.GetRadiusAttr().Get() == pytest.approx(.095)
            assert pole.GetHeightAttr().Get() == pytest.approx(2.5)
            assert tuple(pole.GetOrderedXformOps()[0].Get()) == pytest.approx((x + 3.27 * side, 3.34 * side, 1.25))
            for state, material, visible in (('Red', 'stop_light', UsdGeom.Tokens.inherited),
                                             ('Green', 'walk_light', UsdGeom.Tokens.invisible)):
                for face in range(2):
                    lens = UsdGeom.Mesh.Get(stage, f'{prefix}/{state}/Lens_{face}')
                    counts = lens.GetFaceVertexCountsAttr().Get()
                    assert len(counts) > 35 and set(counts) == {8}
                    assert UsdGeom.Imageable(lens).ComputeVisibility() == visible
                    bound, _ = UsdShade.MaterialBindingAPI(lens).ComputeBoundMaterial()
                    assert bound.GetPath().name == material
                    assert max(bound.ComputeSurfaceSource()[0].GetInput('emissiveColor').Get()) > 1.
    assert collision == expected


def test_football_cover_fits_the_sphere_and_composes_with_its_material():
    pytest.importorskip('pxr')
    from pxr import Ar, Usd, UsdGeom, UsdPhysics, UsdShade
    from green_city.green_city_77_routes import BALL_RADIUS
    from green_city.green_city_77_sport import add_ball_cover

    stage = Usd.Stage.CreateInMemory()
    ball = stage.DefinePrim('/Ball', 'Xform')
    add_ball_cover(ball)
    prims = list(Usd.PrimRange(ball))
    mesh, = (prim for prim in prims if prim.IsA(UsdGeom.Mesh))
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default']).ComputeWorldBound(mesh).ComputeAlignedBox()
    assert tuple(bounds.GetMin()) == pytest.approx((-BALL_RADIUS,) * 3, abs=1e-6)
    assert tuple(bounds.GetMax()) == pytest.approx((BALL_RADIUS,) * 3, abs=1e-6)
    assert not any(prim.HasAPI(UsdPhysics.CollisionAPI) for prim in prims)
    material, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
    surface = material.ComputeSurfaceSource()[0]
    for name in ('diffuseColor', 'normal'):
        texture = UsdShade.Shader(surface.GetInput(name).GetConnectedSource()[0].GetPrim())
        asset = texture.GetInput('file').Get()
        assert asset.resolvedPath and Ar.GetResolver().OpenAsset(Ar.ResolvedPath(asset.resolvedPath))


def test_parked_fleet_keeps_placements_and_composes_after_relocation(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Gf, Usd, UsdGeom, UsdPhysics, UsdShade
    from green_city.assets.geometry import Asset
    from green_city.assets.green_city_77_cars import street_traffic
    from green_city.green_city_77_routes import ROAD_HALF_WIDTH

    source = tmp_path/'recording'
    asset = Asset(source/'district.usda', (62., 22., .24), 'district', 0.)
    # Kit can build the anonymous layer without the output directory in its search path.
    asset.stage = Usd.Stage.Open(asset.stage.GetRootLayer())
    street_traffic(asset)
    assert asset.stage.GetPrimAtPath('/Asset/Traffic/Shell').GetAttribute('userProperties:design_reference').Get()
    asset.save()
    relocated = source.rename(tmp_path/'relocated')
    stage = Usd.Stage.Open(str(relocated/'district.usda'))
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'render'])
    guide = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['guide'])
    transforms = UsdGeom.XformCache(Usd.TimeCode.Default())
    placements = (
        ('Lagoon', 'Xiaomi SU7', -45.6, -4.15, 1., True, (4.997, 1.40)),
        ('Shell', 'Roewe Marvel X', -5.9, -4.15, 1., True, (4.741, 1.747)),
        ('Oxblood', 'Haval H7', -23.4, 3.88, -1., True, (4.766, 1.766)),
        ('MarinaWagon', 'Hongqi H7', -30.35, 3.92, -1., False, (5.090, 1.511)),
        ('MarketTruck', 'Wuling Hongguang S', -51.21, -4.19, 1., False, (4.486, 1.932)),
    )
    for name, reference, x, y, forward, collision, (length, height) in placements:
        root = stage.GetPrimAtPath(f'/Asset/Traffic/{name}')
        assert root.GetAttribute('userProperties:design_reference').Get() == reference
        transform = transforms.GetLocalToWorldTransform(root)
        assert tuple(transform.ExtractTranslation()) == pytest.approx((x, y, 0.))
        assert tuple(transform.TransformDir(Gf.Vec3d.XAxis())) == pytest.approx((forward, 0., 0.))
        drawables = [p for p in Usd.PrimRange(root) if p.IsA(UsdGeom.Mesh) or p.IsA(UsdGeom.Subset)]
        materials = {UsdShade.MaterialBindingAPI(p).ComputeBoundMaterial()[0] for p in drawables}
        assert materials and all(materials)
        shaders = [mat.ComputeSurfaceSource()[0] for mat in materials]
        opacities = [s.GetInput('opacity').Get() for s in shaders if s.GetInput('opacity')]
        assert any(value is not None and 0. < value < 1. for value in opacities)
        images = {p.GetAttribute('inputs:file').Get().path for mat in materials
                  for p in Usd.PrimRange(mat.GetPrim()) if p.HasAttribute('inputs:file')}
        assert './textures/green_city_77_plate.png' in images
        assert len(images) > 1
        if name != 'Lagoon':
            assert 'THL A29 Limited' in root.GetAttribute('userProperties:source_notice').Get()
        bounds = cache.ComputeWorldBound(root).ComputeAlignedBox()
        assert bounds.GetMin()[2] == pytest.approx(0., abs=.016)
        assert bounds.GetSize()[0] == pytest.approx(length, abs=.12)
        assert bounds.GetSize()[2] == pytest.approx(height, abs=.10)
        assert bounds.GetMin()[1] > ROAD_HALF_WIDTH or bounds.GetMax()[1] < -ROAD_HALF_WIDTH
        collider = root.GetChild('Collider')
        assert bool(collider) == collision
        if collision:
            assert collider.HasAPI(UsdPhysics.CollisionAPI)
            size = guide.ComputeWorldBound(collider).ComputeAlignedBox().GetSize()
            assert tuple(size) == pytest.approx((4.18, 1.83, .98))
    su7 = stage.GetPrimAtPath('/Asset/Traffic/Lagoon')
    assert 's1657270997' in su7.GetAttribute('userProperties:source_credit').Get()
    assert su7.GetAttribute('userProperties:source_license').Get() == 'https://creativecommons.org/licenses/by/4.0/'


def test_roewe_glass_has_no_overlapping_reverse_faces():
    pytest.importorskip('pxr')
    from itertools import accumulate
    from pxr import Usd, UsdGeom, UsdShade
    from green_city.assets.green_city_77_cars import TRAFFIC_MODELS

    stage = Usd.Stage.Open(str(TRAFFIC_MODELS))
    glass = set()
    for prim in Usd.PrimRange(stage.GetPrimAtPath('/Traffic/Shell')):
        if not prim.IsA(UsdGeom.Subset):
            continue
        material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
        opacity = material.ComputeSurfaceSource()[0].GetInput('opacity')
        if not opacity or opacity.Get() is None or opacity.Get() >= 1.:
            continue
        mesh = UsdGeom.Mesh(prim.GetParent())
        points = mesh.GetPointsAttr().Get()
        indices = mesh.GetFaceVertexIndicesAttr().Get()
        offsets = list(accumulate(mesh.GetFaceVertexCountsAttr().Get(), initial=0))
        for face in UsdGeom.Subset(prim).GetIndicesAttr().Get():
            corners = indices[offsets[face]:offsets[face+1]]
            polygon = tuple(sorted(tuple(round(x, 5) for x in points[i]) for i in corners))
            assert polygon not in glass
            glass.add(polygon)
    assert glass


def optical_recess_fixture():
    """Two inset wells in a curved surface in the native neck-pitch frame."""
    import numpy as np

    points, faces = [], []
    angles = 2 * np.pi * np.arange(36) / 36
    for side in (-1, 1):
        previous = None
        for radius, inset in ((.030, 0.), (.026, 0.), (.021, 0.), (.018, 0.), (.018, .040)):
            y = side * .0317 + radius * np.cos(angles)
            z = .159 + radius * np.sin(angles)
            x = .125 - 5 * y**2 - 3 * (z - .159)**2 - inset
            ring = np.arange(len(points), len(points) + len(angles))
            points.extend(np.column_stack((x, y, z)))
            if previous is not None:
                faces.extend(np.column_stack((previous, np.roll(previous, -1), ring)))
                faces.extend(np.column_stack((np.roll(previous, -1), np.roll(ring, -1), ring)))
            previous = ring
    return np.asarray(points, dtype=np.float32), np.asarray(faces, dtype=np.int32)


def test_head_finish_overrides_only_the_instanced_head_visuals():
    pytest.importorskip('pxr')
    from pxr import Sdf, Usd, UsdGeom, UsdPhysics, UsdShade
    from green_city.green_head_finish import WAVE_EMISSION, apply_green_head_finish

    stage = Usd.Stage.CreateInMemory()
    original = UsdShade.Material.Define(stage, '/Original')
    source = UsdGeom.Xform.Define(stage, '/Source').GetPrim()
    mesh = UsdGeom.Mesh.Define(stage, '/Source/neck_pitch_link')
    points, triangles = optical_recess_fixture()
    mesh.CreatePointsAttr(points.tolist())
    mesh.CreateFaceVertexCountsAttr([3] * len(triangles))
    mesh.CreateFaceVertexIndicesAttr(triangles.ravel().tolist())
    normal = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
        'normals', Sdf.ValueTypeNames.Normal3fArray, UsdGeom.Tokens.faceVarying)
    normal.Set([(0., 0., 1.), (0., 1., 0.)])
    normal.SetIndices([0, 0, 0, 1, 1, 1])
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(original)
    robot = '/World/Fleet/Green_0'
    head = robot + '/Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
    shell = head + '/neck_pitch_link'
    left = head + '/left_head_camera'
    right = head + '/right_head_camera'
    collision = head + '/neck_pitch_link_1'
    for path in (shell, left, right, collision):
        instance = UsdGeom.Xform.Define(stage, path).GetPrim()
        instance.GetReferences().AddInternalReference(source.GetPath())
        instance.SetInstanceable(True)
    authored = stage.GetRootLayer().ExportToString()

    apply_green_head_finish(stage, [robot])

    styled = stage.GetSessionLayer().ExportToString()
    apply_green_head_finish(stage, [robot])
    assert stage.GetSessionLayer().ExportToString() == styled

    def bound(path):
        proxy = stage.GetPrimAtPath(path + '/neck_pitch_link')
        assert proxy.IsInstanceProxy()
        return UsdShade.MaterialBindingAPI(proxy).ComputeBoundMaterial()[0].GetPath().pathString

    assert bound(shell) == '/World/GreenHeadFinishes/Shell'
    for path in (left, right):
        assert not stage.GetPrimAtPath(path).IsActive()
        assert not stage.GetPrimAtPath(path + '/neck_pitch_link')
    assert bound(collision) == '/Original'
    assert UsdGeom.Imageable.Get(stage, collision).ComputeVisibility() == UsdGeom.Tokens.inherited
    assert not stage.GetPrimAtPath(shell + '/Visor')
    assert not stage.GetPrimAtPath(shell + '/NeckBoot')
    shell_mesh = UsdGeom.Mesh.Get(stage, shell + '/neck_pitch_link')
    assert shell_mesh.GetPrim().IsInstanceProxy()
    assert not shell_mesh.GetPrim().HasAPI(UsdPhysics.CollisionAPI)
    material, _ = UsdShade.MaterialBindingAPI(shell_mesh.GetPrim()).ComputeBoundMaterial()
    assert material.ComputeSurfaceSource()[0].GetInput('emissiveColor').HasConnectedSource()
    uv = UsdGeom.PrimvarsAPI(shell_mesh).GetPrimvar('st')
    assert uv.GetInterpolation() == UsdGeom.Tokens.faceVarying and not uv.IsIndexed()
    assert len(uv.Get()) == len(shell_mesh.GetFaceVertexIndicesAttr().Get())
    mask = UsdShade.Shader.Get(stage, '/World/GreenHeadFinishes/Shell/LightMask')
    assert Path(mask.GetInput('file').Get().resolvedPath).is_file()
    assert tuple(mask.GetInput('scale').Get()) == pytest.approx((*WAVE_EMISSION, 1.))
    assert WAVE_EMISSION[1] > 8 * max(WAVE_EMISSION[0], WAVE_EMISSION[2])
    assert mask.GetInput('scale').GetAttr().GetNumTimeSamples() == 0
    smoothed = UsdGeom.PrimvarsAPI(shell_mesh).GetPrimvar('normals')
    assert smoothed.GetInterpolation() == UsdGeom.Tokens.vertex and not smoothed.IsIndexed()
    assert len(smoothed.Get()) == len(shell_mesh.GetPointsAttr().Get())
    assert material.ComputeSurfaceSource()[0].GetInput('diffuseColor').HasConnectedSource()
    trim = UsdShade.Shader.Get(stage, '/World/GreenHeadFinishes/Shell/TrimMask')
    assert Path(trim.GetInput('file').Get().resolvedPath).is_file()
    collision_mesh = UsdGeom.Mesh.Get(stage, collision + '/neck_pitch_link')
    assert collision_mesh.GetPointsAttr().Get() == mesh.GetPointsAttr().Get()
    assert collision_mesh.GetFaceVertexIndicesAttr().Get() == mesh.GetFaceVertexIndicesAttr().Get()
    original_normals = UsdGeom.PrimvarsAPI(collision_mesh).GetPrimvar('normals')
    assert original_normals.IsIndexed()
    assert stage.GetRootLayer().ExportToString() == authored


def test_optical_repair_closes_both_wells_and_shares_the_native_rims():
    import numpy as np
    from green_city.green_head_finish import repair_optical_recesses, wave_uvs

    points, triangles = optical_recess_fixture()
    vertices, faces = repair_optical_recesses(points, triangles)
    centers = vertices[faces].mean(axis=1)
    for side in (-1, 1):
        radius = np.hypot(centers[:, 1] - side * .0317, centers[:, 2] - .159)
        repaired = faces[radius < .025]
        assert len(repaired) > 0
        corners = vertices[repaired]
        assert corners[..., 0] == pytest.approx(.125 - 5 * corners[..., 1]**2
                                               - 3 * (corners[..., 2] - .159)**2, abs=.0001)
        # The patch spans the full projected area, with outward-facing triangles.
        area = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])[:, 0] / 2
        assert np.all(area > 0) and area.sum() > np.pi * .024**2
    edges = faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    edges, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    boundaries = vertices[edges[counts == 1]]
    assert np.hypot(np.abs(boundaries[..., 1]) - .0317, boundaries[..., 2] - .159) == pytest.approx(.030)
    assert wave_uvs(vertices, faces).shape == (faces.size, 2)


def test_head_shell_normals_use_corner_angles_across_uneven_triangles():
    import numpy as np
    from green_city.green_head_finish import smooth_shell_normals

    points = np.asarray([(0., 0., 0.), (4., 0., 0.), (0., 2., 0.), (0., 0., .5)])
    triangles = np.asarray([(0, 1, 2), (0, 3, 1)])
    normals = smooth_shell_normals(points, triangles)
    assert normals[0] == pytest.approx((0., 2**-.5, 2**-.5))
    assert normals[2] == pytest.approx((0., 0., 1.))
    assert normals[3] == pytest.approx((0., 1., 0.))


def test_visor_mask_contains_one_continuous_wave():
    import numpy as np
    from PIL import Image
    from green_city.green_head_finish import LIGHT_MASK

    with Image.open(LIGHT_MASK) as image:
        pixels = np.asarray(image.convert('L'))
    assert not pixels[[0, -1], :].any() and not pixels[:, [0, -1]].any()
    np.testing.assert_array_equal(pixels, pixels[:, ::-1])
    stroke = pixels > 127
    columns = np.flatnonzero(stroke.any(axis=0))
    assert len(columns) > .8 * pixels.shape[1]
    assert np.all(np.diff(columns) == 1)
    rows = [np.flatnonzero(stroke[:, column]) for column in columns]
    assert all(np.all(np.diff(row) == 1) for row in rows)
    assert max(map(len, rows)) < .08 * pixels.shape[0]
    centers = np.asarray([row.mean() for row in rows])
    # Image rows increase downward. The crest is near the middle of the face.
    midpoint = len(centers) // 2
    assert centers[midpoint] <= centers.min() + 1
    assert centers[len(centers) // 3] > centers[midpoint] + .06 * pixels.shape[0]
    assert centers[-1] > centers[len(centers) // 2] + .20 * pixels.shape[0]
