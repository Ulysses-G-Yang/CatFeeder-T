# -*- coding: utf-8 -*-
"""生成 pcb/kicad/design.kicad_sch（系统 Python 运行，无 KiCad 依赖）。
- 符号从官方库文本提取并内嵌（lib_symbols）
- HX711 / 电源符号为自定义内嵌符号
- 每个 pin：2.54mm 引出线 + 全局标签 / 电源符号 / no-connect
- 电气正确性由 netlist.py 单一事实源保证（同一数据同时驱动 PCB 生成）
"""
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist as NL

KICAD_SYMS = os.environ.get("KICAD_SYMBOL_DIR") or os.path.expandvars(
    r"%LOCALAPPDATA%\Programs\KiCad\10.0\share\kicad\symbols")
SHEET_VERSION = "20231120"

# ---------------- s-expression 解析/序列化 ----------------
def tokenize(s):
    tok = re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', s)
    return tok

def parse(txt):
    toks = tokenize(txt)
    pos = 0

    def parse_one():
        nonlocal pos
        t = toks[pos]
        if t == "(":
            pos += 1
            lst = []
            while toks[pos] != ")":
                lst.append(parse_one())
            pos += 1
            return lst
        if t == ")":
            raise ValueError("unbalanced")
        pos += 1
        return t
    out = []
    while pos < len(toks):
        out.append(parse_one())
    return out

def fmt_atom(a):
    return a  # 已是原文 token（含引号）

def ser(node, ind=0):
    if not isinstance(node, list):
        return fmt_atom(node)
    if not node:
        return "()"
    if all(not isinstance(x, list) for x in node) and len(node) <= 4:
        return "(" + " ".join(fmt_atom(x) for x in node) + ")"
    pad = "\t" * ind
    parts = [pad + "\t" + ser(x, ind + 1) for x in node[1:] if isinstance(x, list)]
    atoms = [fmt_atom(x) for x in node[1:] if not isinstance(x, list)]
    head = "(" + fmt_atom(node[0]) + ("" if not atoms else " " + " ".join(atoms))
    if not parts:
        return head + ")"
    return head + "\n" + "\n".join(parts) + "\n" + pad + ")"

def unq(s):
    return s[1:-1] if s.startswith('"') else s

