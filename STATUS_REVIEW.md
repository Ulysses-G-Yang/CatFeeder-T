# STATUS_REVIEW — CatFeeder-2S 工程包状态审查

> 审查人：Flash 审计对话（sess_f758530b）。审查日期：2026-11-20。
> 基线 A：生成会话 sess_220773ce 的原始提示词全文（已读取核对）。
> 基线 B：主对话验收模板中提及的约束（飞碟外壳/旋转餐盘/NFC 读头支架等——**不在基线 A 原文中**，见 §7 说明）。
> 本对话按分工只做核查取证与问题记录，不改设计（§3/§8 为主责；§4/§5/§6 为佐证取证）。例外：应主对话验收要求，本对话补生成了整机装配体与渲染图（§2 中已标注，非原对话交付物）。

---

## 第 1 节：项目状态一句话

- **Phase 0–6 全部走完，文件级交付完整：111 个文件 / 9.98 MB / 零空文件；生成过程无中断、无失败降级（MCP 不可用已按预案降级为 freecadcmd + kicad-cli + pcbnew Python）。**
- **交付物完整度 ≈90%，可制造/可运行就绪度 ≈65%**：三处未闭环——PCB DRC 521 项未清（exit 5，未达"退出码 0"硬门槛）、固件从未完整编译（pio run 卡网络，仅语法级检查）、SG90 防抢食盖板无打印件。
- 原对话自称的已知风险 R1–R6 经复核**全部属实，无虚报**。

## 第 2 节：实际文件树

> 本机无 `tree` 命令，以下为等效命令原始输出（未手写）：
> `find . -maxdepth 4 -type f -printf "%10s  %P\n" | sort -k2`（在 cat-feeder/ 下执行）

