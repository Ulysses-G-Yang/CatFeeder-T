# -*- coding: utf-8 -*-
"""斜槽 chute_v2：锥管 Ø32→Ø44，轴角 45°，从转子下板出粮口（r29@az300, z125）
到落杯端（r66@az300, z88）。两端水平截头（z125 顶 / z88 底）——斜锥端面不再
下探穿盘（修干涉）。顶部法兰 2×M4 对 plate_bottom 出粮口法兰孔。"""
import math
from lib_geom import V, box, cyl, cone_shell, cut_many, fuse_many, polar, as_solid
import params_v2 as P


def build():
    x0, y0 = polar(P.CH_R0, P.CH_AZ)
    x1, y1 = polar(P.CH_R1, P.CH_AZ)
    dx, dz = P.CH_R1 - P.CH_R0, P.CH_Z1 - P.CH_Z0        # (+37, -37)
    L = math.sqrt(dx * dx + dz * dz)                      # ~52.3
    tilt = 180.0 - math.degrees(math.atan2(dx, -dz))      # +Z → (dx,0,dz)/L（朝下外）
    cone = as_solid(cone_shell(P.CH_D0 / 2.0, P.CH_D1 / 2.0, L + 20.0, wall=2.4))
    cone.rotate(V(0, 0, 0), V(0, 1, 0), tilt)          # 先在 XZ 面倾斜
    cone.rotate(V(0, 0, 0), V(0, 0, 1), P.CH_AZ)       # 再转到落粮站 az300
    cone.translate(V(x0, y0, P.CH_Z0))
    # ---- 两端水平截头：仅保留 88 ≤ z ≤ 125 ----
    cone = as_solid(cone.cut(box(500.0, 500.0, 100.0, -250.0, -250.0, P.CH_Z1 - 100.0)))
    cone = as_solid(cone.cut(box(500.0, 500.0, 100.0, -250.0, -250.0, P.CH_Z0)))
    # ---- 法兰（贴 plate_bottom 底面 z125） ----
    flg = box(34.0, 44.0, 3.0, x0 - 17.0, y0 - 22.0, P.CH_Z0 - 3.0)
    flg.rotate(V(x0, y0, 0), V(0, 0, 1), P.CH_AZ - 90.0)
    holes = []
    for s in (-15.0, 15.0):
        hx = x0 + s * math.cos(math.radians(P.CH_AZ + 90.0))
        hy = y0 + s * math.sin(math.radians(P.CH_AZ + 90.0))
        holes.append(cyl(2.25, 8.0, hx, hy, P.CH_Z0 - 4.0))
    body = fuse_many([cone, flg])
    body = as_solid(cut_many(body, holes))
    return [("chute_v2", body)]
