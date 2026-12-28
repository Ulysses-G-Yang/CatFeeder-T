# -*- coding: utf-8 -*-
"""服务甲板 service_deck（固定承载件，z150..155）：Ø170 盘 + 中心 Ø142 过仓孔 +
3 辐射臂（az0/120/240，r85..150）→ 扇形固定耳（r150..164，M4 上接罩内螺柱垫）+
3 过孔横梁（跨仓孔，M3×50 拉杆上端 z146..150.5 套管 Ø9/Ø3.4 @r51）。
料仓法兰搁本板顶面（r71..79 环带）。"""
from lib_geom import V, box, cyl, sector_solid, cut_many, fuse_many, polar
import params_v2 as P


def build():
    z0, t = P.DECK_Z0, P.DECK_T
    deck = cyl(P.DECK_R, t, 0, 0, z0)
    deck = deck.cut(cyl(P.DECK_HOLE_R, t + 2, 0, 0, z0 - 1))
    arms, tabs, bars = [], [], []
    for az in list(P.DECK_TAB_AZ):
        # 辐射臂 r85..150（宽 20）
        a = box(65.0, 20.0, t, 85.0, -10.0, z0)
        a.rotate(V(0, 0, 0), V(0, 0, 1), az)
        arms.append(a)
        # 扇形耳（防方角戳穿罩壁）
        tb = sector_solid(150.0, 164.0, az - 4.5, az + 4.5, 149.6, 2.0)
        hx, hy = polar(157.0, az)
        tb = tb.cut(cyl(1.6, t + 4, hx, hy, z0 - 2))
        tabs.append(tb)
    for az in P.HANGER_AZ:
        px, py = polar(P.HANGER_R, az)
        # 跨孔横梁 r44..86 × 20（托拉杆套管）
        b = box(42.0, 20.0, t, px - 21.0, py - 10.0, z0)
        b = b.cut(cyl(1.7, t + 4, px, py, z0 - 2))
        bars.append(b)
        # 套管 Ø9/Ø3.4 z145.5..151
        po = cyl(4.5, 5.5, px, py, 146.0)
        po = po.cut(cyl(1.7, 9.0, px, py, 145.0))
        bars.append(po)
    return [("service_deck", fuse_many([deck] + arms + tabs + bars))]
