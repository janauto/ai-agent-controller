#ifndef AIKEY_HAPTIC_H
#define AIKEY_HAPTIC_H
/* 振动样式纯逻辑（AI 笔 P1）：不依赖 IDF，可在电脑端单元测试。
 *
 * 硬件：MOTOR_EN 高 = N 管导通 = 马达通电。这里只决定“此刻该输出多大强度（0–100）”，
 *   怎么变成 PWM（ERM 直流调占空比，或 LRA 谐振频率方波）由 bsp_haptic 负责。
 * 保护（两层，互不依赖）：
 *   1. 这里：连续通电到 AK_HAPTIC_MAX_ON_MS（默认 1900 ms）就强制停并进入冷却，冷却期内拒绝新的样式；
 *   2. bsp_haptic：硬件定时器独立计时，到 2000 ms 强制关，主循环卡死也有效。第 1 层先动作，第 2 层只是兜底。
 *   这两层限制的是“单次连续通电”。上位机反复触发时，马达可以在冷却（默认 500 ms）后再转，长期占空比不设上限。
 * 样式参数是按常见 0832 扁平马达估的，未在实物上调过。 */
#include <stdbool.h>
#include <stdint.h>

enum { AK_HAP_NONE = 0, AK_HAP_CLICK, AK_HAP_DOUBLE, AK_HAP_WARN, AK_HAP_LONG, AK_HAP_TICK, AK_HAP_COUNT };

typedef struct { uint16_t ms; uint8_t level; } ak_haptic_seg;   /* level：0 = 停，1–100 = 强度 % */

typedef struct {
    uint16_t max_on_ms;      /* 连续通电上限 */
    uint16_t cooldown_ms;    /* 触发上限后的冷却时间 */
    uint16_t kick_ms;        /* ERM 起转助推：每次从停到转的头几毫秒按 100% 输出；LRA 填 0 */
} ak_haptic_cfg;

typedef struct {
    ak_haptic_cfg cfg;
    const ak_haptic_seg *seg;
    uint8_t count, index, strength, pattern;
    bool active, on, tripped;
    uint32_t seg_started_ms, on_since_ms, tripped_ms;
} ak_haptic;

void ak_haptic_default_cfg(ak_haptic_cfg *cfg);
/* cfg 为 NULL 时用默认值 */
void ak_haptic_init(ak_haptic *h, const ak_haptic_cfg *cfg);
const ak_haptic_seg *ak_haptic_pattern(uint8_t pattern, uint8_t *count);
/* 样式总时长（毫秒）；未知样式返回 0 */
uint32_t ak_haptic_pattern_ms(uint8_t pattern);
static inline bool ak_haptic_args_ok(uint8_t pattern, uint8_t strength)
{
    return pattern > AK_HAP_NONE && pattern < AK_HAP_COUNT && strength >= 1 && strength <= 100;
}
/* 开始一个样式（打断正在播的）。参数非法或在冷却期内返回 false */
bool ak_haptic_start(ak_haptic *h, uint8_t pattern, uint8_t strength, uint32_t now_ms);
void ak_haptic_stop(ak_haptic *h);
/* 返回此刻应输出的强度 0–100。要按不低于 5 ms 一次的节奏调用 */
uint8_t ak_haptic_poll(ak_haptic *h, uint32_t now_ms);
static inline bool ak_haptic_active(const ak_haptic *h) { return h->active; }
#endif
