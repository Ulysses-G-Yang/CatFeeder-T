# CatFeeder-T (v2)

**Open-Source Multi-Cat 125 kHz RFID Smart Feeder** — 6-slot rotating turntable + dome enclosure + ESP32-S3.

> [!IMPORTANT]
> **Looking for the first physical builder!** I do not currently have the hardware budget or a 3D printer to assemble a physical unit, so the entire CAD assembly, precompiled ESP32-S3 firmware, and ~200 RMB (~$30) module wiring guide are open-sourced under MIT. If you enjoy 3D printing, ESP32, or multi-cat DIY projects, **please feel free to print, flash, test, fork, or build this** — photos, test logs, issues, and PRs are all warmly welcome!

> [!WARNING]
> **Do not fabricate the custom PCB yet.** The D2 diode polarity fix does not resolve the remaining power-layout issue: inductor `L1` is about 61 mm from the `U2` (LM2596S-5.0) buck regulator. The long switching loop can cause interference and unstable power. Passing DRC checks manufacturing design rules only; it does not mean this board is ready to fabricate or assemble. For now, build the bench prototype with off-the-shelf modules using [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md).

CatFeeder-T identifies each cat by a 125 kHz (EM4100) collar tag, rotates a
6-slot turntable so that cat gets its own slot, dispenses a measured portion
with a stepper-driven rotor, and opens a servo gate only for the authorized cat.
The whole machine is designed around an ESP32-S3.

![CatFeeder-T v2 studio hero render (Blender Cycles + AgX)](3d/render_promo/01_hero_studio.png)

![CatFeeder-T v2 feeding opening and liner tray detail (gate open 42°)](3d/render_promo/02_detail_bowl_rfid.png)

![CatFeeder-T v2 17-part modular exploded view (Blender Cycles + AgX)](3d/render_promo/03_exploded_overview.png)

![CatFeeder-T v2 top cutaway view showing the 6-slot turntable](3d/render_v2/machine_top.png)

![CatFeeder-T v2 turntable rotated 40° with the single gate swung open 42°](3d/render_v2/turntable_motion_40_gateopen.png)

*Blender Cycles + AgX model renders (`3d/render_promo/`) and FreeCAD cutaway/motion views (`3d/render_v2/`) of the checked v2 assembly. These are 3D model renders, not photographs of a physical unit — no physical unit has been built yet; looking for makers to print, flash, and test!*

---

## How It Works

CatFeeder-T separates multi-cat meals (including prescription diets) through a closed-loop **identify -> index -> dispense & weigh -> open gate -> retire dirty slot** cycle:

```mermaid
flowchart LR
    A[IDLE] --> B[DETECTING<br/>125 kHz EM4100 RFID<br/>+ FC-51 IR]
    B --> C[AUTHORIZED<br/>Match cat & daily quota]
    C --> D["POSITION<br/>N20 16T/96T + A3144 Hall<br/>Interlock: gate_closed && !ir"]
    D --> E[DISPENSING<br/>28BYJ-48 6-pocket rotor<br/>+ HX711/YZC-133 load cell]
    E --> F[EATING<br/>SG90 opens breakaway gate<br/>~30 g release]
    F --> G[RETIRE & LOGGING<br/>Close gate, rotate dirty slot<br/>away & log grams eaten]
    G --> A
```

1. **Identify the cat:** As a cat approaches the feeding opening, the 125 kHz (`EM4100`) RFID reader (`JY-L601A`) reads its collar tag while the `FC-51` IR sensor confirms presence. The ESP32-S3 checks the cat profile and remaining daily quota.
2. **Rotate to that cat's own bowl:** A bottom `N20` encoder motor drives a `16T/96T` internal gear ring with an `A3144` Hall slot index to bring that cat's dedicated slot under the chute. **Hard safety interlock:** firmware forbids rotating the turntable whenever the gate is open or IR detects presence (`gate_closed && !ir`).
3. **Portion dispense & load-cell feedback:** Under the top hopper, a `28BYJ-48` stepper drives a 6-pocket rotor (~2.5 g/pocket) down a 45° chute into the bowl, while a floating weighing platform (`YZC-133` 1–5 kg load cell, 2 kg recommended + `HX711`) tracks grams dispensed and eaten.
4. **Authorized access & anti-pinch safety:** An `SG90` servo opens the gate only for the matched cat. The gate uses a breakaway C-clip (~30 g finger push releases it, and it opens by hand if power is lost). Once the cat leaves, the gate closes and the turntable rotates the used slot away so other cats cannot steal leftovers.

### Expected performance & 4 physical validation gates

