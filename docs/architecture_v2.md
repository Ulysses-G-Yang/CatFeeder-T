# CatFeeder-T 转盘分食版 架构冻结文档（Phase T0）

版本：v2.0（冻结基线；后续变更须 bump 版本并同步 PCB / 固件 / 接线表 / mech_elec_interface.md）
前身：CatFeeder-2S（双碗位静态分食器，v1 已归档于 `_archive_v1/`，含 F-01~F-14 全部遗留问题记录）。
默认假设：**2 猫家庭、干粮、单次 5–20 g、室内单相 12V 供电**。
形态对标：趴爪爪（PawzZ）转盘分餐体验——单料仓 + 旋转多格餐盘 + 罩壳单进食口。
识别保持 **125 kHz RFID 项圈方案**（docs/rfid.md 全文继续有效；无摄像头/无视觉算法/无 NFC 硬件）。

---

## 1. 系统架构（v2）

### 1.1 文字架构

```
12V/2A DC 适配器
 └─ 主控板 cat-feeder-pcb-v2（ESP32-S3-WROOM-1-N8R2）
     ├─ 电源链：12V ─LM2596→ 5V ─AMS1117→ 3.3V（沿用 v1 框架）
     ├─ 定量机构：28BYJ-48 + ULN2003（Ø96 转子 6×2.5 g，中央料仓喉部，沿用 v1）
     │   └─ 转子霍尔索引 HALL1（堵转/零位）
     ├─ 转盘驱动：N20 减速电机 1:50 + 磁编码码盘(AB) + L9110S H 桥
     │   ├─ 20T 小齿轮 → 转盘 180T 内齿圈（m0.8，减速比 9:1）
     │   └─ 转盘槽位霍尔索引 TIDX（6 磁铁，每格一个）
     ├─ 进食口：SG90 门（一推即脱连杆，防夹双保险）+ IR 在场确认 IR1
     ├─ 识别：JY-L601A ×1（罩壳进食口檐下，单天线；P-MOS 供电门控保留）
     ├─ 称重：HX711 ×1 + 5 kg 悬臂梁（承托转盘主轴 → 整盘缺粮/余粮监测）
     └─ UI：SSD1306 OLED、2 按键、蜂鸣器、WS2812×2、USB-C、Wi-Fi AP 配网
机械链（单线）：中央料仓(Ø100×~170) → 定量转子(6 腔) → 45° 固定斜槽(chute_v2)
   → 旋转餐盘 6 格（LOAD 站位 210° 落粮）→ 转至进食口（EAT 站位 0°）开门进食
   → 关门后脏格转离（RETIRE 180° 停驻区）→ 人工提罩取内衬盘清洗
```

### 1.2 Mermaid 系统架构图

```mermaid
flowchart TB
    subgraph PWR["电源（沿用 v1 框架）"]
        ADP["12V/2A 适配器"] --> BUCK["LM2596 5V/3A"] --> LDO["AMS1117-3.3"]
    end
    subgraph MCU["主控板 cat-feeder-pcb-v2"]
        ESP["ESP32-S3-WROOM-1-N8R2"]
    end
    subgraph FEED["定量出粮（固定，中央）"]
        HOP["料仓 hopper_v2 ~1.1L"]
        ROT["28BYJ-48+ULN2003<br/>Ø96 转子 6×2.5g"]
        CHU["chute_v2 45° 斜槽"]
        RH["转子霍尔 HALL1"]
    end
    subgraph TT["转盘子系统（旋转）"]
        N20["N20 1:50 + 磁码盘 AB<br/>L9110S H 桥"]
        GEAR["20T/180T 齿副 9:1"]
        TRAY["转盘 6 格 + 内衬盘"]
        TIDX["槽位霍尔 TIDX ×6 磁铁"]
    end
    subgraph PORT["罩壳进食口（唯一开口）"]
        GATE["SG90 门<br/>一推即脱连杆"]
        IRP["IR 在场 IR1"]
        RFI["JY-L601A 单天线<br/>(P-MOS 门控保留)"]
    end
    subgraph SCA["整盘称重"]
        LC["HX711 + 5kg 悬臂梁<br/>承托转盘主轴"]
    end
    subgraph UI["UI / 配网（沿用 v1）"]
        OLED["SSD1306 I2C"]
        BTN["按键×2"]
        BUZ["蜂鸣器"]
        WS["WS2812×2"]
        WIFI["Wi-Fi AP 配网 + Web 配置"]
    end
    BUCK --> ESP
    HOP --> ROT --> CHU --> TRAY
    ESP -->|4×GPIO| ROT
    ESP -->|GPIO| RH
    ESP -->|2×GPIO PWM| N20 --> GEAR --> TRAY
    ESP -->|2×GPIO 中断| N20
    ESP -->|GPIO| TIDX
    ESP -->|LEDC PWM| GATE
    ESP -->|GPIO| IRP
    ESP -->|UART RX + GATE1| RFI
    ESP -->|GPIO 位带| LC
    ESP --- OLED & BTN & BUZ & WS & WIFI
```

