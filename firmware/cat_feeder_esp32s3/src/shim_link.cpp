// 链接垫片（仅离线手工构建需要）：本地通用 xtensa 工具链（crosstool-NG esp-13.2）
// 的 newlib/libgcc 未含 Espressif 补丁版提供的两个钩子。语义：
// - _Unwind_SetEnableExceptionFdeSorting：unwinder FDE 排序提示，IDF 的
//   cxx_exception_stubs 在无异常场景即为空实现；本固件异常仅堆栈展开用，空实现等价。
// - _cleanup_r：newlib 退出清理钩子，仅在 exit() 时被调；嵌入式固件不退出，
//   空实现安全（UART 日志即时刷出，无 stdio 缓冲依赖）。
// 正式 arduino-cli/pio 构建下不需要本文件（官方工具链自带强符号）。
#include <cstdint>
extern "C" {
void _Unwind_SetEnableExceptionFdeSorting(int) {}
void _cleanup_r(struct _reent *) {}
}
