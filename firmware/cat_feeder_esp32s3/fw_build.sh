#!/bin/bash
# CatFeeder-T 固件离线全量构建（PIO 网络墙替代路径，模拟 arduino-cli 行为）
# 依赖：C:\pioxt\xtensa-esp-elf（xtensa 13.2）+ C:\pioxt\ard（arduino-esp32 2.x gitee 镜像）
# 产出：$OUT/firmware.elf（+ map）
# 用法：bash fw_build.sh   （在 firmware/cat_feeder_esp32s3/ 下）
set -e
FW="$(cd "$(dirname "$0")" && pwd)/src"
X=/c/pioxt/xtensa-esp-elf/bin
ARD=/c/pioxt/ard
SDK=$ARD/tools/sdk/esp32s3
MT=qio_qspi                     # N8R2（quad PSRAM）+ 未用 PSRAM → qspi 融合
OUT=/c/pioxt/build_v2
CC=$X/xtensa-esp32s3-elf-gcc.exe
CXX=$X/xtensa-esp32s3-elf-g++.exe
AR=$X/xtensa-esp32s3-elf-ar.exe
rm -rf "$OUT"; mkdir -p "$OUT/core" "$OUT/sketch" "$OUT/libs"

# ---- 从 platform.txt 提取官方 include 列表（免手工同步） ----
INC_FILE=$OUT/incs.txt
python - <<'PYEOF'
import re, os
pt = open(r"C:/pioxt/ard/platform.txt", encoding="utf-8", errors="replace").read()
sdk = r"C:/pioxt/ard/tools/sdk/esp32s3"
mt = "qio_qspi"
line = re.search(r"compiler\.cpreprocessor\.flags\.esp32s3=(.*)", pt).group(1)
line = line.replace("{compiler.sdk.path}", sdk).replace("{build.memory_type}", mt)
incs = re.findall(r'"(-I[^"]+)"', line)
defs = [t for t in re.findall(r'(-D[^ "\[]+|"mbedtls/esp_config\.h")', line.split('"-I')[0])]
out = " ".join(incs)
open(r"C:/pioxt/build_v2/incs.txt", "w").write(out)
open(r"C:/pioxt/build_v2/ppdefs.txt", "w").write(
    '-DHAVE_CONFIG_H -DUNITY_INCLUDE_CONFIG_H -DWITH_POSIX -D_GNU_SOURCE '
    '-DESP_PLATFORM -D_POSIX_READER_WRITER_LOCKS '
    '-DMBEDTLS_CONFIG_FILE=\\"mbedtls/esp_config.h\\"')
print("incs:", len(incs))
PYEOF
MBEDDEF='-DMBEDTLS_CONFIG_FILE="mbedtls/esp_config.h"'   # 值内双引号字面保留
INCS=$(cat "$OUT/incs.txt")
PPDEFS=$(cat "$OUT/ppdefs.txt")

DEFS="$PPDEFS $MBEDDEF -DARDUINO=10819 -DARDUINO_ESP32S3_DEV -DARDUINO_ARCH_ESP32 \
-DARDUINO_USB_MODE=1 -DARDUINO_USB_CDC_ON_BOOT=1 -DARDUINO_RUNNING_CORE=1 \
-DARDUINO_EVENT_RUNNING_CORE=1 -DCORE_DEBUG_LEVEL=1 -DARDUINO_ESP32S3_DEVKIT \
-DF_CPU=240000000L"
ALLINC="-I$ARD/cores/esp32 -I$ARD/variants/esp32s3 -I$SDK/$MT/include -I$SDK/include $INCS"
CFLAGS="-mlongcalls -ffunction-sections -fdata-sections -Wno-error=unused-function \
-Wno-error=unused-variable -Wno-error=deprecated-declarations -Wno-unused-parameter \
-Wno-sign-compare -ggdb -Os -freorder-blocks -Wwrite-strings -fstack-protector \
-fstrict-volatile-bitfields -Wno-error=unused-but-set-variable -fno-jump-tables \
-fno-tree-switch-conversion -Wno-old-style-declaration -include stdint.h -include stdbool.h -MMD -c"
CXXFLAGS="$CFLAGS -std=gnu++11 -fexceptions -fno-rtti"