---

## 2. 三个 [DECISION]（本版仅有的架构自由度）

### 2.a [DECISION] 格数与盘径：**6 格（Ø250 转盘 + 浅格 + 可拆 PETG 内衬盘）**

对比（裁决维度：2 猫家庭洗护 / 分量 / 落粮半径）：

| 维度 | 4 格（嵌 Ø120 不锈钢碗，复用 v1 碗） | **6 格（浅格+可拆内衬盘）✔** |
|---|---|---|
| 盘径/罩径 | 碗 Ø128 翻边 → 格心 r≥95、盘 Ø≈340、罩 Ø≈370 | 格心 r85、杯 Ø64 → 盘 Ø250、罩 Ø300（占地 −35%） |
| 旋转质量 | 4×不锈钢碗 ≈0.8–1.0 kg + 粮 → ≥1.1 kg | 内衬盘 PETG ≈0.18 kg + 转盘 0.28 kg + 粮 0.12 kg ≈ **0.6 kg** |
| 洗护 | 4 只碗逐只洗（v1 经验：碗与卡口环藏污） | **整只内衬盘提起一次带走**，6 浅杯易冲；无卡口死角 |
| 格子预算（2 猫） | 4 格 = 2 猫×2 餐占满，脏格无处轮转，**排队场景直接死锁** | 6 格 = 2 猫各 1 在用 + 2 脏格停驻 + 2 备用，**排队/超时回收有裕量** |
| 分量 | 碗深 40 mm 可堆粮 | 浅杯 Ø64×25 ≈ 80 mL，单餐 5–20 g 干粮平铺 ≤15 mm，足够 |
| 落粮半径 | 大目标（Ø120）容错高 | 杯 Ø64 + 内衬裙边挡溅；斜槽出口对格心，落点半径 ≤32 mm 可接受 |
| v1 资产 | 复用碗与 bowl_adapter | bowl_adapter 淘汰（内衬盘替代） |

**定案理由**：2 猫家庭的格子预算是硬约束（防抢食时序要求脏格轮转与排队并行不死锁），4 格不满足；
6 格同时把旋转质量压到 0.6 kg、罩径压到 Ø300，驱动与噪音指标同步受益。v1 的 Ø120 不锈钢碗
退出食路（料仓铲/备用件角色），食路全部食品级 PETG 可拆洗。

**冻结参数**（v2.0.1 数值自洽修正：T1 建模推导联立「漏斗壁角 ≥44°、斜槽落角 ≥46°、
杯不悬空过底、罩壁-盘缘净空 ≥8 mm」后的解，决策本身不变）：
6 格 @60° 分度；格心半径 **R70**；杯 Ø64×25（盲腔，不穿透盘底）；转盘外径 **Ø220**；
罩壳 **椭球 a175/b165**（内 r≈172）+Ø350 裙边，总高 245；LOAD 站位（斜槽落点）az300°；
EAT 站位（进食口）az90°（前）；脏格停驻区 az240°±30°（后左）。