The CAD geometry (17 PETG parts, **0 unadjudicated interferences** across static pairs, a 6-phase turntable sweep, and the gate closed/open poses), 22/22 pin netlist check, and precompiled ESP32-S3 firmware state machine are all closed-loop on paper, **but no physical unit has been built yet**. Full-size `base`, `dome_lower`, and `dome_upper` need a bed of at least 360 mm. Full-size `service_deck` is 258 × 297 mm, so one side is over a 256 mm bed. Split versions of those four parts are in `3d/stl/split256/`; the largest split piece is 243.00 mm in XY. The one-piece files stay in `3d/stl/`. Split joints have not been strength-tested, and no physical unit has been built. Real-world performance depends on four bench/cat tests we want makers to validate:

1. **3D-printed 96T/16T gear mesh:** smoothness, backlash (target <= 1 deg), and motor stall margin on PETG prints.
2. **125 kHz RFID read range through the dome wall:** reliable collar-tag detection distance without false triggers from a neighboring cat.
3. **Breakaway gate feel:** confirming the C-clip releases smoothly around ~30 g without unintended pops during normal servo motion.
4. **Cat acceptance:** verifying cats comfortably put their head into the dome opening and tolerate motor/servo noise.

---

## Quick Start (No Custom PCB Required)

You can build a ~200 RMB (~$30) bench prototype with off-the-shelf modules and flash the precompiled firmware directly from your browser:

