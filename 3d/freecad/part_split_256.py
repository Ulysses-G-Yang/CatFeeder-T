# -*- coding: utf-8 -*-
"""256 mm 分件：base / dome_lower / dome_upper / service_deck。

一体件仍由 part_*.py 导出，本模块只生成分件。切开位置避开称重立柱、
进食口、RFID 舱垫、门传动槽、料仓孔和吊柱。接合用打印定位销 + M3 法兰。
销孔中心必须落在法兰实体内，外侧面保留完整孔壁。"""
import math
import FreeCAD as App
import Part
from lib_geom import V, box, cyl, fuse_many, as_solid, polar
import params_v2 as P
import part_base
import part_dome
import part_service_deck

PIN_R = 2.0
PIN_HOLE_R = 2.2
PIN_LEN = 6.0
PIN_ROOT = 1.2
M3_R = 1.7
FLANGE_H = 8.0
BED_LIMIT = 250.0

# 切开位置（机器坐标，mm）
BASE_X, BASE_Y = -50.0, 40.0
DOME_L_X, DOME_L_Y = 62.0, 42.0
DOME_U_Z = 218.0
DOME_U_X, DOME_U_Y = 62.0, 42.0
DECK_X, DECK_Y = 20.0, 20.0


def _solid(shape):
    s = as_solid(shape.removeSplitter() if hasattr(shape, "removeSplitter") else shape)
    if not s.Solids:
        raise RuntimeError("boolean produced no solid")
    return s.Solids[0] if len(s.Solids) == 1 else as_solid(s)


def _cyl_axis(r, h, origin, axis):
    ax = V(*axis)
    if ax.Length < 1e-9:
        raise RuntimeError("zero axis")
    ax.normalize()
    return Part.makeCylinder(r, h, V(*origin), ax)


def _half(axis, cut, keep_greater, z0=-30.0, h=420.0, span=520.0):
    if axis == "x":
        if keep_greater:
            return box(span, span, h, cut, -span / 2.0, z0)
        return box(span, span, h, cut - span, -span / 2.0, z0)
    if axis == "y":
        if keep_greater:
            return box(span, span, h, -span / 2.0, cut, z0)
        return box(span, span, h, -span / 2.0, cut - span, z0)
    if keep_greater:
        return box(span, span, h, -span / 2.0, -span / 2.0, cut)
    return box(span, span, h, -span / 2.0, -span / 2.0, cut - h)


def _inside(shape, x, y, z, tol=0.08):
    return bool(shape.isInside(V(x, y, z), tol, True))


def _require_hole_wall(shape, cx, cy, cz, axis, hole_r, wall=2.2, n=12):
    """孔心必须在空腔，孔壁外一圈必须在实体内。"""
    ax = V(*axis)
    ax.normalize()
    # 构造垂直于轴的两个方向
    tmp = V(0, 0, 1) if abs(ax.z) < 0.9 else V(1, 0, 0)
    u = ax.cross(tmp)
    u.normalize()
    v = ax.cross(u)
    v.normalize()
    if _inside(shape, cx, cy, cz):
        raise RuntimeError("hole center still solid at (%.2f,%.2f,%.2f)" % (cx, cy, cz))
    miss = 0
    rad = hole_r + wall
    for i in range(n):
        a = 2.0 * math.pi * i / n
        px = cx + rad * (u.x * math.cos(a) + v.x * math.sin(a))
        py = cy + rad * (u.y * math.cos(a) + v.y * math.sin(a))
        pz = cz + rad * (u.z * math.cos(a) + v.z * math.sin(a))
        if not _inside(shape, px, py, pz):
            miss += 1
    if miss:
        raise RuntimeError("hole wall missing %d/%d at (%.2f,%.2f,%.2f)" % (miss, n, cx, cy, cz))


def _require_pin(shape, cx, cy, cz):
    if not _inside(shape, cx, cy, cz):
        raise RuntimeError("pin missing at (%.2f,%.2f,%.2f)" % (cx, cy, cz))


