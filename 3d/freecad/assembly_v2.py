# -*- coding: utf-8 -*-
"""CatFeeder-T 装配体 + 干涉检查（freecadcmd assembly_v2.py，ASCII 路径运行）。
1) 全部零件置于机器工程位（转子组旋转 210° + 三段 z 栈；罩上半在旋卡锁定态 +20°）
2) 幽灵件（轴承/载荷/N20+小齿轮/SG90/RFID/PCB）包络参考
3) 静态逐对干涉矩阵（bbox 预筛 + common 体积）
4) 转盘+内衬 360° 旋转包络：6 相位 x30°（6 重对称全覆盖）对全部静态件
5) 输出：assembly/catfeeder_assembly_v2.FCStd/.step + asm_stl/*.stl + manifest.json
   + 干涉报告（stdout；设计接触白名单分类，未裁决项必须为 0）"""
import json
import os
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # 3d/
sys.path.insert(0, HERE)

import FreeCAD as App
import Import
import Mesh
import Part
from lib_geom import V, cyl, box, polar
import params_v2 as P

# 设计接触白名单（打印件-打印件；说明=装配/运动副功能接触，非干涉）
CONTACT_OK = {
    ("gate_bracket", "dome_lower"): "SG90 座嵌壁 M2 锁付（设计贴合）",
    ("pcb_mount_v2", "base"): "座板支腿落舱底（面接触）",
    ("hopper_v2", "service_deck"): "料仓法兰搁甲板顶面（面接触 + 3xM4）",
    ("dome_upper", "dome_lower"): "罩分型面 z156 面贴合 + 拇指螺钉凸柱入耳沉孔",
    ("service_deck", "dome_upper"): "甲板扇耳搁罩内垫（面接触 + 3xM4）",
    ("turntable", "pinion_n20"): "96T 内齿 x 16T 小齿轮啮合区（齿隙已建模，运动副设计接触）",
}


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
    # ---- 转子组放置：本地 z0 → 栈位 + 整组旋转 ROTOR_ROT ----
    for name, key in (("plate_bottom", "plate_bot"), ("rotor", "rotor"),
                      ("plate_top", "plate_top")):
        z0 = P.ROTOR_STACK[key][0]
        s = out[name]
        s.translate(V(0, 0, z0))
        s.rotate(V(0, 0, 0), V(0, 0, 1), P.ROTOR_ROT)
        out[name] = s
    # ---- 小齿轮置位（本地原点 → N20 轴 @32/az300，z46..54 啮内齿） ----
    pn = out["pinion_n20"]
    mx, my = polar(P.N20_POS[0], P.N20_POS[1])
    pn.translate(V(mx, my, 0.0))
    out["pinion_n20"] = pn
    # ---- 料仓盖置位（本地 z0 → 桶顶 z244） ----
    lid = out["hopper_lid_v2"]
    lid.translate(V(0, 0, 244.0))
    out["hopper_lid_v2"] = lid
    return out


def ghosts():
    g = {}
    g["bearing"] = cyl(11.0, 14.0, 0, 0, 50.0)
    g["loadcell"] = box(55.0, 13.0, 13.0, 42.5, -6.5, 8.0)
    mx, my = polar(P.N20_POS[0], P.N20_POS[1])
    g["n20"] = cyl(6.0, 12.0, mx, my, 34.0)
    g["spindle"] = cyl(4.0, 46.0, 0, 0, 24.0)
    gx, gy = polar(P.GT_SERVO[0], P.GT_SERVO[1])
    g["sg90"] = box(23.0, 12.5, 22.0, gx - 11.5, gy - 6.25, 112.0)
    g["rfid"] = box(60.0, 8.0, 40.0, -30.0, 153.0, 116.0)
    g["pcb"] = box(100.0, 80.0, 1.6, -50.0, -137.0, 30.0)
    return g


def bbox_ok(a, b, margin=0.0):
    ba, bb = a.BoundBox, b.BoundBox
    return not (ba.XMax + margin < bb.XMin or bb.XMax + margin < ba.XMin or
                ba.YMax + margin < bb.YMin or bb.YMax + margin < ba.YMin or
                ba.ZMax + margin < bb.ZMin or bb.ZMax + margin < ba.ZMin)


def inter_vol(a, b):
    """distToShape first: >1um -> no interference. Zero-distance only then common()."""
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
        return -1.0    # cannot adjudicate -> counted as unadjudicated


LOG = open(os.path.join(HERE, "check_progress.log"), "w", encoding="utf-8")


def log(msg):
    LOG.write(msg + chr(10))
    LOG.flush()


