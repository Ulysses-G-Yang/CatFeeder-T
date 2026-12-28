// CatFeeder-T（v2 转盘版）主程序
// 状态机：IDLE→DETECTING→AUTHORIZED→POSITION→DISPENSING→POSITION→EATING→RETIRE→LOGGING
// 单进食口单天线；MENU 长按 3s = SERVICE（洗盘复位/检修），FAULT 短按清除。
#include <Arduino.h>
#include <esp_task_wdt.h>
#include "config.h"
#include "rfid.h"
#include "feeder.h"
#include "ui.h"
#include "store.h"
#include "wifi_cfg.h"

Rfid rfidMain;
static Feeder feeder;
static RfidEvent pendingEv;
static bool evReady = false;

// findCat 属主 = feeder.cpp（rfid.h 声明）
void feedWatchdog() { esp_task_wdt_reset(); }

// 标定 CLI：CAL <cpg>（称重）| TT <cpr_motor>（转盘编码）| DOSE <g/pocket> | TARE
static float& dosePerPocket() { static float v = GRAMS_PER_POCKET; return v; }
static void cliTick() {
    static String line;
    while (Serial.available()) {
        char c = Serial.read();
        if (c != '\n' && c != '\r') { line += c; continue; }
        if (line.length()) {
            float v = 0;
            if (sscanf(line.c_str(), "CAL %f", &v) == 1) {
                storeSetCal(v);
                Serial.printf("[cal] scale=%.1f counts/g saved\n", v);
            } else if (sscanf(line.c_str(), "TT %f", &v) == 1) {
                Serial.printf("[tt] cpr_motor=%.0f (edit config.h TT_CPR_MOTOR)\n", v);
            } else if (sscanf(line.c_str(), "DOSE %f", &v) == 1) {
                dosePerPocket() = v;
                Serial.printf("[dose] %.2f g/pocket\n", v);
            } else if (line == "TARE") {
                Serial.println("[tare] SERVICE 模式下空盘执行");
            } else if (line == "STAT") {
                const SlotInfo* sl = feeder.slots();
                for (int i = 0; i < NUM_SLOTS; i++)
                    Serial.printf("  slot%d st=%d g=%.1f left=%.1f\n", i,
                                  (int)sl[i].state, sl[i].gramsDispensed, sl[i].gramsLeft);
            }
            line = "";
        }
    }
}

void setup() {
    Serial.begin(115200);
    delay(50);
    esp_task_wdt_init(20, true);          // 整盘转位 ~8s + 出粮 10s，留余量
    esp_task_wdt_add(NULL);

    pinMode(IR1_PIN, INPUT);
    pinMode(BTN1_PIN, INPUT_PULLUP);      // BOOT
    pinMode(BTN2_PIN, INPUT_PULLUP);

    storeBegin();
    ui.begin();
    ui.showIdle();

    feeder.begin();
    rfidMain.begin();
    wifiCfg.begin();

    Serial.println("[main] CatFeeder-T v2 ready. CLI: CAL/TT/DOSE/TARE/STAT");
    ui.beep(1, 120);
}

static uint32_t lastBtn = 0;

void loop() {
    const uint32_t now = millis();
    esp_task_wdt_reset();

    if (!evReady) evReady = rfidMain.poll(pendingEv);

    // BTN1 短按：FAULT 清除 / 正常态手动测试提示
    if (digitalRead(BTN1_PIN) == LOW && now - lastBtn > 800) {
        lastBtn = now;
        Serial.println("[btn1] ack");
        ui.beep(1, 60);
    }
    // BTN2(MENU) 长按 3s：SERVICE ↔ 复位（洗盘确认）
    static uint32_t btn2DownAt = 0;
    if (digitalRead(BTN2_PIN) == LOW) {
        if (!btn2DownAt) btn2DownAt = now;
        else if (now - btn2DownAt > 3000) {
            btn2DownAt = now;
            feeder.serviceReset();          // 洗盘后全格 CLEAN（人工确认制 §3.2）
            Serial.println("[service] slots reset CLEAN");
            ui.beep(2, 120);
        }
    } else btn2DownAt = 0;

    feeder.tick(now);

    if (evReady) {
        evReady = false;
        Serial.printf("[rfid] tag=%s auth=%d\n", pendingEv.tag, pendingEv.authorized);
        feeder.onRfid(pendingEv);
    }

    wifiCfg.loop();
    storeDayRollover();
    cliTick();
    ui.tick();
    delay(2);
}
