#pragma once
#include <Arduino.h>

// HX711 位带驱动 + 中值/EMA 滤波 + 克数换算
class Hx711 {
public:
    void begin(uint8_t sck, uint8_t dout);
    bool ready();                 // 新数据就绪
    int32_t readRaw();            // 阻塞读 24bit
    void tare(int n = 8);         // 去皮
    float grams();                // 滤波后克数（可负）
    float filtered();             // 滤波后原始计数
private:
    uint8_t _sck, _dout;
    long _offset = 0;
    float _ema = 0;
    bool _emaInit = false;
    // TODO: CALIBRATE: 称重标定系数（counts per gram），见 docs/calibration.md
    float _scale_cpg = -420.0f;   // 默认 5kg 传感器典型值，必须实测
};
