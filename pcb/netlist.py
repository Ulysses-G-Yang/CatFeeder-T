# -*- coding: utf-8 -*-
"""CatFeeder-T（v2 转盘版）原理图/PCB/BOM/接线表单一事实源。
引脚冻结表与 docs/architecture_v2.md §5 一致（碗位2 删除 → 转盘子系统：
L9110S H 桥 IO15/16、编码器 AB IO17/18、槽位索引 TIDX IO21）；
HX711 SOP-16 引脚号遵循官方 datasheet：
1 VSUP 2 BASE 3 AVDD 4 VFB 5 AGND 6 VBG 7 INA- 8 INA+ 9 INB- 10 INB+ 11 PD_SCK
12 DOUT 13 XO 14 XI 15 RATE 16 DVDD（本项目：片内稳压器不用→VSUP/AVDD=+5V、
DVDD=+3V3、VFB=GND、BASE/VBG/INB/XO 悬空、XI=GND（片内振荡）、RATE=GND 10SPS）。
符号引用 ("lib","Name")，pin 按名称（IC，运行时解析编号）或编号（无源件）。
PCB 布局锚点：mm，原点左下，板 100×80；gen_board.py 会做碰撞松弛微调。"""

NC = None

S_ESP32 = ("RF_Module", "ESP32-S3-WROOM-1")
S_LM2596 = ("Regulator_Switching", "LM2596S-5")
S_AMS = ("Regulator_Linear", "AMS1117-3.3")
S_ULN = ("Transistor_Array", "ULN2003A")
S_USBC = ("Connector", "USB_C_Receptacle")
S_R = ("Device", "R")
S_C = ("Device", "C")
S_L = ("Device", "L")
S_FUSE = ("Device", "Polyfuse")
S_D = ("Device", "D_Schottky")
S_NPN = ("Device", "Q_NPN")
S_NFET = ("Device", "Q_NMOS")
S_PFET = ("Device", "Q_PMOS")
S_WS = ("LED", "WS2812B")
S_SW = ("Switch", "SW_Push")
S_HX = "CUSTOM_HX711"

F_ESP32 = ("RF_Module", "ESP32-S3-WROOM-1")
F_TO263 = ("Package_TO_SOT_SMD", "TO-263-5_TabPin3")
F_SOT223 = ("Package_TO_SOT_SMD", "SOT-223-3_TabPin2")
F_SOIC16 = ("Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm")
S_L9110S = "CUSTOM_L9110S"
F_SOIC8 = ("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm")
F_SOT23 = ("Package_TO_SOT_SMD", "SOT-23")
F_SMA = ("Diode_SMD", "D_SMA")
F_WS = ("LED_SMD", "LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm")
F_L = ("Inductor_SMD", "L_Bourns_SRN6045TA")
F_FUSE = ("Fuse", "Fuse_1206_3216Metric")
F_USBC = ("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12")
F_TB2 = ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal")
F_H = lambda n: ("Connector_PinHeader_2.54mm", "PinHeader_1x%02d_P2.54mm_Vertical" % n)
F_SW = ("Button_Switch_THT", "SW_PUSH_6mm_H5mm")
F_R0603 = ("Resistor_SMD", "R_0603_1608Metric")
F_C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
F_C0805 = ("Capacitor_SMD", "C_0805_2012Metric")
F_C1206 = ("Capacitor_SMD", "C_1206_3216Metric")
F_EL63 = ("Capacitor_SMD", "CP_Elec_6.3x7.7")
F_EL810 = ("Capacitor_SMD", "CP_Elec_8x10.5")
F_MH = ("MountingHole", "MountingHole_3.2mm_M3")

COMPS = []

def C_(ref, value, sym, fp, pins, mpn="", mfr="", x=0.0, y=0, rot=0):
    COMPS.append(dict(ref=ref, value=value, sym=sym, fp=fp, pins=pins,
                      mpn=mpn, mfr=mfr, x=x, y=y, rot=rot))

# ============ 电源（顶左横排；U1 天线朝板上缘，铜箔禁铺区见 gen_board） ============
C_("J2", "DC 12V", ("Connector_Generic", "Conn_01x02"), F_TB2,
   [(1, "+12V"), (2, "GND")], "TB-5.0-2P", "CJT", x=20, y=74.295, rot=90)
