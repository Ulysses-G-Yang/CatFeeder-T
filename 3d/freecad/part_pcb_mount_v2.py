# -*- coding: utf-8 -*-
"""pcb_mount_v2：基座 PCB 舱内座板 126×104×4（z20..24，舱内四周 2mm 间隙）+ 四角支腿（Ø10，z4..20）
+ 台阶柱 ×4 @±44/±34（孔阵跨 88×68 = KiCad MH (6,6)/(94,6)/(6,74)/(94,74)，修 F-14）
+ 出线缺口（北/南各 20×6）。板 M3 底孔 Ø1.6。"""
from lib_geom import box, cyl, cut_many, fuse_many
import params_v2 as P


def build():
    w, d, t = P.PM_PLATE
    bx, by = P.BAY_C
    x0, y0 = bx - w / 2.0, by - d / 2.0
    plate = box(w, d, t, x0, y0, 20.0)
    legs = [cyl(5.0, 16.0, x0 + 8.0 + sx * (w - 16.0), y0 + 8.0 + sy * (d - 16.0), 4.0)
            for sx in (0, 1) for sy in (0, 1)]
    bosses = []
    holes = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            bosses.append(cyl(3.5, P.BOSS_H, bx + sx * P.MH_SPAN[0], by + sy * P.MH_SPAN[1], 24.0))
            holes.append(cyl(1.6, P.BOSS_H + 4, bx + sx * P.MH_SPAN[0], by + sy * P.MH_SPAN[1], 22.0))
    body = fuse_many([plate] + legs + bosses)
    body = cut_many(body, holes)
    # 出线缺口（两长边中部）+ 支腿减料孔
    body = body.cut(box(20.0, 8.0, t + 2, bx - 10.0, y0 - 2.0, 19.0))
    body = body.cut(box(20.0, 8.0, t + 2, bx - 10.0, y0 + d - 6.0, 19.0))
    return [("pcb_mount_v2", body)]
