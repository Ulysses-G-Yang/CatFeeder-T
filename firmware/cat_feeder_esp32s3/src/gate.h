#pragma once
#include <Arduino.h>
#include "config.h"

// 进食口门（SG90，罩外弧形摆门）。防夹双保险（固件侧）：
// 关门行程超过 GATE_MOVE_MS 时间窗 → 判受阻 → 回退重试一次 → 保持开位告警。
// 机械侧 30 g 一推即脱由 C 口/颈槽承担（见 3d/assembly.md §4.10）。
enum class GateResult : uint8_t { DONE, OBSTRUCTED };

class Gate {
public:
    void begin(uint8_t pin, uint8_t ledcCh);
    GateResult close();               // 阻塞至行程判定
    void open();                      // 开门（受夹风险低，非阻塞）
    bool isOpen() const { return _open; }
    bool busy() const;
private:
    void setUs(int us);
    uint8_t _pin, _ch = 0;
    bool _open = false;
    uint32_t _moveStart = 0;
};
