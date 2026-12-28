# 工具链实测快照（人读版）

> **这是快照，不是决策逻辑；决策逻辑在 `.zcode/skills/cat-feeder-toolchain/SKILL.md`。**
> 最新自动快照：`docs/toolchain-latest.md`（probe 脚本覆盖写）。
> 本快照采集时间：2026-11-20，采集人：Flash 审计对话。全部输出为命令原文，无推测。

## 总判定

```text
TOOLCHAIN: FreeCAD=CLI; KiCad=CLI; PIO=SYNTAX
```

## 1. FreeCAD — 判定 CLI（GUI 可视但 MCP 不可用）

- 版本：`FreeCAD 1.1.4 Revision: 20260928 (Git shallow)`
- 可执行文件：`%LOCALAPPDATA%\Programs\FreeCAD 1.1\bin\freecadcmd.exe`（无头）/ 同目录 `freecad.exe`（GUI）；**均不在 PATH，必须用完整路径**
- 启动命令：`freecadcmd <script.py>`（脚本与输出必须放纯 ASCII 路径，中文路径进程崩溃）

### 无头能力矩阵（freecadcmd 实跑）

```text
FreeCAD VERSION: 1.1.4
create_solid               OK    vol=6000 mm3
export_step                OK    6807 bytes
export_stl                 OK    684 bytes
import_step_bbox           OK    Import.open->doc Unnamed objs=1 bbox=10x20x30 mm
export_multi_app_part      OK    AP214 products=3 assembly_links=2
assembly_object_headless   OK    TypeId=Assembly::AssemblyObject
```

### GUI 模式 vs 无头模式能力差异（实测结论）

| 能力 | GUI (freecad.exe) | 无头 (freecadcmd) |
|---|---|---|
| 建实体/布尔/导出 STEP·STL | ✅ | ✅ |
| 导入 STEP 测 bbox | ✅ | ✅（需 `Import.open` 文档差集 + `Import.insert` 兜底） |
| AP214 装配结构写入 | ✅ | ✅ **实测可写**（App::Part 导出 schema AUTOMOTIVE_DESIGN 214，PRODUCT=3、NAUO=2）——"无头无 AP214"的假设被实测推翻 |
| Assembly::AssemblyObject 创建 | ✅ | ✅ 对象可建（求解器/交互约束仍建议 GUI） |
| 可视化/视图树/GuiDocument.xml | ✅ | ❌ 无头保存的 FCStd **无 GuiDocument.xml**：GUI 打开是灰模、无相机（视图空白先按"全部适配"，不是文件损坏） |
| FreeCADMCP RPC | GUI 加载插件后监听 **TCP 9875**（实测 LISTENING + TcpClient 连通 True） | ❌ 无 GUI 即无 RPC |

### MCP 状态：DOWN（实跑 stderr 原文）

```text
$ uvx freecad-mcp     # uvx = %APPDATA%\Python\Python312\Scripts\uvx.exe
error: Request failed after 3 retries in 32.3s
  cause: Failed to fetch: https://pypi.org/simple/freecad-mcp/
  cause: error sending request for url (https://pypi.org/simple/freecad-mcp/)
  cause: client error (Connect)
  cause: tls handshake eof
```

- FreeCADMCP **插件本体已装**（`%APPDATA%\FreeCAD\v1-1\Mod\FreeCADMCP\InitGui.py` 存在），端口 9875 在两个 GUI 实例上 LISTENING——卡点只在 **uvx 拉不起 MCP server**（PyPI 被墙）。
- 端口 11968：`由于目标计算机积极拒绝` ——**该端口不属于本机 FreeCADMCP，探测判据一律用 9875**。
- 降级路径（可复现）：
  - 建模/改件：`freecadcmd C:\Users\Public\<script>.py`（参数化宏 `3d/freecad/part_*.py`，`build_all.py` 全量重生成）
  - 交互编辑（网络修复后）：单实例 GUI + `uvx freecad-mcp`

## 2. KiCad — 判定 CLI（kicad-cli 六子命令可用，MCP 不可用）

- 版本：`10.0.8`（kicad-cli --version 原文）
- 可执行文件：`%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe`；**不在 PATH**（`where kicad-cli` → 无法找到）
- 工程锁：打开工程前删 `pcb/kicad/~*.lck`