### 2.b [DECISION] 转盘驱动：**N20 减速电机(1:50)+磁编码码盘，闭环定位**

负载与扭矩估算（转盘侧，最坏工况）：

| 项 | 估算 |
|---|---|
| 旋转质量 | 转盘 PETG Ø250×4 ≈0.28 + 内衬 0.18 + 粮 6×20 g=0.12 + 磁铁/紧固 0.02 ≈ **0.60 kg**（W≈5.9 N） |
| 轴承摩擦矩（2×608ZZ，µ≈0.0015，dm=22mm） | M≈µ·W·dm/2 ≈ 0.0001 N·m（可忽略） |
| 内衬下残粮刮擦（最坏 0.5 N @ r120） | 0.06 N·m |
| 角加速（0→90°/s 用 0.4 s，I≈½·0.6·0.115²≈0.004 kg·m²） | ≈0.008 N·m |
| **峰值合成** | **≈0.07 N·m @ 转盘** |

| 方案 | 扭矩 | 定位 | 噪音/速度 | 判定 |
|---|---|---|---|---|
| 28BYJ-48 直驱 | 低速可用 ≈0.03–0.05 N·m，峰值裕度不足（刮擦工况会失步） | 0.176°/步但齿轮背隙 2–3°，开环+霍尔单向逼近才勉强 ≤±1.5° | 齿轮啸叫 1–2 s/次，~15 rpm 慢 | 否 |
| **N20 1:50 + 码盘 + L9110S ✔** | 额定 ≈0.25 N·m，经 20T/180T 齿副 9:1 折盘侧 2.25 N·m（电流限幅），裕度 >3×（含齿效 0.9） | 码盘 44 count/电机转 ×50 ×9 = **0.018°/count @盘**；槽位霍尔终定位，单向逼近消除背隙 → **≤±1.5° 步数域成立** | 有刷电机短促噪声，巡航 90°/s，120° 行程 ≈1.4 s，符合 N1 ≤55 dBA@1m | **是** |

**定案理由**：定位精度与堵转检测是转盘的生死指标——28BYJ-48 开环背隙 + 扭矩裕度不足在最坏
刮擦工况直接失步；N20 闭环把「位置、堵转、速度」全部收敛到码盘反馈，固件 turntable.cpp 用
加减速曲线 + 编码器闭环 + TIDX 槽位校准实现，堵转=「驱动中码盘无增量」天然可检，反转脱困
复用 v1 转子策略。成本增量 ≈¥15（电机+H 桥），换掉一整类失效模式。

**冻结参数**：N20 6V 1:50 带 AB 磁编码（11 对极，44 count/电机转）；齿副 m0.8、20T/180T、
减速比 9:1；巡航 90°/s、加减速 0.4 s 梯形曲线；终定位恒逆时针单向逼近；TIDX 霍尔 ×6 磁铁
（转盘下缘 r110）。

### 2.c [DECISION] 计量与称重策略：**体积计量为主 + 整盘称重仅做缺粮/余粮监测**（确认默认方案）

v1 的 HX711 双路静态碗称重（差重闭环 ±20%）在转盘架构下不再成立：进食位是旋转格，格与格
不共享固定秤台；旋转中不可称重。

| 方案 | 判定 |
|---|---|
| 每格独立秤（6×HX711+滑环） | 否：滑环引入磨损/噪声，成本×6，无收益 |
| 双剪切梁+转盘浮置 | 否：与轴承/齿圈冲突，精度浪费在监测用途上 |
| **体积计量（Ø96 转子 6×2.5 g 腔）+ 整盘单点称重监测 ✔** | 是 |

**定案**：
- **计量主路径**：沿用 v1 定量转子（6 腔 ×2.5 g，5–20 g = 2–8 腔），克数分辨率 = 腔数 +
  体积标定（docs/calibration.md v2 口径）；转子霍尔堵转保护沿用。
