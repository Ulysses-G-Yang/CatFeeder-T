# CatFeeder-T custom PCB

> [!WARNING]
> **Do not fabricate the custom PCB yet.** The D2 diode polarity fix does not resolve the remaining power-layout issue: inductor `L1` is about 61 mm from the `U2` (LM2596S-5.0) buck regulator. The long switching loop can cause interference and unstable power. Passing DRC checks manufacturing design rules only; it does not mean this board is ready to fabricate or assemble. For now, build the bench prototype with off-the-shelf modules using [`docs/prototype_wiring_v2.md`](../docs/prototype_wiring_v2.md).

> [!WARNING]
> **定制电路板暂时不要打样或贴片。** D2 二极管的极性已经修正，但电源布局仍有问题：电感 `L1` 距离 `U2`（LM2596S-5.0）降压芯片约 61 毫米，较长的开关回路容易产生干扰，导致供电不稳定。DRC 检查通过只表示符合电路板设计规则，不代表这块板已经可以打样或贴片。目前请按照 [`docs/prototype_wiring_v2.md`](../docs/prototype_wiring_v2.md)，用现成模块搭建原型。
