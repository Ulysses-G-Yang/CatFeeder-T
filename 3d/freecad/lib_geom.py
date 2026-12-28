# -*- coding: utf-8 -*-
"""CatFeeder-2S 参数化几何库（FreeCAD Part 原语，mm）"""
import math
import FreeCAD as App
import Part

V = App.Vector

def box(dx, dy, dz, x=0.0, y=0.0, z=0.0):
    return Part.makeBox(dx, dy, dz, V(x, y, z))

def cyl(r, h, x=0.0, y=0.0, z=0.0, axis=(0, 0, 1)):
    if axis != (0, 0, 1):
        ax = V(0, 0, 1).cross(V(*axis))
        ang = math.degrees(math.acos(max(-1.0, min(1.0, V(0, 0, 1).dot(V(*axis))))))
        s = Part.makeCylinder(r, h, V(0, 0, 0), V(*axis))
        return s.translate(V(x, y, z))
    return Part.makeCylinder(r, h, V(x, y, z), V(0, 0, 1))

def rect_wire(cx, cy, dx, dy, z=0.0):
    """闭合矩形线框，中心 (cx,cy)。"""
    hx, hy = dx / 2.0, dy / 2.0
    pts = [V(cx - hx, cy - hy, z), V(cx + hx, cy - hy, z),
           V(cx + hx, cy + hy, z), V(cx - hx, cy + hy, z),
           V(cx - hx, cy - hy, z)]
    return Part.Wire(Part.makePolygon(pts))

def loft_solid(w1, w2):
    """两平行线框间放样实体。"""
    return Part.makeLoft([w1, w2], True)

def sector_face(r_in, r_out, a0, a1, z=0.0, step_deg=4.0):
    """扇形（圆弧以弦逼近，偏差<0.1mm）闭合线框。角度单位：度。"""
    pts = []
    n = max(2, int(math.ceil((a1 - a0) / step_deg)))
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append(V(r_in * math.cos(a), r_in * math.sin(a), z))
    for i in range(n, -1, -1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append(V(r_out * math.cos(a), r_out * math.sin(a), z))
    pts.append(pts[0])
    return Part.Wire(Part.makePolygon(pts))

def polar(r, ang_deg):
    a = math.radians(ang_deg)
    return (r * math.cos(a), r * math.sin(a))

def cut_many(base, tools):
    for t in tools:
        base = base.cut(t)
    return base

def as_solid(shape):
    """布尔结果有时是 Compound，外壳 BoundBox 会漂；取出真正的实体。"""
    sols = list(shape.Solids) if hasattr(shape, "Solids") else []
    if len(sols) == 1:
        return sols[0]
    if len(sols) > 1:
        s = sols[0]
        for t in sols[1:]:
            s = s.fuse(t)
        return s.Solids[0] if s.Solids else s
    return shape

def fuse_many(shapes):
    s = shapes[0]
    for t in shapes[1:]:
        s = s.fuse(t)
    return as_solid(s.removeSplitter())

# ---- v2 增补（转盘架构） ----

def circle_wire(r, z=0.0, cx=0.0, cy=0.0, seg=48):
    """闭合圆线框（正多边形逼近）。"""
    import math as _m
    pts = [V(cx + r * _m.cos(2 * _m.pi * i / seg), cy + r * _m.sin(2 * _m.pi * i / seg), z)
           for i in range(seg + 1)]
    return Part.Wire(Part.makePolygon(pts))

def sector_solid(r_in, r_out, a0, a1, z0, h):
    """扇环形挤出实体（角度度）。"""
    w = sector_face(r_in, r_out, a0, a1, z=z0)
    return Part.Face(w).extrude(V(0, 0, h))

def annulus_shell(r_out, r_in, z0, h):
    """圆环柱实体。"""
    return cyl(r_out, h, 0, 0, z0).cut(cyl(r_in, h + 2, 0, 0, z0 - 1))

def cone_shell(r1, r2, h, wall=2.4):
    """锥管（两端内径 r1/r2，壁厚 wall），局部 z0=小端。"""
    outer = Part.makeCone(r1, r2, h, V(0, 0, 0), V(0, 0, 1))
    inner = Part.makeCone(r1 - wall, r2 - wall, h, V(0, 0, wall), V(0, 0, 1))
    return outer.cut(inner)

def at_az(rad, az_deg):
    """极坐标 → (x, y)。"""
    return polar(rad, az_deg)

def place_radial(shape, rad, az_deg, z):
    """把局部原点/局部 +X 指向方位 az 的实体平移到 (rad@az, z)。"""
    x, y = polar(rad, az_deg)
    shape.translate(V(x, y, z))
    return shape

