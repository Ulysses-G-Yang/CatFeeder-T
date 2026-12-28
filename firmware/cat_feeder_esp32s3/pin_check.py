#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""固件 ↔ PCB 引脚一致性静态校验 v2（转盘版，不依赖工具链）。
对照 firmware config.h 与 pcb/netlist.py 冻结表（docs/architecture_v2.md §5），
任一不一致即退出码非 0。用法: python pin_check.py"""
import re
import sys
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(ROOT, "..", "..", "pcb")))
import netlist as NL  # noqa: E402

cfg = open(os.path.join(ROOT, "src", "config.h"), encoding="utf-8").read()
io2pad = {
    "IO1": "39", "IO2": "38", "IO4": "4", "IO5": "5", "IO6": "6", "IO7": "7",
    "IO8": "12", "IO9": "17", "IO10": "18", "IO11": "19", "IO12": "20",
    "IO13": "21", "IO14": "22", "IO15": "8", "IO16": "9", "IO17": "10",
    "IO18": "11", "IO21": "23", "IO35": "28",
    "IO45": "26", "IO48": "25", "IO0": "27",
}

# 固件声明的（信号名, 引脚号）
fw = {}
for m in re.finditer(r"^#define\s+(\w+_PIN)\s+(\d+)\s*(?://.*)?$", cfg, re.M):
    fw[m.group(1)] = int(m.group(2))
for m in re.finditer(r"#define ST1_PINS \{(\d+), (\d+), (\d+), (\d+)\}", cfg):
    for i, g in enumerate(m.groups()):
        fw["ST1_IN%d" % (i + 1)] = int(g)

# netlist 侧：U1 每个名称引脚的网络
u1 = next(c for c in NL.COMPS if c["ref"] == "U1")
io_net = {}
for pin, net in u1["pins"]:
    if isinstance(pin, str) and pin.startswith("IO") and pin in io2pad:
        io_net[pin] = net

# 期望映射（v2）：固件宏 → (U1 IO 名, 网络)
EXPECT = {
    "RFID1_RX_PIN": ("IO13", "RFID1_TX"), "RFID1_GATE_PIN": ("IO14", "GATE1"),
    "IR1_PIN": ("IO10", "IR1"),
    "HX1_SCK_PIN": ("IO11", "SCK1"), "HX1_DOUT_PIN": ("IO12", "DOUT1"),
    "HALL1_PIN": ("IO8", "HALL1"),
    "SERVO1_PIN": ("IO9", "SERVO1"),
    "I2C_SDA_PIN": ("IO1", "SDA"), "I2C_SCL_PIN": ("IO2", "SCL"),
    "BTN1_PIN": ("IO0", "BTN1"), "BTN2_PIN": ("IO35", "BTN2"),
    "BUZZER_PIN": ("IO45", "BUZZ"), "WS_PIN": ("IO48", "WS_IN"),
    "ST1_IN1": ("IO4", "ST1_IN1"), "ST1_IN2": ("IO5", "ST1_IN2"),
    "ST1_IN3": ("IO6", "ST1_IN3"), "ST1_IN4": ("IO7", "ST1_IN4"),
    # ---- v2 转盘子系统（碗位 2 回收改派） ----
    "TT_INA_PIN": ("IO15", "TT_INA"), "TT_INB_PIN": ("IO16", "TT_INB"),
    "TT_ENC_A_PIN": ("IO17", "ENC_A"), "TT_ENC_B_PIN": ("IO18", "ENC_B"),
    "TT_TIDX_PIN": ("IO21", "TIDX"),
}

bad = 0
print("%-16s %-6s %-6s %-12s %s" % ("FW macro", "fw#", "pad#", "net(期望)", "verdict"))
for macro, (io, netname) in EXPECT.items():
    if macro not in fw:
        print("%-16s MISSING in config.h" % macro)
        bad += 1
        continue
    pad = io2pad[io]
    nl_net = io_net.get(io)
    if nl_net != netname:
        print("%-16s %-6d pad%-3s %-12s MISMATCH(netlist=%s)"
              % (macro, fw[macro], pad, netname, nl_net))
        bad += 1
    else:
        print("%-16s %-6d pad%-3s %-12s OK" % (macro, fw[macro], pad, netname))

print("USB DM/DP 由原生 USB（IO19/20）承担，netlist 网络 =",
      io_net.get("IO19"), io_net.get("IO20"))
print("\n%s" % ("PIN CHECK: PASS" if bad == 0 else "PIN CHECK: %d MISMATCH" % bad))
sys.exit(1 if bad else 0)
