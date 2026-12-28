# -*- coding: utf-8 -*-
"""转子夹层板 v2（复用 v1 参数化设计）：plate_top（进粮口 Ø34 @30°）+
plate_bottom（出粮口 Ø34 @90°——v2 改：对齐机器 az300 落粮站、电机安装槽、
斜槽法兰孔）。两板 Ø110×4，6×M3 拉杆孔（配 M3×16 尼龙拉杆）。
v2 装配栈：bottom(125..130) — 转子(130..142，间隙 0.4×2) — top(142..147)。"""
from lib_geom import box, cyl, cut_many, polar

R_PLATE = 55.0
T = 4.0
R_BOLT = 51.0          # M3 拉杆分布圆（板缘内 4mm）
HOLE_INLET = 17.0      # 进/出粮口半径 Ø34
HOLE_OFF = 29.0        # 偏心距
A_IN, A_OUT = 30.0, 90.0

def build():
    # ---- 上板（各自以 z=0 为基面导出，装配堆叠见 assembly.md）----
    top = cyl(R_PLATE, T)
    ix, iy = polar(HOLE_OFF, A_IN)
    top = top.cut(cyl(HOLE_INLET, T + 2, ix, iy, -1))
    top = top.cut(cyl(12.75, T + 2, 0, 0, -1))            # 中心过孔 Ø25.5（榖 Ø24+间隙）
    for k in range(6):
        bx, by = polar(R_BOLT, 60.0 * k + 30.0)
        top = top.cut(cyl(1.6, T + 2, bx, by, -1))
    # ---- 下板 ----
    bot = cyl(R_PLATE, T)
    ox, oy = polar(HOLE_OFF, A_OUT)
    bot = bot.cut(cyl(HOLE_INLET, T + 2, ox, oy, -1))
    bot = bot.cut(cyl(2.1, T + 2, 0, 0, -1))              # 轴过孔 Ø4.2
    # 28BYJ-48 法兰安装槽 2×(3.2×9) @y=±18
    for sy in (-18.0, 18.0):
        s = box(3.2, 9.0, T + 2, -1.6, sy - 4.5, -1)
        bot = bot.cut(s)
    for k in range(6):
        bx, by = polar(R_BOLT, 60.0 * k + 30.0)
        bot = bot.cut(cyl(1.6, T + 2, bx, by, -1))
    # 导粮槽法兰孔 2×Ø4.5（沿出粮口局部 x 向 ±15）
    bot = bot.cut(cyl(2.25, T + 2, ox - 15, oy, -1))
    bot = bot.cut(cyl(2.25, T + 2, ox + 15, oy, -1))
    return [("plate_top", top), ("plate_bottom", bot)]
