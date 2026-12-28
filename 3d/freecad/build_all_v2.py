# -*- coding: utf-8 -*-
"""CatFeeder-T 全零件无头构建（freecadcmd build_all_v2.py，须在 ASCII 路径运行）。
产出（相对本脚本目录）：freecad/<part>.FCStd  step/<body>.step  stl/<body>.stl
STL 落床导出（zmin→0，供切片）；STEP 保留机器坐标（供装配）。
打印体积/包围盒自检表；INVALID SHAPE 即退出码 1。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # 3d/
sys.path.insert(0, HERE)

import FreeCAD as App
import Import
import Mesh
import Part

PARTS = ["part_base", "part_float_plate", "part_turntable", "part_liner_tray",
         "part_rotor", "part_rotor_plate", "part_chute_v2", "part_service_deck",
         "part_hopper_v2", "part_dome", "part_feeder_gate", "part_pcb_mount_v2"]

FC_DIR = HERE
STEP_DIR = os.path.join(ROOT, "step")
STL_DIR = os.path.join(ROOT, "stl")
for d in (FC_DIR, STEP_DIR, STL_DIR):
    os.makedirs(d, exist_ok=True)


def export_stl(shape, path):
    s = shape.copy()
    # BoundBox 在布尔后可能过期；用顶点落地，避免斜槽悬空
    zmin = min(v.Z for v in s.Vertexes) if s.Vertexes else s.BoundBox.ZMin
    s.translate(App.Vector(0, 0, -zmin))
    pts, facets = s.tessellate(0.15)
    m = Mesh.Mesh([(pts[a], pts[b], pts[c]) for a, b, c in facets])
    m.write(path)


report, bad, nbodies = [], 0, 0
for mod_name in PARTS:
    mod = __import__(mod_name)
    bodies = mod.build()
    doc = App.newDocument(mod_name)
    for name, shape in bodies:
        nbodies += 1
        if not shape.isValid():
            report.append("!! %s/%s INVALID SHAPE" % (mod_name, name))
            bad += 1
            continue
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        Import.export([obj], os.path.join(STEP_DIR, name + ".step"))
        export_stl(shape, os.path.join(STL_DIR, name + ".stl"))
        b = shape.BoundBox
        report.append("OK %-18s vol=%8.1fcm3 bbox=[%.0f,%.0f,%.0f]..[%.0f,%.0f,%.0f]"
                      % (name, shape.Volume / 1000.0, b.XMin, b.YMin, b.ZMin,
                         b.XMax, b.YMax, b.ZMax))
    doc.recompute()
    doc.saveAs(os.path.join(FC_DIR, mod_name.replace("part_", "") + ".FCStd"))
    App.closeDocument(doc.Name)

print("\n".join(report))
print("BUILD DONE: %d modules, %d bodies, %d invalid" % (len(PARTS), nbodies, bad))
sys.exit(1 if bad else 0)
