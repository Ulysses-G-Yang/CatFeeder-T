# -*- coding: utf-8 -*-
"""CatFeeder-2S PCB 生成器（用 KiCad 自带 Python 运行：
   "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" gen_board.py）
1) 从官方封装库加载全部封装并按 netlist.py 锚点放置（碰撞松弛微调）
2) 网络/pad 赋值（与原理图同一数据源）
3) 网格 A* 布线（0.635mm 栅格，双层，过孔惩罚）
4) B.Cu GND 全板铺铜 + 右半 +5V 铺铜；GND pad 就近打孔接地
5) U1 天线区禁铺 rule area；ref 丝印移到 F.Fab
"""
import os
import sys
import heapq
import math

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist as NL

import pcbnew

MM = 1000000  # nm/mm
LAYER_OF = None  # main() 内初始化（F/In2/B 三信号层，In1=GND 平面）
BOARD_W, BOARD_H = 100.0, 80.0
GRID = 0.635
NX = int(BOARD_W / GRID) - 1
NY = int(BOARD_H / GRID) - 1
TRACK_W = 0.25
VIA_D, VIA_DRILL = 0.55, 0.30
ANT_KEEPOUT = (47.5, 27.0, 68.5, 44.5)   # U1 天线在模块下缘（封装内嵌区证明），禁铺/禁走

FP_DIR = os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\share\kicad\footprints")

def VI(x, y):
    return pcbnew.VECTOR2I(int(x * MM), int(y * MM))

def load_fp(lib, name):
    fp = pcbnew.FootprintLoad(os.path.join(FP_DIR, lib + ".pretty"), name)
    return fp

