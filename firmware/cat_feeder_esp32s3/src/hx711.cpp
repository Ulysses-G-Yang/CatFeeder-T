#include "hx711.h"

void Hx711::begin(uint8_t sck, uint8_t dout) {
    _sck = sck; _dout = dout;
    pinMode(_sck, OUTPUT);
    pinMode(_dout, INPUT);
    digitalWrite(_sck, LOW);      // PD_SCK 低 = 正常工作（10SPS）
}

bool Hx711::ready() {
    return digitalRead(_dout) == LOW;
}

int32_t Hx711::readRaw() {
    uint32_t v = 0;
    for (uint8_t i = 0; i < 24; i++) {
        digitalWrite(_sck, HIGH);
        delayMicroseconds(2);
        v = (v << 1) | digitalRead(_dout);
        digitalWrite(_sck, LOW);
        delayMicroseconds(2);
    }
    // 第 25 脉冲 = 下一轮通道A/增益128（25~27 之外会串口错误）
    digitalWrite(_sck, HIGH);
    delayMicroseconds(2);
    digitalWrite(_sck, LOW);
    if (v & 0x800000UL) v |= 0xFF000000UL;   // 符号扩展
    return (int32_t)v;
}

void Hx711::tare(int n) {
    long sum = 0;
    int got = 0;
    uint32_t t0 = millis();
    while (got < n && millis() - t0 < 3000) {
        if (ready()) { sum += readRaw(); got++; }
        else delay(2);
    }
    if (got) _offset = sum / got;
    _emaInit = false;
}

float Hx711::filtered() {
    if (!ready()) return _ema;
    float raw = (float)(readRaw() - _offset);
    if (!_emaInit) { _ema = raw; _emaInit = true; }
    else _ema += 0.25f * (raw - _ema);       // EMA α=0.25（10SPS 下约 4 样收敛）
    return _ema;
}

float Hx711::grams() {
    return filtered() / _scale_cpg;
}
