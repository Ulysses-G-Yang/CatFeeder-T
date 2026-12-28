# -*- coding: utf-8 -*-
"""复核 256 mm 分件导出：网格闭合、床面尺寸、STEP 销/孔圆柱面。
freecadcmd check_split_256.py"""
import os
import sys
import math
import struct
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import FreeCAD as App
import Import
import Mesh
import Part

STL_DIR = os.path.join(ROOT, "stl", "split256")
STEP_DIR = os.path.join(ROOT, "step", "split256")
BED = 250.0


def load_tris(path):
    with open(path, "rb") as f:
        data = f.read()
    n = struct.unpack_from("<I", data, 80)[0]
    tris = []
    off = 84
    for _ in range(n):
        vals = struct.unpack_from("<12fH", data, off)
        tris.append(((vals[3], vals[4], vals[5]),
                     (vals[6], vals[7], vals[8]),
                     (vals[9], vals[10], vals[11])))
        off += 50
    return tris


def q(p, s=1000.0):
    return (int(round(p[0] * s)), int(round(p[1] * s)), int(round(p[2] * s)))


def mesh_report(path):
    tris = load_tris(path)
    xs, ys, zs = [], [], []
    edges = collections.Counter()
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a, b, c in tris:
        for p in (a, b, c):
            xs.append(p[0]); ys.append(p[1]); zs.append(p[2])
        qa, qb, qc = q(a), q(b), q(c)
        union(qa, qb); union(qb, qc); union(qc, qa)
        for e in ((qa, qb), (qb, qc), (qc, qa)):
            edges[tuple(sorted(e))] += 1
    return {
        "dx": max(xs) - min(xs),
        "dy": max(ys) - min(ys),
        "dz": max(zs) - min(zs),
        "zmin": min(zs),
        "shells": len({find(v) for v in parent}),
        "open": sum(1 for c in edges.values() if c == 1),
        "nonmanifold": sum(1 for c in edges.values() if c > 2),
        "tris": len(tris),
    }


def load_step(path):
    doc = App.newDocument("chk")
    Import.insert(path, doc.Name)
    shapes = [o.Shape for o in doc.Objects if hasattr(o, "Shape")]
    App.closeDocument(doc.Name)
    if not shapes:
        raise RuntimeError("no shape in " + path)
    s = shapes[0]
    for t in shapes[1:]:
        s = s.fuse(t)
    return s


def cyl_faces(shape):
    pins, pin_holes, m3 = [], [], []
    for f in shape.Faces:
        surf = f.Surface
        if surf.TypeId != "Part::GeomCylinder":
            continue
        r = surf.Radius
        c = surf.Center
        ax = surf.Axis
        rec = (round(r, 2), round(c.x, 2), round(c.y, 2), round(c.z, 2),
               round(ax.x, 2), round(ax.y, 2), round(ax.z, 2), round(f.Area, 1))
        # 收紧半径，避免把基座 M4 沉孔 r=2.25 算成销孔
        if abs(r - 2.0) < 0.03:
            pins.append((rec, f))
        elif abs(r - 2.2) < 0.03:
            pin_holes.append((rec, f))
        elif abs(r - 1.7) < 0.03:
            m3.append((rec, f))
    return pins, pin_holes, m3


def wall_ok(shape, cx, cy, cz, axis, hole_r, wall, n=12):
    ax = App.Vector(*axis)
    ax.normalize()
    tmp = App.Vector(0, 0, 1) if abs(ax.z) < 0.9 else App.Vector(1, 0, 0)
    u = ax.cross(tmp); u.normalize()
    v = ax.cross(u); v.normalize()
    if shape.isInside(App.Vector(cx, cy, cz), 0.08, True):
        return False
    rad = hole_r + wall
    for i in range(n):
        a = 2.0 * math.pi * i / n
        p = App.Vector(cx, cy, cz) + u * (rad * math.cos(a)) + v * (rad * math.sin(a))
        if not shape.isInside(p, 0.08, True):
            return False
    return True


def stl_section_circles(path, origin, normal, radius, tol=0.35):
    """在 STL 上用平面切开，统计接近给定半径的闭合折线。"""
    mesh = Mesh.Mesh(path)
    # FreeCAD Mesh.crossSections 需要点列
    wires = mesh.crossSections([[
        App.Vector(origin),
        App.Vector(origin) + App.Vector(normal),
    ]], 0.01) if hasattr(mesh, "crossSections") else None
    return wires


def main():
    bad = 0
    print("MESH CHECK", flush=True)
    names = sorted(f[:-4] for f in os.listdir(STL_DIR) if f.endswith(".stl"))
    for name in names:
        r = mesh_report(os.path.join(STL_DIR, name + ".stl"))
        ok = (r["shells"] == 1 and r["open"] == 0 and r["nonmanifold"] == 0
              and abs(r["zmin"]) <= 0.02 and r["dx"] <= BED and r["dy"] <= BED)
        if not ok:
            bad += 1
        print("%s %-22s bed %.2f x %.2f x %.2f zmin=%.3f shells=%d open=%d nonman=%d"
              % ("OK" if ok else "BAD", name, r["dx"], r["dy"], r["dz"], r["zmin"],
                 r["shells"], r["open"], r["nonmanifold"]), flush=True)

    print("STEP PIN/HOLE CHECK", flush=True)
    total_pins = total_ph = total_m3 = 0
    for name in names:
        shape = load_step(os.path.join(STEP_DIR, name + ".step"))
        pins, pin_holes, m3 = cyl_faces(shape)
        total_pins += len(pins)
        total_ph += len(pin_holes)
        total_m3 += len(m3)
        # 每个销孔/M3 孔抽查孔壁
        hole_fail = 0
        hole_notes = []
        for rec, face in pin_holes + m3:
            r, cx, cy, cz, ax, ay, az, area = rec
            com = face.CenterOfMass
            if not wall_ok(shape, com.x, com.y, com.z, (ax, ay, az), r, 1.3 if r > 2.0 else 1.5):
                hole_fail += 1
                hole_notes.append("r%.2f@(%.1f,%.1f,%.1f)" % (r, com.x, com.y, com.z))
        pin_fail = 0
        for rec, face in pins:
            com = face.CenterOfMass
            if not shape.isInside(com, 0.08, True):
                pin_fail += 1
        status = "OK" if hole_fail == 0 and pin_fail == 0 and (pins or pin_holes or m3) else "BAD"
        # 盖板和部分零件应同时有销或孔；每个分件至少要有接合特征
        if not (pins or pin_holes):
            status = "BAD"
        if status != "OK":
            bad += 1
        extra = ("  " + ",".join(hole_notes)) if hole_notes else ""
        print("%s %-22s pins=%d pin_holes=%d m3=%d hole_fail=%d pin_fail=%d%s"
              % (status, name, len(pins), len(pin_holes), len(m3), hole_fail, pin_fail, extra), flush=True)

    # 一体件必须仍在
    for stem in ("base", "dome_lower", "dome_upper", "service_deck"):
        for folder, ext in (("stl", ".stl"), ("step", ".step")):
            path = os.path.join(ROOT, folder, stem + ext)
            if not os.path.isfile(path):
                print("MISSING one-piece", path)
                bad += 1
    print("TOTAL pins=%d pin_holes=%d m3=%d" % (total_pins, total_ph, total_m3), flush=True)
    print("CHECK BAD=%d" % bad, flush=True)
    sys.exit(1 if bad else 0)


try:
    print("CHECK START", STL_DIR, flush=True)
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)