def _flange_box(axis, cut, along, z0, length, thick, height):
    """法兰跨在切开面上。axis 是切开面法向。"""
    if axis == "x":
        return box(thick, length, height, cut - thick / 2.0, along - length / 2.0, z0)
    if axis == "y":
        return box(length, thick, height, along - length / 2.0, cut - thick / 2.0, z0)
    return box(length, thick, height, along - length / 2.0, cut - thick / 2.0, z0)


def add_floor_joint(shape, axis, cut, along, z0, pin_side):
    """底板/甲板法兰：销和 M3 都沿切开面法向，孔完全落在法兰半厚内。"""
    length, thick = 24.0, 22.0
    flange = _flange_box(axis, cut, along, z0, length, thick, FLANGE_H)
    shape = _solid(shape.fuse(flange))
    # 销、螺钉沿法兰长度方向错开
    pin_along = along - 6.0
    m3_along = along + 6.0
    zc = z0 + FLANGE_H / 2.0
    if axis == "x":
        pin_axis = (1.0, 0.0, 0.0) if pin_side > 0 else (-1.0, 0.0, 0.0)
        pin_origin = (cut - pin_side * PIN_ROOT, pin_along, zc)
        hole_origin = (cut - pin_side * 0.3, pin_along, zc)
        m3_origin = (cut - thick / 2.0 - 0.4, m3_along, zc)
        m3_axis = (1.0, 0.0, 0.0)
        pin_pt = (cut + pin_side * (PIN_LEN * 0.5), pin_along, zc)
        hole_pt = (cut + pin_side * 3.2, pin_along, zc)
        m3_pt = (cut + pin_side * 3.0, m3_along, zc)
        m3_wall_pt_axis = (1.0, 0.0, 0.0)
    else:
        pin_axis = (0.0, 1.0, 0.0) if pin_side > 0 else (0.0, -1.0, 0.0)
        pin_origin = (pin_along, cut - pin_side * PIN_ROOT, zc)
        hole_origin = (pin_along, cut - pin_side * 0.3, zc)
        m3_origin = (m3_along, cut - thick / 2.0 - 0.4, zc)
        m3_axis = (0.0, 1.0, 0.0)
        pin_pt = (pin_along, cut + pin_side * (PIN_LEN * 0.5), zc)
        hole_pt = (pin_along, cut + pin_side * 3.2, zc)
        m3_pt = (m3_along, cut + pin_side * 3.0, zc)
        m3_wall_pt_axis = (0.0, 1.0, 0.0)
    return {
        "shape": shape,
        "pin_axis": pin_axis,
        "pin_origin": pin_origin,
        "hole_origin": hole_origin,
        "hole_axis": pin_axis,
        "m3_origin": m3_origin,
        "m3_axis": m3_axis,
        "m3_h": thick + 0.8,
        "pin_pt": pin_pt,
        "hole_pt": hole_pt,
        "m3_pt": m3_pt,
        "m3_wall_axis": m3_wall_pt_axis,
        "pin_side": pin_side,
        "axis": axis,
        "cut": cut,
        "pin_along": pin_along,
        "m3_along": m3_along,
        "zc": zc,
    }


def _side_point(joint, along_key, dist):
    """Point inside this piece's half of the flange, dist mm off the cut."""
    cut = joint["cut"]
    axis = joint["axis"]
    # caller passes signed distance toward the piece
    if axis == "x":
        return (cut + dist, joint[along_key], joint["zc"])
    return (joint[along_key], cut + dist, joint["zc"])


