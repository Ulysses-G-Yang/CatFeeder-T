# -*- coding: utf-8 -*-
"""导出 256 mm 分件。不改写一体件 STL/STEP/FCStd。
freecadcmd build_split_256.py   （须在 ASCII 路径运行）"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import FreeCAD as App
import Import
import Mesh
import part_split_256 as S

STL_DIR = os.path.join(ROOT, "stl", "split256")
STEP_DIR = os.path.join(ROOT, "step", "split256")
FC_DIR = os.path.join(HERE, "split256")
for d in (STL_DIR, STEP_DIR, FC_DIR):
    os.makedirs(d, exist_ok=True)


def export_stl(shape, path):
    s = shape.copy()
    zmin = min(v.Z for v in s.Vertexes) if s.Vertexes else s.BoundBox.ZMin
    s.translate(App.Vector(0, 0, -zmin))
    pts, facets = s.tessellate(0.15)
    m = Mesh.Mesh([(pts[a], pts[b], pts[c]) for a, b, c in facets])
    m.write(path)


def vertex_size(shape):
    xs = [v.X for v in shape.Vertexes]
    ys = [v.Y for v in shape.Vertexes]
    zs = [v.Z for v in shape.Vertexes]
    return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs),
            min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))


def main():
    bodies = S.build()
    doc = App.newDocument("split256")
    bad = 0
    print("SPLIT256 BUILD")
    for name, shape in bodies:
        if not shape.isValid() or len(shape.Solids) != 1:
            print("!! %s INVALID solids=%d valid=%s" % (name, len(shape.Solids), shape.isValid()))
            bad += 1
            continue
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        Import.export([obj], os.path.join(STEP_DIR, name + ".step"))
        export_stl(shape, os.path.join(STL_DIR, name + ".stl"))
        dx, dy, dz, xmin, ymin, zmin, xmax, ymax, zmax = vertex_size(shape)
        flag = "BED-OK" if dx <= S.BED_LIMIT and dy <= S.BED_LIMIT else "BED-OVER"
        if flag != "BED-OK":
            bad += 1
        print("%s %-22s vol=%7.1fcm3  bed=%.2f x %.2f  h=%.2f  %s"
              % (flag, name, shape.Volume / 1000.0, dx, dy, dz, flag))
    doc.recompute()
    doc.saveAs(os.path.join(FC_DIR, "split256.FCStd"))
    App.closeDocument(doc.Name)
    print("SPLIT256 DONE bodies=%d bad=%d" % (len(bodies), bad))
    sys.exit(1 if bad else 0)


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)