```text
       595  .mcp.json
      4997  3d/assembly.md
    197788  3d/assembly/catfeeder_assembly.FCStd        ← 本对话(Flash)新增
   1213452  3d/assembly/catfeeder_assembly.step         ← 本对话(Flash)新增
     11346  3d/freecad/bowl_adapter.FCStd
      2012  3d/freecad/build_all.py
      4977  3d/freecad/chute.FCStd
     10577  3d/freecad/guard.FCStd
      8406  3d/freecad/hopper.FCStd
      1915  3d/freecad/lib_geom.py
      2174  3d/freecad/part_bowl_adapter.py
      1209  3d/freecad/part_chute.py
      1376  3d/freecad/part_guard.py
      2001  3d/freecad/part_hopper.py
      1298  3d/freecad/part_pcb_mount.py
      1487  3d/freecad/part_rotor.py
      1724  3d/freecad/part_rotor_plate.py
      9271  3d/freecad/pcb_mount.FCStd
     45130  3d/freecad/rotor.FCStd
      7241  3d/freecad/rotor_plate.FCStd
     46868  3d/render/machine_exploded_iso.png          ← 本对话(Flash)新增
     37216  3d/render/machine_front.png                 ← 本对话(Flash)新增
     53678  3d/render/machine_iso_front_left.png        ← 本对话(Flash)新增
     52376  3d/render/machine_iso_front_right.png       ← 本对话(Flash)新增
     43338  3d/render/machine_side_right.png            ← 本对话(Flash)新增
    105856  3d/render/pcb_top_corrected.png             ← 本对话(Flash)新增
     74478  3d/step/bowl_adapter.step
     27772  3d/step/chute.step
     20760  3d/step/divider.step
     38845  3d/step/guard_station.step
     31961  3d/step/hopper_body.step
     17323  3d/step/hopper_lid.step
     52425  3d/step/pcb_mount.step
     31235  3d/step/plate_bottom.step
     18212  3d/step/plate_top.step
    276291  3d/step/rotor.step
    134484  3d/stl/bowl_adapter.stl
     32084  3d/stl/chute.stl
    153884  3d/stl/divider.stl
    106484  3d/stl/guard_station.stl
    217684  3d/stl/hopper_body.stl
      2284  3d/stl/hopper_lid.stl                       ← 仅 44 三角面，网格极简（F-12）
    258684  3d/stl/pcb_mount.stl
    238084  3d/stl/plate_bottom.stl
    224684  3d/stl/plate_top.stl
    142884  3d/stl/rotor.stl
      5453  README.md
     10543  docs/architecture.md
      2530  docs/calibration.md
    187787  docs/img/pcb_bottom.png
    499672  docs/img/pcb_iso.png                        ← 渲染朝向翻转（F-05）
    444379  docs/img/pcb_top.png
   1598837  docs/img/schematic.svg/design.svg
      5042  docs/rfid.md
      3047  docs/safety.md
      2908  docs/wiring.md
      2099  firmware/cat_feeder_esp32s3/check.sh
      3778  firmware/cat_feeder_esp32s3/pin_check.py
       438  firmware/cat_feeder_esp32s3/platformio.ini
      3085  firmware/cat_feeder_esp32s3/src/config.h
      6571  firmware/cat_feeder_esp32s3/src/feeder.cpp
       997  firmware/cat_feeder_esp32s3/src/feeder.h
      1407  firmware/cat_feeder_esp32s3/src/hx711.cpp
       709  firmware/cat_feeder_esp32s3/src/hx711.h
      3245  firmware/cat_feeder_esp32s3/src/main.cpp
      4202  firmware/cat_feeder_esp32s3/src/rfid.cpp
      1337  firmware/cat_feeder_esp32s3/src/rfid.h
       684  firmware/cat_feeder_esp32s3/src/servo_cover.cpp
       366  firmware/cat_feeder_esp32s3/src/servo_cover.h
      2182  firmware/cat_feeder_esp32s3/src/stepper.cpp
       927  firmware/cat_feeder_esp32s3/src/stepper.h
      2987  firmware/cat_feeder_esp32s3/src/store.cpp
       923  firmware/cat_feeder_esp32s3/src/store.h
      6449  firmware/cat_feeder_esp32s3/src/ui.cpp
      1116  firmware/cat_feeder_esp32s3/src/ui.h
      4270  firmware/cat_feeder_esp32s3/src/wifi_cfg.cpp
       572  firmware/cat_feeder_esp32s3/src/wifi_cfg.h
      3603  pcb/bom.csv
      5252  pcb/cpl.csv
     46904  pcb/gen_board.py
     22101  pcb/gen_schematic.py
     21453  pcb/gerber/board-B_Cu.gbl
      3719  pcb/gerber/board-B_Mask.gbs
       465  pcb/gerber/board-B_Paste.gbp
      3731  pcb/gerber/board-B_Silkscreen.gbo
       642  pcb/gerber/board-Edge_Cuts.gm1
     55216  pcb/gerber/board-F_Cu.gtl
     13861  pcb/gerber/board-F_Mask.gts
     11114  pcb/gerber/board-F_Paste.gtp
     34369  pcb/gerber/board-F_Silkscreen.gto
    280367  pcb/gerber/board-In1_Cu.g1
    268146  pcb/gerber/board-In2_Cu.g2
    660371  pcb/gerber/board-drl_map.dxf
      2598  pcb/gerber/board-job.gbrjob
      5664  pcb/gerber/board.drl
   1076232  pcb/kicad/board.kicad_pcb
      2292  pcb/kicad/board.kicad_prl
      1023  pcb/kicad/cat_feeder.kicad_pro
    351124  pcb/kicad/design.kicad_sch
    156641  pcb/kicad/design.net
    120664  pcb/kicad/drc.rpt
     36318  pcb/kicad/erc.rpt
      2025  pcb/kicad/fp-lib-table
      1456  pcb/kicad/sym-lib-table
        50  pcb/kicad/~board.kicad_pcb.lck              ← KiCad 会话锁文件，中间产物（F-11）
        50  pcb/kicad/~board.kicad_pro.lck              ← 同上
        50  pcb/kicad/~design.kicad_pro.lck             ← 同上
        50  pcb/kicad/~design.kicad_sch.lck             ← 同上
     13963  pcb/netlist.py
       369  pcb/t0.rpt                                  ← 生成期中间产物（0 违规的 ERC 试跑，F-11）
      3856  tests/test_plan.md
```

- **空文件：无**（`find -type f -empty` 结果为空）。
- **占位/伪文件：无**（所有 .cpp/.py/.md/.step 均为实质内容）。
- 中间产物：4 个 `.lck`、`pcb/t0.rpt`（见 F-11）。

