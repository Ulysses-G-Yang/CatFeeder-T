#pragma once
#include <Arduino.h>
#include "config.h"

// UI：SSD1306 128×64 I2C（自研极简驱动，无外部库）+ 蜂鸣 + WS2812
// 布局：第0行 状态条(2 碗位色块) / 第1-3行 大数字（碗位1 克数）/ 第4-6行（碗位2）
class Ui {
public:
    void begin();
    void showIdle();
    void showState(uint8_t st, FeederState s);
    void showGrams(uint8_t st, float g);
    void beep(uint8_t n, uint16_t ms = 80);
    void setLed(uint8_t st, uint8_t r, uint8_t g, uint8_t b);
    void tick();                                   // 蜂鸣时序
private:
    void cmd(uint8_t c);
    void data(const uint8_t* b, int n);
    void setCursor(uint8_t col, uint8_t row);
    void drawBig(uint8_t row, const char* str);    // 3 倍宽大数字
    void px(uint8_t x, uint8_t y, uint8_t on);
    uint8_t fb[8][128];                            // 8 页 × 128 列
    void flush();
    // 蜂鸣
    uint8_t beepLeft = 0;
    uint32_t beepTgl = 0;
    // 夜间静音
    bool quiet();
    // WS2812
    void wsSend(uint8_t r, uint8_t g, uint8_t b);
    uint32_t ledMem[2] = {0, 0};
};
extern Ui ui;
