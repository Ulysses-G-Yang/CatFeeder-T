#pragma once
#include <Arduino.h>
#include "config.h"

// RFID 事件（v2：单天线单进食口，station 字段弃用恒 0）
struct RfidEvent {
    uint8_t station;      // 恒 0（保留字段，日志格式兼容）
    char tag[11];         // 10 位十六进制 + '\0'
    bool authorized;      // 白名单命中且配额未超
    uint32_t ts;
};

class Rfid {
public:
    void begin();
    void setPower(bool on);              // RUN 常开；SERVICE/夜间静音断电
    bool poll(RfidEvent& ev);            // 每 50ms 轮询；true 时 event 有效
    bool tagPresent() const { return millis() - _lastSeen < RFID_FRAME_GAP_MS * 8; }
private:
    int readFrame(char out[11]);
    char _candTag[11] = {0};
    uint32_t _candSince = 0;
    uint32_t _lastSeen = 0;
    uint8_t _buf[32];
    int _bufLen = 0;
    uint32_t _lastByteMs = 0;
    uint32_t _lastEventMs = 0;
};

// 白名单接口（feeder.cpp 提供；由 wifi_cfg 存于 NVS）
struct CatProfile {
    char tag[11];
    char name[16];
    uint8_t slotPref;              // v2：偏好首格（0..5，可选）
    uint16_t quotaGramsPerDay;
};
extern CatProfile g_cats[8];
extern int g_catCount;
int findCat(const char* tag);  // -1 = 未登记
