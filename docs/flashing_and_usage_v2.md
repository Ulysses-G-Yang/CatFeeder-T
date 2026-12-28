# CatFeeder-T (v2) Flashing, Wi-Fi Setup & Bench Test Guide

# 零基础烧录、配网与台架测试教程

This guide lets you flash and test the ESP32-S3 firmware **without installing PlatformIO or compiling code**, using the prebuilt `.bin` image in `firmware/cat_feeder_esp32s3/prebuilt/`.

本教程面向零硬件/零开发环境基础的复刻者：直接用仓库自带的预编译 `.bin` 固件，通过浏览器即可完成 ESP32-S3 烧录、手机配网、录入猫咪 RFID 标签以及台架自检。

---

## 1. Hardware prerequisites / 准备清单

- **Board:** `ESP32-S3-DevKitC-1` with **N8R2** module (8 MB Flash + 2 MB Quad PSRAM).
  - Why N8R2? `BTN2` uses `GPIO35`, which is reserved by Octal PSRAM on N16R8 boards.
- **Cable:** A **data-capable** USB-C cable (charge-only cables will not show a serial port).
- **Wiring (optional for Step 2):** You can flash and test Wi-Fi/Serial with **only the bare ESP32-S3 board over USB**. Connect sensors/motors later following [`docs/prototype_wiring_v2.md`](prototype_wiring_v2.md).

---

## 2. Flash the firmware / 烧录固件（三选一）

### Option A: Browser one-click flash (no IDE needed) / 浏览器一键烧录（最简单）

1. Download the single merged firmware file from this repo:
   - `firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin`
2. Open Espressif's official web flasher in **Chrome** or **Edge**:
   - [https://espressif.github.io/esptool-js/](https://espressif.github.io/esptool-js/)
3. Plug the ESP32-S3 board into your computer via the **USB** port (native USB CDC on IO19/20; on dual-USB DevKitC-1 boards, either USB port works for flashing).
4. Click **Connect** and select the ESP32-S3 serial port.
   - If the port does not appear or fails to sync: **hold the `BOOT` button**, tap `RST`, then release `BOOT` to enter download mode.
5. In the **Program** section:
   - **Flash Address:** `0x0`
   - **File:** choose `catfeeder_v2_esp32s3_n8r2_merged.bin`
6. Click **Program** and wait until it reaches 100%.
7. Press the **`RST`** button on the board to boot the firmware.

### Option B: Command-line `esptool` / 命令行烧录

```bash
pip install esptool
esptool.py --chip esp32s3 --baud 460800 write_flash 0x0 firmware/cat_feeder_esp32s3/prebuilt/catfeeder_v2_esp32s3_n8r2_merged.bin
```

If you prefer flashing individual partitions from `firmware/cat_feeder_esp32s3/prebuilt/`:

| Offset | File |
| --- | --- |
| `0x0` | `bootloader.bin` |
| `0x8000` | `partitions.bin` |
| `0xe000` | `boot_app0.bin` |
| `0x10000` | `firmware.bin` |

### Option C: Build & flash from source with PlatformIO / 从源码编译烧录

```bash
cd firmware/cat_feeder_esp32s3
pio run -t upload
pio device monitor -b 115200
```

`platformio.ini` is configured with `board_build.arduino.memory_type = qio_qspi` for the N8R2 module.

---

## 3. First boot & Wi-Fi / Cat Profile Setup / 首次开机配网与录入猫咪

1. After flashing and pressing `RST`, the buzzer (if connected) plays **1 startup beep**, and the serial monitor (`115200` baud) prints:
   ```text
   [main] CatFeeder-T v2 ready. CLI: CAL/TT/DOSE/TARE/STAT
   ```
2. Because no Wi-Fi credentials are saved yet (or if the saved Wi-Fi cannot connect within 30 s), the board automatically starts an open Wi-Fi hotspot named:
   - **SSID:** `CatFeeder-Setup` (no password)
3. Connect to **`CatFeeder-Setup`** from your phone or laptop.
4. A setup web page opens automatically (captive portal). If it does not pop up, open `http://192.168.4.1/` in your browser.
5. On the page:
   - Enter your home **Wi-Fi SSID** and **Password**.
   - Fill in up to **8 cat profiles**:
     - **标签 (Tag):** 125 kHz EM4100 tag ID (at least 4 characters; see Step 4 to read your tag ID from serial).
     - **名字 (Name):** Cat name.
     - **碗位 (Slot pref):** Preferred slot.
     - **日配额 g (Daily quota):** Daily allowance in grams (`0–500`, default `60`).
6. Click **保存并重启连接 (Save & Reboot)**. The settings are saved to NVS and the board reboots.
7. While in AP mode, visiting `http://192.168.4.1/log` exports feeding logs as JSON.

---

## 4. Controls, OLED & Serial CLI / 按键、屏幕与串口校准命令

### Physical buttons & OLED
- **OLED (SSD1306 128×64, I2C `0x3C`):** Shows `0.0g` when idle and updates dispensed weight during feeding.
- **`BTN1` (`GPIO0` / `BOOT`, short press):** Acknowledge / clear fault (`[btn1] ack`, 1 beep).
- **`BTN2` (`GPIO35` / `MENU`, hold 3 seconds):** Service reset after washing the 6-slot liner tray — marks all 6 slots `CLEAN` (`[service] slots reset CLEAN`, 2 beeps).

### Serial CLI (`115200` baud, send with newline)

| Command | Effect |
| --- | --- |
| `STAT` | Print state, dispensed grams, and remaining grams for slots 0–5 |
| `CAL <counts_per_gram>` | Calibrate and save HX711 load-cell scale factor to NVS |
| `DOSE <grams_per_pocket>` | Override runtime rotor dose per pocket (default in `config.h`) |
| `TT <cpr_motor>` | Print turntable encoder CPR note (persist by editing `TT_CPR_MOTOR` in `config.h`) |
| `TARE` | Reminder to tare empty tray in SERVICE mode |

---

## 5. Recommended Bench-Test Order / 推荐台架分步测试顺序

Test in this order **before** 3D printing or loading kibble:

1. **Bare board USB test (no modules wired):**
   - Flash `catfeeder_v2_esp32s3_n8r2_merged.bin`, open serial at `115200`, verify `[main] CatFeeder-T v2 ready` and `STAT` output.
   - Connect phone to `CatFeeder-Setup` and verify the setup page loads.
2. **Sensors only (3.3 V / 5 V):**
   - Wire OLED (`GPIO1`/`GPIO2`), JY-L601A RFID (**remember the 1 kΩ / 2 kΩ resistor divider on RFID TX -> GPIO13!**), HX711, IR, and Hall sensors per [`docs/prototype_wiring_v2.md`](prototype_wiring_v2.md).
   - Bring a 125 kHz EM4100 tag near the antenna and verify serial prints `[rfid] tag=<ID> auth=0` (copy `<ID>` into the web setup page so `auth=1`).
   - Place a known weight (e.g. 100 g) on the load cell and save `CAL <value>`.
3. **Actuators with external 5 V 3 A power (common GND with ESP32-S3):**
   - Test SG90 gate (`GPIO9`), 28BYJ-48 rotor (`GPIO4–7`), and N20 turntable (`GPIO15–18`).
   - **Safety check:** Confirm the turntable refuses to rotate while the gate is open or IR detects presence, and confirm the gate C-clip releases with ~30 g finger push.

For full hardware test cases, see [`tests/test_plan.md`](../tests/test_plan.md) and [`3d/assembly.md`](../3d/assembly.md).
