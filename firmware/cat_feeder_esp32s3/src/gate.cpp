#include "gate.h"

static int usToDuty(int us) {
    return (int)((uint64_t)us * 65535 / 20000);   // 50Hz, LEDC 16bit
}

void Gate::begin(uint8_t pin, uint8_t ledcCh) {
    _pin = pin;
    _ch = ledcCh;
    ledcSetup(_ch, SERVO_FREQ_HZ, 16);
    ledcAttachPin(_pin, _ch);
    setUs(SERVO_CLOSE_US);            // 上电关门（安全位：断电态门可手推）
    _open = false;
    _moveStart = millis();
}

void Gate::setUs(int us) {
    ledcWrite(_ch, usToDuty(us));
}

void Gate::open() {
    setUs(SERVO_OPEN_US);
    _open = true;
    _moveStart = millis();
}

bool Gate::busy() const {
    return millis() - _moveStart < GATE_MOVE_MS;
}

GateResult Gate::close() {
    // 受阻检测：门快脱（一推即脱）后舵机臂空转到时窗尽头仍读不到闭合……
    // 本机无门位置反馈，以行程时间窗判定：第一次超窗 → 回退（开门半程）再关；
    // 第二次超窗 → 保持开位并上报 OBSTRUCTED（上层告警，绝不硬憋）。
    for (int attempt = 0; attempt < 2; attempt++) {
        setUs(SERVO_CLOSE_US);
        _moveStart = millis();
        while (busy()) delay(20);      // 行程时间窗
        if (!digitalRead(IR1_PIN)) {   // IR 无遮挡 → 门路通畅，视为已闭合
            _open = false;
            return GateResult::DONE;
        }
        setUs((SERVO_OPEN_US + SERVO_CLOSE_US) / 2);   // 回退半程
        delay(400);
    }
    open();
    return GateResult::OBSTRUCTED;
}
