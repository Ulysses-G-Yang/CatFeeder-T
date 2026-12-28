#include "stepper.h"
#include "config.h"

void Rotor::begin(const uint8_t pins[4], uint8_t hallPin) {
    memcpy(_pins, pins, 4);
    _hall = hallPin;
    for (int i = 0; i < 4; i++) pinMode(_pins[i], OUTPUT);
    pinMode(_hall, INPUT_PULLUP);
    powerOff();
}

void Rotor::applyCoil(uint8_t pattern) {
    for (int i = 0; i < 4; i++)
        digitalWrite(_pins[i], (pattern >> i) & 1);
}

void Rotor::powerOff() {
    applyCoil(0);   // 空闲断电：省电、防发热、防夹
}

bool Rotor::hallActive() {
    return digitalRead(_hall) == LOW;
}

void Rotor::stepHalf(int dir) {
    _seqIdx = (uint8_t)((_seqIdx + (dir > 0 ? 1 : 7)) & 7);
    applyCoil(HALF_SEQ[_seqIdx]);
    _pos += dir;
}

StepResult Rotor::runPockets(int n, void (*onIdle)()) {
    const int total = n * POCKET_STEPS;
    int jams = 0;
    for (;;) {                                     // retry 入口
        uint32_t lastEdgeMs = millis();
        bool hallWas = hallActive();
        for (int done = 0; done < total; done++) {
            int remain = total - done;
            int ramp = done < 200 ? done : (remain < 200 ? remain : 200);
            int us = STEPPER_MIN_DELAY_US
                   - (STEPPER_MIN_DELAY_US - STEPPER_MAX_DELAY_US) * ramp / 200;
            stepHalf(+1);
            delayMicroseconds(us);
            if ((done & 63) == 0 && onIdle) onIdle();
            bool h = hallActive();
            if (h != hallWas) {                    // 任意边沿 = 转子在动
                lastEdgeMs = millis();
                hallWas = h;
            }
            if (millis() - lastEdgeMs > JAM_TIMEOUT_MS) {
                powerOff();
                jams++;
                if (jams > JAM_MAX_RETRIES) return StepResult::JAM;
                for (int k = 0; k < JAM_REVERSE_STEPS; k++) {   // 反转脱困
                    stepHalf(-1);
                    delayMicroseconds(STEPPER_MIN_DELAY_US);
                    if ((k & 63) == 0 && onIdle) onIdle();
                }
                delay(300);
                break;                             // 重走本腔
            }
        }
        return StepResult::OK;                     // 正常完成
    }
}
