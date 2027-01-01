#include "stepper.h"
#include "config.h"

static int roundNearestDiv(long numerator, int denominator) {
    // Half-up rounding for non-negative values: round(n/d) = (n + d/2) / d.
    return (int)((numerator + denominator / 2) / denominator);
}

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

int Rotor::stepsForPocket(int pocketIndex) const {
    // Cumulative rounding so six consecutive pockets sum to STEPS_PER_REV.
    int i = pocketIndex % POCKET_COUNT;
    if (i < 0) i += POCKET_COUNT;
    int next = roundNearestDiv((long)(i + 1) * STEPS_PER_REV, POCKET_COUNT);
    int prev = roundNearestDiv((long)i * STEPS_PER_REV, POCKET_COUNT);
    return next - prev;
}

int Rotor::stepsForPockets(int n) const {
    int total = 0;
    for (int i = 0; i < n; i++)
        total += stepsForPocket(_pocketIndex + i);
    return total;
}

StepResult Rotor::runPockets(int n, void (*onIdle)()) {
    if (n <= 0) {
        powerOff();                                // idle: 28BYJ-48 coils de-energized
        return StepResult::OK;
    }
    int remaining = stepsForPockets(n);
    int jams = 0;
    while (remaining > 0) {
        uint32_t lastEdgeMs = millis();
        bool hallWas = hallActive();
        int moved = 0;
        bool jammed = false;
        while (moved < remaining) {
            int remain = remaining - moved;
            int ramp = moved < 200 ? moved : (remain < 200 ? remain : 200);
            int us = STEPPER_MIN_DELAY_US
                   - (STEPPER_MIN_DELAY_US - STEPPER_MAX_DELAY_US) * ramp / 200;
            stepHalf(+1);
            delayMicroseconds(us);
            moved++;
            if ((moved & 63) == 0 && onIdle) onIdle();
            bool h = hallActive();
            if (h != hallWas) {                    // 任意边沿 = 转子在动
                lastEdgeMs = millis();
                hallWas = h;
            }
            if (millis() - lastEdgeMs > JAM_TIMEOUT_MS) {
                jammed = true;
                break;
            }
        }
        remaining -= moved;
        if (!jammed) break;                        // requested motion finished

        powerOff();
        jams++;
        if (jams > JAM_MAX_RETRIES) {
            powerOff();
            return StepResult::JAM;
        }
        for (int k = 0; k < JAM_REVERSE_STEPS; k++) {   // 反转脱困
            stepHalf(-1);
            delayMicroseconds(STEPPER_MIN_DELAY_US);
            if ((k & 63) == 0 && onIdle) onIdle();
        }
        remaining += JAM_REVERSE_STEPS;            // reverse undoes forward progress
        delay(300);
        // retry remaining motion; do not report success after reverse
    }
    _pocketIndex = (_pocketIndex + n) % POCKET_COUNT;
    powerOff();                                    // de-energize coils after normal completion
    return StepResult::OK;                         // only after the requested pockets completed
}