def apply_joint_cut(piece, joint, owns_pin, piece_sign):
    """piece_sign: -1 if piece lies on the negative side of the cut, else +1."""
    if owns_pin:
        pin = _cyl_axis(PIN_R, PIN_ROOT + PIN_LEN, joint["pin_origin"], joint["pin_axis"])
        piece = _solid(piece.fuse(pin))
        # 销尖在对面，销根必须留在本侧
        root = _side_point(joint, "pin_along", piece_sign * 0.6)
        _require_pin(piece, *root)
        _require_pin(piece, *joint["pin_pt"])
    else:
        hole = _cyl_axis(PIN_HOLE_R, PIN_LEN + 1.0, joint["hole_origin"], joint["hole_axis"])
        piece = _solid(piece.cut(hole))
        hp = _side_point(joint, "pin_along", piece_sign * 3.2)
        _require_hole_wall(piece, hp[0], hp[1], hp[2], joint["hole_axis"], PIN_HOLE_R, wall=1.6)
    m3 = _cyl_axis(M3_R, joint["m3_h"], joint["m3_origin"], joint["m3_axis"])
    piece = _solid(piece.cut(m3))
    mp = _side_point(joint, "m3_along", piece_sign * 3.0)
    _require_hole_wall(piece, mp[0], mp[1], mp[2], joint["m3_wall_axis"], M3_R, wall=2.0)
    return piece


def _piece_owns_pin(piece_key, axis, pin_side):
    # pin_side > 0：销长在切开面正侧，负侧零件出销、正侧开孔
    if axis == "x":
        negative = piece_key.startswith("xn")
    else:
        negative = "_yn" in piece_key or piece_key.endswith("yn")
    if pin_side > 0:
        return negative
    return not negative


def split_quadrants(shape, xcut, ycut, prefix):
    out = {}
    for xg, xn in ((False, "xn"), (True, "xp")):
        for yg, yn in ((False, "yn"), (True, "yp")):
            key = "%s_%s_%s" % (prefix, xn, yn)
            piece = _solid(shape.common(_half("x", xcut, xg)).common(_half("y", ycut, yg)))
            out[key] = piece
    return out


def _vertex_span(shape):
    xs = [v.X for v in shape.Vertexes]
    ys = [v.Y for v in shape.Vertexes]
    return min(xs), max(xs), min(ys), max(ys)


def _attach_grid_joints(pieces, joints, xcut, ycut):
    for key, piece in list(pieces.items()):
        for joint in joints:
            axis = joint["axis"]
            cut = joint["cut"]
            xmin, xmax, ymin, ymax = _vertex_span(piece)
            # 用零件名判断所属半区。销伸出后顶点范围会离开切缝，不能再用 bbox 判断。
            side_x = key.split("_")[-2]
            side_y = key.split("_")[-1]
            if axis == "x":
                if not (ymin - 1.0 <= joint["pin_along"] <= ymax + 1.0):
                    continue
                piece_sign = -1 if side_x == "xn" else 1
                owns = (piece_sign < 0) if joint["pin_side"] > 0 else (piece_sign > 0)
            else:
                if not (xmin - 1.0 <= joint["pin_along"] <= xmax + 1.0):
                    continue
                piece_sign = -1 if side_y == "yn" else 1
                owns = (piece_sign < 0) if joint["pin_side"] > 0 else (piece_sign > 0)
            pieces[key] = apply_joint_cut(piece, joint, owns, piece_sign)
            piece = pieces[key]
    return pieces


def build_base_split():
    body = part_base.build()[0][1]
    joints = []
    # 竖切 x=-50：法兰放在 PCB 舱外侧
    for along, pin_side in ((-162.0, 1), (96.0, 1)):
        spec = add_floor_joint(body, "x", BASE_X, along, P.BASE_FLOOR_T, pin_side)
        body = spec["shape"]
        joints.append(spec)
    # 横切 y=40
    for along, pin_side in ((-128.0, 1), (100.0, 1)):
        spec = add_floor_joint(body, "y", BASE_Y, along, P.BASE_FLOOR_T, pin_side)
        body = spec["shape"]
        joints.append(spec)
    pieces = split_quadrants(body, BASE_X, BASE_Y, "base")
    return _attach_grid_joints(pieces, joints, BASE_X, BASE_Y)