C_("F1", "Polyfuse 2A", S_FUSE, F_FUSE,
   [(1, "+12V"), (2, "12V_F")], "0ZCJ0020FF2E", "Bel Fuse", x=27, y=76.835, rot=0)
C_("D1", "SS34", S_D, F_SMA,
   [("A", "12V_F"), ("K", "12V_P")], "SS34", "MDD", x=33, y=76.835, rot=0)
C_("C1", "470uF/16V", S_C, F_EL810,
   [(1, "12V_P"), (2, "GND")], "16PK470MEFC8X10", "Rubycon", x=11.5, y=63.5, rot=90)
C_("C2", "100n/50V", S_C, F_C1206,
   [(1, "12V_P"), (2, "GND")], "CL31B104KBCNNNC", "Samsung", x=18, y=66.04, rot=90)
C_("U2", "LM2596S-5.0", S_LM2596, F_TO263,
   [("VIN", "12V_P"), ("GND", "GND"), ("OUT", "SW"), ("FB", "+5V"),
    ("~{ON}/OFF", "GND")], "LM2596S-5.0", "TI", x=32, y=67.31, rot=90)
C_("D2", "SS34", S_D, F_SMA,
   [("A", "GND"), ("K", "SW")], "SS34", "MDD", x=41, y=77.47, rot=270)
C_("L1", "33uH/2A", S_L, F_L,
   [(1, "SW"), (2, "+5V")], "SRN6045TA-330M", "Bourns", x=43.5, y=71.12, rot=90)
C_("C3", "470uF/10V", S_C, F_EL810,
   [(1, "+5V"), (2, "GND")], "10PK470MEFC8X10", "Rubycon", x=43, y=52.705, rot=90)
C_("C4", "100n/50V", S_C, F_C1206,
   [(1, "+5V"), (2, "GND")], "CL31B104KBCNNNC", "Samsung", x=48, y=77.47, rot=0)
C_("U3", "AMS1117-3.3", S_AMS, F_SOT223,
   [("VI", "+5V"), ("GND", "GND"), ("VO", "+3V3")], "AMS1117-3.3", "AMS", x=36, y=62.23, rot=180)
C_("C7", "22uF/10V", S_C, F_EL63,
   [(1, "+5V"), (2, "GND")], "10PK22MEFC6X7", "Rubycon", x=30, y=53.34, rot=0)
C_("C5", "22uF/10V", S_C, F_EL63,
   [(1, "+3V3"), (2, "GND")], "10PK22MEFC6X7", "Rubycon", x=20, y=40.005, rot=0)
C_("C6", "100n", S_C, F_C0603,
   [(1, "+3V3"), (2, "GND")], "CL10B104KB8NNNC", "Samsung", x=43.5, y=64.135, rot=90)
C_("C18", "22uF/10V", S_C, F_EL63,
   [(1, "+3V3"), (2, "GND")], "10PK22MEFC6X7", "Rubycon", x=40, y=29.21, rot=0)
C_("C19", "100n", S_C, F_C0603,
   [(1, "+3V3"), (2, "GND")], "CL10B104KB8NNNC", "Samsung", x=74, y=24.765, rot=90)
C_("C8", "470uF/10V", S_C, F_EL810,
   [(1, "+5V"), (2, "GND")], "10PK470MEFC8X10", "Rubycon", x=88, y=76.835, rot=0)   # v2：让出 ULN→MOTOR1 通道

