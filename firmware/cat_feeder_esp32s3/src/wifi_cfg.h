#pragma once
#include <Arduino.h>

// Wi-Fi 配网：优先连已存 SSID；失败/按键触发 → AP 热点 + 强制门户
// 门户功能：修改 WiFi / 猫档案（标签-名字-碗位-配额）/ 导出日志 JSON
class WifiCfg {
public:
    void begin();          // 尝试 STA，30s 失败转 AP
    void loop();
    bool online();
    void startPortal();    // 手动触发（长按 BTN2）
    uint32_t ip();
private:
    void handleRoot();
    void handleSave();
    void handleLog();
    bool _ap = false;
    uint32_t _tryStart = 0;
};
extern WifiCfg wifiCfg;