def q(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'

# ---------------- 官方符号提取 ----------------
def load_lib_blocks():
    need = {}
    for c in NL.COMPS:
        if isinstance(c["sym"], tuple):
            need.setdefault(c["sym"][0], set()).add(c["sym"][1])
    libmap = {}
    sym_dir = KICAD_SYMS
    if not os.path.isdir(sym_dir):
        existing = os.path.join(HERE, "kicad", "design.kicad_sch")
        if os.path.isfile(existing):
            tree = parse(open(existing, encoding="utf-8").read())
            roots = tree[0] if tree and isinstance(tree[0], list) and tree[0][0] == "kicad_sch" else []
            libs = next((x for x in roots if isinstance(x, list) and x and x[0] == "lib_symbols"), [])
            for top in libs[1:]:
                if isinstance(top, list) and top and top[0] == "symbol" and ":" in unq(top[1]):
                    libname, nm = unq(top[1]).split(":", 1)
                    if libname in need:
                        blk = list(top)
                        blk[1] = q(nm)
                        libmap[(libname, nm)] = blk
            if libmap:
                return libmap
        if os.path.isdir("/usr/share/kicad/symbols"):
            sym_dir = "/usr/share/kicad/symbols"
    for libname, names in need.items():
        path = os.path.join(sym_dir, libname + ".kicad_sym")
        txt = open(path, encoding="utf-8").read()
        tree = parse(txt)
        roots = tree if tree and isinstance(tree[0], list) and tree[0][0] == "kicad_symbol_lib" else tree
        if roots and isinstance(roots[0], list) and roots[0][0] == "kicad_symbol_lib":
            roots = roots[0][1:]
        for top in roots:
            if isinstance(top, list) and top[0] == "symbol":
                nm = unq(top[1])
                if nm in names:
                    libmap[(libname, nm)] = top
    missing = [k for k in [("x", n) for _, ns in need.items() for n in ns]
               if (k[1] if k[0] == "x" else k) not in libmap]
    return libmap

def lib_prefix_resolve(libmap):
    """LM2596S-5 之类前缀匹配（netlist 写的是短名）"""
    have = {lib: [unq(b[1]) for (lib, n), b in libmap.items()] for lib in set(l for l, _ in libmap)}
    return have

# ---------------- 引脚信息 ----------------
def pins_of(block):
    """[(number, name, x, y, angle)]（递归收集 pin 节点，Y 上坐标系）"""
    out = []

    def walk(n):
        if isinstance(n, list):
            if n and n[0] == "pin":
                typ, style = n[1], n[2]
                at = [c for c in n if isinstance(c, list) and c[0] == "at"][0]
                name = [c for c in n if isinstance(c, list) and c[0] == "name"][0]
                num = [c for c in n if isinstance(c, list) and c[0] == "number"][0]
                out.append((unq(num[1]), unq(name[1]),
                            float(at[1]), float(at[2]), float(at[3])))
                return
            for c in n:
                walk(c)
    walk(block)
    return out

def load_block_from_lib(libname, symname):
    path = os.path.join(KICAD_SYMS, libname + ".kicad_sym")
    tree = parse(open(path, encoding="utf-8").read())
    roots = tree[0][1:] if tree[0][0] == "kicad_symbol_lib" else tree
    for t in roots:
        if isinstance(t, list) and t[0] == "symbol" and unq(t[1]) == symname:
            return t
    return None

def resolve_pins(libmap, lib, name):
    """跟随 extends 链取引脚（KiCad 派生符号无自身引脚）。"""
    seen = set()
    key = (lib, name)
    blk = libmap.get(key)
    while True:
        if blk is None or key in seen:
            raise SystemExit("cannot resolve pins for %s:%s" % (lib, name))
        seen.add(key)
        p = pins_of(blk)
        if p:
            return blk, p
        ext = [c for c in blk if isinstance(c, list) and c[0] == "extends"]
        if not ext:
            return blk, p
        e = ext[0][1]
        base = unq(e[0] if isinstance(e, list) else e)
        key = (lib, base)
        blk = libmap.get(key) or load_block_from_lib(lib, base)
        if blk is not None:
            libmap[key] = blk

# ---------------- 自定义符号 ----------------
def hx711_symbol():
    pindefs = [  # (num, name, side)  左列 1-8，右列 16-9
        (1, "VSUP", "L"), (2, "BASE", "L"), (3, "AVDD", "L"), (4, "VFB", "L"),
        (5, "AGND", "L"), (6, "VBG", "L"), (7, "INA-", "L"), (8, "INA+", "L"),
        (16, "DVDD", "R"), (15, "RATE", "R"), (14, "XI", "R"), (13, "XO", "R"),
        (12, "DOUT", "R"), (11, "PD_SCK", "R"), (10, "INB+", "R"), (9, "INB-", "R"),
    ]
    pins = []
    for i, (num, nm, side) in enumerate(pindefs):
        y = 63.5 - i * 5.08
        if side == "L":
            x, ang = -12.7, 0      # 角度指向符号体（+x）
        else:
            x, ang = 12.7, 180
        pins.append(["pin", "passive", "line", ["at", "%.2f" % x, "%.2f" % y, "%d" % ang],
                     ["length", "2.54"],
                     ["name", q(nm), ["effects", ["font", ["size", "1.27", "1.27"]]]],
                     ["number", q(str(num)), ["effects", ["font", ["size", "1.27", "1.27"]]]]])
    body = ["symbol", q("HX711_1_1"),
            ["rectangle", ["start", "-10.16", "68.58"], ["end", "10.16", "-17.78"],
             ["stroke", ["width", "0.254"], ["type", "default"]],
             ["fill", ["type", "none"]]]] + pins
    return ["symbol", q("HX711"),
            ["pin_names", ["offset", "1.016"]],
            ["exclude_from_sim", "no"],
            ["in_bom", "yes"], ["on_board", "yes"],
            body]

def l9110s_symbol():
    pindefs = [  # (num, name, side) 左列 1-4，右列 8-5
        (1, "IA", "L"), (2, "IB", "L"), (3, "GND", "L"), (4, "GND", "L"),
        (8, "VCC", "R"), (7, "OB", "R"), (6, "NC", "R"), (5, "OA", "R"),
    ]
    pins = []
    for i, (num, nm, side) in enumerate(pindefs):
        y = 30.48 - i * 5.08
        if side == "L":
            x, ang = -10.16, 0
        else:
            x, ang = 10.16, 180
        pins.append(["pin", "passive", "line", ["at", "%.2f" % x, "%.2f" % y, "%d" % ang],
                     ["length", "2.54"],
                     ["name", q(nm), ["effects", ["font", ["size", "1.27", "1.27"]]]],
                     ["number", q(str(num)), ["effects", ["font", ["size", "1.27", "1.27"]]]]])
    body = ["symbol", q("L9110S_1_1"),
            ["rectangle", ["start", "-7.62", "33.02"], ["end", "7.62", "-5.08"],
             ["stroke", ["width", "0.254"], ["type", "default"]],
             ["fill", ["type", "none"]]]] + pins
    return ["symbol", q("L9110S"),
            ["pin_names", ["offset", "1.016"]],
            ["exclude_from_sim", "no"],
            ["in_bom", "yes"], ["on_board", "yes"],
            body]


def power_symbol(name):
    """name ∈ {GND,+3V3,+5V,+12V}；连接点 (0,0)，pin 名/号留空（官方 power 规范）"""
    fill = ["fill", ["type", "none"]]
    stroke = ["stroke", ["width", "0"], ["type", "default"]]
    if name == "GND":
        g = [["polyline", ["pts", ["xy", "0", "0"], ["xy", "0", "-1.27"],
                           ["xy", "1.27", "-1.27"], ["xy", "-1.27", "-1.27"],
                           ["xy", "-1.27", "-2.54"], ["xy", "1.27", "-2.54"]],
              stroke, fill]]
        ang = "270"  # 角度指向符号体（图形在下方）
    else:
        g = [["polyline", ["pts", ["xy", "0", "0"], ["xy", "0", "1.27"]], stroke, fill],
             ["polyline", ["pts", ["xy", "-1.27", "1.27"], ["xy", "1.27", "1.27"],
                           ["xy", "0", "2.54"], ["xy", "-1.27", "1.27"]], stroke, fill]]
        ang = "90"  # 图形在上方
    pin = ["pin", "power_in", "line", ["at", "0", "0", ang], ["length", "0"],
           ["name", q(""), ["effects", ["font", ["size", "1.27", "1.27"]]]],
           ["number", q(""), ["effects", ["font", ["size", "1.27", "1.27"]]]]]
    return ["symbol", q(name), ["power", "global"],
            ["pin_numbers", ["hide", "yes"]],
            ["pin_names", ["offset", "0"], ["hide", "yes"]],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["symbol", q(name + "_1_1")] + g + [pin]]

def pwrflag():
    pin = ["pin", "power_out", "line", ["at", "0", "0", "90"], ["length", "0"],
           ["name", q(""), ["effects", ["font", ["size", "1.27", "1.27"]]]],
           ["number", q(""), ["effects", ["font", ["size", "1.27", "1.27"]]]]]
    return ["symbol", q("PWR_FLAG"),
            ["pin_names", ["offset", "0"], ["hide", "yes"]],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["symbol", q("PWR_FLAG_1_1"),
             ["polyline", ["pts", ["xy", "0", "0"], ["xy", "0", "1.27"]],
              ["stroke", ["width", "0"], ["type", "default"]], ["fill", ["type", "none"]]], pin]]

# ---------------- 原理图布局 ----------------
SCHEME_X = {  # 各分区起始 x（mm）
    "PWR": 30, "MCU": 170, "S1": 300, "S2": 430, "UI": 170,
}
PLACE = {  # ref -> (x, y) 手工布局（A2 纸 594×420）
    # 电源
    "J2": (25, 300), "F1": (25, 260), "D1": (25, 220), "C1": (25, 170), "C2": (55, 170),
    "U2": (80, 250), "L1": (80, 180), "D2": (110, 180), "C3": (25, 110), "C4": (55, 110),
    "U3": (110, 250), "C7": (140, 250), "C5": (140, 190), "C6": (140, 130),
    # 主控
    "U1": (200, 180), "R17": (150, 60), "C11": (170, 60),
    "SW1": (200, 30), "SW2": (250, 30), "J1": (330, 30), "R1": (300, 30), "R2": (360, 30),
    # UI
    "J3": (150, 330), "R13": (120, 330), "R14": (120, 300),
    "D6": (400, 330), "D7": (450, 330), "R12": (400, 300), "C9": (400, 270), "C10": (450, 270),
    "R11": (200, 330), "Q3": (230, 330), "J16": (260, 330), "C8": (120, 220),
    # 碗位1
    "U6": (310, 220), "J4": (310, 120), "Q4": (360, 220), "R15": (390, 220), "Q1": (360, 160),
    "J6": (310, 60), "C12": (360, 60), "R3": (390, 60), "R5": (420, 60),
    "U4": (310, 380), "C14": (360, 380), "C16": (390, 380), "J8": (420, 380),
    "J12": (450, 220), "R7": (450, 180), "J14": (450, 120), "R9": (450, 80), "J10": (450, 20),
    # 转盘子系统（N20+L9110S+编码+TIDX）
    "U8": (440, 220), "J17": (540, 220), "J18": (440, 80), "J19": (540, 120),
    "R18": (470, 80), "R19": (470, 60), "R20": (570, 150),
    "C18": (170, 130), "C19": (190, 130),
    "MH1": (560, 380), "MH2": (575, 380), "MH3": (560, 350), "MH4": (575, 350),
}
POWER_NETS = {"GND", "+3V3", "+5V", "+12V"}

def fx(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")

def build():
    libmap = load_lib_blocks()
    # LM2596 前缀解析
    lm_key = None
    for (lib, nm), blk in libmap.items():
        if nm.startswith("LM2596S-5"):
            lm_key = (lib, nm)
    lib_syms = {}       # (lib,name) -> block
    pin_cache = {}      # block -> pins list
    for c in NL.COMPS:
        s = c["sym"]
        if s == NL.S_HX:
            lib_syms[("catfeeder", "HX711")] = hx711_symbol()
        elif s == NL.S_L9110S:
            lib_syms[("catfeeder", "L9110S")] = l9110s_symbol()
        elif isinstance(s, tuple):
            lib, nm = s
            if (lib, nm) not in libmap:
                if nm == "LM2596S-5" and lm_key:
                    lib_syms[(lib, nm)] = libmap[lm_key]
                else:
                    raise SystemExit("missing symbol %s:%s" % (lib, nm))
            else:
                lib_syms[(lib, nm)] = libmap[(lib, nm)]
    for net in POWER_NETS:
        lib_syms[("catfeeder", net)] = power_symbol(net)
    lib_syms[("catfeeder", "PWR_FLAG")] = pwrflag()

    items = []          # sheet 子节点（lib_symbols 在部件循环后组装，确保 extends 重命名生效）

    used_pins = {}
    uid = [0]

    def U():
        uid[0] += 1
        return str(uuid.UUID(int=uid[0]))

    pwr_n = [0]

    def add_power(net, x, y, justify_up):
        pwr_n[0] += 1
        ref = "#PWR%04d" % pwr_n[0]
        lbl = (fx(x), fx(y + (2.0 if not justify_up else -2.0)))
        sy = ["symbol", ["lib_id", q("catfeeder:" + net)], ["at", fx(x), fx(y), "0"],
              ["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"],
              ["on_board", "yes"], ["dnp", "no"],
              ["uuid", q(U())],
              ["property", "Reference", q(ref),
               ["at", fx(x), fx(y), "0"], ["effects", ["hide", "yes"]]],
              ["property", "Value", q(net),
               ["at", lbl[0], lbl[1], "0"],
               ["effects", ["font", ["size", "1.27", "1.27"]]]],
              ["instances", ["project", q("cat_feeder"),
                             ["path", q("/" + ROOT_UUID), ["reference", q(ref)], ["unit", "1"]]]]]
        items.append(sy)

    def add_glabel(net, x, y, ang):
        shape = "input" if ang == 0 else ("output" if ang == 180 else "bidirectional")
        items.append(["global_label", q(net), ["shape", shape],
                      ["at", fx(x), fx(y), fx(ang)],
                      ["fields_autoplaced", "yes"],
                      ["effects", ["font", ["size", "1.0", "1.0"]],
                       ["justify", "left" if ang == 0 else "right"]],
                      ["uuid", q(U())],
                      ["property", "Intersheetrefs", q("${INTERSHEET_REFS}"),
                       ["at", fx(x), fx(y), "0"], ["effects",
                        ["font", ["size", "1.27", "1.27"]], ["hide"]]]])

    def add_stub(x1, y1, x2, y2):
        items.append(["wire", ["pts", ["xy", fx(x1), fx(y1)], ["xy", fx(x2), fx(y2)]],
                      ["stroke", ["width", "0"], ["type", "default"]],
                      ["uuid", q(U())]])

    def add_nc(x, y):
        items.append(["no_connect", ["at", fx(x), fx(y)], ["uuid", q(U())]])

    for c in NL.COMPS:
        ref = c["ref"]
        px = round(PLACE[ref][0] / 2.54) * 2.54
        py = round(PLACE[ref][1] / 2.54) * 2.54
        s = c["sym"]
        if s == NL.S_HX:
            key = ("catfeeder", "HX711")
        elif s == NL.S_L9110S:
            key = ("catfeeder", "L9110S")
        else:
            lib, nm = s
            key = (lib, nm)
        blk = lib_syms[key]
        if key[0] == "catfeeder":
            pins = pins_of(blk)
        else:
            base_blk, pins = resolve_pins(libmap, key[0], key[1])
            if base_blk is not blk and pins:
                # 派生符号：内嵌基符号定义、改名为派生名并去除 extends 引用
                base_name = unq(base_blk[1])
                s = ser(base_blk)
                s = s.replace('(symbol "%s' % base_name, '(symbol "%s' % key[1])
                s = re.sub(r'\(extends "[^"]+"\)', '', s)
                ren = parse(s)[0]
                lib_syms[key] = ren
                blk = ren
        by_num = {p[0]: p for p in pins}
        by_name = {p[1]: p for p in pins}
        fp = "%s:%s" % (c["fp"][0], c["fp"][1])
        # 解析本器件引脚 -> (number, net)
        resolved = []
        for pin, net in c["pins"]:
            if isinstance(pin, int) or (isinstance(pin, str) and pin.isdigit()):
                resolved.append((str(pin), net))
            else:
                strip = lambda nm: nm.replace("~{", "").replace("}", "")
                cand = [p for p in pins if unq(p[1]) == pin or strip(unq(p[1])) == strip(pin)]
                if not cand:
                    raise SystemExit("pin %s not found on %s (%s)" % (pin, ref, key))
                for p in cand:          # 同名多焊盘（GND/VBUS/SHIELD…）全部连接
                    resolved.append((p[0], net))
        used_pins[ref] = [num for num, _ in resolved]

        # 符号实例
        props = [["property", "Reference", q(ref), ["at", fx(px), fx(py), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["hide"]]],
                 ["property", "Value", q(c["value"]), ["at", fx(px), fx(py + 6), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["hide"]]],
                 ["property", "Footprint", q(fp), ["at", fx(px), fx(py), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["hide"]]],
                 ["property", "Datasheet", q("~"), ["at", fx(px), fx(py), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["hide"]]],
                 ["property", "Manufacturer", q(c["mfr"]), ["at", fx(px), fx(py), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["hide"]]],
                 ["property", "MPN", q(c["mpn"]), ["at", fx(px), fx(py), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["hide"]]]]
        sy = ["symbol", ["lib_id", q("%s:%s" % key)], ["at", fx(px), fx(py), "0"],
              ["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"],
              ["on_board", "yes"], ["dnp", "no"], ["uuid", q(U())]] + props
        for p in pins:
            if p[0] in used_pins[ref]:
                sy.append(["pin", q(p[0]), ["uuid", q(U())]])
        sy.append(["instances", ["project", q("cat_feeder"),
                                  ["path", q("/" + ROOT_UUID), ["reference", q(ref)], ["unit", "1"]]]])
        items.append(sy)

        # 未列入网络表的引脚自动 NC（如 U1 的 IO3/IO36/IO37）
        listed = set(used_pins[ref])
        for p in pins:
            if p[0] not in listed:
                add_nc(px + p[2], py - p[3])
        seen_pos = set()
        # 每个引脚：stub + 标签/电源/NC（同位引脚只出一次 stub）
        for num, net in resolved:
            p = by_num[num]
            _, _, lx, ly, ang = p
            posk = (round(lx, 3), round(ly, 3))
            if posk in seen_pos:
                continue
            seen_pos.add(posk)
            # lib(Y上) -> sheet(Y下)
            sx, sy_ = px + lx, py - ly
            rad = {"0": (1, 0), "90": (0, 1), "180": (-1, 0), "270": (0, -1)}[("%g" % ang).rstrip(".")]
            # lib 外向 = -(cos,sin)；sheet Y 翻转 → (-cos, +sin)
            dx, dy = -rad[0] * 2.54, rad[1] * 2.54
            ex, ey = sx + dx, sy_ + dy
            if net is None:
                add_nc(sx, sy_)
                continue
            add_stub(sx, sy_, ex, ey)
            if net in POWER_NETS:
                add_power(net, ex, ey, justify_up=(dy < 0))
            else:
                add_glabel(net, ex, ey, 0 if dx > 0 else 180)

    for i, net in enumerate(["GND", "+5V", "+12V", "12V_P"]):
        pwr_n[0] += 1
        ref = "#PWR%04d" % pwr_n[0]
        fx_, fy_ = 20.32 + i * 10.16, 403.86
        items.append(["symbol", ["lib_id", q("catfeeder:PWR_FLAG")],
                      ["at", fx(fx_), fx(fy_), "0"], ["unit", "1"],
                      ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
                      ["dnp", "no"], ["uuid", q(U())],
                      ["property", "Reference", q(ref), ["at", fx(fx_), fx(fy_), "0"],
                       ["effects", ["hide", "yes"]]],
                      ["property", "Value", q("PWR_FLAG"),
                       ["at", fx(fx_), fx(fy_ - 3), "0"],
                       ["effects", ["font", ["size", "1.27", "1.27"]]]],
                      ["instances", ["project", q("cat_feeder"),
                                     ["path", q("/" + ROOT_UUID),
                                      ["reference", q(ref)], ["unit", "1"]]]]])
        add_glabel(net, fx_, fy_, 90)

    # ---- lib_symbols（此刻所有派生符号已被重命名副本替换）----
    lib_symbols = []
    seen = set()
    for (lib, nm), blk in sorted(lib_syms.items()):
        key = lib + ":" + nm
        if key in seen:
            continue
        seen.add(key)
        b = [x for x in blk]
        b[0], b[1] = "symbol", q(key)
        lib_symbols.append(b)
    lib_symbols.sort(key=lambda b: unq(b[1]))

    root = ["kicad_sch",
            ["version", SHEET_VERSION],
            ["generator", "catfeeder_gen"],
            ["generator_version", "10.0"],
            ["uuid", q(ROOT_UUID)],
            ["paper", "A2"],
            ["title_block",
             ["title", q("CatFeeder-T turntable multi-cat RFID feeder")],
             ["date", q("2026-11-19")],
             ["rev", q("2.0")],
             ["comment", "1", q("generated from pcb/netlist.py - single source of truth")]],
            ["lib_symbols"] + lib_symbols] + items + [
            ["sheet_instances", ["path", q("/"), ["page", q("1")]]]
    ]
    return root

ROOT_UUID = "00000000-0000-0000-0000-0000000000ca"

SYMLIBS = ["Connector", "Connector_Generic", "Device", "LED", "Mechanical",
           "Regulator_Linear", "Regulator_Switching", "RF_Module", "Switch",
           "Transistor_Array"]
FPLIBS = ["Button_Switch_THT", "Capacitor_SMD", "Connector_PinHeader_2.54mm",
          "Connector_USB", "Diode_SMD", "Fuse", "Inductor_SMD", "LED_SMD",
          "MountingHole", "Package_SO", "Package_TO_SOT_SMD", "Regulator_Switching",
          "RF_Module", "Resistor_SMD", "TerminalBlock_Phoenix"]

def write_tables(outdir):
    sym = ["sym_lib_table"] + [["lib", ["name", q(n)], ["type", q("KiCad")],
                                ["uri", q("${KICAD_SYMBOL_DIR}/%s.kicad_sym" % n)],
                                ["options", q("")], ["descr", q("")]] for n in SYMLIBS]
    sym.append(["lib", ["name", q("catfeeder")], ["type", q("KiCad")],
                ["uri", q("${KICAD_SYMBOL_DIR}/power.kicad_sym")], ["options", q("")],
                ["descr", q("alias for embedded customs")]])
    with open(os.path.join(outdir, "sym-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write(ser(sym) + "\n")
    fp = ["fp_lib_table"] + [["lib", ["name", q(n)], ["type", q("KiCad")],
                              ["uri", q("${KICAD_FOOTPRINT_DIR}/%s.pretty" % n)],
                              ["options", q("")], ["descr", q("")]] for n in FPLIBS]
    with open(os.path.join(outdir, "fp-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write(ser(fp) + "\n")

def main():
    tree = build()
    out = os.path.join(HERE, "kicad")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "design.kicad_sch")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(ser(tree) + "\n")
    write_tables(out)
    print("wrote", path, os.path.getsize(path), "bytes")

if __name__ == "__main__":
    main()