# ============ 主控（模块天线朝板上缘） ============
C_("U1", "ESP32-S3-WROOM-1-N8R2", S_ESP32, F_ESP32, [
    ("3V3", "+3V3"), ("EN", "EN"),
    ("IO0", "BTN1"), ("IO1", "SDA"), ("IO2", "SCL"),
    ("IO4", "ST1_IN1"), ("IO5", "ST1_IN2"), ("IO6", "ST1_IN3"), ("IO7", "ST1_IN4"),
    ("IO8", "HALL1"), ("IO9", "SERVO1"), ("IO10", "IR1"),
    ("IO11", "SCK1"), ("IO12", "DOUT1"), ("IO13", "RFID1_TX"), ("IO14", "GATE1"),
    ("IO15", "TT_INA"), ("IO16", "TT_INB"), ("IO17", "ENC_A"), ("IO18", "ENC_B"),
    ("USB_D-", "USB_DM"), ("USB_D+", "USB_DP"), ("IO21", "TIDX"),
    ("IO35", "BTN2"), ("IO38", NC), ("IO39", NC),
    ("IO40", NC), ("IO41", NC), ("IO42", NC),
    ("IO45", "BUZZ"), ("IO46", NC), ("IO47", NC), ("IO48", "WS_IN"),
    ("TXD0", NC), ("RXD0", NC),
    ("GND", "GND"),
], "ESP32-S3-WROOM-1-N8R2", "Espressif", x=58, y=55.88, rot=0)
C_("R17", "10k", S_R, F_R0603, [(1, "EN"), (2, "+3V3")], "RC0603FR-0710KL", "Yageo", x=38, y=45.72, rot=0)
C_("C11", "1uF", S_C, F_C0603, [(1, "EN"), (2, "GND")], "CL10B105KB8NNNC", "Samsung", x=38, y=41.91, rot=90)
C_("SW1", "BOOT", S_SW, F_SW, [(1, "BTN1"), (2, "GND")], "TS-1187A", "XKB", x=40, y=8.255, rot=0)
C_("SW2", "MENU", S_SW, F_SW, [(1, "BTN2"), (2, "GND")], "TS-1187A", "XKB", x=76, y=8.255, rot=0)
C_("R13", "4.7k", S_R, F_R0603, [(1, "SDA"), (2, "+3V3")], "RC0603FR-074K7L", "Yageo", x=40, y=22.225, rot=90)
C_("R14", "4.7k", S_R, F_R0603, [(1, "SCL"), (2, "+3V3")], "RC0603FR-074K7L", "Yageo", x=45, y=22.225, rot=90)
C_("J3", "OLED", ("Connector_Generic", "Conn_01x04"), F_H(4),
   [(1, "GND"), (2, "+3V3"), (3, "SCL"), (4, "SDA")], "PH2.0-4P", "CJT", x=26, y=8.255, rot=180)
C_("R12", "330R", S_R, F_R0603, [(1, "WS_IN"), (2, "WS_DI")], "RC0603FR-07330RL", "Yageo", x=77, y=36.195, rot=0)
C_("D6", "WS2812B", S_WS, F_WS,
   [("VDD", "+3V3"), ("DIN", "WS_DI"), ("DOUT", "WS_DI2"), ("VSS", "GND")],
   "WS2812B", "Worldsemi", x=89, y=34.29, rot=90)
C_("D7", "WS2812B", S_WS, F_WS,
   [("VDD", "+3V3"), ("DIN", "WS_DI2"), ("DOUT", NC), ("VSS", "GND")],
   "WS2812B", "Worldsemi", x=89, y=43.815, rot=90)
C_("C9", "100n", S_C, F_C0603, [(1, "+3V3"), (2, "GND")], "CL10B104KB8NNNC", "Samsung", x=84, y=31.75, rot=0)
C_("C10", "100n", S_C, F_C0603, [(1, "+3V3"), (2, "GND")], "CL10B104KB8NNNC", "Samsung", x=84, y=45.72, rot=0)
C_("R11", "1k", S_R, F_R0603, [(1, "BUZZ"), (2, "BUZZ_B")], "RC0603FR-071KL", "Yageo", x=24, y=17.145, rot=0)
C_("Q3", "S8050", S_NPN, F_SOT23,
   [("B", "BUZZ_B"), ("E", "GND"), ("C", "BUZZ_C")], "S8050", "SL", x=20, y=12.065, rot=90)
C_("J16", "BUZZER", ("Connector_Generic", "Conn_01x02"), F_H(2),
   [(1, "BUZZ_C"), (2, "+5V")], "PH2.0-2P", "CJT", x=14, y=8.255, rot=180)