def _dome_inner_r(z, lower=True):
    if lower and z < P.DOME_Z0:
        return P.DOME_SKIRT[0]
    r = P.DOME_A * math.sqrt(max(1e-9, 1.0 - ((z - P.DOME_Z0) / P.DOME_B) ** 2))
    return max(r - P.DOME_WALL, 8.0)


def add_dome_joint(shape, axis, cut, y_or_x, zc, pin_side, lower=True):
    """罩壳内侧法兰。沿切开面法向出销、开 M3 孔。"""
    length, thick, height = 22.0, 16.0, 14.0
    # 法兰贴在内壁：从内半径向内 thick
    if axis == "x":
        # 切开 x=cut，法兰沿 Y
        r = _dome_inner_r(zc, lower)
        # 取切开线与内壁交点的 Y 符号
        yy = y_or_x
        inward = -1.0 if yy > 0 else 1.0
        y0 = yy + inward * 1.0
        # 盒子：X 跨切开面，Y 向内，Z 居中
        x0 = cut - thick / 2.0
        if inward < 0:
            flange = box(thick, length, height, x0, y0 - length, zc - height / 2.0)
            pin_along_y = y0 - length / 2.0 - 5.0
            m3_along_y = y0 - length / 2.0 + 5.0
        else:
            flange = box(thick, length, height, x0, y0, zc - height / 2.0)
            pin_along_y = y0 + length / 2.0 - 5.0
            m3_along_y = y0 + length / 2.0 + 5.0
        shape = _solid(shape.fuse(flange))
        pin_axis = (1.0, 0.0, 0.0) if pin_side > 0 else (-1.0, 0.0, 0.0)
        joint = {
            "shape": shape,
            "axis": "x",
            "cut": cut,
            "pin_side": pin_side,
            "pin_axis": pin_axis,
            "pin_origin": (cut - pin_side * PIN_ROOT, pin_along_y, zc),
            "hole_origin": (cut - pin_side * 0.3, pin_along_y, zc),
            "hole_axis": pin_axis,
            "m3_origin": (cut - thick / 2.0 - 0.4, m3_along_y, zc),
            "m3_axis": (1.0, 0.0, 0.0),
            "m3_h": thick + 0.8,
            "pin_pt": (cut + pin_side * (PIN_LEN * 0.5), pin_along_y, zc),
            "hole_pt": (cut - pin_side * 3.0, pin_along_y, zc),
            "m3_pt": (cut + pin_side * 2.6, m3_along_y, zc),
            "m3_wall_axis": (1.0, 0.0, 0.0),
            "pin_along": pin_along_y,
            "m3_along": m3_along_y,
            "zc": zc,
        }
        return joint
    # axis == y
    xx = y_or_x
    inward = -1.0 if xx > 0 else 1.0
    x0 = xx + inward * 1.0
    yb = cut - thick / 2.0
    if inward < 0:
        flange = box(length, thick, height, x0 - length, yb, zc - height / 2.0)
        pin_along_x = x0 - length / 2.0 - 5.0
        m3_along_x = x0 - length / 2.0 + 5.0
    else:
        flange = box(length, thick, height, x0, yb, zc - height / 2.0)
        pin_along_x = x0 + length / 2.0 - 5.0
        m3_along_x = x0 + length / 2.0 + 5.0
    shape = _solid(shape.fuse(flange))
    pin_axis = (0.0, 1.0, 0.0) if pin_side > 0 else (0.0, -1.0, 0.0)
    return {
        "shape": shape,
        "axis": "y",
        "cut": cut,
        "pin_side": pin_side,
        "pin_axis": pin_axis,
        "pin_origin": (pin_along_x, cut - pin_side * PIN_ROOT, zc),
        "hole_origin": (pin_along_x, cut - pin_side * 0.3, zc),
        "hole_axis": pin_axis,
        "m3_origin": (m3_along_x, cut - thick / 2.0 - 0.4, zc),
        "m3_axis": (0.0, 1.0, 0.0),
        "m3_h": thick + 0.8,
        "pin_pt": (pin_along_x, cut + pin_side * (PIN_LEN * 0.5), zc),
        "hole_pt": (pin_along_x, cut - pin_side * 3.0, zc),
        "m3_pt": (m3_along_x, cut + pin_side * 2.6, zc),
        "m3_wall_axis": (0.0, 1.0, 0.0),
        "pin_along": pin_along_x,
        "m3_along": m3_along_x,
        "zc": zc,
    }


