# 256 mm 分件说明

一体件仍然保留。`base`、`dome_lower`、`dome_upper` 需要至少 360 mm 床；`service_deck` 为 258 × 297 mm：

| 一体件 | STL / STEP / FCStd | 床面 |
| --- | --- | --- |
| base | `3d/stl/base.stl`，`3d/step/base.step`，`3d/freecad/base.FCStd` | 360 × 360 mm |
| dome_lower | `3d/stl/dome_lower.stl`，`3d/step/dome_lower.step`，`3d/freecad/dome.FCStd` | 350 × 349 mm |
| dome_upper | `3d/stl/dome_upper.stl`，`3d/step/dome_upper.step`，`3d/freecad/dome.FCStd` | 326 × 344 mm |
| service_deck | `3d/stl/service_deck.stl`，`3d/step/service_deck.step`，`3d/freecad/service_deck.FCStd` | 258 × 297 mm |

256 mm 床请改打下面的分件。最大分件 XY 为 243.00 mm。分件 STL 在 `3d/stl/split256/`，STEP 在 `3d/step/split256/`，源文件在 `3d/freecad/part_split_256.py` 与 `3d/freecad/split256/split256.FCStd`。重新导出：

```bash
freecadcmd 3d/freecad/build_split_256.py
freecadcmd 3d/freecad/check_split_256.py
freecadcmd 3d/freecad/assembly_split_256.py
```

脚本需在纯 ASCII 路径运行。分件 STL 已落床，`zmin = 0`。

## 切开位置

机器坐标：z=0 桌面，+Y 为进食口方向。

| 母件 | 切开 | 避开的功能部位 |
| --- | --- | --- |
| base | 竖直面 x=−50，水平面 y=40 | 称重立柱在 +X；进食槛台和门枢轴柱留在前侧整块上 |
| dome_lower | x=62，y=42 | 进食口、RFID 舱垫、红外孔、门传动槽都留在 x<62 的两块上 |
| dome_upper | 先在 z=218 水平分开，下环再按 x=62、y=42 切开 | 提手和顶检修口留在上盖；下环保留 6 个拇指螺钉耳和 3 个甲板垫 |
| service_deck | x=20，y=20 | 三个固定耳、三根吊柱和三个料仓 M4 孔都不在切缝上 |

每块分件的打印包围盒都小于 250 mm，给 256 mm 床留出边距。实测值见文末。

## 怎么销接和锁紧

每个切缝用两类接合。基座法兰在底板上面，罩壳法兰在内壁，甲板法兰在底面，避免顶到料仓法兰：

1. **定位销**：一侧打出 Ø4.0 mm 销，另一侧是 Ø4.4 mm 孔。销长 6 mm。
2. **M3 法兰**：切缝两侧各留法兰，穿 M3 螺丝。孔径按 Ø3.4 mm 间隙孔建模。建议每处用 M3×12 和螺母；本仓库没有做接头强度试验。

销在负侧零件上，孔在正侧零件上：

- 竖切缝：`xn` 出销，`xp` 开孔
- 横切缝：`yn` 出销，`yp` 开孔
- 上罩水平缝：下环出销，上盖开孔

装配顺序：先对销，再穿 M3。四块基座先拼成整圆，再装浮动板和转盘。下罩四块拼好后落在基座止口上。上罩先拼下环，再盖上盖。甲板四块在机外拼好，再吊装。

分件接头尚未做实物强度或密封试验。没有实物样机。RFID 仍是 125 kHz EM4100 项圈标签，读卡模块 JY-L601A。定量仍是步进驱动的 6 腔转子。

## 分件实测床面

下列尺寸来自导出 STL 的顶点包围盒，单位 mm。

| 分件 | X | Y | Z |
| --- | --- | --- | --- |
| base_xn_yn | 135.96 | 220.00 | 52.00 |
| base_xn_yp | 131.50 | 136.81 | 160.00 |
| base_xp_yn | 230.00 | 225.99 | 52.00 |
| base_xp_yp | 225.50 | 139.98 | 52.00 |
| dome_lower_xn_yn | 243.00 | 223.00 | 103.80 |
| dome_lower_xn_yp | 237.89 | 131.96 | 103.80 |
| dome_lower_xp_yn | 113.00 | 211.65 | 103.80 |
| dome_lower_xp_yp | 107.89 | 121.65 | 103.80 |
| dome_upper_xn_yn | 228.47 | 219.93 | 72.20 |
| dome_upper_xn_yp | 223.88 | 129.93 | 72.20 |
| dome_upper_xp_yn | 103.93 | 195.98 | 72.20 |
| dome_upper_xp_yp | 93.88 | 105.98 | 67.80 |
| dome_upper_cap | 241.98 | 241.98 | 56.00 |
| service_deck_xn_yn | 120.07 | 174.63 | 13.00 |
| service_deck_xn_yp | 120.07 | 128.63 | 13.00 |
| service_deck_xp_yn | 143.93 | 118.00 | 13.00 |
| service_deck_xp_yp | 66.00 | 70.00 | 13.00 |

网格复核：17 个分件 STL 均为 1 个连通壳、0 条开口边、0 条非流形边，且 `zmin = 0`。销和孔在导出的 STEP 与 STL 上都在，孔壁完整。

分件装回机器坐标后，`assembly_split_256.py` 的未裁决干涉为 0：分件与其余打印件、分件彼此、转盘 6 相位扫掠、门关位和 42° 开位都没有新的实体交叠。一体件装配检查仍以 `docs/assembly_check_v2.md` 为准。
