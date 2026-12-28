#include "wifi_cfg.h"
#include <WiFi.h>
#include <DNSServer.h>
#include <WebServer.h>
#include "store.h"
#include "ui.h"
#include "config.h"

WifiCfg wifiCfg;

static WebServer* web = nullptr;
static DNSServer* dns = nullptr;
static const char AP_SSID[] = "CatFeeder-Setup";

void WifiCfg::begin() {
    char ssid[33] = {0}, pass[65] = {0};
    storeGetWifi(ssid, sizeof(ssid) - 1, pass, sizeof(pass) - 1);
    WiFi.persistent(false);
    if (ssid[0]) {
        WiFi.mode(WIFI_STA);
        WiFi.begin(ssid, pass);
        _tryStart = millis();
        Serial.printf("[wifi] connecting to %s ...\n", ssid);
    } else {
        startPortal();
    }
}

void WifiCfg::startPortal() {
    if (_ap) return;
    _ap = true;
    WiFi.mode(WIFI_AP);
    WiFi.softAP(AP_SSID);
    dns = new DNSServer();
    dns->start(53, "*", WiFi.softAPIP());
    web = new WebServer(80);
    web->on("/", [this]() { handleRoot(); });
    web->on("/save", HTTP_POST, [this]() { handleSave(); });
    web->on("/log", [this]() { handleLog(); });
    web->onNotFound([this]() { handleRoot(); });   // 强制门户
    web->begin();
    Serial.printf("[wifi] AP %s @ %s\n", AP_SSID,
                  WiFi.softAPIP().toString().c_str());
    ui.beep(2);
}

void WifiCfg::loop() {
    if (_ap) {
        dns->processNextRequest();
        web->handleClient();
        return;
    }
    // STA 连接中，30s 超时转 AP
    if (!online() && _tryStart && millis() - _tryStart > 30000)
        startPortal();
}

bool WifiCfg::online() {
    return !_ap && WiFi.status() == WL_CONNECTED;
}
uint32_t WifiCfg::ip() {
    if (_ap) return (uint32_t)WiFi.softAPIP();
    if (WiFi.status() == WL_CONNECTED) return (uint32_t)WiFi.localIP();
    return 0;
}

static const char PAGE[] PROGMEM = R"HTML(<!DOCTYPE html>
<html><head><meta charset=utf-8 name=viewport content="width=device-width,initial-scale=1">
<title>CatFeeder</title><style>body{font-family:sans-serif;max-width:420px;margin:16px auto}
input{width:100%;padding:8px;margin:4px 0;box-sizing:border-box}button{padding:10px 24px}
.cat{border:1px solid #ccc;border-radius:8px;padding:8px;margin:8px 0}</style></head>
<body><h2>🐱 CatFeeder-2S</h2>
<form method=post action=/save>
<h3>Wi-Fi</h3>
SSID<input name=wsid><br>Password<input name=wpass type=password><br>
<h3>猫档案</h3>)HTML";

void WifiCfg::handleRoot() {
    String html = FPSTR(PAGE);
    for (int i = 0; i < 8; i++) {
        html += "<div class=cat>标签<input name=tag" + String(i) + " value='" +
                (i < g_catCount ? g_cats[i].tag : "") + "'>名字<input name=nm" +
                String(i) + " value='" + (i < g_catCount ? g_cats[i].name : "") +
                "'>碗位<select name=st" + String(i) + "><option value=0>左</option><option value=1" +
                ((i < g_catCount && g_cats[i].slotPref == 1) ? " selected" : "") +
                ">右</option></select>日配额g<input name=q" + String(i) +
                " type=number value='" + String(i < g_catCount ? g_cats[i].quotaGramsPerDay : 60) +
                "'></div>";
    }
    html += "<button>保存并重启连接</button></form>"
            "<p><a href=/log>导出喂食日志(JSON)</a></p></body></html>";
    web->send(200, "text/html", html);
}

void WifiCfg::handleSave() {
    const char* wsid = web->arg("wsid").c_str();
    const char* wpass = web->arg("wpass").c_str();
    if (wsid && wsid[0]) storeSetWifi(wsid, wpass ? wpass : "");
    int n = 0;
    for (int i = 0; i < 8; i++) {
        String t = web->arg("tag" + String(i));
        t.trim();
        if (t.length() < 4) continue;
        strncpy(g_cats[n].tag, t.c_str(), 10);
        g_cats[n].tag[10] = 0;
        strncpy(g_cats[n].name, web->arg("nm" + String(i)).c_str(), 15);
        g_cats[n].name[15] = 0;
        g_cats[n].slotPref = web->arg("st" + String(i)) == "1" ? 1 : 0;
        g_cats[n].quotaGramsPerDay =
            (uint16_t)constrain(web->arg("q" + String(i)).toInt(), 0, 500);
        n++;
    }
    g_catCount = n;
    storeSaveCats();
    web->send(200, "text/html", "<meta charset=utf-8>已保存，3s 后重启连接…");
    delay(1000);
    ESP.restart();
}

void WifiCfg::handleLog() {
    String out;
    storeLogExportJson(out);
    web->send(200, "application/json", out);
}