- **称重副路径**：单 HX711 + 5 kg 悬臂梁**承托转盘主轴固定端**（转盘重量经轴承→主轴→载荷），
  仅在**静止且门关**时采样（取稳态 5 s 均值），用途限定：
  ① 出粮后复核（±40% 容差，超差记日志不阻断）；② 判「格未清空/余粮」支持 RETIRE 分级；
  ③ 料仓缺粮趋势（整盘质量斜率）；④ 喂食量统计。
- 旋转偏载误差：单点悬臂梁对偏心质量有读数摆动，静止采样 + 5 s 均值后 ≤±3 g（监测用途足够）。
- HX711 由 v1 的 2 片减为 **1 片**。

---

## 3. 防抢食时序设计（罩壳单进食口 + 时序隔离）

### 3.1 物理层

- 罩壳仅一个进食口（90×90 拱形，EAT 站位 0°），口外即格；**非进食位全部被罩壳遮挡**，
  猫只能吃到当前对口的格子。
- 进食口门（SG90 + feeder_gate 一推即脱连杆，30 g 脱离力）：DETECTING/AUTHORIZED/POSITION/
  DISPENSING 全程闭合，仅 EATING 开启。[SAFETY] 防夹双保险：机械（一推即脱）+ 固件（到达
  时间窗判受阻→回退重试一次→保持开位告警），吸取 F-02 教训——**机构件与打印件同步交付**。
- [SAFETY] **门开启期间（EATING）转盘绝对禁止旋转**（猫头在格内，旋转=剪切夹点）；
  固件层 POSITION 前置条件 = gate_closed() && !ir_present()。

### 3.2 格子归属分配表（固件数据结构）

```
slot[6]: { state ∈ {CLEAN, RESERVED, SERVING, DIRTY_PARTIAL, DIRTY_EMPTY},
           owner_cat_id, grams_dispensed, grams_left, t_reserved, t_served }
分配规则（AUTHORIZED 时执行）：
 1. 候选 = state==CLEAN 的格；空集 → FAULT_NO_CLEAN_SLOT（蜂鸣+OLED「洗盘」，见 §4）
 2. 在候选中选 |Δθ| 最小者；平手取终逼近方向（逆时针）行程更短者
 3. 置 RESERVED + owner；旋转将该格带至 LOAD 站位（210°）装粮 → 再带至 EAT（0°）→ SERVING
回收规则（RETIRE 时执行）：
 - 吃空（grams_left ≤ 15%·dispensed）→ DIRTY_EMPTY；否则 DIRTY_PARTIAL（余粮记日志）
 - 脏格转离：关门后把该格转至 180°±30° 停驻区（若占用则取最近非端口扇区）
 - 清洗复位：用户提罩清洗内衬后，长按 MENU ≥3 s → 全部 DIRTY_* → CLEAN（人工确认制，
   不装罩壳开合开关，少一个故障点）
```

### 3.3 排队 / 超时规则（覆盖两猫先后到达）

- **队列**：FIFO，每猫最多 1 个在队条目（重复授权去抖），容量 2（2 猫家庭）。
- **串行化是安全要求**：A 猫 EATING 期间转盘禁止旋转（§3.1），因此 B 猫的
  POSITION/DISPENSING 必须等 A 的 RETIRE 完成。B 入队时：短哔 1 声 + WS2812 呼吸黄，
  OLED 显示「排队：B」。B 最长等待 = A 进食窗（10 min）。
- **超时回收**：EATING 中 IR 离场 ≥120 s → 结束会话转 RETIRE；进食窗 10 min 到 → RETIRE；
  RESERVED 后 15 min 未进入 EATING（异常排队堆积）→ 该格直接 RETIRE 回收。
- **陌生标签**：EATING 中口部出现陌生标签 ≥1.5 s → 记日志 + 红闪；合门请求被 IR 在场
  （A 仍埋头）压制时每 5 s 重试，防夹优先于防抢（A 抬头后门即闭合）。
- 两猫先后到达时序图：

