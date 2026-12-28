# -*- coding: utf-8 -*-
"""服务甲板 service_deck（固定承载件，z150..155）：Ø170 环 + 中心 Ø142 过仓孔 +
3 辐射臂（与环搭接）→ 扇形固定耳 + 3 根径向拉杆横梁。
料仓支撑环搁本板顶面，3×M4 孔在 az60/180/300、r81，避开 az0/120/240 拉杆。"""
from lib_geom import V, box, cyl, sector_solid, cut_many, fuse_many, polar
import params_v2 as P


def build():
    z0, t = P.DECK_Z0, P.DECK_T
    deck = cyl(P.DECK_R, t, 0, 0, z0)
    deck = deck.cut(cyl(P.DECK_HOLE_R, t + 2, 0, 0, z0 - 1))
    arms, tabs, bars = [], [], []
    for az in list(P.DECK_TAB_AZ):
        # 辐射臂从 r72 起，与环搭接，停在罩垫内侧（垫从 r151 / z151.8 起）
        a = box(78.0, 22.0, t, 72.0, -11.0, z0)
        a.rotate(V(0, 0, 0), V(0, 0, 1), az)
        arms.append(a)
        # 扇形耳与臂搭接，顶面停在 z151.6，避免吃进罩垫
        tb = sector_solid(146.0, 164.0, az - 5.0, az + 5.0, z0, 1.6)
        hx, hy = polar(157.0, az)
        tb = tb.cut(cyl(1.6, t + 4, hx, hy, z0 - 2))
        tabs.append(tb)
    for az in P.HANGER_AZ:
        px, py = polar(P.HANGER_R, az)
        # 径向横梁 r30..76，跨过中心孔并搭上环带
        b = box(46.0, 20.0, t, 30.0, -10.0, z0)
        b.rotate(V(0, 0, 0), V(0, 0, 1), az)
        b = b.cut(cyl(1.7, t + 4, px, py, z0 - 2))
        bars.append(b)
        po = cyl(4.5, 5.5, px, py, 146.0)
        po = po.cut(cyl(1.7, 9.0, px, py, 145.0))
        bars.append(po)
    body = fuse_many([deck] + arms + tabs + bars)
    # 料仓 M4：落在环带上，避开拉杆方位
    for az in (60.0, 180.0, 300.0):
        hx, hy = polar(81.0, az)
        body = body.cut(cyl(2.25, t + 4, hx, hy, z0 - 2))
    return [("service_deck", body.removeSplitter())]