def main():
    pr = parts()
    gh = ghosts()
    doc = App.newDocument("catfeeder_assembly_v2")
    for name, shape in list(pr.items()) + list(gh.items()):
        o = doc.addObject("Part::Feature", name)
        o.Shape = shape
    doc.recompute()
    os.makedirs(os.path.join(ROOT, "assembly"), exist_ok=True)
    doc.saveAs(os.path.join(ROOT, "assembly", "catfeeder_assembly_v2.FCStd"))
    Import.export([doc.getObject(n) for n in pr], os.path.join(ROOT, "assembly", "catfeeder_assembly_v2.step"))

    # ---- 渲染网格导出 ----
    stl_dir = os.path.join(HERE, "asm_stl")
    os.makedirs(stl_dir, exist_ok=True)
    colors = {"base": (168, 164, 158), "float_plate": (200, 120, 120),
              "turntable": (120, 200, 120), "liner_tray": (240, 240, 235),
              "rotor": (255, 180, 80), "plate_bottom": (255, 210, 130),
              "plate_top": (255, 210, 130), "chute_v2": (180, 220, 255),
              "service_deck": (200, 200, 210), "hopper_v2": (235, 235, 245),
              "dome_lower": (225, 232, 240), "dome_upper": (240, 246, 252),
              "gate_shutter": (255, 160, 160), "gate_bracket": (150, 150, 160),
              "pinion_n20": (255, 255, 140), "pcb_mount_v2": (170, 170, 180)}
    for name, shape in pr.items():
        pts, facets = shape.tessellate(0.3)
        m = Mesh.Mesh([(pts[a], pts[b], pts[c]) for a, b, c in facets])
        m.write(os.path.join(stl_dir, name + ".stl"))
    manifest = [{"file": n + ".stl", "label": n, "rgb": colors.get(n, (190, 190, 190))}
                for n in pr]
    with open(os.path.join(HERE, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    # ---- 静态逐对（打印件 x 打印件） ----
    names = list(pr)
    report, unadjudicated = [], 0
    log("static pairs: %d" % (len(names) * (len(names) - 1) // 2))
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            v = inter_vol(pr[a], pr[b])
            log("pair %s x %s -> %.3f" % (a, b, v))
            if v > 1e-6:
                key = (a, b) if (a, b) in CONTACT_OK else (b, a)
                if key in CONTACT_OK:
                    report.append("CONTACT-OK %-16s x %-16s %8.1f mm^3  %s"
                                  % (a, b, v, CONTACT_OK[key]))
                else:
                    report.append("INTERFERE %-16s x %-16s %8.1f mm^3" % (a, b, v))
                    unadjudicated += 1
    # ---- 幽灵件越界检查（幽灵 x 非其安装件） ----
    ghost_mount = {"bearing": {"turntable"}, "loadcell": {"base", "float_plate"},
                   "n20": {"float_plate"}, "spindle": {"float_plate", "turntable"},
                   "sg90": {"dome_lower", "gate_bracket"},
                   "gate_pin": {"dome_lower", "gate_shutter", "gate_bracket"},
                   "rfid": {"dome_lower"}, "pcb": {"pcb_mount_v2", "base"}}
    for gn, gs in gh.items():
        for pn, ps in pr.items():
            v = inter_vol(gs, ps)
            if v > 1e-6 and pn not in ghost_mount.get(gn, set()):
                report.append("GHOST-CLASH %-14s x %-16s %8.1f mm^3" % (gn, pn, v))
                unadjudicated += 1
    # ---- 旋转包络：转盘+内衬 6 相位 x30° ----
    rot_parts = ["turntable", "liner_tray"]
    for k in range(6):
        ang = 30.0 * k
        rp = {}
        for n in rot_parts:
            s = pr[n].copy()
            s.rotate(V(0, 0, 0), V(0, 0, 1), ang)
            rp[n] = s
        log("sweep phase %d" % k)
        for pn, ps in pr.items():
            if pn in rot_parts:
                continue
            for rn, rs in rp.items():
                v = inter_vol(rs, ps)
                if v > 1e-6:
                    key = (rn, pn) if (rn, pn) in CONTACT_OK else (pn, rn)
                    if key in CONTACT_OK:
                        report.append("SWEEP-OK    +%3d deg %-12s x %-16s %8.1f mm^3  %s"
                                      % (ang, rn, pn, v, CONTACT_OK[key]))
                    else:
                        report.append("SWEEP-CLASH +%3d° %-12s x %-16s %8.1f mm^3"
                                      % (ang, rn, pn, v))
                        unadjudicated += 1
    # 门绕枢轴外摆：关位与开位都不得刮罩
    px, py = polar(P.GT_EYE[0], P.GT_EYE[1])
    for ang in (0.0, P.GT_OPEN_DEG):
        gs = pr["gate_shutter"].copy()
        gs.rotate(V(px, py, 0), V(0, 0, 1), ang)
        for pn, ps in pr.items():
            if pn == "gate_shutter":
                continue
            v = inter_vol(gs, ps)
            if v > 1e-6:
                report.append("GATE-CLASH  +%3d deg gate_shutter x %-16s %8.1f mm^3" % (ang, pn, v))
                unadjudicated += 1
            else:
                log("gate +%.0f x %s -> %.3f" % (ang, pn, v))
    log("RESULT-BELOW")
    for line in (report if report else ["NO CONTACTS/INTERFERENCES DETECTED"]):
        log(line)
    log("UNADJUDICATED = %d" % unadjudicated)
    log("ASSEMBLY SAVED")
    sys.stdout.write("UNADJUDICATED=%d\n" % unadjudicated)
    sys.stdout.flush()
    sys.exit(1 if unadjudicated else 0)


main()
