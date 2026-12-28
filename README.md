# CatFeeder-T (v2)

**Open-Source Multi-Cat 125 kHz RFID Smart Feeder** — 6-slot rotating turntable + dome enclosure + ESP32-S3.

CatFeeder-T identifies each cat by a 125 kHz (EM4100) collar tag, rotates a
6-slot turntable so that cat gets its own slot, dispenses a measured portion
with a stepper-driven rotor, and opens a servo gate only for the authorized cat.
The whole machine is designed around an ESP32-S3.

![CatFeeder-T v2 assembly, exploded CAD view](3d/render_v2/machine_exploded_iso.png)

![CatFeeder-T v2 assembly, top CAD view showing the 6-slot turntable](3d/render_v2/machine_top.png)

*CAD edge views of the v2 assembly exported from FreeCAD (`3d/render_v2/`, 2026-11-20). No physical unit has been built yet.*

---

## Project status

| Area | Status |
| --- | --- |
| **3D mechanical (FreeCAD)** | ✅ Design complete, ❌ not printed. 17 parametric v2 parts (`.FCStd` / `.step` / `.stl`) plus the full assembly `3d/assembly/catfeeder_assembly_v2.step`. `docs/assembly_check_v2.md` reports **0 unadjudicated interferences** (136 static pairs + 6-phase rotation sweep + 7 purchased-part envelopes). |
| **Firmware (ESP32-S3)** | ✅ Implemented and compiled, ❌ not tested on hardware. v2 state machine (`firmware/cat_feeder_esp32s3/STATE_TABLE.md`), 22/22 pins verified against the v2 netlist (`pin_check.py`), compiled and linked to an Xtensa ELF with `fw_build.sh`. |
| **4-layer custom PCB (KiCad 10)** | ⚠️ **WIP — NOT ready for fabrication.** Schematic and board sources are in `pcb/kicad/`. `pcb/kicad/drc_v2.rpt` reports **302 DRC violations + 6 unconnected `+3V3` pads**, and 13 DRC checks are currently ignored. The files in `pcb/gerber/`, `pcb/bom.csv` and `pcb/cpl.csv` are byte-identical to the archived **v1** outputs, so do **not** send them to a fab. |
| **Low-cost prototype option** | 💡 You can skip the custom PCB and build a bench prototype with an off-the-shelf **ESP32-S3-DevKitC-1 N8R2** and common modules: see [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md). |

The earlier dual-bowl design (v1) is kept locally by the author and is not part of this repository.
`README` history and `STATUS_REVIEW.md` still describe that v1 state in places (for example 10 printed parts and 521 DRC violations); the table above is the current v2 status.

## Help wanted / Contributions welcome

This project is looking for people who enjoy hardware. Useful contributions:

- **PCB / hardware engineers:** clean up the 302 DRC violations and 6 unconnected `+3V3` pads in `pcb/kicad/board.kicad_pcb` (mostly same-layer shorts and crossings from auto-routing), re-enable the ignored checks, and regenerate v2 Gerber / BOM / CPL files.
- **Makers with a 3D printer:** print the 17 parts in `3d/stl/` (PETG) and test-fit them; report clearances, assembly issues and the gate release force.
- **ESP32 developers:** flash `firmware/cat_feeder_esp32s3/` to an ESP32-S3-DevKitC-1 and bench-test it with the modules in [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md).
- **Anyone:** open an issue with questions, photos, or fixes. Pull requests are welcome.

## Repository layout

| Path | Contents |
| --- | --- |
| `3d/freecad/` | Parametric FreeCAD sources (`part_*.py`, `build_all_v2.py`, `params_v2.py`) and `.FCStd` files |
| `3d/stl/`, `3d/step/` | 17 printable v2 parts |
| `3d/assembly/` | Full v2 assembly (`catfeeder_assembly_v2.FCStd`, `.step`); notes in `3d/assembly.md` |
| `3d/render_v2/` | v2 CAD views (v2). `3d/render/` and `docs/img/` are older v1 images |
| `firmware/cat_feeder_esp32s3/` | ESP32-S3 firmware (PlatformIO / Arduino), `pin_check.py`, `fw_build.sh`, `STATE_TABLE.md` |
| `pcb/` | `gen_schematic.py`, `gen_board.py`, `netlist.py`, KiCad project in `pcb/kicad/`, DRC/ERC reports |
| `docs/` | Architecture (`architecture_v2.md`), assembly check, wiring, calibration, safety, RFID notes, prototype guide |
| `tests/test_plan.md` | Test plan (all items pending physical testing) |

## License

Released under the [MIT License](LICENSE).

---

# CatFeeder-T（v2）中文说明

**开源多猫 125 kHz RFID 智能喂食器** —— 6 格旋转餐盘 + 飞碟罩外壳 + ESP32-S3。

CatFeeder-T 通过 125 kHz（EM4100）项圈标签识别每只猫，把 6 格转盘转到属于这只猫的格子，
用步进转子定量出粮，并且只为已授权的猫打开舵机进食门。整机基于 ESP32-S3 设计。

## 项目状态

| 部分 | 状态 |
| --- | --- |
| **3D 结构（FreeCAD）** | ✅ 设计完成，❌ 尚未打印。17 个参数化 v2 零件（`.FCStd` / `.step` / `.stl`）+ 整机装配 `3d/assembly/catfeeder_assembly_v2.step`。`docs/assembly_check_v2.md` 记录 **0 处未裁决干涉**。 |
| **固件（ESP32-S3）** | ✅ 已实现并编译链接，❌ 尚未上板实测。v2 状态机见 `STATE_TABLE.md`，`pin_check.py` 校验 22/22 引脚与 v2 网表一致，`fw_build.sh` 已链接出 Xtensa ELF。 |
| **4 层定制 PCB（KiCad 10）** | ⚠️ **进行中 —— 不能直接打板。** `pcb/kicad/drc_v2.rpt`：**302 条 DRC 违规 + 6 处 `+3V3` 未连接焊盘**，另有 13 项 DRC 检查目前被忽略。`pcb/gerber/`、`pcb/bom.csv`、`pcb/cpl.csv` 与归档的 **v1** 输出完全相同，**请勿直接送厂**。 |
| **低成本原型方案** | 💡 可以先不定制 PCB，用现成的 **ESP32-S3-DevKitC-1 N8R2** 加常见模块搭原型，见 [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md)。 |

早期的双碗版（v1）未包含在本仓库中。`STATUS_REVIEW.md` 等文档部分内容仍是 v1 口径，请以上表的 v2 状态为准。

## 欢迎参与

- **PCB / 硬件工程师：** 帮忙清理 `pcb/kicad/board.kicad_pcb` 中的 302 条 DRC 和 6 处 `+3V3` 未连接（多为自动布线造成的同层短路与交叉），重新打开被忽略的检查，并重新导出 v2 的 Gerber / BOM / CPL。
- **有 3D 打印机的 maker：** 用 PETG 打印 `3d/stl/` 的 17 个零件并试装，反馈间隙、装配问题和门的脱离力。
- **ESP32 开发者：** 把 `firmware/cat_feeder_esp32s3/` 烧到 ESP32-S3-DevKitC-1，配合 [`docs/prototype_wiring_v2.md`](docs/prototype_wiring_v2.md) 的模块做台架测试。
- **所有人：** 欢迎提 Issue 或 Pull Request。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。
