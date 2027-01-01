#include "feeder.h"
#include "ui.h"
#include "store.h"
#include <math.h>

// g_cats/g_catCount 属主 = store.cpp（rfid.h 已 extern 声明）
extern Rfid rfidMain;                 // main.cpp 定义
extern void feedWatchdog();           // main.cpp 定义（WDT 喂狗）
static bool rfidTagNear(uint32_t now) { (void)now; return rfidMain.tagPresent(); }

// 剂量策略：默认单餐 DOSE；按猫配置留 Web 扩展
static float doseForCat(int catIdx) {
    // TODO: CALIBRATE: 按猫档案/时段的剂量策略（Web 配置项接入后替换）
    (void)catIdx;
    return 10.0f;
}

static void uiDenyFlash() { ui.setLed(0, 255, 0, 0); ui.beep(2, 150); ui.setLed(0, 0, 0, 0); }
static void uiNotifyQueued(const char* name) { ui.beep(1, 80); ui.setLed(1, 255, 200, 0); }
static void uiAlarm(int n, const char* /*why*/) { ui.beep(n, 250); ui.setLed(0, 255, 0, 0); }

int findCat(const char* tag) {
    for (int i = 0; i < g_catCount; i++)
        if (!strncmp(g_cats[i].tag, tag, 10)) return i;
    return -1;
}

const char* stateName(FeederState s) {
    switch (s) {
        case FeederState::IDLE: return "IDLE";
        case FeederState::DETECTING: return "DETECTING";
        case FeederState::AUTHORIZED: return "AUTHORIZED";
        case FeederState::POSITION: return "POSITION";
        case FeederState::DISPENSING: return "DISPENSING";
        case FeederState::EATING: return "EATING";
        case FeederState::RETIRE: return "RETIRE";
        case FeederState::LOGGING: return "LOGGING";
        case FeederState::STALL_RECOVERY: return "STALL_RECOVERY";
        case FeederState::JAM_RECOVERY: return "JAM_RECOVERY";
        case FeederState::SERVICE: return "SERVICE";
        case FeederState::FAULT: return "FAULT";
    }
    return "?";
}

static bool irPresent() { return digitalRead(IR1_PIN) == HIGH; }

void Feeder::begin() {
    const uint8_t pins[4] = ST1_PINS;
    _rotor.begin(pins, HALL1_PIN);
    _tt.begin();
    _gate.begin(SERVO1_PIN, 0);
    _scale.begin(HX1_SCK_PIN, HX1_DOUT_PIN);
    for (int i = 0; i < NUM_SLOTS; i++) {
        _slot_tbl[i].state = SlotState::CLEAN;
        _slot_tbl[i].ownerCat = -1;
        _slot_tbl[i].gramsDispensed = 0;
        _slot_tbl[i].gramsLeft = 0;
        _slot_tbl[i].tReserved = 0;
    }
    setState(FeederState::IDLE);
}

void Feeder::setState(FeederState s) {
    _st = s;
    _tEnter = millis();
    ui.showState(0, s);
}

bool Feeder::gateClosedSafe() {
    // [SAFETY] 门开启或口部有猫期间转盘绝对禁转（architecture_v2.md §3.1）
    return !_gate.isOpen() && !irPresent() && !_gate.busy();
}

int Feeder::gramsToPockets(float g) {
    // Round once: nearest pocket count for g / GRAMS_PER_POCKET, then clamp 1..8.
    int n = (int)floorf(g / GRAMS_PER_POCKET + 0.5f);
    return constrain(n, 1, 8);
}

int Feeder::pickCleanSlot(int prefCat) {
    // §3.2：CLEAN 中选 |Δθ| 最小；平手取逆时针行程更短（首格偏好破平）
    int best = -1;
    float bestD = 1e9;
    for (int i = 0; i < NUM_SLOTS; i++) {
        if (_slot_tbl[i].state != SlotState::CLEAN) continue;
        float ph = fmodf(i * ANGLE_SLOT_DEG + _tt.deg(), 360.0f);
        float d = fabsf(ph - SLOT_PHASE_LOAD);
        if (d > 180) d = 360 - d;
        if (prefCat >= 0 && g_cats[prefCat].slotPref == i) d -= 0.5f;
        if (d < bestD) { bestD = d; best = i; }
    }
    return best;
}

void Feeder::enqueue(int catIdx) {
    for (int i = 0; i < 2; i++)
        if (_queue[i] == catIdx) return;      // 去重
    for (int i = 0; i < 2; i++)
        if (_queue[i] < 0) { _queue[i] = catIdx; uiNotifyQueued(g_cats[catIdx].name); return; }
}

int Feeder::dequeue() {
    int c = _queue[0];
    _queue[0] = _queue[1];
    _queue[1] = -1;
    return c;
}

