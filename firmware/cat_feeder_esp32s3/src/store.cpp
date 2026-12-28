#include "store.h"
#include <Preferences.h>
#include <time.h>

static Preferences prefs;
static FeedLog ring[128];
static int ringHead = 0, ringCount = 0;

CatProfile g_cats[8];
int g_catCount = 0;
static uint16_t fedToday[8] = {0};           // 与 g_cats 同步
static uint8_t lastDay = 0xFF;

void storeBegin() {
    prefs.begin("catfeeder", false);
    storeLoadCats();
    struct tm t;
    if (getLocalTime(&t, 5)) lastDay = t.tm_mday;
}

bool storeSaveCats() {
    size_t n = sizeof(CatProfile) * g_catCount;
    prefs.putBytes("cats", g_cats, n);
    prefs.putInt("catN", g_catCount);
    return true;
}
bool storeLoadCats() {
    g_catCount = prefs.getInt("catN", 0);
    if (g_catCount < 0 || g_catCount > 8) g_catCount = 0;
    if (g_catCount)
        prefs.getBytes("cats", g_cats, sizeof(CatProfile) * g_catCount);
    return g_catCount > 0;
}

bool storeSetWifi(const char* ssid, const char* pass) {
    prefs.putString("wsid", ssid);
    prefs.putString("wpass", pass);
    return true;
}
bool storeGetWifi(char* ssid, size_t n1, char* pass, size_t n2) {
    String s = prefs.getString("wsid", "");
    String p = prefs.getString("wpass", "");
    strncpy(ssid, s.c_str(), n1);
    strncpy(pass, p.c_str(), n2);
    return s.length() > 0;
}

void storeSetCal(float cpg) { prefs.putFloat("cpg", cpg); }
float storeGetCal() { return prefs.getFloat("cpg", -420.0f); }

bool storeLog(const FeedLog& e) {
    ring[ringHead] = e;
    ringHead = (ringHead + 1) % 128;
    if (ringCount < 128) ringCount++;
    // 持久化最近 32 条（NVS 页磨损均衡：每次喂食 1 次 putBytes ≈ 4 次/天/猫 可接受）
    static uint8_t tick = 0;
    if ((tick++ & 3) == 0) {
        int start = (ringHead - 32 + 128) % 128;
        prefs.putBytes("log", &ring[start], sizeof(FeedLog) * 32);
    }
    // 当日配额累计
    int ci = findCat(e.tag);
    if (ci >= 0 && e.ok) fedToday[ci] += e.grams10 / 10;
    return true;
}
int storeLogCount() { return ringCount; }
bool storeLogGet(int idx, FeedLog& out) {
    if (idx < 0 || idx >= ringCount) return false;
    int pos = (ringHead - ringCount + idx + 128) % 128;
    out = ring[pos];
    return true;
}
void storeLogExportJson(String& out) {
    out.reserve(64 * ringCount + 16);
    out = "[";
    for (int i = 0; i < ringCount; i++) {
        FeedLog e;
        if (!storeLogGet(i, e)) continue;
        char line[96];
        snprintf(line, sizeof(line),
                 "%s{\"t\":%lu,\"tag\":\"%s\",\"st\":%d,\"g\":%d.%d,\"ok\":%d}",
                 i ? "," : "", (unsigned long)e.ts, e.tag, e.station,
                 e.grams10 / 10, abs(e.grams10 % 10), e.ok);
        out += line;
    }
    out += "]";
}

uint16_t catFedToday(const char* tag) {
    int ci = findCat(tag);
    return ci >= 0 ? fedToday[ci] : 0;
}

void storeDayRollover() {
    struct tm t;
    if (!getLocalTime(&t, 5)) return;
    if (lastDay != t.tm_mday) {
        memset(fedToday, 0, sizeof(fedToday));
        lastDay = t.tm_mday;
    }
}
