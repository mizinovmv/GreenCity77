"""OpenUSD primitives shared by the city asset generators."""
from pathlib import Path

from pxr import Ar, Gf, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade


# Linear colors, roughness, metalness. Material values are assumed.
PALETTE = {
    'asphalt': ((.058, .071, .086), .28, 0.),
    'concrete': ((.31, .30, .26), .65, 0.),
    'tile': ((.37, .39, .36), .38, 0.),
    'terrazzo': ((.52, .47, .39), .53, 0.),
    'shadow': ((.084, .09, .089), .71, 0.),
    'coral': ((.54, .18, .11), .72, 0.),
    'teal': ((.025, .25, .24), .35, .38),
    'graphite': ((.053, .066, .068), .4, .54),
    'steel': ((.33, .36, .38), .26, .79),
    'glass': ((.045, .13, .17), .16, .15),
    'shop_glazing': ((.69,.81,.85), .065, 0.),
    'amber_glass': ((.38, .205, .068), .22, .12),
    'amber_light': ((.92, .46, .11), .27, 0.),
    'cyan_light': ((.06, .62, .63), .30, 0.),
    'wood': ((.24, .115, .060), .55, 0.),
    'leaf': ((.075, .27, .085), .49, 0.),
    'young_leaf': ((.24, .39, .12), .46, 0.),
    'soil': ((.081, .049, .026), .94, 0.),
    'rubber': ((.025, .028, .028), .81, 0.),
    'kraft': ((.46, .26, .12), .81, 0.),
    'tape': ((.28, .16, .085), .47, 0.),
    'paint': ((.65, .55, .35), .68, 0.),
    'water': ((.024, .105, .14), .16, .24),
}


class Asset:
    def __init__(self, path, dimensions, material, mass_kg):
        self.path = Path(path)
        self.stage = Usd.Stage.CreateInMemory(self.path.name, Ar.ResolverContext(
            Ar.DefaultResolverContext([str(self.path.parent.resolve())])))
        UsdGeom.SetStageUpAxis(self.stage, UsdGeom.Tokens.z)
        UsdGeom.SetStageMetersPerUnit(self.stage, 1.)
        root = self.xform('/Asset')
        self.stage.SetDefaultPrim(root)
        root.SetCustomData({
            'dimensions_m': Gf.Vec3d(*dimensions), 'material': material,
            'mass_kg': float(mass_kg), 'parameter_status': 'assumed',
            'author': 'isaac-lab-arena project',
        })
        self.materials = {}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.stage.GetRootLayer().Export(str(self.path)):
            raise OSError(f'Could not export {self.path}')
        return self.path

    def xform(self, path, center=(0., 0., 0.)):
        xform = UsdGeom.Xform.Define(self.stage, path)
        if any(center):
            xform.AddTranslateOp().Set(Gf.Vec3d(*center))
        return xform.GetPrim()

    def rigid(self, path, center, mass):
        prim = self.xform(path, center)
        UsdPhysics.RigidBodyAPI.Apply(prim)
        UsdPhysics.MassAPI.Apply(prim).CreateMassAttr(float(mass))
        return prim

    def _material(self, key):
        if key not in self.materials:
            color, roughness, metalness = PALETTE[key]
            path = f'/Asset/Materials/{key}'
            material = UsdShade.Material.Define(self.stage, path)
            shader = UsdShade.Shader.Define(self.stage, f'{path}/Surface')
            shader.CreateIdAttr('UsdPreviewSurface')
            shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
            shader.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(roughness)
            shader.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(metalness)
            if key=='shop_glazing':
                shader.CreateInput('opacity', Sdf.ValueTypeNames.Float).Set(.12)
                shader.CreateInput('ior', Sdf.ValueTypeNames.Float).Set(1.52)
                shader.CreateInput('clearcoat', Sdf.ValueTypeNames.Float).Set(.9)
            if key.endswith('_light'):
                shader.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color) * 1.8)
            output = shader.CreateOutput('surface', Sdf.ValueTypeNames.Token)
            material.CreateSurfaceOutput().ConnectToSource(output)
            self.materials[key] = material
        return self.materials[key]

    def _finish(self, shape, material, friction):
        prim = shape.GetPrim()
        if material is None:
            shape.CreatePurposeAttr(UsdGeom.Tokens.guide)
            UsdPhysics.CollisionAPI.Apply(prim)
            if friction is not None:
                key = str(friction).replace('.', '_')
                surface = UsdShade.Material.Define(self.stage, f'/Asset/Materials/Friction_{key}')
                api = UsdPhysics.MaterialAPI.Apply(surface.GetPrim())
                api.CreateStaticFrictionAttr(friction)
                api.CreateDynamicFrictionAttr(friction)
                UsdShade.MaterialBindingAPI.Apply(prim).Bind(surface, materialPurpose='physics')
        else:
            UsdShade.MaterialBindingAPI.Apply(prim).Bind(self._material(material))
        return prim

    def box(self, path, center, size, material=None, friction=None):
        shape = UsdGeom.Cube.Define(self.stage, path)
        shape.CreateSizeAttr(1.)
        shape.AddTranslateOp().Set(Gf.Vec3d(*center))
        shape.AddScaleOp().Set(Gf.Vec3f(*size))
        return self._finish(shape, material, friction)

    def cylinder(self, path, center, radius, height, material=None, *, axis='Z', friction=None):
        shape = UsdGeom.Cylinder.Define(self.stage, path)
        shape.CreateAxisAttr(axis)
        shape.CreateHeightAttr(height)
        shape.CreateRadiusAttr(radius)
        extents = [radius] * 3
        extents['XYZ'.index(axis)] = height / 2
        shape.CreateExtentAttr([Gf.Vec3f(*[-v for v in extents]), Gf.Vec3f(*extents)])
        shape.AddTranslateOp().Set(Gf.Vec3d(*center))
        return self._finish(shape, material, friction)

    def mesh(self, path, points, faces, material):
        shape = UsdGeom.Mesh.Define(self.stage, path)
        shape.CreatePointsAttr(points)
        shape.CreateFaceVertexCountsAttr([len(face) for face in faces])
        shape.CreateFaceVertexIndicesAttr([index for face in faces for index in face])
        shape.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        shape.CreateExtentAttr(UsdGeom.PointBased.ComputeExtent(shape.GetPointsAttr().Get()))
        return self._finish(shape, material, None)

    def beam(self, path, start, end, radius, material):
        start, end = Gf.Vec3d(*start), Gf.Vec3d(*end)
        delta = end - start
        self.xform(path, tuple((start + end) / 2))
        transform = UsdGeom.Xformable(self.stage.GetPrimAtPath(path))
        transform.AddOrientOp(UsdGeom.XformOp.PrecisionDouble).Set(
            Gf.Rotation(Gf.Vec3d.ZAxis(), delta.GetNormalized()).GetQuat())
        return self.cylinder(f'{path}/Tube', (0., 0., 0.), radius, delta.GetLength(), material)
