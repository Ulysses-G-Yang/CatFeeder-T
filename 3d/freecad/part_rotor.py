# -*- coding: utf-8 -*-
"""定量腔转子：Ø96×12，6 腔（每腔 5.1 cm³ ≈ 2.5 g 干粮），榖 Ø28/Ø14，
轴孔 Ø3.2（28BYJ-48），M3 顶丝孔，堵转检测磁铁槽。"""
import math
from lib_geom import V, box, cyl, sector_face, cut_many, fuse_many, polar

R_DISC = 48.0   # 盘半径
H = 12.0        # 盘厚
N_POCK = 6
POCK_A = 52.0   # 扇形角
POCK_D = 6.0    # 腔深
R_HUB = 14.0    # 榖半径（实体）
R_IN = 14.4     # 腔内缘
R_OUT = 45.6    # 腔外缘（轮缘壁 2.4）

def build():
    disc = cyl(R_DISC, H)
    pockets = []
    for k in range(N_POCK):
        a0 = k * 60.0 + (60.0 - POCK_A) / 2.0     # 每腔居中于 60° 分度
        w = sector_face(R_IN, R_OUT, a0, a0 + POCK_A, z=H - POCK_D)
        p = Part_Face_Extrude(w, POCK_D + 1.0)      # 从腔底向上贯穿，保证顶面开口
        pockets.append(p)
    body = cut_many(disc, pockets)
    # 轴孔
    body = body.cut(cyl(1.6, H + 2, 0, 0, -1))
    # M3 顶丝径向孔（贯通榖壁，稍入轴孔形成定位缺口；位于筋板方位 0°，z=9）
    body = body.cut(cyl(1.3, 15, 1.0, 0, 9.0 - 1.3, axis=(1, 0, 0)))
    # 堵转检测磁铁槽：Ø4×2.5（D4×2 磁铁），顶面 r=41，对准 0° 筋板中心（霍尔在此经过）
    mx, my = polar(41.0, 0.0)
    body = body.cut(cyl(2.0, 2.5, mx, my, H - 2.5))
    return [("rotor", body)]

def Part_Face_Extrude(wire, depth):
    import Part as _P
    f = _P.Face(wire)
    return f.extrude(V(0, 0, depth))