def _wall_hit(shape, axis, cut, sign, z):
    """在切开线上找罩壁内侧附近的点。"""
    if axis == "x":
        y = sign * 40.0
        last = None
        step = 1.0 if sign > 0 else -1.0
        while abs(y) < 190.0:
            if _inside(shape, cut, y, z):
                last = y
            elif last is not None:
                return last
            y += step
        return last
    x = sign * 40.0
    last = None
    step = 1.0 if sign > 0 else -1.0
    while abs(x) < 190.0:
        if _inside(shape, x, cut, z):
            last = x
        elif last is not None:
            return last
        x += step
    return last


def build_dome_lower_split():
    body = part_dome.build_lower()[0][1]
    joints = []
    for zc in (68.0, 128.0):
        for sign in (1.0, -1.0):
            hit = _wall_hit(body, "x", DOME_L_X, sign, zc)
            if hit is None:
                continue
            # 该交点必须落在对应 Y 半区，避免法兰骑在另一条切缝上
            if sign > 0 and hit < DOME_L_Y + 16.0:
                continue
            if sign < 0 and hit > DOME_L_Y - 16.0:
                continue
            spec = add_dome_joint(body, "x", DOME_L_X, hit, zc, 1, lower=True)
            body = spec["shape"]
            joints.append(spec)
        for sign in (1.0, -1.0):
            hit = _wall_hit(body, "y", DOME_L_Y, sign, zc)
            if hit is None:
                continue
            if sign > 0 and hit < DOME_L_X + 16.0:
                continue
            if sign < 0 and hit > DOME_L_X - 16.0:
                continue
            spec = add_dome_joint(body, "y", DOME_L_Y, hit, zc, 1, lower=True)
            body = spec["shape"]
            joints.append(spec)
    if len(joints) < 6:
        raise RuntimeError("dome_lower joints too few: %d" % len(joints))
    pieces = split_quadrants(body, DOME_L_X, DOME_L_Y, "dome_lower")
    return _attach_grid_joints(pieces, joints, DOME_L_X, DOME_L_Y)


def _cap_joint(ring, cap, az):
    """上罩水平分型。壳壁随高度内收，环法兰和盖法兰做成搭接块，销和 M3 落在重叠区。"""
    # 环壁 z210..218 约 r121..128；盖壁 z218..226 约 r111..121
    ring_pad = sector_pad(108.0, 127.5, az - 9.0, az + 9.0, DOME_U_Z - 8.0, 8.0)
    cap_pad = sector_pad(106.0, 119.2, az - 9.0, az + 9.0, DOME_U_Z, 8.0)
    ring = _solid(ring.fuse(ring_pad))
    cap = _solid(cap.fuse(cap_pad))
    px, py = polar(114.0, az)
    pin = cyl(PIN_R, PIN_ROOT + PIN_LEN, px, py, DOME_U_Z - PIN_ROOT)
    ring = _solid(ring.fuse(pin))
    if len(ring.Solids) != 1:
        raise RuntimeError("cap pin pad not fused to ring at az %.1f" % az)
    hole = cyl(PIN_HOLE_R, PIN_LEN + 1.2, px, py, DOME_U_Z - 0.3)
    cap = _solid(cap.cut(hole))
    _require_pin(ring, px, py, DOME_U_Z + 3.0)
    _require_pin(ring, *polar(124.0, az), DOME_U_Z - 4.0)
    _require_hole_wall(cap, px, py, DOME_U_Z + 3.0, (0, 0, 1), PIN_HOLE_R, wall=1.6)
    mx, my = polar(114.0, az + 6.0)
    m3_ring = cyl(M3_R, 10.0, mx, my, DOME_U_Z - 9.0)
    m3_cap = cyl(M3_R, 10.0, mx, my, DOME_U_Z - 1.0)
    ring = _solid(ring.cut(m3_ring))
    cap = _solid(cap.cut(m3_cap))
    _require_hole_wall(ring, mx, my, DOME_U_Z - 4.0, (0, 0, 1), M3_R, wall=1.8)
    _require_hole_wall(cap, mx, my, DOME_U_Z + 4.0, (0, 0, 1), M3_R, wall=1.8)
    return ring, cap