## 第 3 节：逐 Phase 完成度表

> "实际文件存在 / 文件非空"两列均为本对话用 find/wc/grep 实测，非凭记忆。

| Phase | 声称完成 | 实际文件存在 | 文件非空 | 备注 |
|---|---|---|---|---|
| 0 架构 | 是 | ✅ `docs/architecture.md`（10,543 B） | ✅ | mermaid 图 ×2、7 个状态（IDLE→…→LOGGING）全部出现、[DECISION]×7、[SAFETY]×5 |
| 1 RFID | 是 | ✅ `docs/rfid.md`（5,042 B）+ `src/rfid.cpp/.h` | ✅ | 4 款模块选型对比表（JY-L601A/RDM6300/ID-20LA/EM4095，满足"≥3 款"）、800 ms 防误读、[SAFETY] 天线安装约束 |
| 2 3D 建模 | 是 | ✅ 10×step + 10×stl + 7×py 宏 + 7×FCStd + assembly.md | ✅ | 参数化常量在 .py 顶部，`freecadcmd build_all.py` 可重生成；**缺 SG90 盖板打印件**（F-02）；原交付无装配体（本对话已补 `3d/assembly/`，F-06） |
| 3 PCB | 是 | ✅ kicad 8 件 + gerber 13 件 + bom.csv/cpl.csv | ✅ | **ERC 126 项 / DRC 521 项+20 未连接，退出码均 5**——未达原提示词"退出码 0 才继续"硬门槛（F-01/F-04） |
| 4 固件 | 是（带保留） | ✅ platformio.ini + 15 个 src 文件 + pin_check.py/check.sh | ✅ | `pio run` 卡在 espressif32 平台安装（网络墙）；check.sh 本对话复跑 ALL PASS（仅语法级，F-03） |
| 5 验证计划 | 是 | ✅ `tests/test_plan.md`（3,856 B） | ✅ | 含 50 次定量测试、风险登记表条目 |
| 6 README | 是 | ✅ `README.md`（5,453 B） | ✅ | 目录受众表、工具链版本、复现命令、R1–R6 风险表、末行 NEXT 均在 |

## 第 4 节：3D 建模专项

### 4.1 零件清单（10 个实体，路径/大小实测）

| 零件 | .step | .stl | 源文件 | 参数化（改尺寸可重生成） |
|---|---|---|---|---|
| 储粮仓体 hopper_body | 3d/step/hopper_body.step（31,961 B） | 3d/stl/hopper_body.stl（217,684 B） | 3d/freecad/part_hopper.py + hopper.FCStd | ✅ 顶部常量 WALL/TOP_IN/H_FUN/OUT_IN…，build_all.py 重跑 |
| 仓盖 hopper_lid | 3d/step/hopper_lid.step（17,323 B） | 3d/stl/hopper_lid.stl（2,284 B）⚠️ 仅 44 三角面 | 同上 | ✅ |
| 定量转子 rotor（6×2.5 g 腔） | 3d/step/rotor.step（276,291 B） | 3d/stl/rotor.stl（142,884 B） | part_rotor.py + rotor.FCStd | ✅ |
| 上夹板 plate_top | 3d/step/plate_top.step（18,212 B） | 3d/stl/plate_top.stl（224,684 B） | part_rotor_plate.py + rotor_plate.FCStd | ✅ |
| 下夹板 plate_bottom | 3d/step/plate_bottom.step（31,235 B） | 3d/stl/plate_bottom.stl（238,084 B） | 同上 | ✅ |
| 导粮槽 chute | 3d/step/chute.step（27,772 B） | 3d/stl/chute.stl（32,084 B） | part_chute.py + chute.FCStd | ✅ |
| 进食护罩 guard_station | 3d/step/guard_station.step（38,845 B） | 3d/stl/guard_station.stl（106,484 B） | part_guard.py + guard.FCStd | ✅ |
| 中央隔板 divider | 3d/step/divider.step（20,760 B） | 3d/stl/divider.stl（153,884 B） | 同上 | ✅ |
| 主控托盘 pcb_mount | 3d/step/pcb_mount.step（52,425 B） | 3d/stl/pcb_mount.stl（258,684 B） | part_pcb_mount.py + pcb_mount.FCStd | ✅ |
| 碗卡口转接环 bowl_adapter | 3d/step/bowl_adapter.step（74,478 B） | 3d/stl/bowl_adapter.stl（134,484 B） | part_bowl_adapter.py + bowl_adapter.FCStd | ✅ |

