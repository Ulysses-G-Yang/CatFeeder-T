#pragma once
#include <Arduino.h>
#include "rfid.h"

// NVS 存储：猫档案 / 喂食日志（环形）/ 当日配额
struct FeedLog {
    uint32_t ts;            // epoch（离线时 = 上电秒数）
    char tag[11];
    uint8_t station;
    int16_t grams10;        // ×10
    uint8_t ok;             // 1=正常 0=异常（堵转/差重超限）
};

void storeBegin();
bool storeSaveCats();
bool storeLoadCats();
bool storeSetWifi(const char* ssid, const char* pass);
bool storeGetWifi(char* ssid, size_t n1, char* pass, size_t n2);
bool storeLog(const FeedLog& e);
int  storeLogCount();
bool storeLogGet(int idx, FeedLog& out);     // idx 0=最旧（含已循环）
void storeLogExportJson(String& out);        // Web 导出
uint16_t catFedToday(const char* tag);       // 当日已喂克数
void storeDayRollover();                     // 零点清零当日统计
void storeSetCal(float cpg);
float storeGetCal();
