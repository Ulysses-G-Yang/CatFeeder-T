# -*- coding: utf-8 -*-
"""转盘 turntable：Ø220，z50..83.5。底板 8mm 内含 96T m0.8 内齿圈（N20 16T 小齿轮
啮合，减速 6:1）；中心 Ø22 轴承座（2×608ZZ，z50..64）+ Ø18 主轴螺母让位（z64..71.5）；
6×Ø63 盲杯腔 @R70（60° 分度，slot0 对 az90=EAT）；底面 6×D4×2 槽位磁铁座 @r95。"""
from lib_geom import V, cyl, cut_many, fuse_many, polar, sector_solid
import params_v2 as P


def build():
    z0 = P.TT_Z0
    # ---- 盘体（Ø220 整厚，杯腔盲挖） ----
    body = cyl(P.TT_R, P.TT_TOP - z0, 0, 0, z0)

    # ---- 6×杯腔（z58..83.5，floor 8mm） ----
    for k in range(P.N_SLOT):
        cx, cy = polar(P.SLOT_R, P.AZ_EAT + 60.0 * k)
        body = body.cut(cyl(P.POCKET_D / 2.0, P.POCKET_DEPTH + 1.0,
                            cx, cy, P.TT_TOP - P.POCKET_DEPTH))

    # ---- 内齿圈：96 齿隙扇形切（隙=齿宽 → 背隙由小齿轮侧让 0.15mm） ----
    pitch_a = 360.0 / P.GEAR_N                # 3.75°
    tooth_a = pitch_a * 0.5
    for i in range(P.GEAR_N):
        a = i * pitch_a + pitch_a / 2.0
        body = body.cut(sector_solid(P.GEAR_R_TIP, P.GEAR_R_RIM + 1.0,
                                     a - tooth_a / 2.0, a + tooth_a / 2.0, z0, P.TT_ZB_T + 1.0))
    # 注：齿圈以内（r0..43.5）保留实体——兼作轴承座幅板，不减重

    # ---- 轴承座 Ø22（z50..64.5）+ 螺母让位 Ø18（z64..71.5） ----
    body = body.cut(cyl(P.BEAR_BORE_R, 14.5, 0, 0, z0))
    body = body.cut(cyl(P.NUT_RECESS_R, 7.5, 0, 0, z0 + 14.0))

    # ---- 6×槽位磁铁座（底面 r95，与格同相 az90+60k） ----
    for k in range(P.N_SLOT):
        cx, cy = polar(P.TIDX_MAG_R, P.AZ_EAT + 60.0 * k)
        body = body.cut(cyl(2.1, 2.2, cx, cy, z0))

    # ---- 减重：杯间底板留 3 mm 底皮，不碰齿圈、轴承座和杯底 ----
    for k in range(P.N_SLOT):
        a_mid = P.AZ_EAT + 60.0 * k + 30.0
        body = body.cut(sector_solid(50.0, 102.0, a_mid - 5.0, a_mid + 5.0, z0 + 3.0, 5.0))
    return [("turntable", body)]