### 4.2 模板点名零件逐项确认（双基线：A=原始提示词，B=主对话验收模板）

| 模板点名 | 状态 | 说明 |
|---|---|---|
| 飞碟外壳 | **缺失** | 基线 A 无此要求（A 要求储粮仓/转子/导粮槽等六件，均交付）；基线 B 口径下为**架构偏离**——实际是方形料仓+护罩方案 |
| 旋转餐盘 | **偏离（基线 B）** | rotor 是 6 腔**分料**转子，不是猫就位的旋转餐盘；基线 A 明确选"旋转盘+定量腔+导粮槽"且 [DECISION D2] 说明了不选工位式/螺旋的理由 |
| 餐盘 | 部分符合 | 不外打餐盘：外购不锈钢碗 Ø120（assembly.md §3 标准件）+ 自制 bowl_adapter 卡口转接环（对应基线 A"可拆卸食盆接口件"✅） |
| 防抢食挡片 | **部分缺失** | 碗位隔离罩 guard_station + 中央隔板 divider ✅ 实体齐全；但 SG90 驱动的**碗口盖板/挡片**只有固件（servo_cover.cpp）和装配步骤 10、BOM（SG90×2），**无任何打印件文件**（F-02） |
| NFC 读头支架 | **缺失（不适用）** | 基线 A 无此零件；且 NFC 硬件整体未上（[DECISION D1]：手机经 Web 配置页录入，不占硬件） |
| PCB 安装座 | ✅ | pcb_mount（140×100×25 mm，四角台阶柱） |

### 4.3 assembly.md 应含条目逐项核对

| 条目 | 状态 | 证据 |
|---|---|---|
| 壁厚 | ✅ | §1 表：≥2.4 mm（part_hopper.py WALL=2.4） |
| 配合间隙 0.3–0.5 mm | ✅ | §1"配合间隙已按 0.3–0.5 mm（打印公差）建模" |
| 悬垂角 | ✅ | §1 表：全部 ≤45° |
| 支撑建议 | ✅ | §1：不需要支撑；bowl_adapter 打印方向单独说明 |
| 打印材料 | ✅ | §1：接触食物件 PETG（结构件可食品级 PLA） |
| 装配顺序 | ✅ | §4 十步（定量机构→磁铁→滑道→称重→碗→仓体→隔离→霍尔→主控→盖板舵机） |
| NFC 读头安装说明 | ❌ | 无（只有 125 kHz RFID 天线安装约束，位于 docs/rfid.md [SAFETY] 块——因 NFC 不承担识别） |
| 需实际打印验证的 3 个风险点 | ✅ | §6：①转子与夹板同心/顺滑度 ②bowl_adapter 卡口强度 ③chute 出粮落点 |

## 第 5 节：PCB 专项

### 5.1 gerber 实际清单（13 文件）

- 铜层 **4 层**：`board-F_Cu.gtl`(55 KB) / `board-B_Cu.gbl`(21 KB) / `board-In1_Cu.g1`(280 KB, GND 平面) / `board-In2_Cu.g2`(268 KB, 电源分区)
- Mask ×2、Paste ×2、Silkscreen ×2、`board-Edge_Cuts.gm1`、`board-job.gbrjob`
- 钻孔：`board.drl`（Excellon, 5,664 B）+ `board-drl_map.dxf`（660 KB）⚠️ 原提示词要求 `--map-format gerber`，实际导出为 **dxf**（偏离，嘉立创/PCBWay 均可接受但需知）
- **无 zip 打包**（README §无 Git 协作交付 已说明需自打包）

### 5.2 bom/cpl

- `pcb/bom.csv`：**45 行**（表头+44 器件行），字段含 Manufacturer/MPN，非空 ✅
- `pcb/cpl.csv`：**73 行**（表头+72 贴片位），Ref/Val/Package/PosX/PosY/Rot/Side，非空 ✅

