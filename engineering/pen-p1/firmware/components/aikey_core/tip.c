#include "tip.h"
#include "board_config.h"
#include <string.h>

#define BLOCK 32u   /* 判断“读数稳定”的窗口：32 个样本，200 Hz 下 160 ms */

void ak_tip_default_cfg(ak_tip_cfg *c)
{
    c->mode = AK_TIP_OFF;
    c->haptic = false;
    c->down = AK_TIP_DOWN;
    c->up = AK_TIP_UP;
    c->full_scale_mv = AK_TIP_FULL_SCALE_MV;
}

void ak_tip_cfg_encode(const ak_tip_cfg *c, uint8_t o[AK_TIP_CFG_WIRE])
{
    o[0] = c->mode;
    o[1] = c->haptic ? 1 : 0;
    o[2] = (uint8_t)c->down; o[3] = (uint8_t)(c->down >> 8);
    o[4] = (uint8_t)c->up; o[5] = (uint8_t)(c->up >> 8);
    o[6] = (uint8_t)c->full_scale_mv; o[7] = (uint8_t)(c->full_scale_mv >> 8);
}

bool ak_tip_cfg_decode(const uint8_t in[AK_TIP_CFG_WIRE], ak_tip_cfg *c)
{
    ak_tip_cfg t;
    if (in[1] > 1) return false;
    t.mode = in[0];
    t.haptic = in[1] == 1;
    t.down = (uint16_t)(in[2] | in[3] << 8);
    t.up = (uint16_t)(in[4] | in[5] << 8);
    t.full_scale_mv = (uint16_t)(in[6] | in[7] << 8);
    if (!ak_tip_cfg_valid(&t)) return false;
    *c = t;
    return true;
}

static void restart_zero(ak_tip *t)
{
    t->zero_sum = 0;
    t->zero_count = 0;
}

static void begin_zero(ak_tip *t)
{
    t->zeroed = false;
    t->down = false;
    t->pressure = 0;
    t->confirm = 0;
    t->holding = false;
    restart_zero(t);
}

void ak_tip_init(ak_tip *t, const ak_tip_cfg *cfg)
{
    memset(t, 0, sizeof *t);
    if (cfg && ak_tip_cfg_valid(cfg)) t->cfg = *cfg;
    else ak_tip_default_cfg(&t->cfg);
}

bool ak_tip_set_cfg(ak_tip *t, const ak_tip_cfg *cfg)
{
    if (!ak_tip_cfg_valid(cfg)) return false;
    t->cfg = *cfg;
    t->confirm = 0;
    return true;
}

uint8_t ak_tip_power(ak_tip *t, bool on)
{
    if (on == t->powered) return AK_TIP_EV_NONE;
    uint8_t event = t->down ? AK_TIP_EV_UP : AK_TIP_EV_NONE;
    t->powered = on;
    t->have_filt = false;
    t->saturated = false;
    t->stable = false;
    t->blk_count = 0;
    t->noise_mv = 0;
    t->raw_mv = 0;
    begin_zero(t);          /* 上电：重新取零点；断电：回到未取零 */
    return event;
}

bool ak_tip_zero(ak_tip *t, uint8_t *event)
{
    if (event) *event = AK_TIP_EV_NONE;
    if (!t->powered) return false;
    if (event && t->down) *event = AK_TIP_EV_UP;
    begin_zero(t);
    return true;
}

static uint8_t sat8(unsigned v) { return v > 255u ? 255u : (uint8_t)v; }

