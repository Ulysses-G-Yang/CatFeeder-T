# 新对话启动序列（bootstrap）

> 每一步都给了预期输出；输出不符时按「失败处理」行操作，不要跳步。
> 决策表与失败模式见 `.zcode/skills/cat-feeder-toolchain/SKILL.md`；接口事实见 `docs/mech_elec_interface.md`。

## B-1 定位项目根

```bash
cd <path-to>/cat-feeder
```
预期：进入 cat-feeder/（含 README.md、STATUS_REVIEW.md、3d/ pcb/ firmware/ docs/）。

## B-2 跑工具链探测（Skill 首步）

PowerShell（Windows 首选）：
```bash
powershell -NoProfile -ExecutionPolicy Bypass -File .zcode/skills/cat-feeder-toolchain/scripts/probe.ps1
```
或 Git Bash：
```bash
bash .zcode/skills/cat-feeder-toolchain/scripts/probe.sh
```
预期（当前基线，2026-11-20）：
- 末行 `TOOLCHAIN: FreeCAD=CLI; KiCad=CLI; PIO=SYNTAX`
- KiCad 六退出码 `erc=5 drc=5 gerbers=0 drill=0 pos=0 bom=0`（erc/drc 5=项目有违规，工具正常）
- 自动覆盖写 `docs/toolchain-latest.md`
失败处理：probe 报错 → 按错误行修路径（可执行文件位置见 `docs/toolchain.md` §1–3），修不了则手工跑 `docs/toolchain.md` 里的单点命令并手工写 toolchain-latest.md。

## B-3 会话开头输出状态行

```
TOOLCHAIN: FreeCAD=CLI; KiCad=CLI; PIO=SYNTAX
```
（值以 B-2 实测为准，不得照抄本文档。）

## B-4 按决策表选路径（SKILL.md）

- FreeCAD 建模/改件/导出 → freecadcmd；**脚本放 `C:\Users\Public\`**（中文路径崩溃），参数从 `sys.argv[2]` 起。
- KiCad 批处理 → kicad-cli 完整路径；打开工程前 `rm pcb/kicad/~*.lck`。
- PIO → SYNTAX 态：`bash firmware/cat_feeder_esp32s3/check.sh`，对外表述带「未做链接级验证」。

## B-5 设计前的接口基线

读 `docs/mech_elec_interface.md`：板框 100×80、安装孔阵（**C-01 冲突未决**，动 PCB 安装孔或托盘柱位前先读 §2）、天线净空 [SAFETY] 约束。

## B-6 MCP 恢复检查（可选，网络变更后）

```bash
powershell -NoProfile -Command "(New-Object Net.Sockets.TcpClient('127.0.0.1',9875)).Connected"
```
预期：GUI FreeCAD 单实例运行时 `True`（9875=FreeCADMCP；11968 恒 False 不作判据）。
MCP server 本体：`uvx freecad-mcp` / `uvx kicad-mcp-pro`——PyPI 修复前 DOWN（`tls handshake eof`），见 `docs/toolchain.md` §4。

## B-7 纪律提醒

- 3d/ pcb/ firmware/ 只读，除非用户明确要求改设计。
- 每个交付结论必须有命令级证据（probe 输出 / 退出码 / 文件字节数）。
- 会话结束前把新的失败模式补进 SKILL.md「已知失败模式」。
