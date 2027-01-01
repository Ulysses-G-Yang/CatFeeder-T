# CatFeeder-T v2 — Low-Cost Prototype with Off-the-Shelf Modules
# CatFeeder-T v2 —— 现成开发板 + 模块低成本原型指南

This guide builds a working **bench prototype** of CatFeeder-T (v2) from an
off-the-shelf ESP32-S3 development board and common modules, **without ordering
the custom 4-layer PCB** (which is still a work in progress — see the README).

The pin assignment follows the v2 firmware exactly
(`firmware/cat_feeder_esp32s3/src/config.h`, frozen against `pcb/netlist.py`),
so the existing firmware can be used without changing any pin definitions.

本指南用现成的 ESP32-S3 开发板和常见模块，在桌面上搭一套 CatFeeder-T（v2）
**原型**，**不需要定制 4 层 PCB**（定制板仍在进行中，见 README）。
引脚完全对齐 v2 固件 `firmware/cat_feeder_esp32s3/src/config.h`，无需改引脚定义。

> **Status / 状态:** Not yet tested on physical hardware. Nothing in this
> document has been bench-verified. / 尚未在实物上验证，本文档内容未经台架实测。

---

## 1. Shopping list / 采购清单

| Category / 类别 | Item / 采购名称（搜索关键词） | Qty | Notes / 选购要点 |
| --- | --- | --- | --- |
| MCU / 主控 | `ESP32-S3-DevKitC-1 N8R2` | 1 | **Buy N8R2 (quad / 四线 PSRAM).** Avoid R8 (octal PSRAM) boards: octal PSRAM occupies GPIO35, which the firmware uses for BTN2. An ESP32-S3 screw-terminal expansion board is optional but sturdier than jumper wires. / 不要买 R8（八线 PSRAM 会占用 GPIO35）。可另配螺丝端子扩展板。 |
| RFID | `JY-L601A` 125 kHz reader module + antenna | 1 set | UART output, EM4100 compatible. / 确认 UART 串口输出、支持 EM4100。 |
| Cat tags / 猫咪标签 | `125 kHz EM4100` pet collar tag | 1 per cat / 每只猫 1 个 | Diameter **≥ 30 mm** for reliable read range. / 直径 ≥30 mm 读距更稳。每只猫需要自己的项圈标签。 |
| Weighing / 称重 | `YZC-133` load cell (1–5 kg; 2 kg recommended) + `HX711` module | 1 set | HX711 module with headers pre-soldered. |
| Dispensing rotor / 出粮转子 | `28BYJ-48` 5 V stepper + `ULN2003` driver board | 1 set | Common 5 V kit. |
| Turntable drive / 转盘驱动 | `N20` gear motor, **5 V/6 V, 1:50, with AB magnetic encoder** | 1 | The AB encoder is required: the firmware uses it for closed-loop positioning and stall detection. / 必须带 AB 相编码器。 |
| Turntable driver / 转盘功放 | `L9110S` dual DC motor driver module | 1 | Drives the N20. |
| Feeding gate / 进食门 | `SG90` 9 g servo (180°) | 1 | Plastic gears are fine. |
| Index / presence | `A3144` Hall sensor module (3-pin, with LED) | 2 | One for the rotor index, one for the 6-slot turntable index. Plus **7 small magnets** (1 rotor + 6 turntable). |
| Presence / 红外在场 | `FC-51` IR obstacle sensor module | 1 | Mounted at the feeding opening. |
| Display & alert | `0.96" OLED` (SSD1306, I2C, 4-pin) + 3-pin **active-high buzzer module** | 1 each | Use a buzzer module with a transistor driver. The WS2812 can be the RGB LED already on the DevKitC-1 (`GPIO48`). |
| Power / 供电 | `5 V 3 A` supply + DC jack pigtail | 1 | **Dev-board prototype only.** This 5 V supply is not the custom-PCB supply. Do not use the PCB's 12 V 2 A adapter on the bare prototype wiring in this guide. / 仅用于开发板原型。不能和定制板的 12 V 2 A 适配器互换。 |
| USB cable / 数据线 | data-capable USB cable matching the DevKitC-1 port | 1 | Charge-only cables will not enumerate a serial port. / 仅充电线无法烧录。 |
| Wiring / 线材 | jumper wires (M-F / F-F) + `1 kΩ` / `2 kΩ` resistors | 1 set | The resistors form the 5 V → 3.3 V divider for the RFID UART TX. |

When the bench prototype works and you move it into the printed enclosure, add
2× `608ZZ` bearings, an M8 spindle bolt and M3/M5 fasteners.
桌面跑通、准备装进 3D 打印外壳时，再补 2 个 `608ZZ` 轴承、M8 主轴螺丝和 M3/M5 标准件。

---

## 2. Wiring table / 接线表 (aligned with v2 `config.h`)