void Feeder::onRfid(const RfidEvent& ev) {
    switch (_st) {
        case FeederState::IDLE:
        case FeederState::DETECTING:
            strncpy(_tag, ev.tag, 11);
            _lastSeen = millis();
            setState(FeederState::DETECTING);
            if (!ev.authorized) {              // 陌生/超配额：红闪后回 IDLE
                uiDenyFlash();
                setState(FeederState::IDLE);
            }
            break;
        case FeederState::EATING: {
            // 进食中读到他猫（授权）→ 入队（不旋转·防夹）；陌生标签 → 压制合门重试
            int other = findCat(ev.tag);
            if (other >= 0 && other != _cat) {
                enqueue(other);
            } else if (other < 0) {
                if (!_foreignSince) _foreignSince = millis();
            }
            _lastSeen = millis();
            break;
        }
        default:
            _lastSeen = millis();
            break;
    }
}

void Feeder::tick(uint32_t now) {
    switch (_st) {

    case FeederState::IDLE:
        _foreignSince = 0;
        break;

    case FeederState::DETECTING:
        if (now - _lastSeen > 1500) { setState(FeederState::IDLE); break; }
        if (now - _tEnter > RFID_DWELL_MS && irPresent()) {
            int cat = findCat(_tag);
            if (cat < 0) { setState(FeederState::IDLE); break; }
            _cat = cat;
            int s = pickCleanSlot(cat);
            if (s < 0) {                        // 全格脏 → FAULT_NO_CLEAN_SLOT
                uiAlarm(3, "noCleanSlot");
                setState(FeederState::FAULT);
                break;
            }
            _slot = s;
            _slot_tbl[s].state = SlotState::RESERVED;
            _slot_tbl[s].ownerCat = cat;
            _slot_tbl[s].tReserved = now;
            _posStage = 0;
            setState(FeederState::AUTHORIZED);
        }
        break;

    case FeederState::AUTHORIZED:
        // 门保持闭合；转盘把目标格带至装粮位（相位 SLOT_PHASE_LOAD）
        if (gateClosedSafe()) {
            TtResult r = _tt.alignSlot(_slot, SLOT_PHASE_LOAD);
            if (r == TtResult::OK) { setState(FeederState::DISPENSING); }
            else { setState(FeederState::STALL_RECOVERY); }
        }
        break;

    case FeederState::DISPENSING: {
        uint16_t quotaLeft = g_cats[_cat].quotaGramsPerDay;   // 配额检查在 RFID 层
        float dose = constrain(quotaLeft * 0.0f + DOSE_MAX_G * 0.0f + doseForCat(_cat),
                               DOSE_MIN_G, DOSE_MAX_G);       // TODO: CALIBRATE: 剂量策略（Web 配置）
        StepResult r = _rotor.runPockets(gramsToPockets(dose), feedWatchdog);
        if (r == StepResult::OK) {
            _slot_tbl[_slot].gramsDispensed = gramsToPockets(dose) * GRAMS_PER_POCKET;
            _posStage = 1;
            setState(FeederState::POSITION);                   // 带去进食位
        } else {
            setState(FeederState::JAM_RECOVERY);
        }
        break;
    }

    case FeederState::POSITION:
        // 两段：0=装粮位已完（DISPENSING 后）；1=转至进食口
        if (!gateClosedSafe()) break;          // [SAFETY]
        {
            TtResult r = _tt.alignSlot(_slot, SLOT_PHASE_EAT);
            if (r != TtResult::OK) { setState(FeederState::STALL_RECOVERY); break; }
            // TIDX 复核（每格过磁铁），漂移则重标定
            _gate.open();
            _slot_tbl[_slot].state = SlotState::SERVING;
            _tareBefore = trayGrams();
            setState(FeederState::EATING);
        }
        break;

    case FeederState::EATING: {
        bool present = irPresent() && rfidTagNear(now);
        if (present) { _leaveSince = 0; _lastSeen = now; }
        else if (!_leaveSince) _leaveSince = now;

        // 陌生标签 ≥3s：压制合门（IR 在场则每 5s 重试，防夹优先）
        if (_foreignSince && now - _foreignSince >= FOREIGN_TAG_MS) {
            if (_gate.close() == GateResult::DONE) {
                retireCurrent(true);
                setState(FeederState::RETIRE);
                break;
            }
            _foreignSince = now - FOREIGN_TAG_MS + 5000;       // 5s 后重试
        }
        // 离场 ≥120s：3min 宽限内同猫回来可续吃
        if (_leaveSince && now - _leaveSince >= LEAVE_DELAY_MS) {
            if (_gate.close() == GateResult::OBSTRUCTED) {
                uiAlarm(2, "gateBlocked");
                _leaveSince = now;                             // 重等一轮
                break;
            }
            retireCurrent(true);
            setState(FeederState::RETIRE);
            break;
        }
        // 进食窗到
        if (now - _tEnter >= EAT_WINDOW_MS) {
            if (_gate.close() == GateResult::OBSTRUCTED) { uiAlarm(2, "gateBlocked"); break; }
            retireCurrent(true);
            setState(FeederState::RETIRE);
        }
        break;
    }

    case FeederState::RETIRE:
        // 关门已完成 → 静止称重 → 脏格转离停驻区 → LOGGING
        if (gateClosedSafe()) {
            delay(50);
            float after = trayGrams();
            float left = after - _tareBefore;
            if (left < 0) left = 0;
            _slot_tbl[_slot].gramsLeft = left;
            _slot_tbl[_slot].state =
                (left <= _slot_tbl[_slot].gramsDispensed * 0.15f)
                ? SlotState::DIRTY_EMPTY : SlotState::DIRTY_PARTIAL;
            TtResult r = _tt.alignSlot(_slot, SLOT_PHASE_DIRTY);
            if (r != TtResult::OK) { setState(FeederState::STALL_RECOVERY); break; }
            _slot_tbl[_slot].ownerCat = -1;
            setState(FeederState::LOGGING);
        }
        break;

    case FeederState::LOGGING: {
        logSession(true);            // 日志入 NVS（catFedToday 由日志汇总）
        _slot = -1;
        _cat = -1;
        _tag[0] = 0;
        // 队列里有下一位 → 直接 AUTHORIZED 流程
        int nxt = dequeue();
        if (nxt >= 0) {
            strncpy(_tag, g_cats[nxt].tag, 11);
            _cat = nxt;
            int s = pickCleanSlot(nxt);
            if (s >= 0) {
                _slot = s;
                _slot_tbl[s].state = SlotState::RESERVED;
                _slot_tbl[s].ownerCat = nxt;
                _slot_tbl[s].tReserved = now;
                _posStage = 0;
                setState(FeederState::AUTHORIZED);
                break;
            }
        }
        setState(FeederState::IDLE);
        break;
    }

    case FeederState::STALL_RECOVERY:
        // 转盘堵转（rotateDeg 内已反转 ≤3 次）→ 再 reindex 一次；失败 FAULT
        if (now - _tEnter > 100) {
            if (_ttStallRetries < TT_STALL_MAX_RETRIES &&
                _tt.reindex() == TtResult::OK) {
                _ttStallRetries++;
                setState(FeederState::AUTHORIZED);             // 重走选格流程
            } else {
                uiAlarm(3, "turntable");
                setState(FeederState::FAULT);
            }
        }
        break;

    case FeederState::JAM_RECOVERY:
        // 转子卡粮（runPockets 内已反转 ≤3 次）→ 停机告警（不硬怼）
        uiAlarm(3, "rotorJam");
        setState(FeederState::FAULT);
        break;

    case FeederState::SERVICE:
        // 门开+转盘自由：等待人工确认（MENU 长按退出 → serviceReset）
        break;

    case FeederState::FAULT:
        // MENU 键确认清除（简单复位到 IDLE；故障源排查见日志）
        break;
    }

    // RESERVED 超时回收（异常排队堆积）
    for (int i = 0; i < NUM_SLOTS; i++) {
        if (_slot_tbl[i].state == SlotState::RESERVED &&
            i != _slot && now - _slot_tbl[i].tReserved > RESERVE_TIMEOUT_MS) {
            _slot_tbl[i].state = SlotState::DIRTY_EMPTY;      // 未装粮直接标脏回收
            _slot_tbl[i].ownerCat = -1;
        }
    }
}

void Feeder::retireCurrent(bool eaten) { (void)eaten; }

void Feeder::logSession(bool ok) {
    FeedLog e;
    e.ts = (uint32_t)(millis() / 1000);
    strncpy(e.tag, _tag, 11);
    e.station = 0;
    e.grams10 = (int16_t)(_slot_tbl[_slot].gramsDispensed * 10);
    e.ok = ok ? 1 : 0;
    storeLog(e);
}

void Feeder::serviceReset() {
    for (int i = 0; i < NUM_SLOTS; i++) {
        _slot_tbl[i].state = SlotState::CLEAN;
        _slot_tbl[i].ownerCat = -1;
    }
    _queue[0] = _queue[1] = -1;
}

float Feeder::trayGrams() {
    // 整盘监测称重：~3s 采样均值（静止时调用）；仅缺粮/余粮/统计用途
    double acc = 0;
    int n = 0;
    uint32_t t0 = millis();
    while (millis() - t0 < 3000) {
        if (_scale.ready()) { acc += _scale.grams(); n++; }
        delay(20);
    }
    return n ? (float)(acc / n) : _scale.grams();
}