1. **Wiring & shopping list:** [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md) (ESP32-S3-DevKitC-1 N8R2 + common modules)
2. **One-click firmware flashing, Wi-Fi setup & bench test:** [`docs/flashing_and_usage_v2.md`](docs/flashing_and_usage_v2.md)
3. **Precompiled firmware binary (ready for [esptool-js](https://espressif.github.io/esptool-js/) at `0x0`):** [`firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin`](firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin)
4. **3D printing & assembly guide (17 PETG parts):** [`3d/assembly.md`](3d/assembly.md)

---

## Project status

| Area | Status |
| --- | --- |
| **3D mechanical (FreeCAD)** | ✅ Design complete, ❌ not printed. 17 parametric v2 parts (`.FCStd` / `.step` / `.stl`) plus the full assembly `3d/assembly/catfeeder_assembly_v2.step`. `docs/assembly_check_v2.md` reports **0 unadjudicated interferences** (136 static pairs + 6-phase rotation sweep + 7 purchased-part envelopes). |
| **Firmware (ESP32-S3)** | ✅ Implemented & precompiled, ❌ not tested on hardware. v2 state machine (`firmware/cat_feeder_esp32s3/STATE_TABLE.md`), 22/22 pins verified against the v2 netlist (`pin_check.py`), prebuilt merged `.bin` ready in `firmware/cat_feeder_esp32s3/prebuilt/`. |
| **4-layer custom PCB (KiCad 10)** | ⚠️ **Not ready for fabrication or assembly because of the remaining `L1` power-layout issue (see warning above).** DRC is clean under the restored pre-PR #6 clearance requirements (Default netclass 0.20 mm, zone clearance 0.25 mm, hole clearance 0.25 mm, board-edge clearance 0.50 mm). Schematic and board sources are in `pcb/kicad/`, with `D2` (`LM2596S-5.0` catch diode, `A=GND` / `K=SW`) polarity verified across all sources and fabrication outputs (`pcb/pcb_check.py`). `pcb/kicad/drc_v2.rpt` reports **0 DRC violations + 0 unconnected pads**, and previously ignored DRC checks are re-enabled. `pcb/gerber/`, `pcb/bom.csv` and `pcb/cpl.csv` were regenerated from the repaired v2 board. No physical unit has been built yet. |
| **Low-cost prototype option** | 💡 Skip the custom PCB and build a bench prototype with an off-the-shelf **ESP32-S3-DevKitC-1 N8R2** and common modules: see [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md). |

The earlier dual-bowl design (v1) is kept locally by the author and is not part of this repository.
`STATUS_REVIEW.md` still describes that v1 state in places (for example 10 printed parts and 521 DRC violations); the table above is the current v2 status.

## Help wanted / Contributions welcome

This project is looking for makers and hardware enthusiasts to help bring it into the real world:

- **Makers with a 3D printer:** print the 17 parts in `3d/stl/` (PETG) and test-fit them; report clearances, 96T/16T gear mesh, and gate breakaway force. A 256 mm bed can use the splits in `3d/stl/split256/` for `base`, `dome_lower`, `dome_upper`, and `service_deck`. The largest split piece is 243.00 mm in XY.
- **ESP32 developers:** flash [`catfeeder_v2_esp32s3_n8r2_merged.bin`](firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin) to an ESP32-S3-DevKitC-1 N8R2 and bench-test with the modules in [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md).
- **PCB / hardware engineers:** review the repaired `pcb/kicad/board.kicad_pcb` and the regenerated v2 Gerber / BOM / CPL files before fabrication.
- **Anyone:** open an issue with questions, photos, or fixes. Pull requests are welcome.

## Repository layout

| Path | Contents |
| --- | --- |
| `3d/freecad/` | Parametric FreeCAD sources (`part_*.py`, `build_all_v2.py`, `params_v2.py`, `render_v2.py`) and `.FCStd` files |
| `3d/stl/`, `3d/step/` | 17 printable v2 parts; 256 mm splits of the four oversized parts are in `3d/stl/split256/` and `3d/step/split256/` |
| `3d/assembly/` | Full v2 assembly (`catfeeder_assembly_v2.FCStd`, `.step`); notes in `3d/assembly.md` |
| `3d/render_v2/` | High-contrast shaded v2 renders. (`3d/render/` and `docs/img/` are older v1 images) |
| `3d/render_promo/` | Blender model renders for presentation. These are not photographs of a physical unit. |
| `firmware/cat_feeder_esp32s3/` | ESP32-S3 firmware (PlatformIO / Arduino), `pin_check.py`, `fw_build.sh`, `STATE_TABLE.md`, and `prebuilt/` `.bin` images |
| `pcb/` | `gen_schematic.py`, `gen_board.py`, `netlist.py`, `pcb_check.py`, KiCad project in `pcb/kicad/`, DRC/ERC reports |
| `docs/` | Architecture (`architecture_v2.md`), prototype wiring, flashing/usage guide, assembly check, calibration, safety, RFID notes |
| `tests/test_plan.md` | Test plan (all items pending physical testing) |

## License

Released under the [MIT License](LICENSE).

---

# CatFeeder-T（v2）中文说明

**开源多猫 125 kHz RFID 智能喂食器** —— 6 格旋转餐盘 + 飞碟罩外壳 + ESP32-S3。

> [!IMPORTANT]
> **诚邀首位实物复刻者！** 作者目前暂时没有预算和 3D 打印机做实物装机，因此把整套参数化 3D 模型、预编译 ESP32-S3 固件和约 200 元现成模块原型教程全部以 MIT 协议开源出来。如果你对 3D 打印、ESP32 或多猫防抢食感兴趣，**非常欢迎直接拿去打印、烧录、试装或二次改造**——无论成败，发 Issue / PR 或晒图反馈都非常感谢！

> [!WARNING]
> **定制电路板暂时不要打样或贴片。** D2 二极管的极性已经修正，但电源布局仍有问题：电感 `L1` 距离 `U2`（LM2596S-5.0）降压芯片约 61 毫米，较长的开关回路容易产生干扰，导致供电不稳定。DRC 检查通过只表示符合电路板设计规则，不代表这块板已经可以打样或贴片。目前请按照 [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md)，用现成模块搭建原型。

CatFeeder-T 通过 125 kHz（EM4100）项圈标签识别每只猫，把 6 格转盘转到属于这只猫的格子，
用步进转子定量出粮，并且只为已授权的猫打开舵机进食门。整机基于 ESP32-S3 设计。

## 工作原理与预期效果

CatFeeder-T 通过**「认猫 → 转专属碗 → 定量称重出粮 → 单独开门 → 吃完旋走」**闭环，解决多猫抢食和处方粮隔离问题：

```mermaid
flowchart LR
    A[IDLE 待机] --> B[DETECTING 检测<br/>125 kHz EM4100 RFID<br/>+ FC-51 红外]
    B --> C[AUTHORIZED 鉴权<br/>核对猫咪身份与日配额]
    C --> D[POSITION 转盘定位<br/>N20 16T/96T + A3144 霍尔<br/>硬联锁: 门关且无猫]
    D --> E[DISPENSING 定量出粮<br/>28BYJ-48 六腔转子<br/>+ HX711/YZC-133 称重]
    E --> F[EATING 授权进食<br/>SG90 开门<br/>C口约 30 g 遇阻即脱]
    F --> G[RETIRE & LOGGING<br/>关门并旋走脏格<br/>记录本次采食克数]
    G --> A
```

1. **认猫与鉴权**：猫靠近进食口时，檐下的 `125 kHz（EM4100）` RFID 模块（`JY-L601A`）读取项圈标签，红外（`FC-51`）确认在场，ESP32-S3 核对身份与当日剩余配额。
2. **转到专属碗位**：底部 `N20` 编码电机经 `16T/96T` 内齿圈驱动 6 格转盘，配合 `A3144` 霍尔槽位索引转到该猫专属碗；固件内置**硬安全联锁**——只要进食门未关或红外检测到猫在场（`gate_closed && !ir`），严禁转盘动作。
3. **定量出粮与称重闭环**：顶部料仓下的 `28BYJ-48` 步进 6 腔转子按每腔约 `2.5 g` 拨粮，经 45° 斜槽落入碗中，底部浮动称重板（`YZC-133` 1–5 kg 称重传感器，推荐 2 kg + `HX711`）在落粮与离场后静止称重并记录实际采食克数。
4. **只给授权猫开门 + 防夹猫**：`SG90` 舵机只对匹配成功的猫开门；进食门采用 C 口一推即脱结构（约 `30 g` 推力即可脱开，断电时也能直接手推开）。猫离开后关门并将吃过的格子旋离进食口，避免其他猫偷吃剩粮。

### 预期效果与 4 项待实测边界

目前 17 个参数化 3D 零件（静态、6 相位旋转扫描，以及进食门关/开两个姿态 **0 处未裁决干涉**）、22/22 引脚一致性及预编译固件状态机在工程设计层面均已闭环，但**尚未进行实物装机测试**。整尺寸的 `base`、`dome_lower` 和 `dome_upper` 需要至少 360 mm 打印床。整尺寸 `service_deck` 为 258 × 297 mm，一边超过 256 mm。这四件的分件在 `3d/stl/split256/`，最大分件 XY 为 243.00 mm，一体件仍留在 `3d/stl/`。分件接头尚未做强度试验，也还没有实物样机。最终能否稳定达到预期效果，重点取决于以下 4 项实测验证：

1. **3D 打印 96T/16T 齿轮啮合**：PETG 打印件的实际顺滑度、回程间隙（目标 <= 1°）与电机堵转裕量。
2. **125 kHz 天线隔罩壁读取距离**：项圈标签在真实佩戴姿态下能否稳定触发，且不易误读旁边围观的猫。
3. **进食门 30 g 脱离手感**：验证 C 口防夹结构在正常开关门时不误脱、遇到猫头轻顶时又能顺滑脱开。
4. **猫咪接受度**：验证猫咪是否愿意把头探进飞碟罩进食，以及对转盘/舵机声音的适应情况。

## 快速上手（无需打板，约 200 元模块原型）

1. **采购与 22 引脚接线图：** [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md)（现成 ESP32-S3-DevKitC-1 N8R2 + 常见模块）
2. **零基础烧录、配网与台架测试教程：** [`docs/flashing_and_usage_v2.md`](docs/flashing_and_usage_v2.md)
3. **预编译一键烧录固件（[esptool-js](https://espressif.github.io/esptool-js/) 地址 `0x0`）：** [`firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin`](firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin)
4. **3D 打印参数与 17 零件装配指南：** [`3d/assembly.md`](3d/assembly.md)

## 项目状态

| 部分 | 状态 |
| --- | --- |
| **3D 结构（FreeCAD）** | ✅ 设计完成，❌ 尚未打印。17 个参数化 v2 零件（`.FCStd` / `.step` / `.stl`）+ 整机装配 `3d/assembly/catfeeder_assembly_v2.step`。`docs/assembly_check_v2.md` 记录 **0 处未裁决干涉**。 |
| **固件（ESP32-S3）** | ✅ 已实现并预编译 `.bin`，❌ 尚未上板实测。v2 状态机见 `STATE_TABLE.md`，`pin_check.py` 校验 22/22 引脚与 v2 网表一致，预编译合并固件位于 `firmware/cat_feeder_esp32s3/prebuilt/`。 |
| **4 层定制 PCB（KiCad 10）** | ⚠️ **由于 `L1` 电源布局问题尚未修正，暂时不要打样或贴片（见上方提示）。** DRC 已按 PR #6 之前的间距要求清洁，可供打板评审（Default 网络类 0.20 mm、铺铜间距 0.25 mm、孔间距 0.25 mm、板边间距 0.50 mm），`D2`（`LM2596S-5.0` 续流二极管，`A=GND` / `K=SW`）极性已在源脚本、原理图、网表、PCB 与制板文件间统一并由 `pcb/pcb_check.py` 校验。`pcb/kicad/drc_v2.rpt`：**0 条 DRC 违规 + 0 处未连接**，原先忽略的 DRC 检查已重新启用。`pcb/gerber/`、`pcb/bom.csv`、`pcb/cpl.csv` 已从修复后的 v2 板重新导出。尚未实物装机。 |
| **低成本原型方案** | 💡 先不打定制 PCB，直接用 **ESP32-S3-DevKitC-1 N8R2** 加现成模块搭原型，见 [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md)。 |

## 欢迎参与（征集首位实测复刻者）

- **有 3D 打印机的 maker / 博主：** 用 PETG 打印 `3d/stl/` 的 17 个零件试装，反馈间隙、96T/16T 齿轮啮合与进食门脱离力。
- **ESP32 开发者：** 直接刷入 [`catfeeder_v2_esp32s3_n8r2_merged.bin`](firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin)，按 [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md) 做台架测试。
- **PCB / 硬件工程师：** 打板前请评审已修复的 `pcb/kicad/board.kicad_pcb` 以及重新导出的 v2 Gerber / BOM / CPL。
- **所有人：** 欢迎提 Issue 或 Pull Request。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。