uint8_t ak_tip_feed(ak_tip *t, uint16_t mv, uint32_t now_ms)
{
    if (!t->powered) return AK_TIP_EV_NONE;

    /* 1. 低通 */
    if (!t->have_filt) { t->filt_q4 = (uint32_t)mv << 4; t->have_filt = true; }
    else t->filt_q4 = (t->filt_q4 + ((uint32_t)mv << 4)) / 2u;
    uint16_t raw = (uint16_t)((t->filt_q4 + 8u) >> 4);
    t->raw_mv = raw;

    /* 2. 饱和 */
    t->saturated = raw <= AK_TIP_SAT_LOW_MV || raw >= AK_TIP_SAT_HIGH_MV;

    /* 读数稳定性：每 32 个样本结算一次 */
    if (!t->blk_count) t->blk_min = t->blk_max = raw;
    if (raw < t->blk_min) t->blk_min = raw;
    if (raw > t->blk_max) t->blk_max = raw;
    if (++t->blk_count >= BLOCK) {
        t->noise_mv = sat8((unsigned)(t->blk_max - t->blk_min));
        t->stable = t->noise_mv <= AK_TIP_STABLE_MV;
        t->blk_count = 0;
    }

    /* 3. 取零点 */
    if (!t->zeroed) {
        if (t->saturated) { restart_zero(t); return AK_TIP_EV_NONE; }
        if (!t->zero_count) t->zero_min = t->zero_max = raw;
        if (raw < t->zero_min) t->zero_min = raw;
        if (raw > t->zero_max) t->zero_max = raw;
        if ((unsigned)(t->zero_max - t->zero_min) > AK_TIP_STABLE_MV) { restart_zero(t); return AK_TIP_EV_NONE; }
        t->zero_sum += raw;
        if (++t->zero_count >= AK_TIP_ZERO_SAMPLES) {
            t->base_q16 = (uint32_t)((((uint64_t)t->zero_sum << 16) + t->zero_count / 2u) / t->zero_count);
            t->zeroed = true;
            t->confirm = 0;
        }
        return AK_TIP_EV_NONE;
    }

    /* 4. 压力：偏离基线的绝对值 */
    int32_t base = (int32_t)ak_tip_baseline_mv(t);
    uint32_t dev = (uint32_t)(raw >= base ? raw - base : base - raw);
    uint32_t p = (dev * AK_TIP_PRESSURE_MAX + t->cfg.full_scale_mv / 2u) / t->cfg.full_scale_mv;
    t->pressure = (uint16_t)(p > AK_TIP_PRESSURE_MAX ? AK_TIP_PRESSURE_MAX : p);

    /* 5. 落笔 / 抬笔：回差 + 连续确认 */
    uint8_t event = AK_TIP_EV_NONE;
    bool cross = t->down ? t->pressure <= t->cfg.up : t->pressure >= t->cfg.down;
    if (!cross) t->confirm = 0;
    else if (++t->confirm >= AK_TIP_CONFIRM) {
        t->confirm = 0;
        t->down = !t->down;
        event = t->down ? AK_TIP_EV_DOWN : AK_TIP_EV_UP;
    }

    /* 6. 基线慢漂移：只在抬笔、读数稳定、偏离不超过抬笔门限时跟随 */
    if (!t->down && t->stable && !t->saturated && t->pressure <= t->cfg.up) {
        int32_t diff = (int32_t)((uint32_t)raw << 16) - (int32_t)t->base_q16;
        t->base_q16 = (uint32_t)((int32_t)t->base_q16 + diff / (int32_t)(1u << AK_TIP_DRIFT_SHIFT));
    }

    /* 7. 卡住保护：压力超过抬笔门限后读数长时间不变，按“基线错了”处理 */
    bool held = t->down || t->pressure > t->cfg.up;
    if (!held) {
        t->holding = false;
    } else if (!t->holding || event == AK_TIP_EV_DOWN) {      /* 刚开始，或刚落笔：重新计时 */
        t->holding = true;
        t->hold_since_ms = now_ms;
        t->hold_min = t->hold_max = raw;
    } else {
        if (raw < t->hold_min) t->hold_min = raw;
        if (raw > t->hold_max) t->hold_max = raw;
        if ((unsigned)(t->hold_max - t->hold_min) > AK_TIP_STABLE_MV) {
            t->hold_since_ms = now_ms;
            t->hold_min = t->hold_max = raw;
        } else if (now_ms - t->hold_since_ms >= (t->down ? AK_TIP_STUCK_MS : AK_TIP_STUCK_MS / 4u)) {
            if (t->down) event = AK_TIP_EV_UP;
            t->base_q16 = (uint32_t)raw << 16;
            t->down = false;
            t->holding = false;
            t->pressure = 0;
            t->confirm = 0;
            if (t->rezero_count < 255) t->rezero_count++;
        }
    }
    return event;
}

void ak_tip_status(const ak_tip *t, bool driver_ok, uint8_t o[AK_TIP_STATUS_SIZE])
{
    uint16_t base = t->zeroed ? ak_tip_baseline_mv(t) : 0;
    memset(o, 0, AK_TIP_STATUS_SIZE);
    o[0] = (uint8_t)t->raw_mv; o[1] = (uint8_t)(t->raw_mv >> 8);
    o[2] = (uint8_t)base; o[3] = (uint8_t)(base >> 8);
    o[4] = (uint8_t)t->pressure; o[5] = (uint8_t)(t->pressure >> 8);
    o[6] = (uint8_t)((t->powered ? 1 : 0) | (t->zeroed ? 2 : 0) | (t->down ? 4 : 0) | (t->saturated ? 8 : 0) |
                     (t->cfg.haptic ? 16 : 0) | (driver_ok ? 32 : 0) | (t->stable ? 64 : 0));
    o[7] = t->cfg.mode;
    o[8] = (uint8_t)t->cfg.down; o[9] = (uint8_t)(t->cfg.down >> 8);
    o[10] = (uint8_t)t->cfg.up; o[11] = (uint8_t)(t->cfg.up >> 8);
    o[12] = (uint8_t)t->cfg.full_scale_mv; o[13] = (uint8_t)(t->cfg.full_scale_mv >> 8);
    o[14] = t->noise_mv;
    o[15] = t->rezero_count;
}
