# -*- coding: utf-8 -*-
"""进食门 feeder_gate：一块绕基座枢轴外摆的弧形门板 + 罩内 SG90 座。

gate_shutter：连续弧板 r177.5..181 × 关位 az66..108 × z52..152，上下边框把
观察窗连成一块可开合门板（窗只开在中段，不再整高切断）。门尾眼耳与门板
搭接，Ø4.2 孔套基座 Ø4.0 枢轴柱。驱动柱靠近铰链（关位 r172/az110），颈槽
Ø4 供 SG90 长臂 C 口卡住；约 30 g 指推可脱出，断电也可手推开门。
开门 = 绕枢轴外摆 GT_OPEN_DEG，门板离开罩壁，不会扫进罩内。
gate_bracket：罩内舵机座，轴位 r152/az102。座板在轴的局部坐标里开孔：
Ø6.4 轴孔在板内，沿罩壁的两只 M2 距 28 mm（相对轴 y=-19 / y=+9），
孔边到板边留 ≥2.4 mm。"""
import math
from lib_geom import V, box, cyl, sector_solid, cut_many, fuse_many, polar
import params_v2 as P


def _window_cut(az, z0, h, rad=8.0):
    """径向开窗：只切门板壁厚，保留上下边框。"""
    cx, cy = polar(P.GT_R0 - 1.0, az)
    ax = (math.cos(math.radians(az)), math.sin(math.radians(az)), 0.0)
    return cyl(rad, (P.GT_R1 - P.GT_R0) + 4.0, cx, cy, z0 + h / 2.0, axis=ax)


def build_shutter():
    a0 = P.PORT_AZ - P.GT_ARC / 2.0 - 1.0     # az66
    a1 = P.PORT_AZ + P.GT_ARC / 2.0           # az108
    panel = sector_solid(P.GT_R0, P.GT_R1, a0, a1, P.GT_Z0, P.GT_Z1 - P.GT_Z0)

    # 眼孔耳与门板径向、周向搭接，避免只共面
    eye = sector_solid(P.GT_R1 - 1.2, 183.5, a1 - 2.0, a1 + 8.0, P.GT_Z0, P.GT_Z1 - P.GT_Z0)
    exx, eyy = polar(P.GT_EYE[0], P.GT_EYE[1])
    eye = eye.cut(cyl(2.1, 120.0, exx, eyy, P.GT_Z0 - 5.0))

    # 驱动臂留在罩壁外侧，只有细柱穿过传动槽，避免门板外摆时刮壁
    pin_r, pin_az = P.GT_PIN
    boss = sector_solid(pin_r + 1.5, P.GT_R0 + 1.2, pin_az - 2.5, pin_az + 2.5, 126.0, 14.0)
    px, py = polar(pin_r, pin_az)
    # 颈槽用叠柱做出，避免在细柱上挖槽后网格断开
    pin = fuse_many([
        cyl(2.6, 5.0, px, py, 125.0),
        cyl(2.0, 5.0, px, py, 130.0),            # Ø4 颈槽，C 口卡入
        cyl(2.6, 6.0, px, py, 135.0),
    ])

    body = fuse_many([panel, eye, boss, pin])

    # 三扇观察窗，上下各留边框，门板保持一块
    for az in (78.0, 89.0, 100.0):
        body = body.cut(_window_cut(az, 78.0, 52.0, rad=7.5))
    return [("gate_shutter", body.removeSplitter())]


def build_bracket():
    """座板建在舵机轴局部坐标，原点是轴，+X 朝外，+Y 沿罩壁。

    旧孔用 polar(sr-12, saz±4.5)，落在绕机器原点的圆上。座板转完之后
    两个 M2 心都在板外（距板 12.6 mm 和 3.3 mm），Ø6.4 只擦到板边，
    导出后是缺口。这里先在板上挖孔再放到位：SG90 耳距 28 mm，轴在
    两耳之间（偏一侧，局部 y=-19 与 y=+9），孔边到板边 ≥2.4 mm。
    板厚只到 z116，避开 z118 的 RFID 舱垫。
    """
    sr, saz = P.GT_SERVO
    sx, sy = polar(sr, saz)
    pad = box(16.0, 38.0, 4.0, -9.0, -24.0, 112.0)    # x -9..+7，y -24..+14
    rib = box(4.0, 14.0, 12.0, -9.0, -7.0, 112.0)     # 内侧立筋，离开两孔
    body = fuse_many([pad, rib])
    body = body.cut(cyl(3.2, 8.0, 0.0, 0.0, 110.0))           # Ø6.4 轴孔
    body = body.cut(cyl(1.1, 8.0, 0.0, -19.0, 110.0))         # M2
    body = body.cut(cyl(1.1, 8.0, 0.0, 9.0, 110.0))           # M2
    body.rotate(V(0, 0, 0), V(0, 0, 1), saz)
    body.translate(V(sx, sy, 0.0))
    return [("gate_bracket", body.removeSplitter())]


def build():
    return build_shutter() + build_bracket()
