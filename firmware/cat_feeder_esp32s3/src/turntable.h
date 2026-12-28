#pragma once
#include <Arduino.h>
#include "config.h"

// N20 闭环转盘驱动：L9110S 双 PWM + AB 磁编码 + TIDX 槽位霍尔。
// 定位精度验收 ≤±1.5°（步数域，TT_TOL_COUNTS）；终逼近恒逆时针消背隙。
enum class TtResult : uint8_t { OK, STALL, INDEX_LOST };

class Turntable {
public:
    void begin();
    // 盘转 deg 度（正 = 逆时针 TT_APPROACH_DIR），阻塞但周期回调喂 WDT/UI
    TtResult rotateDeg(float deg, void (*onIdle)() = nullptr);
    // 将槽位 slot 的相位转到 phase（度），含最短路径 + 单向终逼近
    TtResult alignSlot(uint8_t slot, int phase, void (*onIdle)() = nullptr);
    // TIDX 校准：慢速转至下一个槽位霍尔沿，把当前槽相位归零
    TtResult reindex(void (*onIdle)() = nullptr);
    bool tidxActive() { return digitalRead(TT_TIDX_PIN) == LOW; }
    long counts() const { return _count; }       // 盘侧累计计数（编码器折算）
    float deg() const { return _count * TT_DEG_PER_COUNT; }
    void coast();                                 // 双端拉低（滑行）
private:
    void drive(int duty);                         // +duty=CCW, -duty=CW, 0=coast
    void driveTo(long targetCounts, void (*onIdle)());
    static void IRAM_ATTR isrA();
    static void IRAM_ATTR isrB();
    static volatile long _encRaw;                 // 电机侧原始计数
    long _count = 0;                              // 盘侧计数（_encRaw / 300）
    uint8_t _retry = 0;
};