### 六子命令退出码（2026-11-20 实跑，输入=当前工程）

| 子命令 | 退出码 | 说明 |
|---|---|---|
| `sch erc --severity-all --exit-code-violations` | **5** | 126 违规（项目问题，非工具故障） |
| `pcb drc --severity-all --exit-code-violations` | **5** | 521 违规 + 20 未连接 |
| `pcb export gerbers` | 0 | 12 文件产出 |
| `pcb export drill --map-format dxf` | 0 | board.drl + board-drl_map.dxf |
| `pcb export pos` | 0 | 73 行 |
| `sch export bom` | 0 | 45 行 |

已知失败模式原文：`pcb export drill --map-format gerber` →
```text
EXIT=1
指定的映射格式无效
```
（KiCad 10 无 gerber drill map，**必须 dxf**）

### MCP 状态：DOWN（两重证据）

1. uvx 拉包失败（同 FreeCAD，`tls handshake eof`，kicad-mcp-pro 同理）；
2. streamable-http 3334 端口 CLOSED。
3. 预期中的"IPC 不可用时保留文件级/导出工具"**无法验证**（server 都起不来，tools/list 未到达）——按 SKILL.md 决策表直接走 kicad-cli，不猜测 MCP 能力。

- 降级路径（可复现）：上述六命令完整写法见 `probe.sh`（权威实现）；改板走 `pcb/gen_board.py` 重生成或 KiCad GUI 手工（GUI 与 pcbnew 均已安装可用）。

## 3. PlatformIO — 判定 SYNTAX（语法级可验证，链接级从未通过）

- 版本：`PlatformIO Core, version 6.2.0`
- 可执行文件：`%APPDATA%\Python\Python312\Scripts\pio.exe`（亦 `python -m platformio`）；**不在 Git Bash PATH**

### 网络判定（60 s 阈值，实跑原文）

```text
$ pio run   # 在 tmp 副本执行，不触碰 firmware/
Processing cat_feeder_esp32s3 (platform: espressif32; board: esp32-s3-devkitc-1; framework: arduino)
--------------------------------------------------------------------------------
Platform Manager: Installing espressif32
[60s 超时仍在 Installing → 判网络不可达]
```

- `~/.platformio/packages/`：**目录不存在**（无离线包）；`platforms/` 同。
- `firmware/cat_feeder_esp32s3/.pio/build`：存在**空构建目录**（2026-11-19 生成会话 pio run 残留，无产物）；`find firmware -name "*.elf"` → **无 ELF**。
- 附注（诚实披露）：本轮审计中曾有一次 pio run 直接在 firmware/ 原目录执行（超时终止），留下上述 `.pio/build` 空目录；属构建缓存非设计文件，后续 pio 可自动复用/清理。

### 本地语法级验证（SYNTAX 态的可用路径）

- arduino-cli：**ABSENT**（where 无结果）
- 本地 xtensa：`C:\pioxt\xtensa-esp-elf\bin\xtensa-esp32s3-elf-g++.exe` →
  `xtensa-esp-elf-g++.exe (crosstool-NG esp-13.2.0_20240530) 13.2.0`
- `firmware/cat_feeder_esp32s3/check.sh` 复跑原文：
```text
OK   rfid.cpp
OK   servo_cover.cpp
OK   stepper.cpp
OK   store.cpp
OK   ui.cpp
OK   wifi_cfg.cpp
----
SYNTAX CHECK: ALL PASS
```

### 三态口径（对外表述必须区分）

| 态 | 含义 | 当前 |
|---|---|---|
| LINK | `pio run` 出 ELF，完整编译链接 | ✗ 从未达到 |
| SYNTAX | xtensa `-fsyntax-only` 级检查通过 | ✓ 当前态（**不等于可编译**，链接期符号/库 API 问题未覆盖） |
| DOWN | 连本地工具链都不可用 | —（xtensa 在，未触发） |

## 4. 网络封锁根因（影响所有 MCP/PIO 恢复预期）

- pypi.org / platformio.org：TLS 握手即断（`SSLEOFError` / `tls handshake eof`）——企业墙/区域网络。
- **恢复条件**：换网络或配置代理后，probe 重跑出现 `FreeCAD=MCP` / `KiCad=MCP` / `PIO=LINK` 即恢复；在此之前所有决策按 SKILL.md 的 CLI/SYNTAX 列执行。