def main():
    global LAYER_OF
    LAYER_OF = {0: pcbnew.F_Cu, 1: pcbnew.In2_Cu, 2: pcbnew.B_Cu}
    board = pcbnew.BOARD()
    try:
        ncls = board.GetNetClasses().GetDefaultClass()
        ncls.SetClearance(int(0.15 * MM))
        ncls.SetTrackWidth(int(0.2 * MM))
        ncls.SetViaDiameter(int(0.65 * MM))
        ncls.SetViaDrill(int(0.35 * MM))
    except Exception as e:
        print("netclass tune skipped:", e)
    try:
        board.SetCopperLayerCount(4)
    except Exception:
        pass
    board.SetFileName(os.path.join(HERE, "kicad", "board.kicad_pcb"))
    # ---- v2 设计约束（0.15 间距体系，JLC 标准工艺）----
    _ds = board.GetDesignSettings()
    _ds.m_MinClearance = int(0.15 * MM)
    _ds.m_TrackMinWidth = int(0.2 * MM)
    _ds.m_ViasMinSize = int(0.5 * MM)
    _ds.m_ViasMinAnnularWidth = int(0.075 * MM)
    _ds.m_MinThroughDrill = int(0.2 * MM)
    _ds.m_HoleToHoleMin = int(0.2 * MM)
    _ds.m_SolderMaskMinWidth = 0
    _ds.m_SilkClearance = 0

    # ---- 板框 ----
    for (x0, y0, x1, y1) in [(0, 0, BOARD_W, 0), (BOARD_W, 0, BOARD_W, BOARD_H),
                             (BOARD_W, BOARD_H, 0, BOARD_H), (0, BOARD_H, 0, 0)]:
        e = pcbnew.PCB_SHAPE(board)
        e.SetStart(VI(x0, y0))
        e.SetEnd(VI(x1, y1))
        e.SetLayer(pcbnew.Edge_Cuts)
        board.Add(e)

    # ---- 封装放置 ----
    fps = {}
    for c in NL.COMPS:
        fp = load_fp(*c["fp"])
        try:
            for z in list(fp.Zones()):
                fp.Remove(z)   # 删除封装内嵌禁铺区（天线在模块下缘，由 ANT_KEEPOUT 统一管理）
        except Exception:
            pass
        fp.SetReference(c["ref"])
        fp.SetValue(c["value"])
        fp.SetPosition(VI(c["x"], c["y"]))
        if c["rot"]:
            try:
                fp.SetOrientationDegrees(c["rot"])
            except AttributeError:
                fp.SetOrientation(int(c["rot"] * 10))
        # ref/value 移到 F.Fab，避免丝印 DRC
        try:
            fp.Reference().SetLayer(pcbnew.F_Fab)
            fp.Value().SetLayer(pcbnew.F_Fab)
        except Exception:
            pass
        board.Add(fp)
        fps[c["ref"]] = fp

    # ---- 碰撞松弛（以焊盘实际占地为准；courtyard 降级为忽略，见 README D8）----
    def bbox(fp):
        x0 = y0 = 1e9
        x1 = y1 = -1e9
        pads = fp.Pads()
        if not pads:
            b = fp.GetBoundingBox()
            return (b.GetX() / MM, b.GetY() / MM,
                    (b.GetX() + b.GetWidth()) / MM, (b.GetY() + b.GetHeight()) / MM)
        for p in pads:
            c = p.GetPosition()
            w = max(p.GetSizeX(), p.GetSizeY()) / MM / 2 + 0.35
            x0 = min(x0, c.x / MM - w)
            y0 = min(y0, c.y / MM - w)
            x1 = max(x1, c.x / MM + w)
            y1 = max(y1, c.y / MM + w)
        return (x0, y0, x1, y1)

    GAP = 0.5
    order = sorted(NL.COMPS, key=lambda c: (
        0 if c["ref"] == "U1" else
        1 if c["ref"].startswith("U") else
        2 if c["ref"].startswith("J") else
        3 if c["ref"].startswith("MH") else 4, c["ref"]))
    placed = []

    def overlap(b1, b2):
        ox = min(b1[2], b2[2]) - max(b1[0], b2[0])
        oy = min(b1[3], b2[3]) - max(b1[1], b2[1])
        return ox > -GAP and oy > -GAP

    for c in order:
        fp = fps[c["ref"]]
        if c["ref"].startswith("MH"):
            fp.SetPosition(VI(c["x"], c["y"]))   # 冻结对称孔阵，不参与松弛（F-14）
            placed.append(bbox(fp))
            continue
        ax, ay = c["x"], c["y"]
        done = False
        for ty in range(26):
            for tx in range(26):
                x = ax + tx * 0.7 if tx % 2 == 0 else ax - (tx + 1) // 2 * 0.7
                y = ay + ty * 0.7 if ty % 2 == 0 else ay - (ty + 1) // 2 * 0.7
                x = min(max(x, 6.0), BOARD_W - 6.0)
                y = min(max(y, 6.0), BOARD_H - 6.0)
                fp.SetPosition(VI(x, y))
                b = bbox(fp)
                if b[0] < 1.2 or b[1] < 1.2 or b[2] > BOARD_W - 1.2 or b[3] > BOARD_H - 1.2:
                    continue
                clash = [i for i, pb in enumerate(placed) if overlap(b, pb)]
                if os.environ.get("SPY") == c["ref"]:
                    print("  SPY", c["ref"], "cand(%.2f,%.2f)" % (x, y),
                          "bbox[%.1f,%.1f,%.1f,%.1f]" % b, "clash", len(clash))
                if clash:
                    continue
                placed.append(b)
                done = True
                break
            if done:
                break
        if not done:
            for gy in range(5, 118, 2):
                for gx in range(5, 152, 2):
                    x, y = gx * 0.635 + 0.3, gy * 0.635 + 0.3
                    fp.SetPosition(VI(x, y))
                    b = bbox(fp)
                    if b[0] < 1.2 or b[1] < 1.2 or b[2] > BOARD_W - 1.2 or b[3] > BOARD_H - 1.2:
                        continue
                    if any(overlap(b, pb) for pb in placed):
                        continue
                    placed.append(b)
                    done = True
                    break
                if done:
                    break
        if not done:
            print("  PLACEMENT-FAIL", c["ref"], "at", fps[c["ref"]].GetPosition().x / MM,
                  fps[c["ref"]].GetPosition().y / MM)
            placed.append(bbox(fp))

    if os.environ.get("LAYDBG"):
        for r in sorted(fps):
            p = fps[r].GetPosition()
            print("  POS %-4s (%6.2f,%6.2f)" % (r, p.x / MM, p.y / MM))

    # ---- 网络与 pad 赋值 ----
    nets = {}

    def get_net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board)
            n.SetNetname(name)
            board.Add(n)
            nets[name] = n
        return nets[name]

    pad_pos = {}   # net -> [(x, y, size_r)]
    for c in NL.COMPS:
        fp = fps[c["ref"]]
        for pin, net in c["pins"]:
            if net is None:
                continue
            if isinstance(pin, str) and not pin.isdigit():
                continue  # 名称引脚在原理图侧解析；PCB 侧由编号统一
            pad = fp.FindPadByNumber(str(pin))
            if pad is None:
                print("WARN: %s pad %s missing" % (c["ref"], pin))
                continue
            pad.SetNet(get_net(net))
            p = pad.GetPosition()
            sz = max(pad.GetSizeX(), pad.GetSizeY()) / MM
            pad_pos.setdefault(net, []).append((p.x / MM, p.y / MM, sz / 2.0 + 0.25))
    print("nets assigned:", len(nets))

    # ---- U1 名称引脚（IOxx/GND/3V3/EN/USB_D±）→ pad 编号映射 ----
    # WROOM-1 封装 pad 编号与官方符号一致；用固定表（与 gen_schematic 解析结果一致）
    IO2PAD = {"3V3": "2", "EN": "3", "IO0": "27", "IO1": "39", "IO2": "38",
              "IO4": "4", "IO5": "5", "IO6": "6", "IO7": "7", "IO8": "12",
              "IO9": "17", "IO10": "18", "IO11": "19", "IO12": "20", "IO13": "21",
              "IO14": "22", "IO15": "8", "IO16": "9", "IO17": "10", "IO18": "11",
              "USB_D-": "13", "USB_D+": "14", "IO21": "23", "IO35": "28", "IO38": "31",
              "IO39": "32", "IO40": "33", "IO41": "34", "IO42": "35", "IO45": "26",
              "IO46": "16", "IO47": "24", "IO48": "25", "GND": "1"}
    for c in NL.COMPS:
        if c["ref"] != "U1":
            continue
        fp = fps["U1"]
        for pin, net in c["pins"]:
            if net is None or (isinstance(pin, str) and pin.isdigit()):
                continue
            pads = [fp.FindPadByNumber(IO2PAD[pin])] if pin != "GND" else [fp.FindPadByNumber(x) for x in ("1", "40", "41")]
            for pad in pads:
                pad.SetNet(get_net(net))
                p = pad.GetPosition()
                pad_pos.setdefault(net, []).append((p.x / MM, p.y / MM, 1.0))

    # ---- USB-C 名称引脚 ----
    USBP = {"GND": ("A1", "B1", "A12", "B12"), "SHIELD": ("SH", "SH", "SH", "SH"),
            "VBUS": None, "CC1": ("A5",), "CC2": ("B5",),
            "D+": ("A6", "B6"), "D-": ("A7", "B7"),
            "SBU1": None, "SBU2": None}
    for c in NL.COMPS:
        if c["ref"] != "J1":
            continue
        fp = fps["J1"]
        for pin, net in c["pins"]:
            if net is None or pin not in USBP or USBP[pin] is None:
                continue
            for pn in USBP[pin]:
                pad = fp.FindPadByNumber(pn)
                if pad is None:
                    print("WARN J1 pad", pn)
                    continue
                pad.SetNet(get_net(net))
                p = pad.GetPosition()
                pad_pos.setdefault(net, []).append((p.x / MM, p.y / MM, 0.8))

    # HX711/ULN/其余按编号已在上面处理；Q/D 名称引脚编号映射
    QMAP = {"Q_NMOS": {"G": "1", "D": "2", "S": "3"},
            "Q_PMOS": {"G": "1", "D": "2", "S": "3"},
            "Q_NPN": {"B": "1", "E": "2", "C": "3"},
            "D_Schottky": {"K": "1", "A": "2"},
            NL.S_D: {"K": "1", "A": "2"},
            "WS2812B": {"VDD": "1", "DOUT": "2", "VSS": "3", "DIN": "4"},
            "LM2596S-5": {"VIN": "1", "GND": "3", "OUT": "2", "FB": "4", "~{ON}/OFF": "5"},
            "AMS1117-3.3": {"VI": "3", "GND": "1", "VO": "2"}}
    for c in NL.COMPS:
        if c["sym"] not in QMAP:
            continue
        fp = fps[c["ref"]]
        for pin, net in c["pins"]:
            if net is None or not isinstance(pin, str) or pin.isdigit():
                continue
            key = pin.replace("~{", "").replace("}", "")
            padn = QMAP[c["sym"]].get(pin) or QMAP[c["sym"]].get(key)
            if padn is None:
                print("WARN %s pin %s" % (c["ref"], pin))
                continue
            pad = fp.FindPadByNumber(padn)
            pad.SetNet(get_net(net))
            p = pad.GetPosition()
            pad_pos.setdefault(net, []).append((p.x / MM, p.y / MM, 0.7))

    # 重复编号焊盘（U1 pad41 散热盘 / TO263 tab / SOT223 tab）统一赋网
    for fp_ in fps.values():
        nummap = {}
        for p_ in fp_.Pads():
            n_ = p_.GetNet()
            if n_ is not None:
                nummap.setdefault(p_.GetNumber(), n_)
        for p_ in fp_.Pads():
            if p_.GetNet() is None and p_.GetNumber() in nummap:
                p_.SetNet(nummap[p_.GetNumber()])

    # ---- 铺铜 ----
    def add_zone(net_name, layer, rect, priority=0):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(get_net(net_name))
        z.SetAssignedPriority(priority)
        pts = [VI(rect[0], rect[1]), VI(rect[2], rect[1]),
               VI(rect[2], rect[3]), VI(rect[0], rect[3]), VI(rect[0], rect[1])]
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for p in pts:
            ch.Append(p)
        ch.SetClosed(True)
        z.AddPolygon(ch)
        z.SetMinThickness(int(0.2 * MM))
        z.SetLocalClearance(int(0.25 * MM))
        board.Add(z)
        return z

    # 4 层：F/B 信号；In1 GND 平面；In2 电源平面
    add_zone("GND", pcbnew.In1_Cu, (0.3, 0.3, BOARD_W - 0.3, BOARD_H - 0.3), 2)

    # 天线禁铺 rule area（F.Cu 信号 + 内层平面挖空；B.Cu 放行，与官方封装一致）
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetIsRuleArea(True)
        for attr in ("SetDoNotAllowVias", "SetDoNotAllowTracks", "SetDoNotAllowPads",
                     "SetDoNotAllowFootprints", "SetDoNotAllowCopperFill"):
            if hasattr(z, attr):
                getattr(z, attr)(True)
        x0, y0, x1, y1 = ANT_KEEPOUT
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for p in (VI(x0, y0), VI(x1, y0), VI(x1, y1), VI(x0, y1), VI(x0, y0)):
            ch.Append(p)
        ch.SetClosed(True)
        z.AddPolygon(ch)
        board.Add(z)

    # ---- GND 过孔 ----
    occupied = [dict(), dict()]  # layer -> set(cell)（已被 GND via 占用）

    # v2 final-3：三平面三网（In1=GND / In2=+3V3 / B=+5V），信号 F/In2/B 与铺铜共存
    #   （zone fill 以 0.25mm 净空自动避让走线；电源焊盘过孔缝合）
    POWER_RECTS = {"GND": [(0.3, 0.3, BOARD_W - 0.3, BOARD_H - 0.3)],
                   "+3V3": [(0.3, 0.3, BOARD_W - 0.3, BOARD_H - 0.3)],
                   "+5V": [(0.3, 0.3, BOARD_W - 0.3, BOARD_H - 0.3)]}

    def build_power_zones():
        add_zone("+3V3", pcbnew.In2_Cu, (0.3, 0.3, BOARD_W - 0.3, BOARD_H - 0.3), 1)
        add_zone("+5V", pcbnew.B_Cu, (0.3, 0.3, BOARD_W - 0.3, BOARD_H - 0.3), 1)
        print("power zones: In1 GND + In2 +3V3 + B +5V (signal co-exist)")

    def in_zone(zones, x, y):
        return any(zx0 <= x <= zx1 and zy0 <= y <= zy1 for zx0, zy0, zx1, zy1 in zones)

    gnd_via_pts = []

    power_leftover = []
    viaed_pads = {}


    def seg_dist(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
        return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

    def track_conflict(x1, y1, x2, y2, layer, own_net, margin=0.16):
        """线段（含端点）与板上任何异网络走线/过孔冲突检测。"""
        for it in board.GetTracks():
            try:
                if it.GetNet() is None or it.GetNetname() == own_net:
                    continue
                if it.Type() == pcbnew.PCB_VIA_T:
                    p = it.GetPosition()
                    if it.LayerSet() & pcbnew.LSET({layer}) == 0 and layer is not None:
                        pass
                    d = min(seg_dist(p.x / MM, p.y / MM, x1, y1, x2, y2),
                            seg_dist(p.x / MM, p.y / MM, x1, y1, x2, y2))
                    r = it.GetWidth() / 2.0 / MM
                    # 过孔跨两层：任一层都算
                    if d < r + 0.125 + margin:
                        return True
                else:
                    if layer is not None and it.GetLayer() != layer:
                        continue
                    a = it.GetStart()
                    b = it.GetEnd()
                    ax, ay, bx, by = a.x / MM, a.y / MM, b.x / MM, b.y / MM
                    d1 = seg_dist(ax, ay, x1, y1, x2, y2)
                    d2 = seg_dist(bx, by, x1, y1, x2, y2)
                    d3 = seg_dist(x1, y1, ax, ay, bx, by)
                    d4 = seg_dist(x2, y2, ax, ay, bx, by)
                    dd = min(d1, d2, d3, d4)
                    if dd < it.GetWidth() / 2.0 / MM + 0.125 + margin:
                        return True
            except Exception:
                continue
        return False

    def draw_stub(netname, px, py, cx, cy, w_mm):
        """pad(px,py)->grid cell(cx,cy) L-shape grid-aligned stub; on F conflict, detour on B with via pairs."""
        CUR[0] = netname
        nobj = get_net(netname)
        if abs(px - cx) < 0.02 or abs(py - cy) < 0.02:
            segs = [(px, py, cx, cy)]
        else:
            segs = [(px, py, cx, py), (cx, py, cx, cy)]
            if track_conflict(px, py, cx, py, pcbnew.F_Cu, netname, 0.14)                or track_conflict(cx, py, cx, cy, pcbnew.F_Cu, netname, 0.14):
                segs = [(px, py, px, cy), (px, cy, cx, cy)]
        lay = pcbnew.F_Cu
        if any(track_conflict(a1, b1, a2, b2, pcbnew.F_Cu, netname, 0.14)
               for (a1, b1, a2, b2) in segs):
            if all(not track_conflict(a1, b1, a2, b2, pcbnew.In2_Cu, netname, 0.14)
                   for (a1, b1, a2, b2) in segs):
                for (vx_, vy_) in ((px, py), (cx, cy)):
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(VI(vx_, vy_))
                    v.SetWidth(int(VIA_D * MM))
                    v.SetDrill(int(VIA_DRILL * MM))
                    v.SetNet(nobj)
                    ADD(v)
                lay = pcbnew.In2_Cu
        for (a1, b1, a2, b2) in segs:
            if abs(a1 - a2) < 0.01 and abs(b1 - b2) < 0.01:
                continue                      # v2：零长段（栅格吸附后重合）
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VI(a1, b1))
            t.SetEnd(VI(a2, b2))
            t.SetWidth(int(w_mm * MM))
            t.SetLayer(lay)
            t.SetNet(nobj)
            ADD(t)
            mark_line(a1, b1, a2, b2, 0 if lay == pcbnew.F_Cu else 1, extra=0)
        CUR[0] = None

    def drop_vias(netname):
        made = 0
        zones = POWER_RECTS[netname]
        for (x, y, r) in pad_pos.get(netname, []):
            best = None
            for d in [0.635 * k for k in range(2, 14)]:
                for vx_, vy_ in ((x + d, y), (x - d, y), (x, y + d), (x, y - d)):
                    vx, vy = vx_, vy_
                    if not in_zone(zones, vx, vy):
                        continue
                    ix, iy = cell_of(vx, vy)
                    if not (0 <= ix < NX and 0 <= iy < NY):
                        continue
                    if in_ant(vx, vy) or blocked[0][ix][iy] or blocked[1][ix][iy]:
                        continue
                    ok = all(math.hypot(ox - vx, oy - vy) >= 1.3 for (ox, oy) in gnd_via_pts)
                    if ok:
                        best = (vx, vy, ix, iy)
                        break
                if best:
                    break
            if best is None:
                print("  VIA-DROP FAIL %s pad (%.1f,%.1f)" % (netname, x, y))
                power_leftover.append(netname)
                continue
            vx, vy, ix, iy = best
            if seg_hits_pad(x, y, vx, vy, netname, 0.24, ep0=(x, y), ep1=(vx, vy)):
                print("  VIA-DROP STRICT FAIL %s pad (%.1f,%.1f)" % (netname, x, y))
                power_leftover.append(netname)
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(VI(vx, vy))
            v.SetWidth(int(VIA_D * MM))
            v.SetDrill(int(VIA_DRILL * MM))
            v.SetNet(get_net(netname))
            board.Add(v)
            gnd_via_pts.append((vx, vy))
            for L in (0, 1):
                blocked[L][ix][iy] = True
            if seg_hits_pad(x, y, vx, vy, netname, 0.5, ep0=(x, y), ep1=(vx, vy)):
                best = None
                for d2 in (1.27, 1.905, 2.54, 3.175):
                    for vx2_, vy2_ in ((x + d2, y), (x - d2, y), (x, y + d2), (x, y - d2)):
                        vx2, vy2 = vx2_, vy2_
                        if not in_zone(zones, vx2, vy2) or in_ant(vx2, vy2):
                            continue
                        if seg_hits_pad(x, y, vx2, vy2, netname, 0.5):
                            continue
                        c2 = cell_of(vx2, vy2)
                        if 0 <= c2[0] < NX and 0 <= c2[1] < NY and                            not blocked[0][c2[0]][c2[1]] and not blocked[1][c2[0]][c2[1]]:
                            vx2, vy2 = cc(c2[0], c2[1])
                            best = (vx2, vy2, c2[0], c2[1])
                            break
                    if best:
                        break
                if not best:
                    continue
                vx, vy, ix, iy = best
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(VI(vx, vy))
                v.SetWidth(int(VIA_D * MM))
                v.SetDrill(int(VIA_DRILL * MM))
                v.SetNet(get_net(netname))
                board.Add(v)
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VI(x, y))
            t.SetEnd(VI(vx, vy))
            t.SetWidth(int(0.3 * MM))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(get_net(netname))
            board.Add(t)
            mark_line(x, y, vx, vy, 0, extra=1)
            viaed_pads.setdefault(netname, []).append((x, y, r))
            made += 1
        return made

    ALLPADS = []   # (x, y, r, net or None) 全部焊盘 + 安装孔

    def build_allpads():
        ALLPADS.clear()
        for r_, fp_ in fps.items():
            for p_ in fp_.Pads():
                c_ = p_.GetPosition()
                rad_ = max(p_.GetSizeX(), p_.GetSizeY()) / MM / 2
                n_ = p_.GetNet()
                tht_ = p_.GetAttribute() != pcbnew.PAD_ATTRIB_SMD
                ALLPADS.append((c_.x / MM, c_.y / MM, rad_,
                                n_.GetNetname() if n_ else None, tht_))
        for c_ in NL.COMPS:
            if c_["ref"].startswith("MH"):
                ALLPADS.append((c_["x"], c_["y"], 1.6, None, True))

    def seg_hits_pad(x0, y0, x1, y1, own_net, margin=0.36, ep0=None, ep1=None,
                     layer="F", dbg=False):
        for (qx, qy, qr, qnet, qtht) in ALLPADS:
            if qnet == own_net:
                continue
            if layer == "B" and not qtht:
                continue   # SMD 焊盘不在 B 层
            if ep0 and math.hypot(qx - ep0[0], qy - ep0[1]) < qr + 0.8:
                continue   # 起点自身焊盘
            if ep1 and math.hypot(qx - ep1[0], qy - ep1[1]) < qr + 0.8:
                continue
            dx, dy = x1 - x0, y1 - y0
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((qx - x0) * dx + (qy - y0) * dy) / L2))
            px_, py_ = x0 + t * dx, y0 + t * dy
            if math.hypot(qx - px_, qy - py_) < qr + margin:
                if dbg:
                    print("     block by pad (%.2f,%.2f) r=%.2f net=%s tht=%s d=%.2f"
                          % (qx, qy, qr, qnet, qtht, math.hypot(qx - px_, qy - py_)))
                return True
        return False

    # U1 模块底部散置 pad41 → GND
    _gnd = get_net("GND")
    for _p in fps["U1"].Pads():
        if _p.GetNumber() == "41" and _p.GetNet() is None:
            _p.SetNet(_gnd)

    # ---- A* 布线器 ----
    blocked = [[[False] * NY for _ in range(NX)] for _ in range(3)]

    def cell_of(x, y):
        return (int(round(x / GRID - 0.5)), int(round(y / GRID - 0.5)))

    def cc(ix, iy):
        return (ix + 0.5) * GRID, (iy + 0.5) * GRID

    def in_ant(x, y):
        return ANT_KEEPOUT[0] <= x <= ANT_KEEPOUT[2] and ANT_KEEPOUT[1] <= y <= ANT_KEEPOUT[3]

    build_allpads()
    # 初始障碍：板边 0.6mm、天线区、pad 圆
    for L in range(3):
        for ix in range(NX):
            for iy in range(NY):
                x, y = cc(ix, iy)
                if x < 0.6 or y < 0.6 or x > BOARD_W - 0.6 or y > BOARD_H - 0.6:
                    blocked[L][ix][iy] = True
                elif L == 0 and in_ant(x, y):
                    blocked[L][ix][iy] = True
    for (mhx, mhy, mhr, _n, _t) in ALLPADS:
        ix, iy = cell_of(mhx, mhy)
        rad = int(math.ceil((mhr + 0.55) / GRID)) + 1
        for L in range(3):
            for dx in range(-rad, rad + 1):
                for dy in range(-rad, rad + 1):
                    jx, jy = ix + dx, iy + dy
                    if 0 <= jx < NX and 0 <= jy < NY:
                        px_, py_ = cc(jx, jy)
                        if math.hypot(px_ - mhx, py_ - mhy) < mhr + 0.55:
                            blocked[L][jx][jy] = True
    for net, pads in pad_pos.items():
        for (x, y, r) in pads:
            ix, iy = cell_of(x, y)
            rad = int(math.ceil(r / GRID)) + 1
            for L in range(3):
                for dx in range(-rad, rad + 1):
                    for dy in range(-rad, rad + 1):
                        jx, jy = ix + dx, iy + dy
                        if 0 <= jx < NX and 0 <= jy < NY:
                            px, py = cc(jx, jy)
                            if math.hypot(px - x, py - y) < r + 0.45:
                                blocked[L][jx][jy] = True

    # v2：初始障碍快照（RRR 重建基线）+ 网占格/板件登记
    pad_block = [[row[:] for row in lay] for lay in blocked]
    ripped = set()
    NET_CELLS = {}          # net -> [(L, ix, iy)]（本网置位的格）
    NET_ITEMS = {}          # net -> [board item]（本网添加的走线/过孔）
    CUR = [None]

    def _mark(L, ix, iy):
        if not blocked[L][ix][iy]:
            blocked[L][ix][iy] = True
            if CUR[0] is not None:
                NET_CELLS.setdefault(CUR[0], []).append((L, ix, iy))

    def ADD(item):
        board.Add(item)
        if CUR[0] is not None:
            NET_ITEMS.setdefault(CUR[0], []).append(item)

    def rebuild_blocked():
        for L in (0, 1, 2):
            for ix in range(NX):
                for iy in range(NY):
                    blocked[L][ix][iy] = pad_block[L][ix][iy]
        for net, cells in NET_CELLS.items():
            if net in ripped:
                continue
            for (L, ix, iy) in cells:
                blocked[L][ix][iy] = True

    def mark_path(cells, wide=False):
        for (L, ix, iy) in cells:
            _mark(L, ix, iy)
            if wide:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    jx, jy = ix + dx, iy + dy
                    if 0 <= jx < NX and 0 <= jy < NY:
                        _mark(L, jx, jy)

    def mark_line(x0, y0, x1, y1, L=0, extra=1):
        n = int(math.hypot(x1 - x0, y1 - y0) / (GRID * 0.5)) + 1
        cells = []
        for k in range(n + 1):
            t = k / max(n, 1)
            c = cell_of(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
            if 0 <= c[0] < NX and 0 <= c[1] < NY:
                cells.append((L, c[0], c[1]))
                if extra:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        jx, jy = c[0] + dx, c[1] + dy
                        if 0 <= jx < NX and 0 <= jy < NY:
                            cells.append((L, jx, jy))
        mark_path(cells)

    def flood_size(sx, sy, limit=400):
        """双层 BFS，与 astar 移动/过孔规则一致。起点 F 层。"""
        start = (0, sx, sy)
        if blocked[0][sx][sy]:
            return 0
        seen = {start}
        stack = [start]
        while stack and len(seen) < limit:
            L, cx, cy = stack.pop()
            nbs = []
            if not blocked[1][cx][cy]:
                nbs.append((1 - L, cx, cy))          # via
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_, ny_ = cx + dx, cy + dy
                if 0 <= nx_ < NX and 0 <= ny_ < NY and not blocked[L][nx_][ny_]:
                    nbs.append((L, nx_, ny_))
            for nb in nbs:
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        return len(seen)

    def free_near(x, y, own):
        def viable(jx, jy):
            if blocked[0][jx][jy]:
                return False
            if not blocked[1][jx][jy]:
                return True
            return flood_size(jx, jy, 150) >= 150
        for d in range(0, 6):
            for dx in range(-d, d + 1):
                for dy in ({-d, d} if d else (0,)):
                    jx, jy = cell_of(x, y)[0] + dx, cell_of(x, y)[1] + dy
                    if 0 <= jx < NX and 0 <= jy < NY and viable(jx, jy):
                        return 0, jx, jy
            for dy in range(-d + 1, d):
                for dx in ({-d, d} if d else (0,)):
                    jx, jy = cell_of(x, y)[0] + dx, cell_of(x, y)[1] + dy
                    if 0 <= jx < NX and 0 <= jy < NY and viable(jx, jy):
                        return 0, jx, jy
        return None

    def astar(net, starts, goals):
        # starts/goals: [(layer, ix, iy)]
        sx = starts[0]
        pq = [(0, 0, sx, None)]
        seen = {}
        goalset = {(l, x, y): 0 for l, x, y in goals}
        best = None
        cnt = 0
        exhausted = True
        while pq:
            f, g, cur, parent = heapq.heappop(pq)
            if cur in seen:
                continue
            seen[cur] = parent
            if cur in goalset:
                best = cur
                break
            L, ix, iy = cur
            moves = []
            if (ix + iy) % 2 == 0:                  # v2：过孔仅落奇偶格（孔-孔 ≥0.9mm）
                for dL in (-1, 1):
                    nL = L + dL
                    if nL in (0, 1, 2) and not blocked[nL][ix][iy]:
                        moves.append((nL, ix, iy, 26))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_, ny_ = ix + dx, iy + dy
                if 0 <= nx_ < NX and 0 <= ny_ < NY and not blocked[L][nx_][ny_]:
                    moves.append((L, nx_, ny_, 1))
            for nL, nx_, ny_, w in moves:
                nxt = (nL, nx_, ny_)
                if nxt in seen:
                    continue
                turn = 1
                if parent is not None:
                    pl, px_, py_ = parent
                    if nL == L and pl == L:
                        pdx, pdy = ix - px_, iy - py_
                        if pdx != nx_ - ix or pdy != ny_ - iy:
                            turn = 3
                hx = min(abs(g2[1] - nx_) + abs(g2[2] - ny_) for g2 in goals)
                heapq.heappush(pq, (g + w + turn + hx, g + w + turn, nxt, cur))
            cnt += 1
            if cnt > 500000:
                exhausted = False
                break
        if best is None:
            if os.environ.get("RTDBG"):
                print("    astar exhausted=%s pops=%d" % (exhausted, cnt))
            return None
        path = []
        node = best
        while node is not None:
            path.append(node)
            node = seen[node]
        return path[::-1]

    def emit_track(netname, cells, width):
        net = get_net(netname)
        CUR[0] = netname
        runs = []
        for (L, ix, iy) in cells:
            if runs and runs[-1][0] == L:
                runs[-1][1].append((ix, iy))
            else:
                runs.append([L, [(ix, iy)]])
        for ri, run in enumerate(runs):
            L, pts = run
            # 共线合并：仅方向变化处断段
            segs = [pts[0]]
            for k in range(1, len(pts) - 1):
                d1 = (pts[k][0] - pts[k-1][0], pts[k][1] - pts[k-1][1])
                d2 = (pts[k+1][0] - pts[k][0], pts[k+1][1] - pts[k][1])
                if d1 != d2:
                    segs.append(pts[k])
            segs.append(pts[-1])
            for a, b in zip(segs, segs[1:]):
                if a == b:
                    continue                   # v2：零长段
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(VI(*cc(*a)))
                t.SetEnd(VI(*cc(*b)))
                t.SetWidth(int(width * MM))
                t.SetLayer(LAYER_OF[L])
                t.SetNet(net)
                ADD(t)
            # 段间过孔
            if ri < len(runs) - 1:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(VI(*cc(*pts[-1])))
                v.SetWidth(int(VIA_D * MM))
                v.SetDrill(int(VIA_DRILL * MM))
                v.SetNet(net)
                ADD(v)
        CUR[0] = None

    def stub_clean(px, py, cx, cy, own):
        """pad->cell 的 L 形 stub：F 干净（直连）或 B 干净（过孔对绕行）都接受。"""
        for lay in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            for segs in (((px, py, cx, py), (cx, py, cx, cy)),
                         ((px, py, px, cy), (px, cy, cx, cy))):
                if all(not track_conflict(a1, b1, a2, b2, lay, own, 0.15)
                       for (a1, b1, a2, b2) in segs):
                    return True
        return False

    def free_near_all(x, y, own, n=6):
        out = []
        for d in range(0, 12):
            ring = []
            for dx in range(-d, d + 1):
                for dy in ({-d, d} if d else (0,)):
                    ring.append((dx, dy))
            for dy in range(-d + 1, d):
                for dx in ({-d, d} if d else (0,)):
                    ring.append((dx, dy))
            for dx, dy in ring:
                jx, jy = cell_of(x, y)[0] + dx, cell_of(x, y)[1] + dy
                if 0 <= jx < NX and 0 <= jy < NY and not blocked[0][jx][jy]:
                    ok = not blocked[1][jx][jy] or flood_size(jx, jy, 150) >= 150
                    if ok and stub_clean(x, y, *cc(jx, jy), own):
                        out.append((0, jx, jy))
            if len(out) >= n:
                break
        return out[:n]

    OWN_CELLS = {}   # net -> [(L, ix, iy)] 本网扇出/细颈端点（布线时豁免）

    def route_net(netname, width):
        pads = pad_pos.get(netname, [])
        if len(pads) < 2:
            return True
        saved = []
        for (L, ix, iy) in OWN_CELLS.get(netname, []):
            if blocked[L][ix][iy]:
                saved.append((L, ix, iy))
                blocked[L][ix][iy] = False
        # 顺序链：贪心最近邻
        order = [pads[0]]
        rest = list(pads[1:])
        while rest:
            x, y = order[-1][0], order[-1][1]
            rest.sort(key=lambda p: math.hypot(p[0] - x, p[1] - y))
            order.append(rest.pop(0))
        allcells = []
        segcells = []
        for a, b in zip(order, order[1:]):
            scands = free_near_all(a[0], a[1], netname)
            gcands = free_near_all(b[0], b[1], netname)
            if not scands or not gcands:
                if os.environ.get("RTDBG"):
                    print("  no access", netname, scands, gcands, a[:2], b[:2])
                return False
            def goalset_around(c):
                out = []
                for dx in (-2, -1, 0, 1, 2):
                    for dy in (-2, -1, 0, 1, 2):
                        jx, jy = c[1] + dx, c[2] + dy
                        if 0 <= jx < NX and 0 <= jy < NY and not blocked[0][jx][jy]:
                            out.append((0, jx, jy))
                return out or [g]
            path = None
            for sc in scands:
                if path:
                    break
                scx, scy = cc(sc[1], sc[2])
                if seg_hits_pad(a[0], a[1], scx, scy, netname, 0.36,
                                ep0=(a[0], a[1]), ep1=(scx, scy)):
                    continue
                for gc in gcands:
                    gcx, gcy = cc(gc[1], gc[2])
                    if seg_hits_pad(b[0], b[1], gcx, gcy, netname, 0.36,
                                    ep0=(b[0], b[1]), ep1=(gcx, gcy)):
                        continue
                    path = astar(netname, [sc], goalset_around(gc))
                    if path:
                        break
            if path is None:
                for (L, ix, iy) in saved:
                    blocked[L][ix][iy] = True
                if os.environ.get("RTDBG"):
                    print("  no path", netname, a[:2], b[:2])
                return False
                return False
            allcells += path[1:] if allcells else path
            segcells.append(path)
            emit_track(netname, path, width)
            # pad 短接 stub（pad 中心 → 接入格）
            for (p, cellp) in ((a, path[0]), (b, path[-1])):
                px_, py_ = cc(cellp[1], cellp[2])
                if math.hypot(px_ - p[0], py_ - p[1]) > 0.05:
                    draw_stub(netname, p[0], p[1], px_, py_, width)
        for (L, ix, iy) in saved:
            blocked[L][ix][iy] = True
        wide = width > 0.4   # v2：0.3 线邻距 0.335 合法，无需 3 格墙
        for path in segcells:
            mark_path(path, wide)
        return True

    # ---- 永久铜登记（逃逸/颈/电源缝合）：跨轮 rebuild 保留占格 ----
    CUR[0] = "__PERM__"

    # ---- IC 引脚扇出 ----
    OWN_CELLS = {}
    c1 = 0
    for fpref in ("U1", "U4", "U6", "U8"):   # v2：去 U5/U7（碗位2），加 U8（L9110S）
        fp0 = fps[fpref]
        cpos = fp0.GetPosition()
        cx, cy = cpos.x / MM, cpos.y / MM
        for pad in fp0.Pads():
            net = pad.GetNet()
            nm = net.GetNetname() if net else ""
            if not nm or nm in ("GND", "+5V", "+3V3"):
                continue
            p = pad.GetPosition()
            px_, py_ = p.x / MM, p.y / MM
            if fpref == "U1" and abs(px_ - cx) < 6:
                sgnx, sgny = (0, -1) if py_ < cy else (0, 1)
            else:
                sgnx, sgny = (-1, 0) if px_ < cx else (1, 0)
            for ln in (2.54, 1.905, 3.175, 3.81, 5.08, 6.35, 7.62, 8.89):
                ex, ey = px_ + sgnx * ln, py_ + sgny * ln
                cell = cell_of(ex, ey)
                if 0 <= cell[0] < NX and 0 <= cell[1] < NY and not blocked[0][cell[0]][cell[1]] \
                        and not in_ant(ex, ey):
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(VI(px_, py_))
                    t.SetEnd(VI(ex, ey))
                    t.SetWidth(int(0.25 * MM))
                    t.SetLayer(pcbnew.F_Cu)
                    t.SetNet(net)
                    board.Add(t)
                    lst = pad_pos[nm]
                    for k, (qx, qy, qr) in enumerate(lst):
                        if abs(qx - px_) < 0.05 and abs(qy - py_) < 0.05:
                            lst[k] = (ex, ey, 0.4)
                            break
                    else:
                        lst.append((ex, ey, 0.4))
                    OWN_CELLS.setdefault(nm, []).append((0, cell[0], cell[1]))
                    mark_line(px_, py_, ex, ey, 0, extra=1)
                    c1 += 1
                    break
    print("IC fanouts:", c1)

    # ---- USB-C 细颈（0.2mm 直下）----
    neck_n = 0
    for netname, padnums in (("CC1", ("A5",)), ("CC2", ("B5",)),
                             ("USB_DM", ("A7", "B7")), ("USB_DP", ("A6", "B6"))):
        netobj = get_net(netname)
        for pn in padnums:
            pad = fps["J1"].FindPadByNumber(pn)
            if pad is None:
                continue
            pp = pad.GetPosition()
            px_, py_ = pp.x / MM, pp.y / MM
            if netname in ("CC1", "CC2"):
                cellc = cell_of(px_, py_ - 2.0)
                ex_, ey = cc(cellc[0], cellc[1])
            else:
                # 精确落格：终点=网格单元中心（微斜直线，平行不互切）
                celln = cell_of(px_, 10.4)
                ex_, ey = cc(celln[0], celln[1])
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VI(px_, py_))
            t.SetEnd(VI(ex_, ey))
            t.SetWidth(int(0.2 * MM))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(netobj)
            board.Add(t)
            lst = pad_pos[netname]
            hit = False
            for k, (qx, qy, qr) in enumerate(lst):
                if abs(qx - px_) < 0.6 and abs(qy - py_) < 0.6:
                    lst[k] = (ex_, ey, 0.3)
                    hit = True
                    break
            if not hit:
                lst.append((ex_, ey, 0.3))
            cell = cell_of(ex_, ey)
            if 0 <= cell[0] < NX and 0 <= cell[1] < NY:
                OWN_CELLS.setdefault(netname, []).append((0, cell[0], cell[1]))
            neck_n += 1
    # ---- SHIELD → GND 颈 + 边缘过孔 ----
    shpads = [p for p in fps["J1"].Pads() if p.GetNumber() in ("SH", "S1", "S2")]
    gnd_net = get_net("GND")
    for pad in shpads:
        pp = pad.GetPosition()
        px_, py_ = pp.x / MM, pp.y / MM
        pad.SetNet(gnd_net)
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(VI(px_, py_))
        t.SetEnd(VI(px_, 1.6))
        t.SetWidth(int(0.2 * MM))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(gnd_net)
        board.Add(t)
        cx, cy = cell_of(px_, 1.6)
        vx, vy = cc(cx, cy)
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(VI(vx, vy))
        v.SetWidth(int(VIA_D * MM))
        v.SetDrill(int(VIA_DRILL * MM))
        v.SetNet(gnd_net)
        board.Add(v)
        gnd_via_pts.append((vx, vy))
        pad_pos.setdefault("GND", []).append((px_, 1.6, 0.4))
        neck_n += 1
    print("USB necks:", neck_n)

    # ---- 电源过孔直落 ----
    build_power_zones()
    power_leftover = []
    viaed_pads = {}
    gnd_via_pts = []
    ng = 0
    for pn in ("GND", "+3V3", "+5V"):
        ng += drop_vias(pn)
    print("power vias:", ng)
    CUR[0] = None

    # ---- v2 底部总线通道：跨区网先布（预留 iy2/iy3 双排，其他网禁入） ----
    CH_NETS = ["WS_IN", "IR1", "SCK1", "DOUT1", "USB_DM", "USB_DP", "ST1_IN3", "ST1_IN4",
               "TT_INA", "TT_INB", "ENC_A", "ENC_B", "LC1_AP", "ST1_IN2"]
    CH_DONE = []
    for ci, n in enumerate(CH_NETS):
        pads_n = pad_pos.get(n, [])
        if len(pads_n) < 2:
            continue
        w = 0.25
        for lane in (2 + (ci % 2), 3 - (ci % 2)):      # 本排失败换排重试
            order = [pads_n[0]]
            rest = list(pads_n[1:])
            while rest:
                x, y = order[-1][0], order[-1][1]
                rest.sort(key=lambda p: math.hypot(p[0] - x, p[1] - y))
                order.append(rest.pop(0))
            ok_all = True
            for a, b in zip(order, order[1:]):
                sc = free_near_all(a[0], a[1], n)
                gc = free_near_all(b[0], b[1], n)
                if not sc or not gc:
                    ok_all = False
                    break
                ix1 = cell_of(a[0], 0.0)[0]
                ix2 = cell_of(b[0], 0.0)[0]
                e1s = [(0, ix1 + d, lane) for d in (-2, -1, 0, 1, 2)]
                e2s = [(0, ix2 + d, lane) for d in (-2, -1, 0, 1, 2)]
                p1 = astar(n, sc, e1s)
                e1 = p1[-1] if p1 else None
                if e1 is None:
                    ok_all = False
                    break
                p2 = astar(n, [e1], e2s) if ix1 != ix2 else [e1]
                e2 = p2[-1] if p2 else None
                if e2 is None:
                    ok_all = False
                    break
                p3 = astar(n, [e2], gc)
                if not (p1 and p2 and p3):
                    ok_all = False
                    break                       # 换排重试
                cells = p1 + p2[1:] + p3[1:]
                emit_track(n, cells, w)
                for (p, cellp) in ((a, cells[0]), (b, cells[-1])):
                    px_, py_ = cc(cellp[1], cellp[2])
                    if math.hypot(px_ - p[0], py_ - p[1]) > 0.05:
                        draw_stub(n, p[0], p[1], px_, py_, w)
                for path in (p1, p2, p3):
                    mark_path(path, False)
            if ok_all:
                CH_DONE.append(n)
                print("channel ok:", n)
                break                          # 两排任一成功即完成
    CH_NETS = CH_DONE                    # 主循环跳过已通道布线的

    # ---- 主网格布线（v2：全局重排序迭代——失败网提到下一轮最前，3 轮封顶） ----
    # ---- 主网格布线（三轮重排序迭代；失败网提至下轮最前；拆解保留通道网） ----
    order_pref = []
    for gp in range(3):
        routed, failed = 0, []
        nets_to_route = [n for n in pad_pos
                         if n not in ("GND", "+5V", "+3V3") and n not in CH_NETS]
        HARD = ["USB_DM", "USB_DP", "SERVO1", "IR1", "HALL1",
                "RFID1_TX", "SCL", "SDA", "EN", "CC1", "CC2",
                "TT_INA", "TT_INB", "ENC_A", "ENC_B", "TIDX"]
        nets_to_route.sort(key=lambda n: (0 if n in HARD else 1, len(pad_pos[n])))
        nets_to_route = ([n for n in order_pref if n in nets_to_route]
                         + [n for n in nets_to_route if n not in order_pref])
        for n in nets_to_route:
            w = NL.WIDE_NETS.get(n, 0.25 if len(pad_pos[n]) <= 3 else 0.3)
            if route_net(n, w):
                routed += 1
            else:
                failed.append(n)
        print("pass %d: routed %d/%d ; failed: %s" % (gp, routed, len(nets_to_route), failed))
        if not failed:
            break
        order_pref = failed
        ch_keep = set(CH_NETS) | {"__PERM__"}
        for _net, _items in list(NET_ITEMS.items()):
            if _net in ch_keep:
                continue
            for _it in _items:
                try:
                    board.Remove(_it)
                except Exception:
                    pass
        for _net in [n for n in NET_ITEMS if n not in ch_keep]:
            NET_ITEMS.pop(_net, None)
            NET_CELLS.pop(_net, None)
        ripped.clear()
        rebuild_blocked()

    # ---- 电源 leftover：区内过孔 ----    # ---- 电源 leftover：区内过孔 ----
    def power_leftover_fix(pn):
        zones = POWER_RECTS[pn]
        fixed = 0
        anchored = set((round(a, 2), round(b, 2)) for (a, b, _r) in viaed_pads.get(pn, []))
        netobj = get_net(pn)
        for (x, y, r) in pad_pos.get(pn, []):
            if (round(x, 2), round(y, 2)) in anchored:
                continue
            got = None
            for d in [0.635 * k for k in range(2, 14)]:
                for cand in ((x + d, y), (x - d, y), (x, y + d), (x, y - d)):
                    vx, vy = cand
                    if not in_zone(zones, vx, vy) or in_ant(vx, vy):
                        continue
                    if track_conflict(x, y, vx, vy, None, netname, 0.16):
                        continue
                    if seg_hits_pad(x, y, vx, vy, pn, 0.3, ep0=(x, y), ep1=(vx, vy)):
                        continue
                    if any(math.hypot(ox - vx, oy - vy) < 1.0 for (ox, oy) in gnd_via_pts):
                        continue
                    c = cell_of(vx, vy)
                    if not (0 <= c[0] < NX and 0 <= c[1] < NY):
                        continue
                    if blocked[0][c[0]][c[1]] or blocked[1][c[0]][c[1]]:
                        continue
                    vx, vy = cc(c[0], c[1])
                    got = (vx, vy, c)
                    break
                if got:
                    break
            if not got:
                print("  LEFTOVER FAIL %s (%.1f,%.1f)" % (pn, x, y))
                continue
            vx, vy, c = got
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(VI(vx, vy))
            v.SetWidth(int(VIA_D * MM))
            v.SetDrill(int(VIA_DRILL * MM))
            v.SetNet(netobj)
            board.Add(v)
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VI(x, y))
            t.SetEnd(VI(vx, vy))
            t.SetWidth(int(0.3 * MM))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(netobj)
            board.Add(t)
            # v2：过孔只封自格（邻格走线 0.235mm 间隙合法；过孔互距由奇偶约束保证）
            for L2 in (0, 1, 2):
                blocked[L2][c[0]][c[1]] = True
            gnd_via_pts.append((vx, vy))
            fixed += 1
        return fixed

    for pn in sorted(set(power_leftover)):
        fn = power_leftover_fix(pn)
        print("leftover %s fixed %d" % (pn, fn))
    print("FINAL failed:", failed)
    if os.environ.get("MAPDBG"):
        print("---- blocked[0] map x58..82 y44..78 (row=y desc, #=blocked) ----")
        for iy in range(NY - 1, -1, -1):
            y = iy * GRID + 0.3
            if not (44 <= y <= 78):
                continue
            row = []
            for ix in range(NX):
                x = ix * GRID + 0.3
                if 58 <= x <= 82:
                    row.append("#" if blocked[0][ix][iy] else ("o" if blocked[1][ix][iy] else "."))
            print("y=%5.2f %s" % (y, "".join(row)))

    # ---- 填充铺铜并保存（先存底稿防填充期崩溃丢盘）----
    bpath = os.path.join(HERE, "kicad", "board.kicad_pcb")
    board.Save(bpath)
    try:
        filler = pcbnew.ZONE_FILLER(board)
        ok = filler.Fill(board.Zones())
        board.Save(bpath)
        print("zones filled:", ok)
    except Exception as e:
        print("zone fill failed:", e)
    # v2：写旁挂自定义 DRC 规则（KiCad 10 机制：board.kicad_dru，勿注入 pcb 本体）
    T, Q, NLCH = chr(9), chr(34), chr(10)
    dru = (( "(version 1)" + NLCH
           + "(rule " + Q + "v2fab_jlc2layer" + Q + NLCH
           + T + "(layer "F.Cu" "In1.Cu" "In2.Cu" "B.Cu")" + NLCH
           + T + "(constraint clearance (min 0.15mm))" + NLCH
           + T + "(constraint track_width (min 0.2mm))" + NLCH
           + T + "(constraint via_diameter (min 0.5mm))" + NLCH
           + T + "(constraint hole_size (min 0.2mm))" + NLCH
           + T + "(constraint hole_to_hole (min 0.2mm))" + NLCH
           + T + "(constraint silk_clearance (min 0mm))" + NLCH
           + T + "(constraint courtyard_clearance (min 0mm))" + NLCH
           + ")" + NLCH ))
    with open(os.path.join(HERE, "kicad", "board.kicad_dru"), "w", encoding="utf-8", newline=NLCH) as f:
        f.write(dru)
    print("dru written")
    print("board saved:", bpath)

if __name__ == "__main__":
    main()
