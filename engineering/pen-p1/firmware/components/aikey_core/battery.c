#include "battery.h"
#include "board_config.h"
#include <string.h>

void ak_batt_default_cfg(ak_batt_cfg *c)
{
    c->div_milli = AK_BATT_DIV_MILLI;
    c->trim_mv = AK_BATT_TRIM_MV;
    c->low_mv = AK_BATT_LOW_MV;
    c->low_clear_mv = AK_BATT_LOW_CLEAR_MV;
    c->cutoff_mv = AK_BATT_CUTOFF_MV;
    c->absent_mv = AK_BATT_ABSENT_MV;
    c->confirm = AK_BATT_CONFIRM;
}

void ak_batt_init(ak_batt *b, const ak_batt_cfg *cfg)
{
    memset(b, 0, sizeof *b);
    if (cfg) b->cfg = *cfg;
    else ak_batt_default_cfg(&b->cfg);
    if (!b->cfg.confirm) b->cfg.confirm = 1;
}

uint16_t ak_batt_filter(uint16_t *s, size_t n, uint16_t *spread)
{
    if (spread) *spread = 0;
    if (!n) return 0;
    for (size_t i = 1; i < n; i++) {           /* 插入排序：n 最多几十 */
        uint16_t v = s[i];
        size_t j = i;
        while (j && s[j - 1] > v) { s[j] = s[j - 1]; j--; }
        s[j] = v;
    }
    if (spread) *spread = (uint16_t)(s[n - 1] - s[0]);
    size_t drop = n / 4;
    uint32_t sum = 0;
    for (size_t i = drop; i < n - drop; i++) sum += s[i];
    size_t kept = n - 2 * drop;
    return (uint16_t)((sum + kept / 2) / kept);
}

uint16_t ak_batt_pin_to_mv(const ak_batt_cfg *c, uint16_t pin_mv)
{
    int32_t mv = (int32_t)(((uint32_t)pin_mv * c->div_milli + 500u) / 1000u) + c->trim_mv;
    if (mv < 0) mv = 0;
    if (mv > 65535) mv = 65535;
    return (uint16_t)mv;
}

uint8_t ak_batt_percent(uint16_t mv)
{
    /* 典型钴酸锂/三元软包的开路电压曲线，分段线性；不同电芯差几个百分点，只作粗略显示 */
    static const struct { uint16_t mv; uint8_t pct; } t[] = {
        {3300, 0}, {3450, 5}, {3680, 10}, {3740, 20}, {3770, 30}, {3790, 40}, {3820, 50},
        {3870, 60}, {3920, 70}, {3980, 80}, {4060, 90}, {4200, 100},
    };
    const unsigned n = sizeof t / sizeof t[0];
    if (mv <= t[0].mv) return 0;
    if (mv >= t[n - 1].mv) return 100;
    for (unsigned i = 1; i < n; i++) {
        if (mv <= t[i].mv) {
            uint32_t span = (uint32_t)(t[i].mv - t[i - 1].mv), into = (uint32_t)(mv - t[i - 1].mv);
            return (uint8_t)(t[i - 1].pct + ((uint32_t)(t[i].pct - t[i - 1].pct) * into + span / 2) / span);
        }
    }
    return 100;
}

static uint8_t bump(uint8_t count) { return count < 255 ? (uint8_t)(count + 1) : count; }

ak_batt_level ak_batt_update(ak_batt *b, uint16_t pin_mv, uint16_t spread_mv, bool vbus)
{
    const ak_batt_cfg *c = &b->cfg;
    uint16_t now = ak_batt_pin_to_mv(c, pin_mv);
    b->pin_mv = pin_mv;
    b->spread_mv = spread_mv;
    b->last_mv = now;
    b->vbus = vbus;

    if (now < c->absent_mv) {
        /* 运行中的板子电池电压不可能这么低（稳压器早就掉电了）：按没接电池或采样坏了处理 */
        b->absent_count = bump(b->absent_count);
        if (b->absent_count >= c->confirm) {
            b->valid = false;
            b->low = false;
            b->low_count = b->clear_count = b->cutoff_count = 0;
            b->percent = 0;
            b->mv = now;
            b->level = AK_BATT_ABSENT;
        }
        return (ak_batt_level)b->level;
    }
    b->absent_count = 0;

    b->mv = b->valid ? (uint16_t)((3u * b->mv + now + 2u) / 4u) : now;
    b->valid = true;
    b->percent = ak_batt_percent(b->mv);

    b->low_count = now < c->low_mv ? bump(b->low_count) : 0;
    b->clear_count = now > c->low_clear_mv ? bump(b->clear_count) : 0;
    if (b->low_count >= c->confirm) b->low = true;
    else if (b->low && b->clear_count >= c->confirm) b->low = false;

    b->cutoff_count = (now < c->cutoff_mv && !vbus) ? bump(b->cutoff_count) : 0;

    b->level = b->cutoff_count >= c->confirm ? AK_BATT_CUTOFF : (b->low ? AK_BATT_LOW : AK_BATT_OK);
    return (ak_batt_level)b->level;
}