| Module / 模块 | Module pin / 模块引脚 | Connect to / 接到 | Notes / 备注 |
| --- | --- | --- | --- |
| JY-L601A (RFID) | `VCC` / `GND` / `TX` | `5V` / `GND` / **via 1 kΩ + 2 kΩ divider → `GPIO13`** (`RFID1_RX_PIN`) | For the prototype, power `VCC` directly from 5 V and skip the `GPIO14` (`RFID1_GATE_PIN`) power gate. / 原型阶段 VCC 直连 5V，跳过 GPIO14 省电门控。 |
| FC-51 (IR) | `VCC` / `GND` / `OUT` | `3.3V` / `GND` / **`GPIO10`** (`IR1_PIN`) | Current firmware treats **HIGH = cat present**. This polarity has not been measured on a physical module. During assembly, check whether the module outputs high or low when obstructed. Change the firmware only if that measurement disagrees. Do not invert the firmware first. |
| HX711 (weighing) | `VCC` / `GND` / `SCK` / `DT` | `3.3V` / `GND` / **`GPIO11`** (`HX1_SCK_PIN`) / **`GPIO12`** (`HX1_DOUT_PIN`) | Wire the load cell red/black/white/green leads to HX711 `E+`/`E-`/`A-`/`A+` as silkscreened. |
| ULN2003 (rotor) | `5V` / `GND` / `IN1..IN4` | `5V` / `GND` / **`GPIO4, 5, 6, 7`** (`ST1_PINS`) | Plug the 28BYJ-48 connector into the driver board. |
| Hall #1 (rotor index) | `VCC` / `GND` / `DO` | `3.3V` / `GND` / **`GPIO8`** (`HALL1_PIN`) | Output goes LOW when the magnet is near. |
| L9110S (turntable) | `VCC` / `GND` / `IA` / `IB` | `5V` / `GND` / **`GPIO15`** (`TT_INA_PIN`) / **`GPIO16`** (`TT_INB_PIN`) | N20 motor leads go to L9110S `MOTOR A`. |
| N20 encoder | `VCC` / `GND` / `A` / `B` | `3.3V` / `GND` / **`GPIO17`** (`TT_ENC_A_PIN`) / **`GPIO18`** (`TT_ENC_B_PIN`) | **Power the encoder from 3.3 V**, not 5 V. |
| Hall #2 (turntable slot index) | `VCC` / `GND` / `DO` | `3.3V` / `GND` / **`GPIO21`** (`TT_TIDX_PIN`) | Senses the 6 slot magnets. |
| SG90 (feeding gate) | red / brown / orange | `5V` / `GND` / **`GPIO9`** (`SERVO1_PIN`) | Servo draws high current; power it from the external 5 V supply. |
| OLED (SSD1306) | `VCC` / `GND` / `SDA` / `SCL` | `3.3V` / `GND` / **`GPIO1`** (`I2C_SDA_PIN`) / **`GPIO2`** (`I2C_SCL_PIN`) | Default I2C address `0x3C`. |
| Buzzer module | `VCC` / `GND` / `I/O` | `3.3V` (or `5V`) / `GND` / **`GPIO45`** (`BUZZER_PIN`) | Active high. |
| Buttons & LED | `BTN1` / `BTN2` / `WS2812` | on-board `BOOT` (`GPIO0`) / **`GPIO35`** / on-board RGB (`GPIO48`) | `BTN2` is optional for the prototype; it is active-low with an external 10 kΩ pull-up. |

Reserved by the design but not wired on the prototype: `GPIO14` (RFID power gate, active low).

---

## 3. Three rules to avoid damaging the board / 新手防烧板 3 条铁律

1. **Common ground / 共地.** The external 5 V supply negative, the ESP32-S3
   `GND`, and every module `GND` must be tied together. Otherwise motors and
   sensors behave erratically.
2. **Don't power motors or the servo from the computer USB port.** Use USB only
   for flashing and serial logs. Power the 5 V loads (28BYJ-48, N20, SG90, RFID)
   from the external `5 V 3 A` supply.
3. **Only the RFID `TX` needs a divider.** `TX` → `1 kΩ` → `GPIO13`, and
   `GPIO13` → `2 kΩ` → `GND` (drops 5 V to about 3.3 V). Power the other
   sensors from 3.3 V as listed above.

---

## 4. Firmware notes / 固件说明

- Build: `firmware/cat_feeder_esp32s3/` (PlatformIO, `board = esp32-s3-devkitc-1`).
  `platformio.ini` is configured for **N8R2 (quad PSRAM)** with
  `board_build.flash_mode = qio` and `board_build.arduino.memory_type = qio_qspi`
  (keeping `GPIO35` free for `BTN2`), matching the precompiled `.bin` in
  `firmware/cat_feeder_esp32s3/prebuilt/`.
- Several constants are marked `TODO: CALIBRATE` (grams per pocket, encoder
  counts, servo pulse widths). See `docs/calibration.md`.
- State machine walkthrough: `firmware/cat_feeder_esp32s3/STATE_TABLE.md`.