```mermaid
sequenceDiagram
    participant A as 猫A(授权)
    participant B as 猫B(授权)
    participant F as 固件状态机
    participant TT as 转盘/门
    A->>F: 进口 RFID≥800ms+IR
    F->>TT: POSITION 选格→LOAD 装粮→EAT
    F->>TT: 开门 (A: EATING)
    B->>F: 进口 RFID≥800ms (A 未离场)
    F-->>B: 入队 哔1声+黄呼吸 (不旋转·防夹)
    A->>F: 离场≥120s / 窗到
    F->>TT: 关门→RETIRE A格转离
    F->>TT: POSITION B格→装粮→EAT
    F->>TT: 开门 (B: EATING)
    B->>F: 吃完离场
    F->>F: RETIRE→LOGGING→IDLE
```

### 3.4 识别位收敛（双天线 → 单天线单进食口）

- 天线：JY-L601A ×1，装罩壳进食口檐下内衬，面朝猫胸（rfid.md [SAFETY] 全文有效：
  距金属 ≥20 mm（含 TIDX 磁铁/轴承钢件）、距 PCB/电源 ≥30 mm、表面 PETG ≥3 mm）。
- **串读问题物理消失**：单进食口 = 单读区，无需 400 ms 交替上电轮询；
- 供电门控（P-MOS GATE1）**硬件保留、逻辑简化**：RUN 态常开，SERVICE/夜间静音态断电
  （省 ~80 mA + 降低夜间 EMC），不再承担碗位隔离职能。
- IR 在场确认保留（防路过误读，rfid.md §3 规则 2 继续有效；规则 3 空间隔离由罩壳替代）。

---

## 4. 喂食状态机 v2

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> DETECTING : RFID 任意标签进入口部读区
    DETECTING --> IDLE : 标签消失 / 陌生标签(红闪2s+日志)
    DETECTING --> AUTHORIZED : 停留≥800ms 且 IR 在场 且 配额未超
    AUTHORIZED --> POSITION : 分配 CLEAN 格(§3.2) 门保持闭合
    POSITION --> DISPENSING : 目标格对齐 LOAD±1.5° (码盘闭环+TIDX校准)
    DISPENSING --> POSITION : 转盘旋转将该格送至 EAT 口
    POSITION --> EATING : 格对齐 EAT±1.5° 且门开启到位
    EATING --> RETIRE : 离场≥120s / 进食窗10min / 陌生标签压制合门生效
    RETIRE --> LOGGING : 关门→整盘称重采样→脏格转离停驻区→格状态落表
    LOGGING --> IDLE : NVS 记录(标签/克数/起止/余粮) 配额扣减 Wi-Fi同步
    POSITION --> STALL_RECOVERY : 驱动中码盘无增量>300ms
    STALL_RECOVERY --> POSITION : 反转0.5格重试(≤3次)
    STALL_RECOVERY --> FAULT : 3次失败→断电+蜂鸣+日志
    DISPENSING --> JAM_RECOVERY : 转子霍尔索引超时(沿用v1)
    JAM_RECOVERY --> DISPENSING : 反转脱困成功(≤3次)
    JAM_RECOVERY --> FAULT : 脱困失败→停机告警
    EATING --> EATING : 陌生标签≥1.5s→合门请求(IR在场则每5s重试,防夹优先)
    IDLE --> SERVICE : 长按MENU≥3s(洗盘复位/检修)
    SERVICE --> IDLE : 再长按MENU(全格CLEAN复位+门测试)
    IDLE --> FAULT : CLEAN格耗尽(6格全脏)
    FAULT --> IDLE : MENU键确认+故障源已排除
