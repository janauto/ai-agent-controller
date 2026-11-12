#include "haptic.h"
#include "board_config.h"
#include <string.h>

/* 确认：一下短促；连击：两下；警告：三下较长；长振：持续提醒（强度低一些）；轻点：落笔反馈用，尽量短 */
static const ak_haptic_seg s_click[] = {{60, 100}};
static const ak_haptic_seg s_double[] = {{50, 100}, {80, 0}, {50, 100}};
static const ak_haptic_seg s_warn[] = {{180, 100}, {120, 0}, {180, 100}, {120, 0}, {180, 100}};
static const ak_haptic_seg s_long[] = {{600, 70}};
static const ak_haptic_seg s_tick[] = {{25, 100}};

const ak_haptic_seg *ak_haptic_pattern(uint8_t pattern, uint8_t *count)
{
    static const struct { const ak_haptic_seg *seg; uint8_t count; } t[AK_HAP_COUNT] = {
        [AK_HAP_CLICK] = {s_click, sizeof s_click / sizeof s_click[0]},
        [AK_HAP_DOUBLE] = {s_double, sizeof s_double / sizeof s_double[0]},
        [AK_HAP_WARN] = {s_warn, sizeof s_warn / sizeof s_warn[0]},
        [AK_HAP_LONG] = {s_long, sizeof s_long / sizeof s_long[0]},
        [AK_HAP_TICK] = {s_tick, sizeof s_tick / sizeof s_tick[0]},
    };
    if (pattern >= AK_HAP_COUNT) { if (count) *count = 0; return NULL; }
    if (count) *count = t[pattern].count;
    return t[pattern].seg;
}

uint32_t ak_haptic_pattern_ms(uint8_t pattern)
{
    uint8_t n = 0;
    const ak_haptic_seg *s = ak_haptic_pattern(pattern, &n);
    uint32_t total = 0;
    for (uint8_t i = 0; i < n; i++) total += s[i].ms;
    return total;
}

void ak_haptic_default_cfg(ak_haptic_cfg *c)
{
    c->max_on_ms = AK_HAPTIC_MAX_ON_MS;
    c->cooldown_ms = AK_HAPTIC_COOLDOWN_MS;
    c->kick_ms = AK_HAPTIC_DEFAULT_LRA ? 0 : AK_HAPTIC_ERM_KICK_MS;
}

void ak_haptic_init(ak_haptic *h, const ak_haptic_cfg *cfg)
{
    memset(h, 0, sizeof *h);
    if (cfg) h->cfg = *cfg;
    else ak_haptic_default_cfg(&h->cfg);
}

bool ak_haptic_start(ak_haptic *h, uint8_t pattern, uint8_t strength, uint32_t now_ms)
{
    if (!ak_haptic_args_ok(pattern, strength)) return false;
    if (h->tripped) {
        if (now_ms - h->tripped_ms < h->cfg.cooldown_ms) return false;
        h->tripped = false;
    }
    h->seg = ak_haptic_pattern(pattern, &h->count);
    h->pattern = pattern;
    h->index = 0;
    h->strength = strength;
    h->seg_started_ms = now_ms;
    h->active = true;
    /* 不清 on / on_since_ms：连着重复触发时，连续通电时间接着算，照样受上限约束 */
    return true;
}

void ak_haptic_stop(ak_haptic *h)
{
    h->active = false;
    h->on = false;
}

uint8_t ak_haptic_poll(ak_haptic *h, uint32_t now_ms)
{
    if (h->tripped && now_ms - h->tripped_ms >= h->cfg.cooldown_ms) h->tripped = false;
    while (h->active && now_ms - h->seg_started_ms >= h->seg[h->index].ms) {
        h->seg_started_ms += h->seg[h->index].ms;
        if (++h->index >= h->count) h->active = false;
    }
    if (!h->active) { h->on = false; return 0; }

    uint8_t base = h->seg[h->index].level;
    if (!base) { h->on = false; return 0; }
    if (!h->on) { h->on = true; h->on_since_ms = now_ms; }
    uint32_t on_ms = now_ms - h->on_since_ms;
    if (on_ms >= h->cfg.max_on_ms) {
        h->active = false;
        h->on = false;
        h->tripped = true;
        h->tripped_ms = now_ms;
        return 0;
    }
    uint8_t level = (uint8_t)(((unsigned)base * h->strength + 50u) / 100u);
    if (!level) level = 1;
    if (on_ms < h->cfg.kick_ms) level = 100;
    return level;
}