# ============ USB-C（仅烧录/日志，不自取电） ============
C_("J1", "USB_C", S_USBC, F_USBC, [
    ("VBUS", NC), ("GND", "GND"),
    ("CC1", "CC1"), ("CC2", "CC2"), ("D+", "USB_DP"), ("D-", "USB_DM"),
    ("SBU1", NC), ("SBU2", NC), ("SHIELD", "GND"),
], "TYPE-C-31-M-12", "HRO", x=58, y=6, rot=0)
C_("R1", "5.1k", S_R, F_R0603, [(1, "CC1"), (2, "GND")], "RC0603FR-075K1L", "Yageo", x=50, y=12.065, rot=0)
C_("R2", "5.1k", S_R, F_R0603, [(1, "CC2"), (2, "GND")], "RC0603FR-075K1L", "Yageo", x=66, y=12.065, rot=0)

# ============ 碗位 1（右列） ============
C_("U6", "ULN2003A", S_ULN, F_SOIC16, [
    (1, "ST1_IN1"), (2, "ST1_IN2"), (3, "ST1_IN3"), (4, "ST1_IN4"),
    (5, NC), (6, NC), (7, NC), (8, "GND"), (9, "+5V"),
    (10, NC), (11, NC), (12, NC),
    (13, "M1_D"), (14, "M1_C"), (15, "M1_B"), (16, "M1_A"),
], "ULN2003A", "TI", x=77, y=71.755, rot=0)
C_("J4", "MOTOR1", ("Connector_Generic", "Conn_01x05"), F_H(5),
   [(1, "+5V"), (2, "M1_A"), (3, "M1_B"), (4, "M1_C"), (5, "M1_D")],
   "PH2.0-5P", "CJT", x=96, y=66.04, rot=270)
C_("J6", "RFID1", ("Connector_Generic", "Conn_01x04"), F_H(4),
   [(1, "5V_RF1"), (2, "GND"), (3, "RFID1_T"), (4, NC)],
   "PH2.0-4P", "CJT", x=96, y=53.975, rot=270)
C_("C12", "100n", S_C, F_C0603, [(1, "5V_RF1"), (2, "GND")], "CL10B104KB8NNNC", "Samsung", x=90, y=57.785, rot=0)
C_("R3", "1k", S_R, F_R0603, [(1, "RFID1_T"), (2, "RFID1_TX")], "RC0603FR-071KL", "Yageo", x=90, y=53.975, rot=0)
C_("R5", "2k", S_R, F_R0603, [(1, "RFID1_TX"), (2, "GND")], "RC0603FR-072KL", "Yageo", x=90, y=50.165, rot=0)
C_("Q4", "AO3400", S_NFET, F_SOT23,
   [("G", "GATE1"), ("S", "GND"), ("D", "GT1")], "AO3400A", "AOS", x=85, y=62.23, rot=90)
C_("R15", "10k", S_R, F_R0603, [(1, "GT1"), (2, "+5V")], "RC0603FR-0710KL", "Yageo", x=89, y=64.135, rot=0)
C_("Q1", "AO3401", S_PFET, F_SOT23,
   [("G", "GT1"), ("S", "+5V"), ("D", "5V_RF1")], "AO3401A", "AOS", x=85, y=53.975, rot=270)
C_("U4", "HX711", S_HX, F_SOIC16, [
    (1, "+5V"), (2, NC), (3, "+5V"), (4, "GND"), (5, "GND"), (6, NC),
    (7, "LC1_AN"), (8, "LC1_AP"), (9, NC), (10, NC), (11, "SCK1"), (12, "DOUT1"),
    (13, NC), (14, "GND"), (15, "GND"), (16, "+3V3"),
], "HX711", "Avia", x=77, y=43.815, rot=0)
C_("C14", "100n", S_C, F_C0603, [(1, "+3V3"), (2, "GND")], "CL10B104KB8NNNC", "Samsung", x=85, y=36.195, rot=0)
C_("C16", "10uF", S_C, F_C0805, [(1, "+5V"), (2, "GND")], "CL21A106KOQNNNE", "Samsung", x=85, y=31.75, rot=0)
C_("J8", "LOADCELL1", ("Connector_Generic", "Conn_01x04"), F_H(4),
   [(1, "+5V"), (2, "GND"), (3, "LC1_AP"), (4, "LC1_AN")], "PH2.0-4P", "CJT", x=96, y=41.91, rot=270)
