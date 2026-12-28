# -*- coding: utf-8 -*-
"""浮动称重板 float_plate（转盘浮置基板，z24..32，Ø110）：
· 中心 M8 主轴台阶（COTS 主轴压入+螺母）
· 载荷传感器加载点凸台 (47.5,0)（YZC-133 自由端 M4 朝上）
· N20 电机座（az300 r32，轴上小齿轮 16T m0.8 啮合转盘内齿）
· TIDX 槽位霍尔支架（az90 臂 r48..95，传感器柱顶距磁铁 1mm）
附：pinion_n20（16T m0.8 小齿轮，M2 轴孔压配，单独打印）。"""
from lib_geom import (V, box, cyl, cut_many, fuse_many, polar, sector_solid)
import params_v2 as P


def build_plate():
    z0, t = P.FP_Z0, P.FP_T
    plate = cyl(P.FP_R, t, 0, 0, z0)
    # 主轴台阶（Ø16 凸台 + M8 过孔）
    hub0 = cyl(8.0, t + 4.0, 0, 0, z0)
    # 载荷加载凸台（Ø16×3 + M4 孔）
    hx, hy = P.FP_HUB
    hub1 = cyl(8.0, 3.0, hx, hy, z0 - 3.0)
    # N20 座：垫台 + 2×M2.5 柱（电机体 r6，轴线 az300 r32）
    mx, my = polar(P.N20_POS[0], P.N20_POS[1])
    mot = fuse_many([box(30.0, 16.0, 2.0, mx - 15.0, my - 8.0, z0 + t),
                     cyl(2.3, 6.0, mx - 9.0, my + 5.0, z0 + t),
                     cyl(2.3, 6.0, mx + 9.0, my - 5.0, z0 + t)])
    # TIDX 支架：立柱(r52, az90) → 臂 z40..44 → 传感器柱 r95
    p0x, p0y = polar(52.0, P.TIDX_ARM_AZ)
    p1x, p1y = polar(P.TIDX_R, P.TIDX_ARM_AZ)
    arm = fuse_many([
        box(8.0, 4.0, 8.0, p0x - 4.0, p0y - 2.0, z0 + t),                 # 立柱
        box(4.0, P.TIDX_R - 44.0, 4.0, p1x - 2.0, 44.0, 40.0),            # 臂（径向）
        box(8.0, 8.0, 9.0, p1x - 4.0, p1y - 4.0, 40.0)])                   # 传感器柱
    arm = cut_many(arm, [cyl(2.25, 12.0, p1x, p1y, 38.0)])                 # A3144 Ø4.5 孔
    body = fuse_many([plate, hub0, hub1, mot, arm])
    body = cut_many(body, [cyl(P.SPINDLE_R + 0.2, 20.0, 0, 0, z0 - 2),    # M8 主轴过孔
                           cyl(1.1, 10.0, hx, hy, z0 - 4)])               # 加载点 M4
    return [("float_plate", body)]


def build_pinion():
    """16T m0.8 小齿轮（z46..54 啮合面，M2.1 轴孔）。齿宽角含 0.15mm 背隙让位。"""
    m = P.GEAR_M
    rp = m * 16.0 / 2.0                     # 6.4
    r_tip, r_root = rp + 0.8, rp - 1.0
    pitch_a = 360.0 / 16.0                  # 22.5°
    tooth_a = pitch_a * 0.42                # 齿略窄 → 背隙
    g = cyl(r_root, 8.0, 0, 0, 46.0)
    for i in range(16):
        a = i * pitch_a
        g = g.fuse(sector_solid(r_root - 0.5, r_tip, a - tooth_a / 2, a + tooth_a / 2, 46.0, 8.0))
    g = g.cut(cyl(1.05, 12.0, 0, 0, 44.0))  # M2.1 压配孔
    g = g.removeSplitter()
    return [("pinion_n20", g)]


def build():
    return build_plate() + build_pinion()
