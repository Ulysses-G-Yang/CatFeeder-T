# -*- coding: utf-8 -*-
"""分件装配干涉检查。一体件装配仍用 assembly_v2.py。
把 base / dome_lower / dome_upper / service_deck 换成 256 mm 分件后，
检查分件与邻件、分件彼此、转盘扫掠和门开合。销孔配合不应产生实体交叠。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import FreeCAD as App
import Import
from lib_geom import V, cyl, box, polar
import params_v2 as P

STEP_DIR = os.path.join(ROOT, "step", "split256")
SPLIT_PARENTS = ("base", "dome_lower", "dome_upper", "service_deck")


def load_step(path):
    doc = App.newDocument("ld")
    Import.insert(path, doc.Name)
    shapes = [o.Shape for o in doc.Objects if hasattr(o, "Shape") and o.Shape.Solids]
    App.closeDocument(doc.Name)
    if len(shapes) != 1:
        raise RuntimeError("%s shapes=%d" % (path, len(shapes)))
    return shapes[0]


def parts():
    out = {}
    import part_base, part_float_plate, part_turntable, part_liner_tray
    import part_rotor, part_rotor_plate, part_chute_v2, part_service_deck
    import part_hopper_v2, part_dome, part_feeder_gate, part_pcb_mount_v2
    for m in (part_base, part_float_plate, part_turntable, part_liner_tray,
              part_rotor_plate, part_chute_v2, part_service_deck,
              part_hopper_v2, part_dome, part_feeder_gate, part_pcb_mount_v2,
              part_rotor):
        for name, shape in m.build():
            out[name] = shape
    for name, key in (("plate_bottom", "plate_bot"), ("rotor", "rotor"),
                      ("plate_top", "plate_top")):
        z0 = P.ROTOR_STACK[key][0]
        s = out[name]
        s.translate(V(0, 0, z0))
        s.rotate(V(0, 0, 0), V(0, 0, 1), P.ROTOR_ROT)
        out[name] = s
    pn = out["pinion_n20"]
    mx, my = polar(P.N20_POS[0], P.N20_POS[1])
    pn.translate(V(mx, my, 0.0))
    out["pinion_n20"] = pn
    lid = out["hopper_lid_v2"]
    lid.translate(V(0, 0, 244.0))
    out["hopper_lid_v2"] = lid
    return out


def bbox_ok(a, b, margin=0.0):
    ba, bb = a.BoundBox, b.BoundBox
    return not (ba.XMax + margin < bb.XMin or bb.XMax + margin < ba.XMin or
                ba.YMax + margin < bb.YMin or bb.YMax + margin < ba.YMin or
                ba.ZMax + margin < bb.ZMin or bb.ZMax + margin < ba.ZMin)


def inter_vol(a, b):
    if not bbox_ok(a, b):
        return 0.0
    try:
        d = a.distToShape(b)[0]
        if d > 0.001:
            return 0.0
    except Exception:
        pass
    try:
        c = a.common(b)
        return c.Volume if c and not c.isNull() else 0.0
    except Exception:
        return -1.0


def main():
    pr = parts()
    splits = {}
    for fn in sorted(os.listdir(STEP_DIR)):
        if fn.endswith(".step"):
            splits[fn[:-5]] = load_step(os.path.join(STEP_DIR, fn))
    neighbors = {k: v for k, v in pr.items() if k not in SPLIT_PARENTS}
    unadjudicated = 0

    print("SPLIT vs NEIGHBOR", flush=True)
    for sn, ss in splits.items():
        for nn, ns in neighbors.items():
            v = inter_vol(ss, ns)
            if v > 1e-3 or v < 0:
                print("INTERFERE %s x %s %.3f" % (sn, nn, v), flush=True)
                unadjudicated += 1

    print("SPLIT vs SPLIT", flush=True)
    names = list(splits)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            v = inter_vol(splits[a], splits[b])
            if v > 1e-3 or v < 0:
                print("INTERFERE %s x %s %.3f" % (a, b, v), flush=True)
                unadjudicated += 1

    print("SWEEP", flush=True)
    for k in range(6):
        ang = 30.0 * k
        for rn in ("turntable", "liner_tray"):
            rs = pr[rn].copy()
            rs.rotate(V(0, 0, 0), V(0, 0, 1), ang)
            for sn, ss in splits.items():
                v = inter_vol(rs, ss)
                if v > 1e-3 or v < 0:
                    print("SWEEP %s +%.0f x %s %.3f" % (rn, ang, sn, v), flush=True)
                    unadjudicated += 1

    px, py = polar(P.GT_EYE[0], P.GT_EYE[1])
    for ang in (0.0, P.GT_OPEN_DEG):
        gs = pr["gate_shutter"].copy()
        gs.rotate(V(px, py, 0), V(0, 0, 1), ang)
        for sn, ss in splits.items():
            v = inter_vol(gs, ss)
            if v > 1e-3 or v < 0:
                print("GATE +%.0f x %s %.3f" % (ang, sn, v), flush=True)
                unadjudicated += 1

    print("UNADJUDICATED=%d" % unadjudicated, flush=True)
    sys.exit(1 if unadjudicated else 0)


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)
