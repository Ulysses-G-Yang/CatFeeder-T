# -*- coding: utf-8 -*-
"""进食门 feeder_gate（罩外弧形摆门，F-02 教训：机构件与打印件同步交付）：
gate_shutter：弧板 r176..179.5 × 42°（关位 az66..108）× z52..152，关位全盖进食口
（口 az75.4..104.6）；门尾外伸眼孔耳（r179.5..183.5 az108..116，Ø4.2 孔 @181.5/az112
——套基座外置枢轴柱，柱脚顶面兼门底止推）；驱动柱（内侧 r171..176 @az63.5..67.5，
z126..138 柱颈槽 Ø4——穿罩壁传动弧槽 az24..68，SG90 长臂 C 口卡入颈槽，
30 g 一推即脱）；观察窗 ×3。
gate_bracket：罩内 SG90 座（扇形 r158..167.5 az40..50，z106..130，M2 双孔 +
2 墙面贴脚）——舵机在内、臂端 C 口经弧槽咬驱动柱。
开门 = 门绕枢轴外摆 ~44°（驱动柱扫 az66→28，弧槽全覆盖）。"""
from lib_geom import V, box, cyl, sector_solid, cut_many, fuse_many, polar
import params_v2 as P


def build_shutter():
    a0 = P.PORT_AZ - P.GT_ARC / 2.0 - 1.0     # az66（驱动柱外让 1°）
    a1 = P.PORT_AZ + P.GT_ARC / 2.0           # az108
    s = sector_solid(P.GT_R0, P.GT_R1, a0, a1, P.GT_Z0, P.GT_Z1 - P.GT_Z0)
    # ---- 眼孔耳（外伸至基座枢轴柱） ----
    eye = sector_solid(179.5, 183.5, a1, a1 + 8.0, P.GT_Z0, P.GT_Z1 - P.GT_Z0)
    exx, eyy = polar(P.GT_EYE[0], P.GT_EYE[1])
    eye = eye.cut(cyl(2.1, 120.0, exx, eyy, P.GT_Z0 - 5.0))
    s = fuse_many([s, eye])
    # ---- 驱动柱（内侧穿罩弧槽；柱颈槽 Ø4 供舵机臂 C 口） ----
    dp = sector_solid(171.0, 176.0, a0 - 2.5, a0 + 2.5, 124.0, 16.0)
    dcx, dcy = polar(173.5, a0)
    dp = dp.cut(cyl(2.0, 12.0, dcx, dcy, 128.0, axis=(0, 0, 1)))   # 颈槽
    s = fuse_many([s, dp])
    # ---- 观察窗 ×3 ----
    for da in (-12.0, -1.0, 10.0):
        cx, cy = polar((P.GT_R0 + P.GT_R1) / 2.0, P.PORT_AZ + da)
        s = s.cut(cyl(11.0, 110.0, cx * 0.992, cy * 0.992, P.GT_Z0))
    return [("gate_shutter", s)]


def build_bracket():
    pad = sector_solid(158.0, 166.0, 40.0, 50.0, 106.0, 24.0)
    feet = []
    for az in (43.0, 47.0):
        fx, fy = polar(164.5, az)
        feet.append(cyl(2.0, 2.0, fx, fy, 104.0))         # 贴墙脚（M2 过孔）
    pad = cut_many(pad, [cyl(1.1, 30.0, *(polar(162.0, az)), 104.0) for az in (43.0, 47.0)])
    return [("gate_bracket", fuse_many([pad] + feet))]


def build():
    return build_shutter() + build_bracket()
