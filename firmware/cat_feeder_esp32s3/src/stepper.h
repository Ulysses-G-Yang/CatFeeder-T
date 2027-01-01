#pragma once
#include <Arduino.h>

// 28BYJ-48 半步驱动 + 梯形加减速 + 霍尔索引堵转检测 + 反转脱困 + 空闲断电
enum class StepResult : uint8_t { OK, JAM, ABORT };

class Rotor {
public:
    void begin(const uint8_t pins[4], uint8_t hallPin);
    // 旋转 n 个定量腔（正=出粮方向）；回调 tick 周期性返回以喂 WDT/UI
    StepResult runPockets(int n, void (*onIdle)() = nullptr);
    void powerOff();
    bool hallActive();
    long position() const { return _pos; }
private:
    void stepHalf(int dir);
    void applyCoil(uint8_t pattern);
    bool waitForHallEdge(uint32_t timeoutMs, void (*onIdle)());
    int stepsForPocket(int pocketIndex) const;
    int stepsForPockets(int n) const;
    uint8_t _pins[4];
    uint8_t _hall;
    uint8_t _seqIdx = 0;
    long _pos = 0;
    uint8_t _lastHall = 0;
    int _pocketIndex = 0;                    // cumulative pocket count for remainder distribution
};

// 半步序列（单-双相励磁，扭矩均匀）
static const uint8_t HALF_SEQ[8] = {
    0b0001, 0b0011, 0b0010, 0b0110,
    0b0100, 0b1100, 0b1000, 0b1001
};
