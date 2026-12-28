# CatFeeder-T 状态机 v2 单元走查表（firmware/cat_feeder_esp32s3/STATE_TABLE.md）

> 源：`src/feeder.cpp::tick()`（2026-11-22 与代码同步）。逐状态列出：进入条件 / 每循环
> 动作 / 迁移条件 / 守卫。异常分支与 [SAFETY] 前置条件单列。
> 编译证据：`fw_build.sh` → firmware.elf（ELF32/EXEC/Xtensa，text 640428 B）；
> `check.sh` ALL PASS；`pin_check.py` PASS（22/22 对 netlist v2）。

## 1. 主链（Happy Path）

| # | 状态 | 进入自 | 进入条件 | 循环内动作 | 迁移（条件 → 目标） |
|---|------|--------|----------|-----------|---------------------|
| 1 | IDLE | 复位/LOGGING | — | 清 _foreignSince | RFID 事件 → DETECTING |
| 2 | DETECTING | IDLE | 任意标签进读区（rfid.poll 事件） | 等 IR+停留窗 | 标签消失 >1.5s → IDLE；陌生/超配额 → 红闪 → IDLE；同 ID ≥800ms 且 IR1 高 且 CLEAN 格可得 → 选格置 RESERVED → AUTHORIZED；6 格全脏 → FAULT（NO_CLEAN_SLOT） |
| 3 | AUTHORIZED | DETECTING | 分配 CLEAN 格（§3.2 规则：|Δθ| 最小+偏好破平） | 等安全前置 | gateClosedSafe()（门闭+IR 无+舵机闲）→ alignSlot(slot, PHASE_LOAD)：OK → DISPENSING；失败 → STALL_RECOVERY |
| 4 | POSITION(0) | DISPENSING | 出粮完毕 | — | alignSlot(slot, PHASE_EAT)：OK → 开门+Serving+去皮 → EATING；失败 → STALL_RECOVERY |
| 5 | DISPENSING | AUTHORIZED | 目标格对齐装粮位 ±1.5° | runPockets(n 腔, WDT 回调) | OK → POSITION(1)；JAM → JAM_RECOVERY |
| 6 | EATING | POSITION(1) | 格对齐进食口，门开 | IR+RFID 在场刷新 _leaveSince | 离场 ≥120s 且关门 OK → RETIRE；窗 10min 到且关门 OK → RETIRE；陌生标签 ≥3s 且关门 OK → RETIRE；关门 OBSTRUCTED → 告警+重等 |
| 7 | RETIRE | EATING | 门已闭合 | 静止称重 3s 均值→gramsLeft；脏格分类（≤15% → DIRTY_EMPTY 否则 DIRTY_PARTIAL） | alignSlot(slot, PHASE_DIRTY) OK → LOGGING；失败 → STALL_RECOVERY |
| 8 | LOGGING | RETIRE | 脏格已停驻 | storeLog(NVS) | 队列有下一位且可得 CLEAN 格 → 直接 AUTHORIZED（该猫）；否则 → IDLE |

注：POSITION 在代码中为单一状态，`_posStage` 0/1 区分「去装粮位」（由 AUTHORIZED 进入
直接 DISPENSING 前不经过）与「去进食位」（DISPENSING 后进入）——与 architecture_v2.md §4
的「POSITION 复用为装粮位与进食位两段」一致。

## 2. 异常分支

| 状态 | 触发 | 处理 | 出口 |
|------|------|------|------|
| STALL_RECOVERY | 转盘 rotateDeg 堵转（驱动 300ms 无编码增量；内部已反转脱困 ≤3 次） | reindex()（慢速找 TIDX 沿归零） | OK → AUTHORIZED 重走（≤3 次）；超 → FAULT（转盘告警 3 哔） |
| JAM_RECOVERY | 转子 runPockets 霍尔索引超时（内部反转 ≤3 次失败） | 停机告警（转子 3 哔） | → FAULT |
| FAULT | 上述/全格脏 | 等待 BTN1 确认 | 人工排查后 → IDLE |
| SERVICE | （预留：MENU 长按已实现洗盘复位 serviceReset，全格→CLEAN，不入独立态） | — | — |
| EATING 内 | 陌生标签 ≥3s | _gate.close()：IR 在场压制→每 5s 重试（防夹优先）；成功才 RETIRE | 见上 |
| EATING 内 | 猫 B（授权）到达 | enqueue(B)（去重，容量 2）+哔+黄灯；**不旋转**（[SAFETY] 门开禁转） | A 结束后 LOGGING → B 的 AUTHORIZED |
| 任意态 | RESERVED 格 15min 未进 EATING | 标 DIRTY_EMPTY 回收（RESERVE_TIMEOUT） | 异常排队兜底 |

## 3. [SAFETY] 守卫清单

- `gateClosedSafe()` = `!gate.isOpen() && !irPresent() && !gate.busy()` ——
  AUTHORIZED/POSITION/RETIRE 一切旋转前置（feeder.cpp:169）。
- 门关受阻：两次行程时间窗超时 → 保持开位 + alarmGateBlocked（绝不硬憋）。
- 堵转双保险：转盘（编码器反馈）/转子（霍尔索引）均反转 ≤3 次后停机告警。
- WDT 20 s，长动作（runPockets/driveTo/reindex）周期回调 feedWatchdog()。

## 4. 编译与一致性证据

```
$ bash fw_build.sh
   core objects: 44 ; core.a 2410866 B
   libWiFi/DNSServer/WebServer/Wire/Preferences/ESPmDNS/Update.a ok
   sketch objects: 22
== ELF OK: /c/pioxt/build_v2/firmware.elf (12019004 bytes) ==
   text 640428  data 144928  bss 667313
$ readelf -h firmware.elf → ELF32 / EXEC / Tensilica Xtensa Processor
$ bash check.sh → SYNTAX CHECK: ALL PASS
$ python pin_check.py → PIN CHECK: PASS（22 宏全对 netlist v2）
```
