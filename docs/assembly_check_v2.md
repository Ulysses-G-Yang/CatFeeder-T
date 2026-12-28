# CatFeeder-T 装配检查报告（docs/assembly_check_v2.md）

> 生成方式：`freecadcmd assembly_v2.py`（2026-11-20 实跑，退出码 0）。
> 方法：全部 17 打印体置于机器工程位（转子组旋转 210°，料仓盖置 z244，小齿轮置
> N20 轴）+ 7 个 COTS 幽灵件（轴承/载荷/主轴/N20/SG90/RFID/PCB）包络参考。
> 判据：bbox 预筛 → `distToShape` 距离场（>1 µm 判无干涉）→ 零距离时 `common()`
> 交叠体积。旋转包络：转盘+内衬 6 相位 ×30°（6 重对称全覆盖 360°）。
> **结论：UNADJUDICATED = 0**（136 静态对 + 6×12 扫描对 + 7×17 幽灵对，唯一
> 接触为白名单裁决项）。

## 1. 设计接触（白名单裁决，非干涉）

| 对 | 体积 | 性质 |
|---|---|---|
| turntable × pinion_n20 | 459 mm³ | 96T 内齿 × 16T 小齿轮啮合区（齿隙已建模；静态 + 6 相位均存在，运动副设计接触） |

## 2. 静态逐对结果

136 对中除上表外**全部交叠体积 = 0**（`check_progress.log` 137 行 pair 记录，
136 行 → 0.000）。关键配合面（面接触，体积 0）：罩分型面 z156.2/155.8、
料仓法兰-甲板 z155/160、甲板耳-罩垫 z151.8、PCB 座腿-舱底 z4、门底-枢轴柱脚
顶面 z52（兼止推）、门眼孔-枢轴柱（Ø4.2/Ø4.0 径向 0.1 间隙）。

## 3. 逐对间隙表（关键运动/装配对，设计值 + 检查证实无交叠）

| # | 对 | 间隙 | 说明 |
|---|---|---|---|
| G-01 | turntable(Ø220) ↔ dome_lower 内壁 | 径向 ≥60 mm（z80 赤道 r172.6 内壁 vs 盘 r110） | 旋转扫掠最大余量 |
| G-02 | turntable 底面 z50 ↔ TIDX 支架柱顶 z49 | 1.0 mm（<5 mm 爪不可入，SAFETY） | 槽位霍尔支架在盘下扫掠区 |
| G-03 | turntable 底面 z50 ↔ N20 机体顶 z46 | 4.0 mm | 电机在盘下扫掠区 |
| G-04 | liner_tray 板顶 z85.5 ↔ chute_v2 锥口 z88 | 2.5 mm（<5 mm，SAFETY） | 落粮口-旋转内衬 |
| G-05 | liner_tray 板顶 z85.5 ↔ plate_bottom 底 z125 | 39.5 mm | 转子组悬高 |
| G-06 | turntable ↔ RFID 舱垫（z118..152） | 垂向 ≥32.5 mm | 天线净空（rfid.md [SAFETY]） |
| G-07 | dome_upper 检修口 Ø156 ↔ 料仓盖 Ø152 | 2.0 mm 径向 | 盖经顶口装入 |
| G-08 | hopper_v2 桶顶 r70.4 ↔ 罩内壁（z244） | ≥9 mm | 桶-罩 |
| G-09 | float_plate(Ø110) ↔ PCB 舱北墙（高 12） | 垂向 8 mm（z16 vs z24） | 浮动板-舱墙（墙降高避让） |
| G-10 | 浮动组 ↔ 基座（除载荷传感器外） | 无接触（悬置证实） | 称重路径唯一性 |
| G-11 | gate_shutter 弧板 ↔ dome 外壁 | 径向 1.0 mm（r176 vs 裙 r175） | 门贴壁滑摆 |
| G-12 | 进食口（az75.4..104.6）↔ 门弧关位（az66..108） | 每侧 ≥3.4° 覆盖余量 | 关位全盖 |
| G-13 | 门驱动柱颈槽 ↔ SG90 C 口 | 30 g 脱离力设计（实测项 T4） | 一推即脱 |
| G-14 | 转盘-罩底缘 | 垂向 ≥29 mm（盘顶 83.5 vs 裙底 52） | SAFETY 增补项 |
| G-15 | 主轴/轴承 ↔ 转盘中心岛 | Ø22 座 + Ø18 让位（配合） | 2×608ZZ |

## 4. 旋转包络（6 相位 ×30°）

| 相位 | turntable+liner × 12 静态件 | 结果 |
|---|---|---|
| 0/30/60/90/120/150° | 全部 | 0 交叠（除齿轮啮合白名单对） |

## 5. 幽灵件越界检查

| 幽灵 | 安装件（允许接触） | 越界 |
|---|---|---|
| bearing(2×608) | turntable 座 | 无 |
| loadcell(YZC-133) | base 立柱 / float_plate 凸台 | 无 |
| spindle(M8) | float_plate / turntable | 无 |
| n20 | float_plate 座 | 无 |
| sg90 | gate_bracket / dome_lower | 无 |
| rfid(JY-L601A) | dome_lower 檐下舱 | 无 |
| pcb(100×80) | pcb_mount_v2 台阶 / base 舱 | 无 |

## 6. 复现命令与证据

```
$ cd C:/Users/Public/cfv2   （脚本自 3d/freecad/ 拷入，ASCII 路径）
$ freecadcmd assembly_v2.py
  RESULT-BELOW
  CONTACT-OK pinion_n20 x turntable 459.1 mm^3 96T 内齿 x 16T 小齿轮啮合区…
  SWEEP-OK +0..+150 deg turntable x pinion_n20 459.1 mm^3（6 相位）
  UNADJUDICATED = 0
  ASSEMBLY SAVED
  EXIT=0
产物：3d/assembly/catfeeder_assembly_v2.FCStd(748KB) / .step(4.37MB)
```