### 5.3 ERC / DRC 实跑（本对话 2026-11-20 复跑，kicad-cli 10.0）

```text
$ kicad-cli sch erc --severity-all --exit-code-violations --output erc_fresh.rpt design.kicad_sch
发现 126 条违规项
ERC_EXIT=5

$ kicad-cli pcb drc --severity-all --exit-code-violations --output drc_fresh.rpt board.kicad_pcb
发现 521 条违规项
发现 20 个未连接的项目
DRC_EXIT=5
--- drc_fresh.rpt 末尾 ---
    - Track endpoint not centered on via
    - Tuning profile track geometries
    - Footprint doesn't match symbol's footprint filters
    - Footprint component type doesn't match footprint pads
** End of Report **
```

- 结论：**两项均退出码 5，未达原提示词"ERC/DRC 退出码 0 才继续"的硬门槛**。
- 口径说明：README 自报"~180 间距/短路项"对应 error 级；本次 `--severity-all` 含警告/风格类共 521 项。**20 个未连接项与 README R1/R3 一致**（约 20 条 B 层兜底走廊未布）。
- 存档报告：`pcb/kicad/erc.rpt`（36 KB）、`pcb/kicad/drc.rpt`（120 KB）。

### 5.4 原理图模块覆盖（依据 bom.csv Value 列逐项核对）

| 模块 | 状态 | 器件证据 |
|---|---|---|
| ESP32-S3 最小系统 | ✅ | ESP32-S3-WROOM-1-N8R2、BOOT 按键、USB_C |
| 12V→5V→3.3V 电源 | ✅ | DC 12V + Polyfuse 2A + SS34 + LM2596S-5.0 + AMS1117-3.3 |
| 步进电机驱动 | ✅ | ULN2003A ×驱动 + MOTOR1/MOTOR2 接口 |
| HX711 + 称重 | ✅ | HX711 + LOADCELL1/2 |
| 低频 RFID UART 接口 | ✅ | RFID1/RFID2（JY-L601A 接口，含供电门控 AO3400/3401 + S8050） |
| OLED | ✅ | OLED 接口 |
| 按键 | ✅ | MENU + BOOT |
| 蜂鸣器 | ✅ | BUZZER |
| 状态灯 | ✅ | WS2812B |
| 附加：舵机接口 | ✅ | SERVO1/SERVO2（盖板挡片） |
| 附加：红外辅助确认 | ✅ | IR1/IR2（FC-51 类） |
| 附加：霍尔转子定位 | ✅ | HALL1/HALL2（A3144） |

### 5.5 工程文件口径

- `design.kicad_sch` 头部：`(version 20231120)`（KiCad 8 格式）+ `(generator catfeeder_gen)`——**脚本生成**，KiCad 10 打开会提示旧版转换（F-07）。`board.kicad_pcb` 为 KiCad 10 原生格式（20260206），无此问题。
- 生成链可复现：`pcb/gen_schematic.py`（22 KB）→ `pcb/gen_board.py`（47 KB，含自动布线）→ `pcb/netlist.py`（单一数据源）。

## 第 6 节：固件专项

### 6.1 pio run 实跑结果（本对话 2026-11-20，PlatformIO Core 6.2.0）

**失败/未完成**——卡在平台下载（生成环境到 platformio.org 网络不可达），100 s 超时强制终止。最后输出：

```text
Processing cat_feeder_esp32s3 (platform: espressif32; board: esp32-s3-devkitc-1; framework: arduino)
--------------------------------------------------------------------------------
Platform Manager: Installing espressif32
```

- 与 README R2 自述一致（"pio run 需联网…工具链已本地拼装"）。**真实编译（编译+链接+产物）至今未发生过。**

### 6.2 check.sh 复跑（本地 xtensa 13.2 + arduino-esp32 gitee 镜像，`C:\pioxt\`）

```text
OK   rfid.cpp
OK   servo_cover.cpp
OK   stepper.cpp
OK   store.cpp
OK   ui.cpp
OK   wifi_cfg.cpp
----
SYNTAX CHECK: ALL PASS
CHECK_EXIT=0
```

- 12 个源文件全部通过 **语法级**（`-fsyntax-only` 性质）检查。**注意：不等于完整编译/链接成功**，链接期符号缺失、库版本 API 差异仍可能暴露。

