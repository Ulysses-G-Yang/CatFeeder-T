#include "rfid.h"

// v2：单天线（JY-L601A @进食口檐下）。双天线 400ms 交替轮询取消——罩壳单口
// 天然无串读；供电门控保留（P-MOS GATE1），RUN 常开 / SERVICE 与夜间静音断电。
// 帧格式（兼容多批次）：02 .. ID .. BCC 03，策略同 v1（STX..ETX 取尾 5 字节 HEX）。

int Rfid::readFrame(char out[11]) {
    if (_bufLen < 4) return 0;
    int s = -1, e = -1;
    for (int i = 0; i < _bufLen; i++) {
        if (_buf[i] == 0x02 && s < 0) s = i;
        if (_buf[i] == 0x03) { e = i; break; }
    }
    if (s < 0 || e <= s + 1) { _bufLen = 0; return 0; }
    uint8_t body[24];
    int n = 0;
    for (int i = s + 1; i < e && n < 24; i++)
        body[n++] = _buf[i];
    _bufLen = 0;
    int start = (n >= 12 && body[0] == 0x0A) ? 1 : 0;
    if (n - start < 6) return 0;
    int idend = n - 1;                     // 去 BCC
    int idstart = idend - 5;               // 5 字节 = 10 hex
    if (idstart < start) return 0;
    static const char* H = "0123456789ABCDEF";
    for (int k = 0; k < 5; k++) {
        out[k * 2] = H[body[idstart + k] >> 4];
        out[k * 2 + 1] = H[body[idstart + k] & 0xF];
    }
    out[10] = 0;
    return 1;
}

void Rfid::begin() {
    pinMode(RFID1_GATE_PIN, OUTPUT);
    digitalWrite(RFID1_GATE_PIN, LOW);     // RUN：天线上电
    Serial1.begin(RFID_BAUD, SERIAL_8N1, RFID1_RX_PIN, -1);
}

void Rfid::setPower(bool on) {
    digitalWrite(RFID1_GATE_PIN, on ? LOW : HIGH);
}

bool Rfid::poll(RfidEvent& ev) {
    uint32_t now = millis();
    while (Serial1.available()) {
        if (_bufLen >= 32) _bufLen = 0;
        _buf[_bufLen++] = (uint8_t)Serial1.read();
        _lastByteMs = now;
    }
    if (_bufLen && now - _lastByteMs > RFID_FRAME_GAP_MS) {
        char tag[11];
        if (readFrame(tag)) {
            if (strncmp(_candTag, tag, 11) == 0) {
                if (_candSince == 0) _candSince = now;
            } else {
                strncpy(_candTag, tag, 11);
                _candSince = now;
            }
            _lastSeen = now;
        } else {
            _bufLen = 0;
        }
    }
    if (_candSince && now - _lastSeen > 1500) {   // 消失判定
        _candSince = 0;
        _candTag[0] = 0;
    }
    if (_candSince && now - _candSince >= RFID_DWELL_MS
            && now - _lastEventMs > 2500) {
        int cat = findCat(_candTag);
        bool ok = (cat >= 0);
        if (ok) {
            extern uint16_t catFedToday(const char* tag);
            if (catFedToday(g_cats[cat].tag) >= g_cats[cat].quotaGramsPerDay)
                ok = false;
        }
        _lastEventMs = now;
        ev.station = 0;
        strncpy(ev.tag, _candTag, 11);
        ev.authorized = ok;
        ev.ts = now;
        _candSince = 0;                    // 事件节流
        return true;
    }
    return false;
}
