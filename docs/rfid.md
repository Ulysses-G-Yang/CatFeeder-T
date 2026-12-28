# RFID 识别子系统（Phase 1）

## 1. 模块选型对比（125/134.2 kHz 低频）

| 指标 | **JY-L601A（金鸽，选定）** | RDM6300 | ID-20LA（SparkFun） | EM4095 自制方案 |
|------|------|------|------|------|
| 频率/协议 | 125 kHz, EM4100/TK4100（可定制 134.2 FD-B） | 125 kHz, EM4100 | 125 kHz, EM4100/Hitag | 125 kHz, 由固件解码 |
| 接口 | UART 9600 自动上报 + Wiegand26 | UART 9600 | UART/USB（板载） | 需 MCU 解调（DCLK/DMOD） |
| 读距（φ30 扣式标签） | 宣称 0–20 cm（板载 60×60 天线） | 出厂线圈 5–8 cm；换大线圈 12–15 cm 但易失谐 | 12–16 cm | 取决于自制天线，工程量大 |
| 供电 | 3.3–5 V，峰值 ~80 mA | 5 V/3.3 V ~50 mA | 2.8–5 V ~110 mA | — |
| 价格 | ¥25–40 | ¥8–15 | ¥130–160 | ¥5（件）+ 时间 |
| 多模块共存 | 供电门控轮询，无互扰 | 同左 | 同左 | 同左 |
| 备注 | 自动连续上报帧（约 10 Hz），解析最简单 | 线圈焊点易断，读距不达标 | 性能好但贵 5 倍 | 仅适合研究，不交付 |

**[DECISION] 选 JY-L601A**：唯一在标签 φ30mm 条件下标称达到 20 cm 的低成本 UART 模块；协议简单（10 Hz 自动上报），固件零依赖；供货充足。**验收口径**：实际读距以 tests/test_plan.md T1 实测为准（≥20 cm 为目标值，≥15 cm 为可接受下限，不足时在碗位天线舱加装铁氧体背板并降额到 15 cm 使用）。

> [SAFETY] 天线安装约束：天线平面距不锈钢碗底 ≥20 mm（金属失谐 + 涡流），距 PCB/电源 ≥30 mm；天线藏于碗位前挡板下沿内衬（猫胸口正对处），表面覆盖 ≥3 mm PETG，无任何可啃咬暴露点。两碗位天线中心距 ≥55 cm（机身 56 cm），且**任一时刻只给一个模块上电**（400 ms 轮询窗，GPIO14/41 P-MOSFET 门控），消除邻碗串读。

## 2. 项圈标签封装规格

| 项 | 规格 |
|----|------|
| 芯片 | EM4100 64-bit 只读 ID |
| 封装 A（推荐） | φ30×4 mm 超声波焊接 ABS 扣式挂牌，内嵌 φ30 天线；整重 2.5–4 g |
| 封装 B | 2×12 mm 玻璃管注入硅胶挂牌（IP68），整重 ≤3 g |
| 总重上限 | **≤8 g（含连接环）**，幼猫用 B |
| 防吞咽 | 挂牌经 **≥80 N 断开力的安全扣**连项圈（猫爪勾住时自动脱落）；无 <15 mm 可分离小件；外壳一体无螺钉 |
| 防丢 | 双挂牌（前后各一）冗余，固件同 ID 等价 |

> [SAFETY] 项圈必须为宠物安全项圈（弹性/卡扣式），标签不得作为项圈承力件；定期检查挂牌磨损。标签电池：无源，无可吞咽电池。

## 3. 防误读策略

1. **时间滤波**：同一 ID **连续 ≥800 ms**（JY-L601A 10 Hz 上报 → ≥6 帧一致）才进入授权判定；800 ms 窗内 ID 变化即重置。
2. **红外辅助确认**：碗位 IR 在场（GPIO10/47 高）与 RFID 同时成立，才判定「猫在该碗位」而非路过。
3. **空间隔离**：双天线交替上电（400 ms 窗），标签不会被两天线同时读到；读到的模块即碗位归属。
4. **迟滞锁定**：授权会话期间（EATING）锁定该标签 10 s，不受他猫标签瞬时读入打断合盖误判（他猫判定需连续 1.5 s 不同 ID）。
5. **Wiegand 未使用**：统一 UART，降低接线复杂度。

## 4. 识别流程图与伪代码

```mermaid
flowchart LR
    A[轮询窗: 使能天线1 400ms] --> B{收到完整帧?}
    B -- 否 --> C[使能天线2 400ms] --> B2{收到完整帧?}
    B2 -- 否 --> A
    B -- 是 --> D[校验和+去重 100ms]
    B2 -- 是 --> D
    D --> E{同ID持续≥800ms?}
    E -- 否 --> A
    E -- 是 --> F{IR该碗位在场?}
    F -- 否 --> A
    F -- 是 --> G{白名单+当日配额?}
    G -- 通过 --> H[AUTHORIZED: 开盖出粮]
    G -- 拒绝 --> I[红闪2s+日志 陌生ID]
```

```c
// 伪代码（实现在 firmware/src/rfid.cpp）
loop 50ms:
    ant = (tick / 400ms) % 2            // 交替上电
    set_power(ant, ON); others OFF
    for frame in uart_drain(ant):
        if checksum_ok(frame) and frame.id != last_id[ant] within 100ms:
            candidate[ant] = {id, t_first=now}
        if frame.id == candidate[ant].id and now - t_first >= 800:  // 停留
            if ir_present(ant):                       // 红外确认
                cat = whitelist.lookup(frame.id)
                if cat and cat.quota_today < cat.quota_max:
                    station_event(ant, AUTHORIZED, cat)
                else:
                    station_event(ant, DENIED, frame.id)   // 红闪+日志
            candidate[ant].t_first = now               // 重置窗
    if now - candidate[ant].t_last > 1500: forget(candidate[ant])  // 消失判定
```

## 5. 数据帧（JY-L601A UART 9600 8N1，EM4100 自动上报）

`STX(0x02) LEN 0x0A ID(5B, LSB 先) CS BCC ETX(0x03)`——不同批次固件帧头略有差异，解析器按「0x02 起、0x03 止、BCC 异或校验」容错处理，10 字节 ID 统一格式化为 10 位十六进制串存白名单与日志。