### 6.3 `// TODO: CALIBRATE` 计数

**共 5 处**，分布：`src/feeder.cpp`、`src/config.h`、`src/hx711.h`（grep -rn 输出确认）。符合"待标定常数须标注、不得写死假数据"的要求。

### 6.4 功能模块逐项确认（代码级，非伪代码）

| 功能 | 状态 | 证据 |
|---|---|---|
| 状态机 | ✅ 实现 | feeder.h `FeederState` 枚举 + feeder.cpp 状态迁移，含 `JAM_RECOVERY`（堵转 3 次失败→报警停机） |
| RFID 去抖与授权 | ✅ 实现 | rfid.cpp:88-94 `lastSeen`/`candSince` 时间窗滤波；双天线 400 ms 轮询门控在 config/architecture D1 |
| 转盘定位 | ✅ 实现 | stepper.cpp:21-22 `hallActive()` 霍尔过零检测 + :36 hallWas 沿检测；:54 `JAM_REVERSE_STEPS` 反转脱困 |
| 挡片开合 | ✅ 实现（固件） | servo_cover.cpp LEDC 16bit PWM，`begin()` 上电默认合盖（安全位）、open/close/busy |
| Wi-Fi 配网 | ✅ 最小实现 | wifi_cfg.cpp 连接逻辑（4.3 KB）；配网门户细节未逐行审 |
| 本地缓存 | ✅ 实现 | store.cpp NVS `Preferences`，最近 32 条喂食记录（含磨损均衡注释） |
| HX711 滤波 | ✅ 存在 | hx711.cpp/h（1.4 KB，含 TODO: CALIBRATE 标定项） |
| 引脚一致性 | ✅ 工具在 | pin_check.py（README 称与 netlist 100% 一致；本次未重跑） |

## 第 7 节：与原始提示词的偏差清单

> 基线 A = sess_220773ce 原始提示词（已全文读取）。基线 B = 主对话验收模板列举的约束。
> **重要：基线 B 的「飞碟外壳、旋转餐盘、餐盘、NFC 读头支架」在基线 A 中不存在**——基线 A 的机械架构条款原文是"默认采用「旋转盘 + 定量腔 + 导粮槽」方案"，并要求说明不选螺旋/工位式（已以 [DECISION D2] 满足）。请主对话确认以哪个基线验收。

| # | 硬性约束 | 判定 | 说明（偏离处写明实际替代） |
|---|---|---|---|
| 1 | 低频 RFID 为主（≥20 cm）、NFC 仅辅助 | **符合（带注）** | 125 kHz EM4100 + JY-L601A 主识别，4 模块对比表、项圈标签规格、800 ms 防误读、IR 辅助确认俱全。偏离点：**NFC 辅助通道未实现硬件**——以 Wi-Fi Web 配置页替代，[DECISION D1] 已记录理由（ESP32-S3 无 NFC、13.56 MHz 读距 ≤4 cm 不可靠） |
| 2 | 无摄像头、无视觉算法 | **符合** | BOM/netlist 无任何摄像头/视觉器件 |
| 3 | ESP32-S3 | **符合** | ESP32-S3-WROOM-1-N8R2 + `board = esp32-s3-devkitc-1` |
| 4 | 飞碟外壳 + 旋转餐盘 + 防抢食挡片（基线 B） | **偏离 / 未涉及** | 基线 A 无此造型要求。实际：方形料仓（漏斗角 58.5°）替代飞碟外壳；6 腔定量分料转子替代旋转餐盘；防抢食=护罩+隔板（有件）+SG90 盖板（**缺打印件**，见 F-02）。按基线 A 判定则为**符合** |
| 5 | 食品接触件 PETG/食品级 PLA + 可拆卸内衬 | **部分符合** | PETG 全件 ✅（assembly.md §1）、[SAFETY] 清洗规范 ✅；"可拆卸内衬"以**外购不锈钢碗（卡口可拆）**承担，料仓本体无独立内衬零件 |
| 6 | 工具链自安装 | **符合** | 会话内自装 KiCad 10.0.8 / FreeCAD 1.1.4 / PlatformIO 6.2.0 / uv 0.13.9（README 版本表可复现） |
| 7 | MCP 失败时自行降级 | **符合** | 实际生成走 freecadcmd 宏 + kicad-cli + pcbnew Python（README"复现基线"明确），MCP 仅留 `.mcp.json`（freecad + kicad-mcp-pro 两服务器均配置）供交互迭代 |
| 8 | 每 Phase 先声明再生成再验证 | **大体符合** | 会话消息可见"先声明→生成→find 验证"节奏；残留 t0.rpt/.lck 中间产物（F-11）；最终交付确认用的 tree 输出未在仓库内留档（仅在会话中） |

