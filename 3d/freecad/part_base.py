# -*- coding: utf-8 -*-
"""基座 base：底盘 Ø365×4 + 壁 r172..175 高 48（z0..48），含：
· PCB 舱（后 (0,-97)，内净 130×108；近浮动板侧墙高 12，其余 36——避 Ø110 浮动板扫掠）
· 称重传感器固定端双立柱（+X r72.5±8）
· 罩座止口 r168..175（dome 裙边落位 + 6×M4 沉孔）
· 前进食口槛台（az90±18°，r150..168，z4..52，低于转盘底 50 不接触）
· 出线槽（后壁 2×20×12）。"""
from lib_geom import box, cyl, cut_many, fuse_many, polar, sector_solid
import params_v2 as P


def build():
    floor = cyl(180.0, P.BASE_FLOOR_T, 0, 0, 0)                    # 底盘 Ø360
    wall = cyl(P.BASE_R_OUT, P.BASE_H - P.BASE_FLOOR_T, 0, 0, P.BASE_FLOOR_T)
    wall = wall.cut(cyl(P.BASE_R_IN, P.BASE_H, 0, 0, P.BASE_FLOOR_T - 1))
    seat = cyl(P.BASE_R_OUT, 4.0, 0, 0, P.BASE_H)                  # 罩座 z48..52
    seat = seat.cut(cyl(168.0, 8.0, 0, 0, P.BASE_H - 1))
    # ---- PCB 舱围栏（内净 130×108 @ (0,-97)；北侧（y=-43，浮动板侧）高 12） ----
    bx, by = P.BAY_C
    iw, ih = P.BAY_IN
    t = 2.4
    bay = fuse_many([
        box(iw + 2 * t, t, 12.0, bx - iw / 2 - t, by + ih / 2, 4),          # 北（低）
        box(iw + 2 * t, t, 36.0, bx - iw / 2 - t, by - ih / 2 - t, 4),      # 南
        box(t, ih, 36.0, bx + iw / 2, by - ih / 2, 4),                      # 东
        box(t, ih, 36.0, bx - iw / 2 - t, by - ih / 2, 4)])                 # 西
    # ---- 传感器固定端双立柱（M4 底孔 Ø2.2） ----
    lc = fuse_many([cyl(4.0, 17.0, P.LC_BOSS_R - 8.0, 0, 4),
                    cyl(4.0, 17.0, P.LC_BOSS_R + 8.0, 0, 4)])
    lc = cut_many(lc, [cyl(1.1, 20.0, P.LC_BOSS_R - 8.0, 0, 3),
                       cyl(1.1, 20.0, P.LC_BOSS_R + 8.0, 0, 3)])
    # ---- 前口槛台（实心扇台，供猫下巴过渡） ----
    # 槛台外缘伸进罩座环（r168..175），避免与座环内圆只共面形成非流形边
    sill = sector_solid(150.0, 170.5, P.AZ_EAT - 18.0, P.AZ_EAT + 18.0, 4.0, 48.0)
    body = fuse_many([floor, wall, seat, bay, lc, sill])
    # ---- 门枢轴柱（罩外 r181.5@az112，全高；柱脚止推面 z52）----
    ex, ey = polar(181.5, 112.0)
    foot = sector_solid(176.0, 187.0, 109.0, 115.0, 44.0, 8.0)
    stem = sector_solid(173.0, 178.0, 110.0, 114.0, 48.0, 4.0)
    post = cyl(2.0, 116.0, ex, ey, 44.0)
    body = fuse_many([body, foot, stem, post])
    # ---- 出线槽（后壁）+ 罩座沉孔 ----
    for da in (-14.0, 14.0):
        cx, cy = polar(173.0, 270.0 + da)
        body = body.cut(box(20.0, 12.0, 12.0, cx - 10.0, cy - 6.0, 30.0))
    for k in range(6):
        cx, cy = polar(171.5, 30.0 + 60.0 * k)
        body = body.cut(cyl(2.25, 10.0, cx, cy, 46.0))
    return [("base", body)]