C_("J12", "HALL1", ("Connector_Generic", "Conn_01x03"), F_H(3),
   [(1, "GND"), (2, "+5V"), (3, "HALL1")], "PH2.0-3P", "CJT", x=96, y=29.845, rot=270)
C_("R7", "10k", S_R, F_R0603, [(1, "HALL1"), (2, "+3V3")], "RC0603FR-0710KL", "Yageo", x=89, y=27.94, rot=0)
C_("J14", "IR1", ("Connector_Generic", "Conn_01x03"), F_H(3),
   [(1, "GND"), (2, "+5V"), (3, "IR1")], "PH2.0-3P", "CJT", x=96, y=19.685, rot=270)
C_("R9", "10k", S_R, F_R0603, [(1, "IR1"), (2, "+3V3")], "RC0603FR-0710KL", "Yageo", x=89, y=19.685, rot=0)
C_("J10", "SERVO1", ("Connector_Generic", "Conn_01x03"), F_H(3),
   [(1, "GND"), (2, "+5V"), (3, "SERVO1")], "PH2.0-3P", "CJT", x=96, y=12.7, rot=270)

# ============ 转盘子系统（N20 闭环驱动 + 编码 + 槽位索引） ============
C_("U8", "L9110S", S_L9110S, F_SOIC8, [
    (1, "TT_INA"), (2, "TT_INB"), (3, "GND"), (4, "GND"),
    (5, "MTT_A"), (6, NC), (7, "MTT_B"), (8, "+5V"),
], "L9110S", "UTC", x=30, y=40.005, rot=0)
C_("J17", "MOTOR_TT", ("Connector_Generic", "Conn_01x02"), F_H(2),
   [(1, "MTT_A"), (2, "MTT_B")], "PH2.0-2P", "CJT", x=8, y=59.69, rot=90)
C_("J18", "ENC_TT", ("Connector_Generic", "Conn_01x04"), F_H(4),
   [(1, "+3V3"), (2, "GND"), (3, "ENC_A"), (4, "ENC_B")],
   "PH2.0-4P", "CJT", x=8, y=40.005, rot=90)
C_("R18", "10k", S_R, F_R0603, [(1, "ENC_A"), (2, "+3V3")], "RC0603FR-0710KL", "Yageo", x=14, y=34.29, rot=90)
C_("R19", "10k", S_R, F_R0603, [(1, "ENC_B"), (2, "+3V3")], "RC0603FR-0710KL", "Yageo", x=14, y=29.845, rot=90)
C_("J19", "TIDX", ("Connector_Generic", "Conn_01x03"), F_H(3),
   [(1, "GND"), (2, "+5V"), (3, "TIDX")], "PH2.0-3P", "CJT", x=8, y=24.13, rot=90)
C_("R20", "10k", S_R, F_R0603, [(1, "TIDX"), (2, "+3V3")], "RC0603FR-0710KL", "Yageo", x=14, y=22.225, rot=0)

# ============ 安装孔（冻结对称阵 88×68，与 pcb_mount_v2 台阶柱 ±44/±34 一致） ============
for i, (mx, my) in enumerate([(6, 6), (94, 6), (6, 74), (94, 74)]):  # 跨 88×68 对称阵（F-14）
    C_("MH%d" % (i + 1), "M3", ("Mechanical", "MountingHole"), F_MH,
       [], "M3x6", "n/a", x=mx, y=my, rot=0)

# 铺铜网络（GND 全板 / +5V 分区）；12V 链与 +3V3 主干走宽线（WIDE_NETS, mm）
ZONE_NETS = ["GND", "+5V"]
WIDE_NETS = {"+12V": 0.5, "12V_F": 0.5, "12V_P": 0.5, "SW": 0.5, "+5V": 0.4, "+3V3": 0.4}

if __name__ == "__main__":
    import collections
    nets = collections.defaultdict(list)
    for c in COMPS:
        for pin, net in c["pins"]:
            if net:
                nets[net].append((c["ref"], str(pin)))
    print("components:", len(COMPS), " nets:", len(nets))
    singles = [n for n, p in nets.items() if len(p) < 2]
    print("single-pin nets (must be empty):", singles)
