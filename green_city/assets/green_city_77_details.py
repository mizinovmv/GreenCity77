"""Batched render meshes for the district's small, repeated details."""
from collections import defaultdict
from math import cos, pi, sin, tau

from pxr import Gf, UsdGeom


class Details:
    """Collect nearby geometry by material before creating USD prims."""

    def __init__(self):
        self.parts = defaultdict(lambda: ([], []))

    def mesh(self, points, faces, material):
        positions, indices = self.parts[material]
        offset = len(positions)
        positions.extend(points)
        indices.extend(tuple(offset + i for i in face) for face in faces)

    def box(self, center, size, material):
        x, y, z = center
        w, d, h = (value / 2 for value in size)
        points = [(x+u*w, y+v*d, z+k*h)
                  for k in (-1, 1) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7)]
        faces.extend((i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4))
        self.mesh(points, faces, material)

    def tube(self, start, end, radius, material, *, sides=8, end_radius=None):
        a, b = Gf.Vec3d(*start), Gf.Vec3d(*end)
        axis = (b-a).GetNormalized()
        reference = Gf.Vec3d.ZAxis() if abs(axis[2]) < .9 else Gf.Vec3d.XAxis()
        u = Gf.Cross(axis, reference).GetNormalized()
        v = Gf.Cross(axis, u)
        points = [tuple(p + r*(u*cos(tau*i/sides) + v*sin(tau*i/sides)))
                  for p, r in ((a, radius), (b, radius if end_radius is None else end_radius))
                  for i in range(sides)]
        faces = [(i, (i+1)%sides, (i+1)%sides+sides, i+sides) for i in range(sides)]
        faces.extend((tuple(reversed(range(sides))), tuple(range(sides, 2*sides))))
        self.mesh(points, faces, material)

    def oval(self, center, radii, material, *, yaw=0.):
        """Low-poly ellipsoid for produce, fishing floats and deck fittings."""
        x, y, z = center
        w, d, h = radii
        c, s = cos(yaw), sin(yaw)
        sides = 8
        points = [(x, y, z-h)]
        for latitude in (-pi/4, 0., pi/4):
            for i in range(sides):
                angle = tau*i/sides
                u = w*cos(latitude)*cos(angle)
                v = d*cos(latitude)*sin(angle)
                points.append((x+c*u-s*v, y+s*u+c*v, z+h*sin(latitude)))
        points.append((x, y, z+h))
        faces = [(0, 1+(i+1)%sides, 1+i) for i in range(sides)]
        for start in (1, 1+sides):
            faces.extend((start+i, start+(i+1)%sides, start+(i+1)%sides+sides, start+i+sides)
                         for i in range(sides))
        faces.extend((len(points)-1, 1+2*sides+i, 1+2*sides+(i+1)%sides) for i in range(sides))
        self.mesh(points, faces, material)

    def write(self, asset, path, *, double_sided=()):
        for material, (points, faces) in self.parts.items():
            mesh = asset.mesh(f'{path}/{material}', points, faces, material)
            if material in double_sided:
                UsdGeom.Mesh(mesh).CreateDoubleSidedAttr(True)
