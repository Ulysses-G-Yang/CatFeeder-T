# -*- coding: utf-8 -*-
"""内衬盘 liner_tray（食品级 PETG，整盘提起清洗）：Ø216×2 平板 + 6×Ø62×25 杯
（落座转盘 Ø63 盲腔，0.5 间隙/侧）+ 中心 Ø56 让位 + 3 提取耳。slot0 对 az90=EAT。"""
from lib_geom import box, cyl, cut_many, fuse_many, polar
import params_v2 as P


def build():
    z0 = P.TT_TOP                                       # 83.5（板贴盘面，杯悬于盲腔内 0.5）
    # ---- 平板 ----
    plate = cyl(P.LR_PLATE_R, P.LR_T, 0, 0, z0)
    # ---- 6×杯（外 Ø62，壁 1.2，底 1.6） ----
    cups = []
    for k in range(P.N_SLOT):
        cx, cy = polar(P.SLOT_R, P.AZ_EAT + 60.0 * k)
        od = P.LR_CUP_OD / 2.0
        cups.append(cyl(od, P.LR_CUP_DEPTH, cx, cy, z0 - P.LR_CUP_DEPTH))
        cups.append(cyl(od + 2.0, 2.0, cx, cy, z0))     # 杯口翻边 Ø66 压板面
    body = fuse_many([plate] + cups)
    # ---- 杯内腔 + 板面孔 + 中心让位 ----
    tools = [cyl(P.LR_HOLE_C / 2.0, P.LR_T + 2, 0, 0, z0 - 1)]
    for k in range(P.N_SLOT):
        cx, cy = polar(P.SLOT_R, P.AZ_EAT + 60.0 * k)
        tools.append(cyl(P.LR_CUP_OD / 2.0 - 1.2, P.LR_CUP_DEPTH + 2,
                         cx, cy, z0 - P.LR_CUP_DEPTH - 1))
        tools.append(cyl(P.LR_CUP_OD / 2.0 + 1.0, P.LR_T + 2, cx, cy, z0 - 1))  # 板面孔 Ø64
    body = cut_many(body, tools)
    # ---- 3 提取耳 ----
    tabs = []
    for az in P.LR_TAB_AZ:
        tx, ty = polar(108.0, az)
        t = box(18.0, 10.0, 3.0, tx - 9.0, ty - 5.0, z0)
        t = t.cut(cyl(1.6, 5, tx, ty, z0 - 1))          # 指孔 Ø3.2
        tabs.append(t)
    body = fuse_many([body] + tabs)
    return [("liner_tray", body)]
