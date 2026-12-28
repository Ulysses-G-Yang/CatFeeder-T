# -*- coding: utf-8 -*-
"""罩壳 dome（雪屋形，PETG，壁 2.4）：裙边 r172..175 z52..80 + 椭球 a180/b191 z80..271。
dome_lower（z52..160）：进食口 88 宽拱（az90，槛 z50/拱顶 z144）、RFID 天线舱垫、
IR 过墙孔、门传动弧槽（r166..176 az24..68 z126..140）、门枢轴双孔（az112，z52..58/
z140..148）、上缘法兰 r158..174 z150..156 + 6×M4 自攻凸柱（az30+60k，z150..160）。
dome_upper（z156..271）：顶检修口 Ø156 + Seat 环 + 提手 + 服务甲板螺柱垫 ×3
（az0/120/240，扇形 r150..166 z152..162）+ 下缘 6 耳（r158..172 z156..162，
沉孔 Ø8.2+Ø4.6，配 M4 拇指螺钉——免工具 ≤30s，替代旋卡：打印可靠性与
干涉洁净度优）。分型面 z156 平面贴合。"""
import math
import Part
from lib_geom import (V, box, cyl, circle_wire, cut_many, fuse_many,
                      polar, sector_solid)
import params_v2 as P


def _ell_r(z):
    return P.DOME_A * math.sqrt(max(1e-9, 1.0 - ((z - P.DOME_Z0) / P.DOME_B) ** 2))


def _shell(z_lo, z_hi, seg=64):
    n = max(8, int((z_hi - z_lo) / 10.0))
    zs = [z_lo + (z_hi - z_lo) * i / n for i in range(n + 1)]
    outer = Part.makeLoft([circle_wire(_ell_r(z), z, seg=seg) for z in zs], True)
    inner = Part.makeLoft([circle_wire(max(_ell_r(z) - P.DOME_WALL, 1.0), z, seg=seg)
                           for z in zs], True)
    return outer.cut(inner)


def build_lower():
    skirt = cyl(P.DOME_SKIRT[1], P.DOME_Z0 - 52.2, 0, 0, 52.2)
    skirt = skirt.cut(cyl(P.DOME_SKIRT[0], P.DOME_Z0 - 50.0, 0, 0, 51.0))
    ell = _shell(P.DOME_Z0, 155.8)
    # 上缘法兰 + 6×M4 自攻凸柱（拇指螺钉）
    rim = cyl(174.0, 6.0, 0, 0, 150.0)
    rim = rim.cut(cyl(158.0, 10.0, 0, 0, 149.0))
    bosses = []
    for k in range(6):
        bx, by = polar(166.0, 30.0 + 60.0 * k)
        b = cyl(3.5, 5.0, bx, by, 150.0)                  # z150..155（低于分型面）
        b = b.cut(cyl(1.4, 9.0, bx, by, 148.0))           # 自攻底孔 Ø2.8
        bosses.append(b)
    body = fuse_many([skirt, ell, rim] + bosses)
    for az in P.DECK_TAB_AZ:          # 甲板扇耳让位窗（切穿 rim+椭球壳）
        body = body.cut(sector_solid(156.0, 175.0, az - 6.0, az + 6.0, 149.0, 9.0))
    # ---- 进食口拱切 ----
    body = body.cut(box(P.PORT_W, 44.0, 50.0, -P.PORT_W / 2, 142.0, P.PORT_Z0))
    body = body.cut(cyl(P.PORT_W / 2, 44.0, 0, 164.0, 100.0, axis=(0, 1, 0)))
    # ---- 门传动弧槽（r166..176 az24..68 z126..140） ----
    body = body.cut(sector_solid(166.0, 176.0, 24.0, 68.0, 126.0, 14.0))
    # ---- RFID 天线舱垫（口内檐下） ----
    pad = box(50.0, 8.0, 34.0, -25.0, 152.0, 118.0)
    holes = [cyl(1.6, 10.0, sx, 157.0, sz, axis=(0, 1, 0))
             for sx in (-20.0, 20.0) for sz in (124.0, 146.0)]
    body = fuse_many([body, cut_many(pad, holes)])
    # ---- IR 过墙孔 ----
    body = body.cut(cyl(5.0, 12.0, 0, 168.0, 105.0, axis=(0, 1, 0)))
    return [("dome_lower", body)]


def build_upper():
    body = _shell(156.2, P.DOME_TOP)
    # 6 耳（拇指螺钉过孔：沉孔 Ø8.2×3 + 通孔 Ø4.6）
    ears = []
    for k in range(6):
        az = 30.0 + 60.0 * k
        e = sector_solid(158.0, 172.0, az - 5.0, az + 5.0, 156.2, 4.8)
        bx, by = polar(166.0, az)
        e = e.cut(cyl(2.3, 10.0, bx, by, 152.0))          # 通孔 Ø4.6
        e = e.cut(cyl(4.1, 3.2, bx, by, 157.8))           # 沉孔（间隙纳螺栓）
        ears.append(e)
    body = fuse_many([body] + ears)
    # ---- 顶检修口 + Seat 环 ----
    body = body.cut(cyl(P.APEX_HOLE_R, 40.0, 0, 0, 240.0))
    seat = cyl(P.APEX_HOLE_R, 3.0, 0, 0, 252.0)
    seat = seat.cut(cyl(64.0, 8.0, 0, 0, 250.0))
    body = fuse_many([body, seat])
    # ---- 服务甲板螺柱垫 ×3（扇形，避开 6 耳方位） ----
    for az in P.DECK_TAB_AZ:
        pad = sector_solid(151.0, 166.0, az - 5.0, az + 5.0, 151.8, 10.0)
        hx, hy = polar(158.0, az)
        pad = pad.cut(cyl(1.4, 14.0, hx, hy, 150.0))   # 自攻底孔 Ø2.8
        body = fuse_many([body, pad])
    # ---- 提手 ----
    h = fuse_many([box(10.0, 12.0, 10.0, -74.0, -6.0, 250.0),
                   box(10.0, 12.0, 10.0, 64.0, -6.0, 250.0),
                   box(148.0, 14.0, 6.0, -74.0, -7.0, 260.0)])
    body = fuse_many([body, h])
    return [("dome_upper", body)]


def build():
    return build_lower() + build_upper()