# ---- 1) core（cores/esp32 递归；stdlib_noniso.c 已含其中） ----
SRC_LIST=$OUT/core_srcs.txt
( cd "$ARD" && find cores/esp32 -name "*.c" -o -name "*.cpp" | grep -v tinyusb_mdns ) > "$SRC_LIST"
n=$(wc -l < "$SRC_LIST")
echo "== building core.a ($n sources) =="
build_one() {
    src="$1"
    obj="$OUT/core/$(echo "$src" | tr '/' '_').o"
    case "$src" in
        *.c) "$CC" $CFLAGS $DEFS $ALLINC "$ARD/$src" -o "$obj" 1>>"$OUT/build.log" 2>&1 ;;
        *)   "$CXX" $CXXFLAGS $DEFS $ALLINC "$ARD/$src" -o "$obj" 1>>"$OUT/build.log" 2>&1 ;;
    esac
}
export -f build_one; export OUT CC CXX CFLAGS CXXFLAGS DEFS ALLINC ARD
( cd "$ARD" && xargs -a "$SRC_LIST" -P 8 -I{} bash -c 'build_one "$@"' _ {} ) || true
fail=$(ls "$OUT/core"/*.o 2>/dev/null | wc -l)
echo "   core objects: $fail"
"$AR" rcs "$OUT/libarduino_core.a" "$OUT/core"/*.o
echo "   core.a: $(stat -c%s "$OUT/libarduino_core.a") bytes"

# ---- 2) 库（本项目依赖） ----
for L in Network WiFi DNSServer WebServer Wire Preferences ESPmDNS Update; do
    [ -d "$ARD/libraries/$L/src" ] || { echo "   (skip $L: not present)"; continue; }
    mkdir -p "$OUT/libs/$L"
    ( cd "$ARD/libraries/$L" && find src -name "*.cpp" -o -name "*.c" ) | while read -r s; do
        o="$OUT/libs/$L/$(echo "$s" | tr '/' '_').o"
        case "$s" in
            *.c) "$CC" $CFLAGS $DEFS $ALLINC -I"$ARD/libraries/$L/src" -I"$ARD/libraries/WiFi/src" -I"$ARD/libraries/FS/src" "$ARD/libraries/$L/$s" -o "$o" 1>>"$OUT/build.log" 2>&1 ;;
            *)   "$CXX" $CXXFLAGS $DEFS $ALLINC -I"$ARD/libraries/$L/src" -I"$ARD/libraries/WiFi/src" -I"$ARD/libraries/FS/src" "$ARD/libraries/$L/$s" -o "$o" 1>>"$OUT/build.log" 2>&1 ;;
        esac
    done
    "$AR" rcs "$OUT/lib$L.a" "$OUT/libs/$L"/*.o 2>/dev/null && echo "   lib$L.a ok" || echo "   lib$L.a INCOMPLETE"
done

# ---- 3) sketch ----
LIBINC=""
for L in Network WiFi DNSServer WebServer Wire Preferences FS; do
    [ -d "$ARD/libraries/$L/src" ] && LIBINC="$LIBINC -I$ARD/libraries/$L/src"
done
for f in "$FW"/*.cpp; do
    o="$OUT/sketch/$(basename "${f%.cpp}").o"
    "$CXX" $CXXFLAGS $DEFS $ALLINC -I"$FW" $LIBINC "$f" -o "$o" || { echo "SKETCH FAIL: $f"; exit 1; }
done
echo "   sketch objects: $(ls "$OUT/sketch" | wc -l)"

# ---- 4) 链接（platform.txt 配方） ----
LIBS=$(python - <<'PYEOF'
import re
pt = open(r"C:/pioxt/ard/platform.txt", encoding="utf-8", errors="replace").read()
print(re.search(r"compiler\.c\.elf\.libs\.esp32s3=(.*)", pt).group(1).strip())
PYEOF
)
ELFFLAGS=$(python - <<'PYEOF'
import re
pt = open(r"C:/pioxt/ard/platform.txt", encoding="utf-8", errors="replace").read()
print(re.search(r"compiler\.c\.elf\.flags\.esp32s3=(.*)", pt).group(1).strip())
PYEOF
)
LINKAS=$(ls "$OUT"/lib*.a 2>/dev/null | tr '
' ' ')
"$CXX" "-Wl,--Map=$OUT/firmware.map" -L"$SDK/lib" -L"$SDK/ld" -L"$SDK/$MT" -L"$OUT"     $ELFFLAGS -Wl,--start-group "$OUT/sketch"/*.o "$OUT/libarduino_core.a"     $LINKAS $LIBS -Wl,--end-group -Wl,-EL -o "$OUT/firmware.elf" 2>>"$OUT/build.log"
echo "== ELF OK: $OUT/firmware.elf ($(stat -c%s "$OUT/firmware.elf") bytes) =="
$X/xtensa-esp32s3-elf-size.exe "$OUT/firmware.elf" || true