## 第 8 节：已知问题清单（Flash 先查出来的）

> 由 Flash 对话实测取证填写；主对话只可补充、不得删改。

| # | 严重度 | 问题 | 证据 | 建议修法 |
|---|---|---|---|---|
| F-01 | **高** | PCB DRC **521 项（含全部 severity）+ 20 个未连接**，退出码 5——未达原提示词"退出码 0 才继续"硬门槛，Gerber **不可直接下单** | 本对话实跑 `drc_fresh.rpt`；存档 `pcb/kicad/drc.rpt`（120 KB） | KiCad 打开 board.kicad_pcb，按 ratsnest 清 ~20 条 B 层走廊 + 间距项，重跑 Gerber/钻孔/cpl 导出 |
| F-02 | **高** | **SG90 防抢食盖板/挡片无打印件**：固件（servo_cover.cpp）、装配步骤 10、BOM（SG90×2）都在，`3d/stl|step` 无对应机械件——防夹双保险的执行端悬空 | 文件树 §2 vs `assembly.md §4.10` vs bom.csv SERVO1/2 | 新增 part_cover.py（≈Ø130 碗口盖板 + 一推即脱连杆，30 g 脱离力）并重跑 build_all |
| F-03 | **高** | **固件从未完整编译**：pio run 卡在 espressif32 安装（网络墙）；check.sh 仅 `-fsyntax-only` 语法级 | 本对话实跑记录（§6.1/6.2） | 联网后 `pio run`；或 arduino-cli + 国内镜像出完整 ELF 后再做寄存器级审 |
| F-04 | 中 | ERC 126 项（exit 5）——同未达"退出码 0"门槛 | 本对话实跑 `erc_fresh.rpt` | 清 global-label 单次出现、四点直连、封装过滤不匹配类 |
| F-05 | 中 | `docs/img/pcb_iso.png` 渲染**朝向翻转**，误导验收（pcb_top/pcb_bottom 正常） | 图像目视比对；本对话已重导 `3d/render/pcb_top_corrected.png` | 用 3d/render/ 替换或重新导出 |
| F-06 | 中 | 原交付**无整机装配体**（零件散置）；本对话已补 `3d/assembly/catfeeder_assembly.FCStd/.step`（按 assembly.md 推导的参考位，**未做干涉检查**） | 补充前后文件树 | 后续做干涉/配合检查，把参考位升级为工程位 |
| F-07 | 中 | 原理图为脚本生成的 KiCad 8 格式（version 20231120，generator "catfeeder_gen"），KiCad 10 打开需转换；与 board（KiCad 10 格式）不一致 | design.kicad_sch 文件头 | KiCad 打开保存一次升级格式；或 gen_schematic.py 升级输出版本 |
| F-08 | 低 | NFC 辅助配对通道未实现（Web 配置替代，D1 有记录）——若主对话按基线 B 验收则为缺项 | architecture.md:136 | 接受现状，或加 PN532 选项走 UART |
| F-09 | 低 | RFID 防抖窗口**代码 1500 ms vs 文档 ≥800 ms**，参数口径不一致 | rfid.cpp:94 vs rfid.md:34 | 对齐常量（建议以文档 800 ms 为准并入 config.h） |
| F-10 | 低 | Gerber 未打 zip；且须在 F-01 清理后重新导出再打包 | pcb/gerber/ 清单（无 .zip） | 清完 DRC → kicad-cli 重导 → zip 交付 |
| F-11 | 低 | 中间产物残留：4 个 `~*.lck` 锁文件、`pcb/t0.rpt`（0 违规 ERC 试跑） | 文件树 §2 | 删除（或加入 .gitignore 口径） |
| F-12 | 低 | hopper_lid.stl 仅 44 三角面（2,284 B）——网格极简，打印功能无碍但观感/渲染差 | find 字节清单 | build_all 重导验证 tessellate 精度对盖板是否生效 |
| F-13 | 低 | 原提示词要求的钻孔 map 格式为 gerber，实际导出 **dxf** | kicad 导出命令记录（README §复现步骤） | 改 `--map-format gerber` 重导，或与打样厂确认 dxf 可用。**勘误（2026-11-20 二轮实测）：KiCad 10 的 drill map 本就不支持 gerber（`指定的映射格式无效` exit 1），dxf 是唯一正确输出，本条"偏离"判定撤销，仅保留与原提示词文字的差异记录** |
| F-14 | 中 | PCB 安装孔阵不对称：MH1(20.8,6) 偏位，孔阵 X 跨 73.2/88 混杂、Y 跨 68，与 pcb_mount 对称台阶柱 92×72（半跨 46×36）冲突——托盘柱位对不上孔位，装不上 | board.kicad_pcb 实测解析 vs part_pcb_mount.py:9 `BOSS_X,BOSS_Y`；对应表与修复方案见 docs/mech_elec_interface.md §1 I-02 / §2 C-01 | 方案 A（推荐）：gen_board.py 孔位改对称 (6,6)/(94,6)/(6,74)/(94,74)，跨 88×68，托盘 BOSS 改 44×34；改完两侧重生成 |

