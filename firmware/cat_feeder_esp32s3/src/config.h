// CatFeeder-T（v2 转盘版）全局配置与引脚定义
// 引脚 = pcb/netlist.py 冻结表（与 docs/architecture_v2.md §5 一致），勿单独修改。
#pragma once
#include <Arduino.h>

// ---------------- 格子 / 站位 ----------------
#define NUM_SLOTS 6                   // 转盘 6 格 @60°
#define ANGLE_SLOT_DEG 60.0f
// 站位方位（转盘格相位域；slot0 对 EAT=0°，LOAD 相位差 +210°，脏格停驻 +150°）
#define SLOT_PHASE_LOAD 210           // 目标格须先转至的装粮相位
#define SLOT_PHASE_EAT 0
#define SLOT_PHASE_DIRTY 150

// ---------------- RFID（JY-L601A 单天线, UART 9600, P-MOS 低电平使能） ----------------
#define RFID_BAUD 9600
#define RFID1_RX_PIN 13
#define RFID1_GATE_PIN 14             // 低 = 天线上电（RUN 常开；SERVICE/夜间断电）
#define RFID_DWELL_MS 800             // 停留判定：同 ID 连续 ≥800ms（rfid.md §3）
#define RFID_FRAME_GAP_MS 120

// ---------------- 红外在场（进食口，高 = 在场） ----------------
#define IR1_PIN 10

// ---------------- HX711（整盘称重监测，10SPS） ----------------
#define HX1_SCK_PIN 11
#define HX1_DOUT_PIN 12

// ---------------- 定量转子 28BYJ-48（ULN2003） ----------------
#define ST1_PINS {4, 5, 6, 7}
// Half-step drive: 28BYJ-48 is 1:64, so one output revolution is 4096 half-steps.
// 4096 is not divisible by 6; do not use integer STEPS_PER_REV / POCKET_COUNT.
// Pocket i uses round((i+1)*STEPS_PER_REV/POCKET_COUNT) - round(i*STEPS_PER_REV/POCKET_COUNT).
#define STEPS_PER_REV 4096
#define POCKET_COUNT 6
// STEPPER_MIN_DELAY_US = start/slow delay; STEPPER_MAX_DELAY_US = cruise/fast delay.
// Starting values only. TODO: CALIBRATE on a physical 28BYJ-48; not bench-verified.
#define STEPPER_MIN_DELAY_US 1800
#define STEPPER_MAX_DELAY_US 1000
#define HALL1_PIN 8                   // 转子索引（低 = 磁铁到位）
// One rotor revolution at the delays above is about 4.26 s of commanded step time.
// HALL1 sees one magnet per revolution, so the longest gap between hall edges is
// about one revolution. 6000 ms stays longer than that estimate. Recheck after
// physical speed calibration.
#define JAM_TIMEOUT_MS 6000
#define JAM_REVERSE_STEPS 227         // about 1/3 of a nominal 682-step pocket
#define JAM_MAX_RETRIES 3

// ---------------- 转盘 N20 闭环（L9110S + AB 磁编码 + TIDX 槽位霍尔） ----------------
#define TT_INA_PIN 15                 // L9110S IA（PWM）
#define TT_INB_PIN 16                 // L9110S IB（PWM）
#define TT_ENC_A_PIN 17               // 编码器 A（中断）
#define TT_ENC_B_PIN 18               // 编码器 B（中断）
#define TT_TIDX_PIN 21                // 槽位索引霍尔（低 = 磁铁对位，6 磁铁）
#define TT_CPR_MOTOR 44               // 11 对极 ×4（计数/电机转） // TODO: CALIBRATE: 实测编码器计数
#define TT_GEAR_MOTOR 50              // 电机减速比 1:50
#define TT_GEAR_TURN 6                // 齿副 96T/16T = 6:1（盘:电机）
#define TT_CPR_TURN (TT_CPR_MOTOR * TT_GEAR_MOTOR * TT_GEAR_TURN)   // 13200 counts/盘转
#define TT_DEG_PER_COUNT (360.0f / TT_CPR_TURN)
#define TT_TOL_COUNTS ((int)(1.5f / TT_DEG_PER_COUNT))             // ±1.5° 步数域
#define TT_CRUISE_DUTY 190            // 0..255 巡航占空比 // TODO: CALIBRATE
#define TT_RAMP_MS 400                // 加减速时程
#define TT_STALL_MS 300               // 驱动中无编码增量 → 堵转
#define TT_STALL_REVERSE_DEG 30.0f    // 堵转反转脱困角度
#define TT_STALL_MAX_RETRIES 3
#define TT_APPROACH_DIR +1            // 终逼近恒为逆时针（消背隙）
#define TT_INDEX_TIMEOUT_MS 8000

// ---------------- 进食门 SG90（LEDC 50Hz） ----------------
#define SERVO1_PIN 9
#define SERVO_FREQ_HZ 50
// TODO: CALIBRATE: 实测舵机脉宽（µs）：关门=门弧全盖口；开门=门摆 42° 全开
#define SERVO_OPEN_US 2000
#define SERVO_CLOSE_US 1000
#define GATE_MOVE_MS 1500             // 行程时间窗（超窗 = 受阻）

// ---------------- UI ----------------
#define I2C_SDA_PIN 1
#define I2C_SCL_PIN 2
#define OLED_ADDR 0x3C
#define BTN1_PIN 0                    // BOOT，低有效
#define BTN2_PIN 35                   // 低有效（外部 10k 上拉）
#define BUZZER_PIN 45                 // 高 = 响（NPN 驱动）
#define WS_PIN 48                     // WS2812 ×2（格状态, 队列）
#define NIGHT_QUIET_START_H 22
#define NIGHT_QUIET_END_H 6

// ---------------- 喂食策略 ----------------
#define DOSE_MIN_G 5.0f
#define DOSE_MAX_G 20.0f
#define GRAMS_PER_POCKET 2.5f         // TODO: CALIBRATE: docs/calibration.md 实测后回填
#define EAT_WINDOW_MS (10UL * 60UL * 1000UL)   // 进食窗 10min
#define LEAVE_DELAY_MS (120UL * 1000UL)        // 离场 120s 结束
#define RESERVE_TIMEOUT_MS (15UL * 60UL * 1000UL)  // RESERVED 15min 未进食 → 回收
#define FOREIGN_TAG_MS (3UL * 1000UL)          // 陌生标签持续 3s → 告警
#define RESUME_GRACE_MS (3UL * 60UL * 1000UL)  // 离场后同猫 3min 内回来续吃
#define WEIGHT_TOL_MONITOR 0.40f      // 整盘称重监测容差 ±40%（不阻断）
#define LOG_CAPACITY 1000

// ---------------- 状态机 v2（docs/architecture_v2.md §4） ----------------
enum class FeederState : uint8_t {
    IDLE, DETECTING, AUTHORIZED, POSITION, DISPENSING, EATING,
    RETIRE, LOGGING, STALL_RECOVERY, JAM_RECOVERY, SERVICE, FAULT
};
const char* stateName(FeederState s);

// ---------------- 格子状态（§3.2 归属分配表） ----------------
enum class SlotState : uint8_t {
    CLEAN, RESERVED, SERVING, DIRTY_PARTIAL, DIRTY_EMPTY
};