def sector_pad(r_in, r_out, a0, a1, z0, h):
    from lib_geom import sector_solid
    return sector_solid(r_in, r_out, a0, a1, z0, h)


def build_dome_upper_split():
    body = part_dome.build_upper()[0][1]
    cap = _solid(body.common(_half("z", DOME_U_Z, True)))
    ring = _solid(body.common(_half("z", DOME_U_Z, False)))
    for az in (45.0, 135.0, 225.0, 315.0):
        ring, cap = _cap_joint(ring, cap, az)
    joints = []
    for zc in (168.0, 200.0):
        for sign in (1.0, -1.0):
            hit = _wall_hit(ring, "x", DOME_U_X, sign, zc)
            if hit is None:
                continue
            if sign > 0 and hit < DOME_U_Y + 16.0:
                continue
            if sign < 0 and hit > DOME_U_Y - 16.0:
                continue
            spec = add_dome_joint(ring, "x", DOME_U_X, hit, zc, 1, lower=False)
            ring = spec["shape"]
            joints.append(spec)
        for sign in (1.0, -1.0):
            hit = _wall_hit(ring, "y", DOME_U_Y, sign, zc)
            if hit is None:
                continue
            if sign > 0 and hit < DOME_U_X + 16.0:
                continue
            if sign < 0 and hit > DOME_U_X - 16.0:
                continue
            spec = add_dome_joint(ring, "y", DOME_U_Y, hit, zc, 1, lower=False)
            ring = spec["shape"]
            joints.append(spec)
    if len(joints) < 6:
        raise RuntimeError("dome_upper ring joints too few: %d" % len(joints))
    pieces = split_quadrants(ring, DOME_U_X, DOME_U_Y, "dome_upper")
    pieces = _attach_grid_joints(pieces, joints, DOME_U_X, DOME_U_Y)
    pieces["dome_upper_cap"] = cap
    return pieces


def build_deck_split():
    body = part_service_deck.build()[0][1]
    joints = []
    # 料仓法兰搁在甲板顶面 r29..79，顶面法兰会顶到料仓。接合改到甲板底面。
    # 甲板环 r71..85 在转子夹板 Ø110 之外，底面下方是空档。
    z0 = P.DECK_Z0 - FLANGE_H
    # 切缝上的实体点：圆环 r≈82
    stations = [
        ("x", DECK_X, -80.0, 1),
        ("x", DECK_X, 78.0, 1),
        ("y", DECK_Y, -80.0, 1),
        ("y", DECK_Y, 74.0, 1),
    ]
    for axis, cut, along, pin_side in stations:
        spec = add_floor_joint(body, axis, cut, along, z0, pin_side)
        body = spec["shape"]
        joints.append(spec)
    pieces = split_quadrants(body, DECK_X, DECK_Y, "service_deck")
    return _attach_grid_joints(pieces, joints, DECK_X, DECK_Y)


def build():
    out = []
    for group in (build_base_split(), build_dome_lower_split(),
                  build_dome_upper_split(), build_deck_split()):
        for name in sorted(group):
            out.append((name, group[name]))
    return out
