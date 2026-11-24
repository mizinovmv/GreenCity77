from pathlib import Path

import pytest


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


def test_head_finish_overrides_only_the_instanced_head_visuals():
    pytest.importorskip('pxr')
    from pxr import Sdf, Usd, UsdGeom, UsdPhysics, UsdShade
    from green_city.green_head_finish import WAVE_EMISSION, apply_green_head_finish

    stage = Usd.Stage.CreateInMemory()
    original = UsdShade.Material.Define(stage, '/Original')
    source = UsdGeom.Xform.Define(stage, '/Source').GetPrim()
    mesh = UsdGeom.Mesh.Define(stage, '/Source/neck_pitch_link')
    mesh.CreatePointsAttr([(0., 0., 0.), (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)])
    mesh.CreateFaceVertexCountsAttr([3, 3])
    mesh.CreateFaceVertexIndicesAttr([0, 1, 2, 0, 3, 1])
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
    visor = UsdGeom.Mesh.Get(stage, shell + '/Visor')
    assert visor.GetPrim().IsInstanceProxy()
    assert not visor.GetPrim().HasAPI(UsdPhysics.CollisionAPI)
    material, _ = UsdShade.MaterialBindingAPI(visor.GetPrim()).ComputeBoundMaterial()
    assert str(material.GetPath()) == '/World/GreenHeadFinishes/Visor'
    assert material.ComputeSurfaceSource()[0].GetInput('emissiveColor').HasConnectedSource()
    uv = UsdGeom.PrimvarsAPI(visor).GetPrimvar('st')
    assert len(uv.Get()) == len(visor.GetPointsAttr().Get())
    mask = UsdShade.Shader.Get(stage, '/World/GreenHeadFinishes/Visor/LightMask')
    assert Path(mask.GetInput('file').Get().resolvedPath).is_file()
    assert tuple(mask.GetInput('scale').Get()) == pytest.approx((*WAVE_EMISSION, 1.))
    assert WAVE_EMISSION[1] > 10 * max(WAVE_EMISSION[0], WAVE_EMISSION[2])
    assert mask.GetInput('scale').GetAttr().GetNumTimeSamples() == 0
    shell_mesh = UsdGeom.Mesh.Get(stage, shell + '/neck_pitch_link')
    smoothed = UsdGeom.PrimvarsAPI(shell_mesh).GetPrimvar('normals')
    assert smoothed.GetInterpolation() == UsdGeom.Tokens.vertex and not smoothed.IsIndexed()
    assert len(smoothed.Get()) == 4
    assert len(UsdGeom.PrimvarsAPI(shell_mesh).GetPrimvar('greenHeadColor').Get()) == 4
    assert UsdShade.Shader.Get(stage, '/World/GreenHeadFinishes/Shell/Surface').GetInput('diffuseColor').HasConnectedSource()
    assert tuple(smoothed.Get()[0]) == pytest.approx((0., 2**-.5, 2**-.5))
    assert shell_mesh.GetPointsAttr().Get() == mesh.GetPointsAttr().Get()
    assert shell_mesh.GetFaceVertexIndicesAttr().Get() == mesh.GetFaceVertexIndicesAttr().Get()
    original_normals = UsdGeom.PrimvarsAPI.Get(stage, collision + '/neck_pitch_link').GetPrimvar('normals')
    assert original_normals.IsIndexed()
    assert stage.GetRootLayer().ExportToString() == authored


def test_head_finish_distinguishes_the_dark_visor_and_shell():
    import numpy as np
    from green_city.green_head_finish import shell_finish

    color, roughness, metallic = shell_finish(np.asarray([
        (.11, 0., .16),  # Front, between the stereo cameras.
        (.11, 0., .226),  # Transition above the brow.
        (-.08, 0., .16),  # Back of the shell at eye height.
        (.09, 0., .25),  # Crown above the visor.
    ]))
    assert color[0, 1] < color[1, 1] < color[2, 1]
    assert color.max() < .1
    assert color[2] == pytest.approx(color[3])
    assert roughness[0] < roughness[2]
    assert metallic[0] > metallic[2]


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
    stroke = pixels > 127
    columns = np.flatnonzero(stroke.any(axis=0))
    assert len(columns) > .8 * pixels.shape[1]
    assert np.all(np.diff(columns) == 1)
    rows = [np.flatnonzero(stroke[:, column]) for column in columns]
    assert all(np.all(np.diff(row) == 1) for row in rows)
    assert max(map(len, rows)) < .04 * pixels.shape[0]
    centers = np.asarray([row.mean() for row in rows])
    assert centers[len(centers) // 4] - centers[3 * len(centers) // 4] > .15 * pixels.shape[0]
