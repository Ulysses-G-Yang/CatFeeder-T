#!/bin/bash
# 固件语义级静态编译检查（xtensa 工具链 + Arduino ESP32 core）
# 用途：无 PlatformIO 网络环境下验证全部源文件可编译。
# 依赖：C:\pioxt\xtensa-esp-elf（xtensa 13.2）+ C:\pioxt\ard（arduino-esp32 gitee 镜像）
FW="$(cd "$(dirname "$0")" && pwd)/src"
G="/c/pioxt/xtensa-esp-elf/bin/xtensa-esp32s3-elf-g++.exe"
A=/c/pioxt/ard
S=$A/tools/sdk/esp32s3/include
INC="-I$A/cores/esp32 -I$A/variants/esp32s3 -I$A/tools/sdk/esp32s3/qio_opi/include"
for d in $(find $A/tools/sdk/esp32s3/include -type d -name include); do INC="$INC -I$d"; done
INC="$INC -I$S/newlib/platform_include -I$S/lwip/include/apps -I$S/lwip/include/apps/dhcpserver -I$S/esp_hw_support/include/soc -I$S/esp_hw_support/include/soc/esp32s3 -I$S/esp_system/include/soc -I$S/lwip/lwip/src/include -I$S/lwip/port/esp32/include -I$S/freertos/include/esp_additions -I$S/freertos/include/esp_additions/freertos -I$S/freertos/port/xtensa/include/freertos"
for l in Wire WiFi DNSServer WebServer Preferences; do INC="$INC -I$A/libraries/$l/src"; done
export PATH="/c/pioxt/xtensa-esp-elf/bin:$PATH"
DEFS="-DARDUINO=10819 -DARDUINO_ESP32S3_DEV -DARDUINO_ARCH_ESP32 -DARDUINO_USB_CDC_ON_BOOT=1 -DARDUINO_USB_MODE=1 -DARDUINO_RUNNING_CORE=1 -DARDUINO_EVENT_RUNNING_CORE=1 -DCORE_DEBUG_LEVEL=1"
fail=0
cd /c/pioxt || exit 2
for f in "$FW"/*.cpp; do
  EXTRA=""
  case $(basename $f) in wifi_cfg.cpp)
    P32=$A/tools/sdk/esp32/include
    EXTRA="-I$P32/protocomm/include/common -I$P32/protocomm/include/security -I$P32/protocomm/include/transports -I$P32/protocomm/include";; esac
  out=$($G -fsyntax-only -std=gnu++2b -Wall -Wextra -Wno-unused-parameter -Wno-attributes $DEFS $INC $EXTRA "$f" 2>&1)
  errs=$(echo "$out" | grep -acE "error:" || true)
  if [ "$errs" -eq 0 ]; then
    echo "OK   $(basename $f)"
  else
    echo "FAIL $(basename $f)"
    echo "$out" | grep -aE "error:" | head -8
    fail=1
  fi
done
echo "----"
[ $fail -eq 0 ] && echo "SYNTAX CHECK: ALL PASS" || echo "SYNTAX CHECK: FAILED"
exit $fail
