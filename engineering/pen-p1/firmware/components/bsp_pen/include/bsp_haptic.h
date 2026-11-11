#pragma once
/* 振动马达驱动：MOTOR_EN（GPIO48）→ N 管低边开关，高 = 通电，板上 100k 下拉。
 *
 * 两种驱动方式（都未实测）：
 *   ERM 扁平转子马达（默认）：20 kHz PWM，占空比 = 强度。
 *   LRA 线性马达（如 LD0832AA，谐振 235 Hz）：输出谐振频率的方波，强度 100% 对应 50% 占空比。
 *     单管低边只能单向推，效率不如 H 桥，振感偏弱是预期内的。
 * 硬时限：从关到开起独立计时，连续通电到 BSP_HAPTIC_MAX_ON_MS 就由定时器强制关断，
 *   之后必须先调用一次 bsp_haptic_set(0, …) 才能再开。主循环卡死时这一层仍然有效。 */
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

/* 初始化后保持关断 */
esp_err_t bsp_haptic_init(void);
/* level：0 = 关，1–100 = 强度 %。只在主循环任务里调用 */
void bsp_haptic_set(uint8_t level, bool lra);
/* 硬时限是否动作过（上电以来，不清零） */
bool bsp_haptic_limit_fired(void);
