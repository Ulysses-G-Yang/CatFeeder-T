#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Automated regression check for the v2 buck converter (U2 LM2596S-5.0 + D2 SS34 + L1)
polarity, cross-artifact netlist parity, physical copper connectivity, CPL, and Gerbers.

Usage: python3 pcb/pcb_check.py
"""
import csv
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist as NL  # noqa: E402
import gen_schematic as GS  # noqa: E402

CU_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")


def find_children(node, tag):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == tag]


def find_child(node, tag):
    for c in node[1:]:
        if isinstance(c, list) and c and c[0] == tag:
            return c
    return None


def unq(s):
    return GS.unq(s)


class DisjointSet:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb

    def connected(self, a, b):
        return self.find(a) == self.find(b)


def pt_seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_seg_dist(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2):
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)

    def on_seg(px, py, qx, qy, rx, ry):
        return (min(px, rx) - 1e-9 <= qx <= max(px, rx) + 1e-9
                and min(py, ry) - 1e-9 <= qy <= max(py, ry) + 1e-9)

    o1 = orient(ax1, ay1, ax2, ay2, bx1, by1)
    o2 = orient(ax1, ay1, ax2, ay2, bx2, by2)
    o3 = orient(bx1, by1, bx2, by2, ax1, ay1)
    o4 = orient(bx1, by1, bx2, by2, ax2, ay2)
    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and ((o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)):
        return 0.0
    if abs(o1) < 1e-9 and on_seg(ax1, ay1, bx1, by1, ax2, ay2):
        return 0.0
    if abs(o2) < 1e-9 and on_seg(ax1, ay1, bx2, by2, ax2, ay2):
        return 0.0
    if abs(o3) < 1e-9 and on_seg(bx1, by1, ax1, ay1, bx2, by2):
        return 0.0
    if abs(o4) < 1e-9 and on_seg(bx1, by1, ax2, ay2, bx2, by2):
        return 0.0
    return min(
        pt_seg_dist(ax1, ay1, bx1, by1, bx2, by2),
        pt_seg_dist(ax2, ay2, bx1, by1, bx2, by2),
        pt_seg_dist(bx1, by1, ax1, ay1, ax2, ay2),
        pt_seg_dist(bx2, by2, ax1, ay1, ax2, ay2),
    )


def pt_in_rect(px, py, cx, cy, hx, hy, margin=0.0):
    return abs(px - cx) <= hx + margin and abs(py - cy) <= hy + margin


def seg_hits_rect(x1, y1, x2, y2, cx, cy, hx, hy, margin=0.0):
    if pt_in_rect(x1, y1, cx, cy, hx, hy, margin) or pt_in_rect(x2, y2, cx, cy, hx, hy, margin):
        return True
    corners = [
        (cx - hx - margin, cy - hy - margin),
        (cx + hx + margin, cy - hy - margin),
        (cx + hx + margin, cy + hy + margin),
        (cx - hx - margin, cy + hy + margin),
    ]
    for (p1, p2) in zip(corners, corners[1:] + corners[:1]):
        if seg_seg_dist(x1, y1, x2, y2, p1[0], p1[1], p2[0], p2[1]) <= 1e-6:
            return True
    return False


def pt_in_poly(px, py, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > py) != (y2 > py)) and (px < (x2 - x1) * (py - y1) / (y2 - y1) + x1):
            inside = not inside
    return inside


def check_generators(errors):
    by_ref = {c["ref"]: c for c in NL.COMPS}
    d2_pins = dict(by_ref["D2"]["pins"])
    d1_pins = dict(by_ref["D1"]["pins"])
    u2_pins = dict(by_ref["U2"]["pins"])
    l1_pins = dict(by_ref["L1"]["pins"])

    if d2_pins != {"A": "GND", "K": "SW"}:
        errors.append(f"netlist.py D2 pins expected {{'A': 'GND', 'K': 'SW'}}, got {d2_pins}")
    if d1_pins != {"A": "12V_F", "K": "12V_P"}:
        errors.append(f"netlist.py D1 pins expected {{'A': '12V_F', 'K': '12V_P'}}, got {d1_pins}")
    if u2_pins.get("VIN") != "12V_P" or u2_pins.get("OUT") != "SW" or u2_pins.get("GND") != "GND":
        errors.append(f"netlist.py U2 pins unexpected: {u2_pins}")
    if l1_pins != {1: "SW", 2: "+5V"}:
        errors.append(f"netlist.py L1 pins expected {{1: 'SW', 2: '+5V'}}, got {l1_pins}")

    gb_txt = open(os.path.join(HERE, "gen_board.py"), encoding="utf-8").read()
    if '"D_Schottky": {"A": "1", "K": "2"}' in gb_txt:
        errors.append("gen_board.py still maps D_Schottky A->1, K->2 (reversed)")
    if '"D_Schottky": {"K": "1", "A": "2"}' not in gb_txt:
        errors.append("gen_board.py missing D_Schottky K->1, A->2 mapping")


def check_schematic(errors):
    sch_path = os.path.join(HERE, "kicad", "design.kicad_sch")
    root = GS.parse(open(sch_path, encoding="utf-8").read())[0]
    lib_sec = find_child(root, "lib_symbols")
    lib_pins = {}
    for sym in find_children(lib_sec, "symbol"):
        lib_pins[unq(sym[1])] = GS.pins_of(sym)

    # Wire endpoint graph and net labels at coordinates
    wires = []
    pt_nets = {}
    comp_syms = {}

    def kpt(x, y):
        return (round(x, 2), round(y, 2))

    for item in root[1:]:
        if not isinstance(item, list) or not item:
            continue
        if item[0] == "wire":
            pts = find_child(item, "pts")
            xys = [c for c in pts[1:] if isinstance(c, list) and c[0] == "xy"]
            if len(xys) >= 2:
                wires.append((kpt(float(xys[0][1]), float(xys[0][2])),
                              kpt(float(xys[-1][1]), float(xys[-1][2]))))
        elif item[0] == "global_label":
            at = find_child(item, "at")
            pt_nets[kpt(float(at[1]), float(at[2]))] = unq(item[1])
        elif item[0] == "symbol":
            lib_id = unq(find_child(item, "lib_id")[1])
            at = find_child(item, "at")
            sx, sy = float(at[1]), float(at[2])
            props = {unq(p[1]): unq(p[2]) for p in find_children(item, "property")}
            ref = props.get("Reference", "")
            if lib_id.startswith("catfeeder:") and ref.startswith("#PWR"):
                val = props.get("Value", "")
                if val != "PWR_FLAG":
                    pt_nets[kpt(sx, sy)] = val
            else:
                comp_syms[ref] = (lib_id, sx, sy)

    adj = {}
    for a, b in wires:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)

    def resolve_pin_net(ref, pin_num):
        lib_id, sx, sy = comp_syms[ref]
        p = next(p for p in lib_pins[lib_id] if p[0] == str(pin_num))
        start = kpt(sx + p[2], sy - p[3])
        seen = {start}
        stack = [start]
        found = set()
        while stack:
            cur = stack.pop()
            if cur in pt_nets:
                found.add(pt_nets[cur])
            for nxt in adj.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return found

    expected = [
        ("D2", "1", {"SW"}),   # Pin 1 = K (cathode)
        ("D2", "2", {"GND"}),  # Pin 2 = A (anode)
        ("D1", "1", {"12V_P"}),
        ("D1", "2", {"12V_F"}),
        ("U2", "1", {"12V_P"}),
        ("U2", "2", {"SW"}),
        ("U2", "3", {"GND"}),
        ("L1", "1", {"SW"}),
        ("L1", "2", {"+5V"}),
    ]
    for ref, pin, exp in expected:
        got = resolve_pin_net(ref, pin)
        if got != exp:
            errors.append(f"design.kicad_sch {ref} pin {pin} expected net {exp}, got {got}")


def check_netlist_file(errors):
    net_path = os.path.join(HERE, "kicad", "design.net")
    root = GS.parse(open(net_path, encoding="utf-8").read())[0]
    nets_sec = find_child(root, "nets")
    net_nodes = {}
    pin_funcs = {}
    for net in find_children(nets_sec, "net"):
        nm = unq(find_child(net, "name")[1])
        nodes = set()
        for nd in find_children(net, "node"):
            r = unq(find_child(nd, "ref")[1])
            p = unq(find_child(nd, "pin")[1])
            pf = find_child(nd, "pinfunction")
            nodes.add((r, p))
            if pf:
                pin_funcs[(r, p)] = unq(pf[1])
        net_nodes[nm] = nodes

    sw = net_nodes.get("SW", set())
    gnd = net_nodes.get("GND", set())
    if sw != {("D2", "1"), ("L1", "1"), ("U2", "2")}:
        errors.append(f"design.net SW nodes expected {{('D2','1'),('L1','1'),('U2','2')}}, got {sw}")
    if ("D2", "2") not in gnd or ("U2", "3") not in gnd or ("D2", "1") in gnd:
        errors.append("design.net GND nodes do not contain D2 pin 2 + U2 pin 3 (or contain D2 pin 1)")
    if not pin_funcs.get(("D2", "1"), "").startswith("K"):
        errors.append(f"design.net D2 pin 1 expected K cathode pinfunction, got {pin_funcs.get(('D2', '1'))!r}")
    if not pin_funcs.get(("D2", "2"), "").startswith("A"):
        errors.append(f"design.net D2 pin 2 expected A anode pinfunction, got {pin_funcs.get(('D2', '2'))!r}")


def check_pcb_and_copper(errors):
    pcb_path = os.path.join(HERE, "kicad", "board.kicad_pcb")
    root = GS.parse(open(pcb_path, encoding="utf-8").read())[0]

    # Collect copper primitives: pads, track segments, vias, and filled zone polygons
    pads = []       # dict(ref, num, net, x, y, hx, hy, layers)
    segs = []       # dict(x1, y1, x2, y2, w, layer, net)
    vias = []       # dict(x, y, r, drill, layers, net)
    polys = []      # dict(layer, net, pts, bbox)
    fp_meta = {}    # ref -> (x, y, rot_deg, layer)

    for item in root[1:]:
        if not isinstance(item, list) or not item:
            continue
        tag = item[0]
        if tag == "footprint":
            fp_layer = unq(find_child(item, "layer")[1])
            at = find_child(item, "at")
            fx, fy = float(at[1]), float(at[2])
            frot = float(at[3]) if len(at) > 3 else 0.0
            ref = ""
            for p in find_children(item, "property"):
                if unq(p[1]) == "Reference":
                    ref = unq(p[2])
                    break
            fp_meta[ref] = (fx, fy, frot, fp_layer)
            th = math.radians(frot)
            # KiCad PCB coordinates are Y-down; positive footprint angle rotates CCW (Wait: in KiCad PCB Y-down,
            # local (dx, dy) transforms by (cx + dx*cos(-th) - dy*sin(-th), cy + dx*sin(-th) + dy*cos(-th))).
            ct, st = math.cos(-th), math.sin(-th)
            for pd in find_children(item, "pad"):
                pnum = unq(pd[1])
                pat = find_child(pd, "at")
                dx, dy = float(pat[1]), float(pat[2])
                prot = float(pat[3]) if len(pat) > 3 else frot
                psz = find_child(pd, "size")
                sx, sy = float(psz[1]), float(psz[2])
                play = [unq(x) for x in find_child(pd, "layers")[1:]]
                cu_set = set()
                for lyr in play:
                    if lyr == "*.Cu":
                        cu_set.update(CU_LAYERS)
                    elif lyr in CU_LAYERS:
                        cu_set.add(lyr)
                if not cu_set:
                    continue
                pnet_node = find_child(pd, "net")
                pnet = unq(pnet_node[-1]) if pnet_node else ""
                wx = fx + dx * ct - dy * st
                wy = fy + dx * st + dy * ct
                if round(prot) % 180 != 0:
                    hx, hy = sy / 2.0, sx / 2.0
                else:
                    hx, hy = sx / 2.0, sy / 2.0
                pads.append(dict(ref=ref, num=pnum, net=pnet, x=wx, y=wy, hx=hx, hy=hy, layers=cu_set))
        elif tag == "segment":
            st_ = find_child(item, "start")
            en_ = find_child(item, "end")
            w_ = float(find_child(item, "width")[1])
            lyr = unq(find_child(item, "layer")[1])
            nnode = find_child(item, "net")
            snet = unq(nnode[-1]) if nnode else ""
            if lyr in CU_LAYERS:
                segs.append(dict(x1=float(st_[1]), y1=float(st_[2]),
                                 x2=float(en_[1]), y2=float(en_[2]),
                                 w=w_, layer=lyr, net=snet))
        elif tag == "via":
            at = find_child(item, "at")
            sz = float(find_child(item, "size")[1])
            drl_node = find_child(item, "drill")
            drl = float(drl_node[1]) if drl_node else 0.3
            lyrs = [unq(x) for x in find_child(item, "layers")[1:]]
            if set(lyrs) == {"F.Cu", "B.Cu"}:
                cu_set = set(CU_LAYERS)
            else:
                cu_set = set(lyrs) & set(CU_LAYERS)
            nnode = find_child(item, "net")
            vnet = unq(nnode[-1]) if nnode else ""
            vias.append(dict(x=float(at[1]), y=float(at[2]), r=sz / 2.0, drill=drl, layers=cu_set, net=vnet))
        elif tag == "zone":
            if find_child(item, "keepout") is not None:
                continue
            znet_node = find_child(item, "net_name")
            znet = unq(znet_node[1]) if znet_node else ""
            for fp in find_children(item, "filled_polygon"):
                lyr = unq(find_child(fp, "layer")[1])
                if lyr not in CU_LAYERS:
                    continue
                pts_node = find_child(fp, "pts")
                pts = [(float(c[1]), float(c[2])) for c in pts_node[1:] if isinstance(c, list) and c[0] == "xy"]
                if len(pts) >= 3:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                    polys.append(dict(layer=lyr, net=znet, pts=pts,
                                      bbox=(min(xs), min(ys), max(xs), max(ys))))

    # 1) Check D2 footprint orientation and pad world positions / assigned pad nets
    if "D2" not in fp_meta:
        errors.append("board.kicad_pcb missing footprint D2")
        return fp_meta, pads
    d2_fx, d2_fy, d2_rot, _ = fp_meta["D2"]
    if round(d2_rot) % 360 != 270:
        errors.append(f"board.kicad_pcb D2 rotation expected -90/270 deg, got {d2_rot}")

    pad_idx = {}
    for idx, p in enumerate(pads):
        pad_idx.setdefault((p["ref"], p["num"]), []).append(idx)

    def require_pad(ref, num, exp_net, exp_xy=None):
        idxs = pad_idx.get((ref, num), [])
        if not idxs:
            errors.append(f"board.kicad_pcb missing pad {ref}.{num}")
            return None
        p = pads[idxs[0]]
        if p["net"] != exp_net:
            errors.append(f"board.kicad_pcb pad {ref}.{num} net expected {exp_net!r}, got {p['net']!r}")
        if exp_xy and math.hypot(p["x"] - exp_xy[0], p["y"] - exp_xy[1]) > 0.02:
            errors.append(f"board.kicad_pcb pad {ref}.{num} pos expected {exp_xy}, got ({p['x']:.4f}, {p['y']:.4f})")
        return idxs[0]

    i_d2_k = require_pad("D2", "1", "SW", (57.8, 72.0))
    i_d2_a = require_pad("D2", "2", "GND", (57.8, 76.0))
    i_u2_vin = require_pad("U2", "1", "12V_P")
    i_u2_out = require_pad("U2", "2", "SW")
    i_u2_gnd = require_pad("U2", "3", "GND")
    i_u2_fb = require_pad("U2", "4", "+5V")
    i_l1_1 = require_pad("L1", "1", "SW")
    i_l1_2 = require_pad("L1", "2", "+5V")
    i_d1_k = require_pad("D1", "1", "12V_P")
    i_d1_a = require_pad("D1", "2", "12V_F")
    i_j2_gnd = require_pad("J2", "2", "GND")
    i_c4_gnd = require_pad("C4", "2", "GND")

    # 2) Build actual physical copper connectivity graph purely from geometry
    n_pads = len(pads)
    n_segs = len(segs)
    n_vias = len(vias)
    n_polys = len(polys)
    off_seg = n_pads
    off_via = off_seg + n_segs
    off_poly = off_via + n_vias
    dsu = DisjointSet(off_poly + n_polys)

    # Pad <-> Seg
    for pi, p in enumerate(pads):
        for si, s in enumerate(segs):
            if s["layer"] in p["layers"]:
                if seg_hits_rect(s["x1"], s["y1"], s["x2"], s["y2"],
                                 p["x"], p["y"], p["hx"], p["hy"], s["w"] / 2.0 + 1e-4):
                    dsu.union(pi, off_seg + si)

    # Pad <-> Via
    for pi, p in enumerate(pads):
        for vi, v in enumerate(vias):
            if p["layers"] & v["layers"]:
                if pt_in_rect(v["x"], v["y"], p["x"], p["y"], p["hx"], p["hy"], v["r"] + 1e-4):
                    dsu.union(pi, off_via + vi)

    # Seg <-> Seg (same layer)
    by_layer_segs = {lyr: [] for lyr in CU_LAYERS}
    for si, s in enumerate(segs):
        by_layer_segs[s["layer"]].append((si, s))
    for lyr, lst in by_layer_segs.items():
        for i in range(len(lst)):
            si1, s1 = lst[i]
            x1a, x1b = min(s1["x1"], s1["x2"]), max(s1["x1"], s1["x2"])
            y1a, y1b = min(s1["y1"], s1["y2"]), max(s1["y1"], s1["y2"])
            for j in range(i + 1, len(lst)):
                si2, s2 = lst[j]
                thr = (s1["w"] + s2["w"]) / 2.0 + 1e-4
                if max(x1a, min(s2["x1"], s2["x2"])) > min(x1b, max(s2["x1"], s2["x2"])) + thr:
                    continue
                if max(y1a, min(s2["y1"], s2["y2"])) > min(y1b, max(s2["y1"], s2["y2"])) + thr:
                    continue
                if seg_seg_dist(s1["x1"], s1["y1"], s1["x2"], s1["y2"],
                                s2["x1"], s2["y1"], s2["x2"], s2["y2"]) <= thr:
                    dsu.union(off_seg + si1, off_seg + si2)

    # Via <-> Seg
    for vi, v in enumerate(vias):
        for lyr in v["layers"]:
            for si, s in by_layer_segs[lyr]:
                if pt_seg_dist(v["x"], v["y"], s["x1"], s["y1"], s["x2"], s["y2"]) <= v["r"] + s["w"] / 2.0 + 1e-4:
                    dsu.union(off_via + vi, off_seg + si)

    # Zone filled_polygon <-> Via / Pad / Seg
    for zi, z in enumerate(polys):
        bx0, by0, bx1, by1 = z["bbox"]
        lyr = z["layer"]
        for vi, v in enumerate(vias):
            if lyr in v["layers"] and bx0 - v["r"] <= v["x"] <= bx1 + v["r"] and by0 - v["r"] <= v["y"] <= by1 + v["r"]:
                # Check center or cardinal points on annular ring (since zone thermal cutouts may leave hole center open)
                ring_r = (v["r"] + v["drill"] / 2.0) / 2.0
                samples = [(v["x"], v["y"]),
                           (v["x"] + ring_r, v["y"]), (v["x"] - ring_r, v["y"]),
                           (v["x"], v["y"] + ring_r), (v["x"], v["y"] - ring_r)]
                if (any(pt_in_poly(sx, sy, z["pts"]) for sx, sy in samples)
                        or any(math.hypot(vx - v["x"], vy - v["y"]) <= v["r"] + 1e-4 for vx, vy in z["pts"])):
                    dsu.union(off_poly + zi, off_via + vi)
        for pi, p in enumerate(pads):
            if lyr in p["layers"] and bx0 - p["hx"] <= p["x"] <= bx1 + p["hx"] and by0 - p["hy"] <= p["y"] <= by1 + p["hy"]:
                samples = [(p["x"], p["y"]),
                           (p["x"] + p["hx"] * 0.8, p["y"]), (p["x"] - p["hx"] * 0.8, p["y"]),
                           (p["x"], p["y"] + p["hy"] * 0.8), (p["x"], p["y"] - p["hy"] * 0.8)]
                if (any(pt_in_poly(sx, sy, z["pts"]) for sx, sy in samples)
                        or any(pt_in_rect(vx, vy, p["x"], p["y"], p["hx"], p["hy"], 1e-4) for vx, vy in z["pts"])):
                    dsu.union(off_poly + zi, pi)

    if None not in (i_d2_k, i_d2_a, i_u2_out, i_l1_1, i_u2_gnd, i_j2_gnd, i_c4_gnd, i_u2_vin, i_l1_2):
        if not dsu.connected(i_d2_k, i_u2_out):
            errors.append("Physical copper FAIL: D2 pad 1 (K) is NOT connected to U2 pad 2 (OUT)")
        if not dsu.connected(i_d2_k, i_l1_1):
            errors.append("Physical copper FAIL: D2 pad 1 (K) is NOT connected to L1 pad 1 (SW)")
        if not dsu.connected(i_d2_a, i_u2_gnd):
            errors.append("Physical copper FAIL: D2 pad 2 (A) is NOT connected to U2 pad 3 (GND)")
        if not dsu.connected(i_d2_a, i_j2_gnd):
            errors.append("Physical copper FAIL: D2 pad 2 (A) is NOT connected to J2 pad 2 (GND)")
        if not dsu.connected(i_d2_a, i_c4_gnd):
            errors.append("Physical copper FAIL: D2 pad 2 (A) is NOT connected to C4 pad 2 (GND)")
        if dsu.connected(i_d2_k, i_d2_a):
            errors.append("Physical copper SHORT: D2 pad 1 (SW) is shorted to D2 pad 2 (GND)")
        if dsu.connected(i_d2_k, i_u2_vin):
            errors.append("Physical copper SHORT: D2 pad 1 (SW) is shorted to U2 pad 1 (12V_P)")
        if dsu.connected(i_d2_k, i_l1_2):
            errors.append("Physical copper SHORT: D2 pad 1 (SW) is shorted to L1 pad 2 (+5V)")
        if i_d1_k is not None and i_d1_a is not None and not dsu.connected(i_d1_k, i_u2_vin):
            errors.append("Physical copper FAIL: D1 pad 1 (K) is NOT connected to U2 pad 1 (VIN)")

    return fp_meta, pads


def check_fabrication_outputs(errors, fp_meta):
    # 1) CPL check
    cpl_path = os.path.join(HERE, "cpl.csv")
    rows = {r["Ref"]: r for r in csv.DictReader(open(cpl_path, encoding="utf-8"))}
    if "D2" not in rows:
        errors.append("cpl.csv missing D2 row")
    else:
        r = rows["D2"]
        px, py, rot = float(r["PosX"]), float(r["PosY"]), float(r["Rot"])
        fx, fy, frot, _ = fp_meta["D2"]
        if math.hypot(px - fx, (-py) - fy) > 1e-3:
            errors.append(f"cpl.csv D2 position ({px}, {py}) mismatches PCB ({fx}, {-fy})")
        if round(rot) % 360 != round(frot) % 360 or round(rot) % 360 != 270:
            errors.append(f"cpl.csv D2 rotation expected -90/270 deg, got {rot}")

    # 2) Gerber X2 F.Cu pad-to-net flash check for D2
    fcu_path = os.path.join(HERE, "gerber", "board-F_Cu.gbr")
    cur_pad = None
    cur_net = None
    d2_flashes = {}
    for line in open(fcu_path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("%TO.P,D2,"):
            cur_pad = line.split(",")[2].rstrip("*%")
        elif line.startswith("%TO.") and not line.startswith("%TO.N,"):
            if line.startswith("%TO.P,"):
                cur_pad = None
        elif line.startswith("%TO.N,"):
            cur_net = line[6:].rstrip("*%")
        elif line == "%TD*%":
            cur_pad = None
            cur_net = None
        elif cur_pad and line.endswith("D03*"):
            m = re.match(r"^X(-?\d+)Y(-?\d+)D03\*$", line)
            if m:
                d2_flashes[cur_pad] = (cur_net, int(m.group(1)) / 1e6, int(m.group(2)) / 1e6)

    if d2_flashes.get("1") != ("SW", 57.8, -72.0):
        errors.append(f"board-F_Cu.gbr D2 pad 1 expected ('SW', 57.8, -72.0), got {d2_flashes.get('1')}")
    if d2_flashes.get("2") != ("GND", 57.8, -76.0):
        errors.append(f"board-F_Cu.gbr D2 pad 2 expected ('GND', 57.8, -76.0), got {d2_flashes.get('2')}")

    # 3) F.Silkscreen cathode marker check (must wrap around Y=-70.49 SW end, not Y=-77.51 GND end)
    fsilk = open(os.path.join(HERE, "gerber", "board-F_Silkscreen.gbr"), encoding="utf-8").read()
    if "X56150000Y-70490000" not in fsilk or "X59450000Y-70490000" not in fsilk:
        errors.append("board-F_Silkscreen.gbr missing D2 cathode silkscreen bar at SW end (Y=-70.49 mm)")
    if "Y-77510000" in fsilk:
        errors.append("board-F_Silkscreen.gbr still contains old D2 cathode silkscreen bar at GND end (Y=-77.51 mm)")


def main():
    errors = []
    check_generators(errors)
    check_schematic(errors)
    check_netlist_file(errors)
    fp_meta, _ = check_pcb_and_copper(errors)
    if fp_meta:
        check_fabrication_outputs(errors, fp_meta)

    if errors:
        for e in errors:
            print("FAIL:", e)
        print(f"\nPCB CHECK: FAILED ({len(errors)} error(s))")
        return 1

    print("OK   generators:   netlist.py D2=(A:GND, K:SW) + gen_board.py D_Schottky=(K:1, A:2)")
    print("OK   schematic:    design.kicad_sch D2.1(K)=SW, D2.2(A)=GND, U2.2(OUT)=SW, L1.1=SW, L1.2=+5V")
    print("OK   netlist:      design.net SW={D2.1(K_1), U2.2(OUT_2), L1.1}, GND includes {D2.2(A_2), U2.3}")
    print("OK   pcb & copper: board.kicad_pcb D2@(57.8,74.0,-90) pad1(K)=SW@(57.8,72.0), pad2(A)=GND@(57.8,76.0); physical copper verified")
    print("OK   fabrication:  cpl.csv D2 Rot=-90, board-F_Cu.gbr D2.1=SW/D2.2=GND, board-F_Silkscreen.gbr cathode on SW end")
    print("\nPCB CHECK: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
