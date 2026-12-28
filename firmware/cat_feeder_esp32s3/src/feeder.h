#pragma once
#include <Arduino.h>
#include "config.h"
#include "rfid.h"
#include "hx711.h"
#include "stepper.h"
#include "turntable.h"
#include "gate.h"

// CatFeeder-T 状态机 v2（docs/architecture_v2.md §4）：
// IDLE→DETECTING→AUTHORIZED→POSITION(装粮位)→DISPENSING→POSITION(进食位)→EATING
// →RETIRE(脏格转离/称重/回收)→LOGGING→IDLE
// 异常：STALL_RECOVERY（转盘）/JAM_RECOVERY（转子）/SERVICE（洗盘）/FAULT。
// [SAFETY] 门开（EATING）期间转盘绝对禁止旋转——POSITION 前置条件 gateClosed && !ir。
struct SlotInfo {
    SlotState state;
    int ownerCat;          // -1 = 无
    float gramsDispensed;
    float gramsLeft;
    uint32_t tReserved;
};

class Feeder {
public:
    void begin();
    void tick(uint32_t now);
    void onRfid(const RfidEvent& ev);
    FeederState state() const { return _st; }
    float trayGrams();                       // 整盘称重（静止时有效）
    const SlotInfo* slots() const { return _slot_tbl; }
    void serviceReset();                     // SERVICE：洗盘后全格 CLEAN
private:
    void setState(FeederState s);
    int gramsToPockets(float g);
    int pickCleanSlot(int prefCat);
    bool gateClosedSafe();                   // [SAFETY] 关门且口部无猫才许旋转
    void enqueue(int catIdx);
    int dequeue();
    void retireCurrent(bool eaten);
    void logSession(bool ok);
    FeederState _st = FeederState::IDLE;
    uint32_t _tEnter = 0, _lastSeen = 0, _foreignSince = 0, _leaveSince = 0;
    char _tag[11] = {0};
    int _cat = -1, _slot = -1;
    int _posStage = 0;                       // 0=去装粮位, 1=去进食位
    int _queue[2] = {-1, -1};                // FIFO 猫索引（2 猫家庭）
    SlotInfo _slot_tbl[NUM_SLOTS];
    Hx711 _scale;
    Rotor _rotor;
    Turntable _tt;
    Gate _gate;
    float _tareBefore = 0;
    uint8_t _ttStallRetries = 0;
    bool _gateBlocked = false;
};

const char* stateName(FeederState s);
