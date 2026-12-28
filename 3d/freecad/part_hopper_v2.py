# -*- coding: utf-8 -*-
"""中央单料仓 hopper_v2（PETG）：Ø136 内净桶 z207..241（~0.53L）+ 漏斗 Ø136→Ø56
z147..207（壁角≥44°）+ 偏心喉管 Ø56 z137..147（中心偏 29@az240，盖转子进料口 local30°）
+ 支撑法兰 r26..79 z140..145（搁服务甲板，3×M4）+ 仓盖（Ø152 + 止口 + 提手）。"""
from lib_geom import (V, box, cyl, circle_wire, loft_solid, cut_many, fuse_many,
                      polar, rect_wire)
import params_v2 as P


def build():
    # ---- 外壳：桶 + 漏斗 + 喉管 + 法兰 ----
    bar_o = cyl(P.HP_BAR_IR + P.HP_WALL, P.HP_Z1 - P.HP_Z0, 0, 0, P.HP_Z0)
    fun_o = loft_solid(circle_wire(P.HP_BAR_IR + P.HP_WALL - 0.4, P.HP_Z0),
                       circle_wire(P.HP_THROAT_D / 2.0 + P.HP_WALL, P.HP_FUN_Z0))
    tox, toy = polar(P.HP_TH_OFF[0], P.HP_TH_OFF[1])
    thr_o = cyl(P.HP_THROAT_D / 2.0 + P.HP_WALL, P.HP_Z0 - P.HP_FUN_Z0, tox, toy, P.HP_FUN_Z0)
    flg = cyl(P.HP_FLANGE[1], 5.0, tox, toy, 155.0)                # 法兰 z155..160 搁甲板顶
    outer = fuse_many([bar_o, fun_o, thr_o, flg])
    # ---- 内腔 ----
    bar_i = cyl(P.HP_BAR_IR, P.HP_Z1 - P.HP_Z0 + 2, 0, 0, P.HP_Z0 - 1)
    fun_i = loft_solid(circle_wire(P.HP_BAR_IR - 0.4, P.HP_Z0 + 1),
                       circle_wire(P.HP_THROAT_D / 2.0, P.HP_FUN_Z0))
    thr_i = cyl(P.HP_THROAT_D / 2.0, 12.0, tox, toy, P.HP_FUN_Z0 - 2)
    flg_i = cyl(P.HP_FLANGE[0], 8.0, tox, toy, 153.0)
    inner = fuse_many([bar_i, fun_i, thr_i, flg_i])
    body = outer.cut(inner)
    # 原点对中的支撑环，搁在服务甲板环带上（偏心法兰本身盖不住甲板三孔）
    ring = cyl(84.0, 5.0, 0, 0, 155.0)
    ring = ring.cut(cyl(72.0, 8.0, 0, 0, 153.5))
    body = fuse_many([body, ring])
    # ---- 支撑环 3×M4，对甲板 az60/180/300 r81 ----
    for az in (60.0, 180.0, 300.0):
        fx, fy = polar(81.0, az)
        body = body.cut(cyl(2.25, 8.0, fx, fy, 153.0))
    # ---- 仓盖：顶板 + 空心止口 + 提手（旧盖是实心圆柱） ----
    skirt_r = P.HP_BAR_IR - 1.0
    skirt = cyl(skirt_r, 10.0, 0, 0, -10.0)
    skirt = skirt.cut(cyl(skirt_r - 2.4, 12.0, 0, 0, -11.0))
    lid = fuse_many([cyl(P.HP_LID_R, 3.0, 0, 0, 0),
                     skirt,
                     box(50.0, 14.0, 9.0, -25.0, -7.0, 3.0)])
    return [("hopper_v2", body), ("hopper_lid_v2", lid.removeSplitter())]