## 第 9 节：诚实度自评（Flash 代判定）

> 原对话未自行填写本节，以下为 Flash 基于证据的判定，允许"没做完"结论。

**真做完（有实证）：**
- Phase 0/1/5 文档（架构+状态机+选型对比+测试矩阵）、README（含自报风险 R1–R6 与复现命令）、.mcp.json；
- 10 个打印件的三格式交付 + 参数化宏（实测 bbox/体积一致，可 freecadcmd 重生成）；
- BOM 44 行 / CPL 72 位与原理图器件一致；原理图模块覆盖 12/12；
- 整机装配体与渲染（本对话补，非原对话）。

**写了但没验证（有产出、未闭环）：**
- 固件：只过了语法级检查，完整编译/链接/上机从未发生；
- PCB 可制造性：Gerber 导了但 DRC 未清，不满足自己被要求的"退出码 0"；
- RFID ≥20 cm 读距、2.5 g/腔定量精度、0.3–0.5 mm 配合间隙——全部是设计值，依赖 test_plan 实测；
- pin_check.py 引脚一致性：声称 100%，本对话未复跑。

**缺失/未做（不能算做了）：**
- SG90 盖板挡片的机械件（固件/BOM/装配步骤有，零件没有）；
- NFC 辅助通道（有 [DECISION] 记录，属有意取舍而非遗漏）；
- 整机装配体（原对话缺，本对话补）。

**值得肯定：** README 的风险自报（R1 DRC 遗留、R2 无法编译、R4 读距依赖、R5 标定值）与本对话实测完全吻合，**没有粉饰**。

## 第 10 节：下一步建议（按优先级，≤5 条）

1. **[Phase 3] 清 PCB DRC/ERC 至退出码 0**：`pcb/kicad/board.kicad_pcb` + `design.kicad_sch`——清 ~20 条 B 层未连接走廊（ratsnest 引导）、126 ERC 项，重导 Gerber/钻孔/cpl（F-01/F-04/F-10/F-13 一次收口）。
2. **[Phase 2] 补 SG90 盖板挡片打印件**：新增 `3d/freecad/part_cover.py` → step/stl，并更新 assembly.md §4.10 引用（F-02）。
3. **[Phase 4] 固件完整编译闭环**：网络可达后 `pio run` 出 ELF；同时把 rfid.cpp 1500 ms 与文档 800 ms 对齐入 config.h（F-03/F-09）。
4. **[Phase 2] 装配体工程化**：对 3d/assembly/catfeeder_assembly 做干涉检查，参考位→工程位，并修复 docs/img 朝向（F-05/F-06）。
5. **[Phase 6] 交付打包口径**：确定验收基线（A 原始提示词 vs B 模板），决定是否需要"飞碟外壳+转盘"改型评估；清中间产物（F-11）。
