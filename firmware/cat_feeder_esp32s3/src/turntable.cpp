#include "turntable.h"

// 编码器 AB 正交解码（电机侧，4 倍频）。齿轮链：编码器 ×50(电机减速) ×6(齿副) → 盘。
volatile long Turntable::_encRaw = 0;
static Turntable* g_tt = nullptr;

void IRAM_ATTR Turntable::isrA() {
    bool a = digitalRead(TT_ENC_A_PIN);
    bool b = digitalRead(TT_ENC_B_PIN);
    _encRaw += (a == b) ? +1 : -1;
}
void IRAM_ATTR Turntable::isrB() {
    bool a = digitalRead(TT_ENC_A_PIN);
    bool b = digitalRead(TT_ENC_B_PIN);
    _encRaw += (a != b) ? +1 : -1;
}

void Turntable::begin() {
    g_tt = this;
    pinMode(TT_INA_PIN, OUTPUT);
    pinMode(TT_INB_PIN, OUTPUT);
    pinMode(TT_ENC_A_PIN, INPUT_PULLUP);
    pinMode(TT_ENC_B_PIN, INPUT_PULLUP);
    pinMode(TT_TIDX_PIN, INPUT_PULLUP);
    coast();
    attachInterrupt(digitalPinToInterrupt(TT_ENC_A_PIN), isrA, CHANGE);
    attachInterrupt(digitalPinToInterrupt(TT_ENC_B_PIN), isrB, CHANGE);
}

void Turntable::coast() {
    analogWrite(TT_INA_PIN, 0);
    analogWrite(TT_INB_PIN, 0);
}

void Turntable::drive(int duty) {
    int d = constrain(duty, -255, 255);
    if (d > 0) {          // CCW：INA=PWM, INB=0
        analogWrite(TT_INB_PIN, 0);
        analogWrite(TT_INA_PIN, d);
    } else if (d < 0) {   // CW
        analogWrite(TT_INA_PIN, 0);
        analogWrite(TT_INB_PIN, -d);
    } else {
        coast();
    }
}

TtResult Turntable::rotateDeg(float deg, void (*onIdle)()) {
    // 盘侧目标：deg / TT_DEG_PER_COUNT；期间堵转（驱动但无编码增量）→ 反转脱困
    long target = _count + (long)(deg / TT_DEG_PER_COUNT);
    for (_retry = 0; _retry <= TT_STALL_MAX_RETRIES; _retry++) {
        driveTo(target, onIdle);
        if (labs(_count - target) <= TT_TOL_COUNTS)
            return TtResult::OK;
        // 未到位（多半堵转）——反转脱困再试
        drive(-TT_CRUISE_DUTY);
        delay((int)(TT_STALL_REVERSE_DEG / TT_DEG_PER_COUNT) > 0
              ? TT_RAMP_MS : TT_RAMP_MS);   // 短促反转（时间域近似）
        coast();
        delay(200);
        if (onIdle) onIdle();
    }
    coast();
    return TtResult::STALL;
}

void Turntable::driveTo(long targetCounts, void (*onIdle)()) {
    const long encPerTurnCount = (long)TT_CPR_MOTOR * TT_GEAR_MOTOR * TT_GEAR_TURN;
    uint32_t t0 = millis();
    uint32_t lastEncMs = millis();
    long lastEnc = _encRaw;
    while (labs(_count - targetCounts) > TT_TOL_COUNTS) {
        _count = _encRaw;       // 原始计数即盘侧折算（TT_CPR_TURN 定义已含全链）
        (void)encPerTurnCount;
        long err = targetCounts - _count;
        // 梯形速度：距离近 → 慢；启动 400ms 内斜升
        uint32_t dt = millis() - t0;
        int cruise = TT_CRUISE_DUTY;
        int ramp = (dt < TT_RAMP_MS) ? (int)(cruise * dt / TT_RAMP_MS) : cruise;
        int slow = (int)cruise * constrain((int)labs(err) / 400, 3, 10) / 10;
        int duty = min(ramp, max(slow, 60));
        drive(duty * TT_APPROACH_DIR * (err >= 0 ? 1 : -1));
        if (_encRaw != lastEnc) { lastEnc = _encRaw; lastEncMs = millis(); }
        if (millis() - lastEncMs > TT_STALL_MS) {   // 堵转
            coast();
            return;
        }
        if (millis() - t0 > TT_INDEX_TIMEOUT_MS) {  // 超时保护
            coast();
            return;
        }
        if (onIdle && (millis() & 0xFF) == 0) onIdle();
        delay(2);
    }
    coast();
}

TtResult Turntable::alignSlot(uint8_t slot, int phase, void (*onIdle)()) {
    // 目标盘角：使 slot 相位 = phase。
    // slot 当前相位 = (slotIndex*60 + deg()) mod 360（slot0 出厂与 TIDX 对齐）
    float slotPhase = fmodf(slot * ANGLE_SLOT_DEG + deg(), 360.0f);
    if (slotPhase < 0) slotPhase += 360.0f;
    float want = fmodf(phase, 360.0f);
    float delta = want - slotPhase;
    while (delta < 0) delta += 360.0f;
    if (delta > 359.0f) delta = 0.0f;
    // 最短路径走完后，若终段方向为顺时针，则改为 delta-360 逆时针逼近（消背隙）
    if (delta > 180.0f)
        delta -= 360.0f;             // 逆时针长路径
    return rotateDeg(delta, onIdle);
}

TtResult Turntable::reindex(void (*onIdle)()) {
    // 慢速逆时针找下一个 TIDX 下降沿，归一 _count 到最近槽位相位
    uint32_t t0 = millis();
    bool was = tidxActive();
    drive(80 * TT_APPROACH_DIR);
    while (millis() - t0 < TT_INDEX_TIMEOUT_MS) {
        bool h = tidxActive();
        if (was && !h) {              // 下降沿错过的反向沿——等待上升沿
        }
        if (!was && h) {              // 进入磁铁区（上升沿）= 槽位对齐
            coast();
            long perSlot = (long)(ANGLE_SLOT_DEG / TT_DEG_PER_COUNT);
            _count = ((_count + perSlot / 2) / perSlot) * perSlot;
            return TtResult::OK;
        }
        was = h;
        if (onIdle && (millis() & 0x7F) == 0) onIdle();
        delay(1);
    }
    coast();
    return TtResult::INDEX_LOST;
}
