#include "ui.h"
#include <Wire.h>

Ui ui;

// 极简 5×7 字模（本设备显示所需字符集：0-9 . : - g A L O P r S t 空格）
static const uint8_t F_0[5] = {0x3E,0x51,0x49,0x45,0x3E};
static const uint8_t F_1[5] = {0x00,0x42,0x7F,0x40,0x00};
static const uint8_t F_2[5] = {0x42,0x61,0x51,0x49,0x46};
static const uint8_t F_3[5] = {0x21,0x41,0x45,0x4B,0x31};
static const uint8_t F_4[5] = {0x18,0x14,0x12,0x7F,0x10};
static const uint8_t F_5[5] = {0x27,0x45,0x45,0x45,0x39};
static const uint8_t F_6[5] = {0x3C,0x4A,0x49,0x49,0x30};
static const uint8_t F_7[5] = {0x01,0x71,0x09,0x05,0x03};
static const uint8_t F_8[5] = {0x36,0x49,0x49,0x49,0x36};
static const uint8_t F_9[5] = {0x06,0x49,0x49,0x29,0x1E};
static const uint8_t F_DOT[5] = {0x00,0x00,0x00,0x00,0x30}; // .
static const uint8_t F_COL[5] = {0x00,0x30,0x00,0x30,0x00}; // :
static const uint8_t F_DASH[5] = {0x00,0x00,0x3F,0x00,0x00};// -
static const uint8_t F_G[5] = {0x3C,0x42,0x49,0x49,0x3A};   // g
static const uint8_t F_A[5] = {0x7E,0x11,0x11,0x11,0x7E};
static const uint8_t F_S[5] = {0x33,0x49,0x49,0x49,0x3F};   // S(tation)
static const uint8_t F_SP[5] = {0,0,0,0,0};

static const uint8_t* glyph(char c) {
    switch (c) {
        case '0': return F_0;  case '1': return F_1;  case '2': return F_2;
        case '3': return F_3;  case '4': return F_4;  case '5': return F_5;
        case '6': return F_6;  case '7': return F_7;  case '8': return F_8;
        case '9': return F_9;
        case '.': return F_DOT; case ':': return F_COL; case '-': return F_DASH;
        case 'g': return F_G;  case 'A': return F_A;  case 'S': return F_S;
        default: return F_SP;
    }
}

void Ui::begin() {
    Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN, 400000);
    Wire.beginTransmission(OLED_ADDR);
    uint8_t ok = Wire.endTransmission() == 0;
    if (!ok) return;
    static const uint8_t init[] = {
        0xAE,0x20,0x00,0xB0,0xC8,0x00,0xD3,0x00,0x81,0xCF,
        0xA1,0xA6,0xA8,0x3F,0xD5,0x80,0x40,0x8D,0x14,0xA4,
        0xDB,0x20,0xD9,0xF1,0xDA,0x12,0xAF};
    for (uint8_t c : init) cmd(c);
    pinMode(BUZZER_PIN, OUTPUT);
    digitalWrite(BUZZER_PIN, LOW);
    pinMode(WS_PIN, OUTPUT);
    digitalWrite(WS_PIN, LOW);
    memset(fb, 0, sizeof(fb));
    flush();
    showIdle();
}

void Ui::cmd(uint8_t c) {
    Wire.beginTransmission(OLED_ADDR);
    Wire.write(0x00); Wire.write(c);
    Wire.endTransmission();
}
void Ui::data(const uint8_t* b, int n) {
    for (int i = 0; i < n; i += 32) {
        Wire.beginTransmission(OLED_ADDR);
        Wire.write(0x40);
        Wire.write(b + i, min(32, n - i));
        Wire.endTransmission();
    }
}
void Ui::setCursor(uint8_t col, uint8_t row) {
    cmd(0xB0 | (row & 7));
    cmd(0x00 | (col & 0x0F));
    cmd(0x10 | (col >> 4));
}
void Ui::px(uint8_t x, uint8_t y, uint8_t on) {
    if (x >= 128 || y >= 64) return;
    if (on) fb[y / 8][x] |= (1 << (y & 7));
    else fb[y / 8][x] &= ~(1 << (y & 7));
}
void Ui::flush() {
    for (uint8_t p = 0; p < 8; p++) {
        setCursor(0, p);
        data(fb[p], 128);
    }
}