```

异常分支与 v1 差异说明：
- **STALL_RECOVERY（新增）**：转盘堵转=「H 桥驱动中编码器无增量」，反转 0.5 格再逼近，
  ≤3 次；比 v1 霍尔超时推断更直接（码盘即反馈）。
- **POSITION 复用为装粮位与进食位两段**（LOAD→EAT），中间 DISPENSING 插入，状态名不变。
- **猫中途离开**：EATING 中离场 ≥120 s 即 RETIRE（余粮留格记 PARTIAL）；若 3 min 内同猫
  回到口部且其格仍在 EAT 位 → 恢复 EATING（会话续期一次）。
- **格未清空**：RETIRE 时称重判 PARTIAL/EMPTY，DIRTY_PARTIAL 格在下次分配中与 DIRTY_EMPTY
  同等排除；不自动倾倒（无倾倒机构），提示人工清洗。
- **FAULT_NO_CLEAN_SLOT**：全格脏 → 蜂鸣三连 + OLED「洗盘」；长按 MENU 进 SERVICE 完成清洗
  复位后回 IDLE。
- JAM_RECOVERY（转子卡粮）、LOGGING（NVS 环形日志 ≥1000 条）沿用 v1 语义。

---

## 5. 引脚分配冻结表 v2（PCB / 固件 / 接线表共用唯一事实源）

模块：ESP32-S3-WROOM-1-**N8R2**（禁用 N8R8：GPIO35–37 不可用）。

| 功能 | GPIO | 方向 | 备注 |
|------|------|------|------|
| I2C SDA（OLED） | 1 | OD | 4.7k 上拉 |
| I2C SCL（OLED） | 2 | OD | 4.7k 上拉 |
| 转子电机 IN1..IN4（ULN2003） | 4,5,6,7 | OUT | 28BYJ-48 定量转子 |
| 转子霍尔 HALL1 | 8 | IN | 低有效，内部上拉 |
| 进食门舵机 SERVO1 | 9 | OUT | LEDC 50 Hz |
| 进食口 IR 在场 IR1 | 10 | IN | 高=在场（当前固件规则；装机须实测模块遮挡电平，未在机器上确认） |
| HX711 SCK / DOUT | 11 / 12 | OUT/IN | 整盘称重（单路） |
| RFID1 TXD→RX | 13 | IN | 1k/2k 分压 |
| RFID1 供电门控 GATE1 | 14 | OUT | P-MOS 低开（RUN 常开） |
| 转盘电机 L9110S INA/INB | 15 / 16 | OUT | PWM 调速+换向 |
| 转盘码盘 ENC_A / ENC_B | 17 / 18 | IN | 中断，AB 正交解码 |
| 转盘槽位索引 TIDX | 21 | IN | 低有效，6 磁铁 |
| USB D− / D+ | 19 / 20 | — | 原生 USB |
| 蜂鸣器 | 45 | OUT | 低预置安全（strapping） |
| 备用 TP1 | 46 | — | 测试点 |
| WS2812 ×2 | 48 | OUT | 330Ω 串联 |
| 按键 1（BOOT 复用） | 0 | IN | 低有效 |
| 按键 2 | 35 | IN | 低有效，10k 上拉 |

（v1 的 ST2 15–18、HALL2 21、HX711-2 38/39、RFID2 40/41、SERVO2 42、IR2 47 全部回收改派
转盘子系统或删除；38/39/40/41/42/47 空置不布。）

红外在场极性：当前固件 `irPresent()` 以 GPIO10 **高电平**为在场，本表与此一致。FC-51 常见模块在检测到物体时输出低电平，但手头模块尚未实测。装机时先测量有遮挡时的输出电平；只有实测与“高=在场”不符时才改固件。不把这一极性写成已经在机器上确认。

---

## 6. 与 v1 的资产复用清单

| 处置 | 资产 | 说明 |
|---|---|---|
| **原样复用** | `part_rotor.py`/`part_rotor_plate.py`（转子+夹板组） | 进口 30°/出口 210° 角度与新布局一致，参数不改 |
| | docs/rfid.md（JY-L601A 选型、帧格式、防误读、项圈 [SAFETY]） | 单天线化仅改部署位（§3.4） |
| | 电源框架（LM2596→AMS1117、SS34、Polyfuse、USB-C） | netlist 电源段原样迁移 |
| | ULN2003+28BYJ-48 转子驱动、OLED/按键/蜂鸣/WS2812/UI 固件骨架 | rfid.cpp/hx711.cpp/store.cpp/wifi_cfg.cpp/ui.cpp/check.sh/pin_check.py |
| | 渲染管线（numpy z-buffer）/装配构建方法论 | `C:\Users\Public\render_assembly.py`→v2 |
| **参数改造** | `part_hopper.py`→`part_hopper_v2.py` | 方仓→Ø100 中央圆仓，高 ~170，容量 ~1.1 L |
| | `part_pcb_mount.py`→`part_pcb_mount_v2.py` | 台阶柱 88×68 半跨（±44/±34）对齐对称孔阵（修 F-14） |
| | `pcb/netlist.py`→v2 | 碗位 2 全删、转盘 5 GPIO 新增、MH 冻结 (6,6)/(94,6)/(6,74)/(94,74) 且豁免松弛（修 F-01/F-14 根因） |
| | `gen_schematic.py`/`gen_board.py`→v2 | ERC/DRC 退出码 0 为门槛；ratsnest 清空，不留 B 层兜底走廊 |
| | `firmware .../config.h`/`feeder.cpp`→v2 | §5 引脚表 + §4 状态机 |
| | `docs/mech_elec_interface.md` | 更新为 v2 接口表（T2 验收项） |
| **淘汰** | bowl_adapter、guard_station、divider、双不锈钢碗 | 内衬盘 + 罩壳替代（§2.a） |
| | servo_cover.cpp（双盖板逻辑） | gate.cpp（单门时序）替代 |
| | HX711 通道 2 / RFID 通道 2 / 电机 2 / 舵机 2 全部电路与固件位 | 单通道化 |
| | docs/calibration.md 双碗称重标定路径 | v2 口径：转子体积标定 + 整盘监测标定 |

---

## 7. [SAFETY] 增补（转盘架构新增项，v1 条目继续有效）

> **[SAFETY] 转盘夹伤点**：门开启（EATING）期间转盘禁止旋转（固件硬前置条件）；转盘与罩壳
> 底缘垂向间隙 ≥12 mm 且罩壳底缘做 45° 内卷导角——猫爪从侧面探入时只触静止罩缘；转盘
> 外缘与罩壁径向间隙 ≥8 mm 无挤压楔形区（间隙要么 <5 mm 探不进、要么 >8 mm 不夹爪）。

> **[SAFETY] 门防夹**：一推即脱连杆 30 g 脱离力（30 g 砝码实测验收）+ 受阻回退重试；门行程
> 时间窗 1.5 s，超窗即判受阻。

> **[SAFETY] 罩壳困猫应急**：罩壳上下半为免工具旋卡（≤30 s 徒手拆装），无任何电锁；断电
> 状态门保持可手动推开（一推即脱同样覆盖断电场景）；提手即为应急开罩把手。

> **[SAFETY] 整盘称重传感器**：载荷仅承受转盘自重+粮（≤1.5 kg design，5 kg 量程），猫踩上
> 罩壳的载荷经罩壳→基座旁路，不经载荷片；基座承重 ≥15 kg。

---

## 8. 文件对应关系（v2）

| 子系统 | 文件 |
|--------|------|
| 架构冻结 | docs/architecture_v2.md（本文档） |
| RFID | docs/rfid.md（复用）, firmware .../src/rfid.cpp（单路化） |
| 机械 | 3d/freecad/part_*.py（v2 全套）, 3d/step, 3d/stl, 3d/assembly.md（v2）, 3d/render_v2/ |
| 电气 | pcb/{netlist,gen_schematic,gen_board}.py（v2）, pcb/kicad/, pcb/gerber_v2/, docs/wiring.md（v2） |
| 固件 | firmware/cat_feeder_esp32s3/（平台上重构） |
| 验证 | tests/test_plan.md（v2）, docs/assembly_check_v2.md |
| 接口事实 | docs/mech_elec_interface.md（v2 接口表） |