void Ui::drawBig(uint8_t row, const char* str) {
    // 3×3 放大：每字符 5×7 → 15×21，行首 row 为 0/1（0:y0, 1:y24）
    uint8_t y0 = row ? 24 : 0;
    uint8_t x = 0;
    for (const char* p = str; *p && x < 126; p++, x += 18) {
        const uint8_t* gl = glyph(*p);
        for (int cx = 0; cx < 5; cx++)
            for (int cy = 0; cy < 7; cy++)
                if (gl[cx] & (1 << cy))
                    for (int a = 0; a < 3; a++)
                        for (int b = 0; b < 3; b++)
                            px(x + cx * 3 + a, y0 + cy * 3 + b, 1);
    }
}

void Ui::showIdle() {
    memset(fb, 0, sizeof(fb));
    drawBig(0, "0.0g");
    drawBig(1, "0.0g");
    for (int x = 0; x < 128; x += 4) { px(x, 22, 1); px(x + 1, 22, 0); } // 分隔虚线
    flush();
}

void Ui::showGrams(uint8_t st, float g) {
    char buf[8];
    int whole = (int)g;
    int frac = (int)((g - whole) * 10 + 0.5f);
    if (frac > 9) { frac = 0; whole++; }
    snprintf(buf, sizeof(buf), "%d.%dg", whole % 100, frac);
    uint8_t x0 = 0, y0 = st ? 0 : 24;              // 碗位0 上，1 下
    for (uint8_t x = 0; x < 128; x++)
        for (uint8_t yy = y0; yy < y0 + 21; yy++) px(x, yy, 0);
    drawBig(st ? 0 : 1, buf);
    flush();
}

void Ui::showState(uint8_t st, FeederState s) {
    // 状态条：两碗位 4×4 色块（左=碗位1）——OLED 单色以闪烁/填充表达，彩色在 LED
    for (uint8_t i = 0; i < 2; i++) {
        uint8_t x = 60 + i * 8;
        for (uint8_t a = 0; a < 5; a++)
            for (uint8_t b = 0; b < 3; b++)
                px(x + a, 0 + b, i == st);
    }
    flush();
}

bool Ui::quiet() {
    int h;
    struct tm t;
    if (getLocalTime(&t, 5)) h = t.tm_hour;
    else return false;
    if (NIGHT_QUIET_START_H > NIGHT_QUIET_END_H)
        return h >= NIGHT_QUIET_START_H || h < NIGHT_QUIET_END_H;
    return h >= NIGHT_QUIET_START_H && h < NIGHT_QUIET_END_H;
}

void Ui::beep(uint8_t n, uint16_t ms) {
    if (quiet()) return;
    pinMode(BUZZER_PIN, OUTPUT);
    for (uint8_t i = 0; i < n; i++) {
        // 无源蜂鸣：4kHz 方波
        uint32_t cycles = (uint32_t)ms * 4;
        for (uint32_t c = 0; c < cycles; c++) {
            digitalWrite(BUZZER_PIN, HIGH);
            delayMicroseconds(125);
            digitalWrite(BUZZER_PIN, LOW);
            delayMicroseconds(125);
        }
        if (i + 1 < n) delay(80);
    }
}

// WS2812 位流（位带，800kHz）
void Ui::wsSend(uint8_t r, uint8_t g, uint8_t b) {
    noInterrupts();
    for (uint8_t rep = 0; rep < 2; rep++) {        // 两个 LED 相同色（简化；碗位色由调用方区分）
        uint8_t col[3] = {g, r, b};
        for (uint8_t c = 0; c < 3; c++) {
            for (int8_t bit = 7; bit >= 0; bit--) {
                bool one = col[c] & (1 << bit);
                digitalWrite(WS_PIN, HIGH);
                for (volatile int q = 0; q < (one ? 5 : 2); q++) {}
                digitalWrite(WS_PIN, LOW);
                for (volatile int q = 0; q < (one ? 2 : 5); q++) {}
            }
        }
    }
    interrupts();
    delayMicroseconds(60);
}

void Ui::setLed(uint8_t st, uint8_t r, uint8_t g, uint8_t b) {
    ledMem[st] = ((uint32_t)r << 16) | ((uint32_t)g << 8) | b;
    // 双灯合成：非零色优先显示
    uint32_t a = ledMem[0] ? ledMem[0] : ledMem[1];
    wsSend((a >> 16) & 0xFF, (a >> 8) & 0xFF, a & 0xFF);
}

void Ui::tick() {}
