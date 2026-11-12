/* 笔尖压感纯逻辑：取零点、压力换算（不分正负）、落笔回差与确认、基线慢漂移、饱和、卡住保护、配置编解码、状态帧。 */
#include "tip.h"
#include "board_config.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define STEP_MS (1000u / AK_TIP_SAMPLE_HZ)
static uint32_t now;
static unsigned downs, ups;

/* 喂 n 个相同的样本，统计事件 */
static void feed(ak_tip *t, unsigned mv, unsigned n)
{
    for (unsigned i = 0; i < n; i++) {
        now += STEP_MS;
        uint8_t e = ak_tip_feed(t, (uint16_t)mv, now);
        if (e == AK_TIP_EV_DOWN) downs++;
        if (e == AK_TIP_EV_UP) ups++;
    }
}

/* 上电并在 base 处取好零点 */
static void ready(ak_tip *t, const ak_tip_cfg *cfg, unsigned base)
{
    ak_tip_init(t, cfg);
    assert(ak_tip_power(t, true) == AK_TIP_EV_NONE);
    feed(t, base, AK_TIP_ZERO_SAMPLES);
    assert(t->zeroed && ak_tip_baseline_mv(t) == base);
    downs = ups = 0;
}

/* 压力单位 → 默认量程下的毫伏偏移（向上取整到能达到该压力） */
static unsigned mv_for(unsigned pressure) { return (pressure * AK_TIP_FULL_SCALE_MV + AK_TIP_PRESSURE_MAX - 1) / AK_TIP_PRESSURE_MAX; }

static void config(void)
{
    ak_tip_cfg c;
    ak_tip_default_cfg(&c);
    assert(c.mode == AK_TIP_OFF && !c.haptic && c.down == AK_TIP_DOWN && c.up == AK_TIP_UP && c.full_scale_mv == AK_TIP_FULL_SCALE_MV);
    assert(ak_tip_cfg_valid(&c) && c.up < c.down);
    uint8_t w[AK_TIP_CFG_WIRE];
    c.mode = AK_TIP_CLICK; c.haptic = true; c.down = 300; c.up = 299; c.full_scale_mv = 1500;
    ak_tip_cfg_encode(&c, w);
    static const uint8_t want[AK_TIP_CFG_WIRE] = {1, 1, 0x2C, 0x01, 0x2B, 0x01, 0xDC, 0x05};
    assert(!memcmp(w, want, sizeof w));
    ak_tip_cfg d;
    assert(ak_tip_cfg_decode(w, &d) && d.mode == 1 && d.haptic && d.down == 300 && d.up == 299 && d.full_scale_mv == 1500);
    /* 非法编码一律拒绝，且不改输出 */
    static const struct { unsigned at; uint8_t v; } bad[] = {{0, 3}, {1, 2}, {4, 0x2C}, {5, 0x02}, {3, 0x04}, {7, 0x06}};
    for (unsigned i = 0; i < sizeof bad / sizeof bad[0]; i++) {
        uint8_t b[AK_TIP_CFG_WIRE]; memcpy(b, w, sizeof b); b[bad[i].at] = bad[i].v;
        ak_tip_cfg keep = d;
        assert(!ak_tip_cfg_decode(b, &keep) && !memcmp(&keep, &d, sizeof d));
    }
    uint8_t zero_up[AK_TIP_CFG_WIRE] = {0, 0, 40, 0, 0, 0, 200, 0};          /* 抬笔门限 0 = 永远抬不起来 */
    uint8_t tiny[AK_TIP_CFG_WIRE] = {0, 0, 40, 0, 25, 0, 19, 0};             /* 量程 19 mV 低于下限 */
    assert(!ak_tip_cfg_decode(zero_up, &d) && !ak_tip_cfg_decode(tiny, &d));
    assert(ak_tip_levels_ok(40, 25, 200) && ak_tip_levels_ok(1023, 1, 20) && ak_tip_levels_ok(2, 1, 1500));
    assert(!ak_tip_levels_ok(25, 25, 200) && !ak_tip_levels_ok(1024, 25, 200) && !ak_tip_levels_ok(40, 25, 1501));

    /* 非法配置初始化时回到默认；运行中设置非法配置不生效 */
    ak_tip t; c.up = c.down;
    ak_tip_init(&t, &c);
    assert(t.cfg.down == AK_TIP_DOWN && t.cfg.mode == AK_TIP_OFF && !t.powered);
    assert(!ak_tip_set_cfg(&t, &c) && t.cfg.down == AK_TIP_DOWN);
}

static void power_and_zero(void)
{
    ak_tip t; ak_tip_init(&t, NULL);
    now = 0; downs = ups = 0;
    /* 没供电：喂什么都没反应，手动取零被拒绝 */
    feed(&t, 100, 500); feed(&t, 3000, 500);
    assert(!t.down && !t.zeroed && t.pressure == 0 && !t.saturated && downs == 0);
    assert(!ak_tip_zero(&t, NULL));

    /* 供电后自动取零：凑够 zero_samples 个稳定样本之前不算数 */
    ak_tip_power(&t, true);
    feed(&t, 1650, AK_TIP_ZERO_SAMPLES - 1);
    assert(!t.zeroed && t.pressure == 0);
    feed(&t, 1650, 1);
    assert(t.zeroed && ak_tip_baseline_mv(&t) == 1650 && t.pressure == 0 && !t.down);

    /* 取零期间在晃：一直取不到，也绝不落笔；停稳后才取到 */
    ak_tip_init(&t, NULL); ak_tip_power(&t, true);
    for (int i = 0; i < 2000; i++) feed(&t, 1650 + (i / 10 % 2 ? 40 : -40), 1);
    assert(!t.zeroed && !t.down && downs == 0);
    feed(&t, 1700, AK_TIP_ZERO_SAMPLES + 8);
    assert(t.zeroed && abs((int)ak_tip_baseline_mv(&t) - 1700) <= 1);

    /* 窗口内允许 stable_mv 以内的噪声，基线取平均 */
    ak_tip_init(&t, NULL); ak_tip_power(&t, true);
    for (unsigned i = 0; i < AK_TIP_ZERO_SAMPLES + 4; i++) feed(&t, 1650 + (i % 2 ? 4 : -4), 1);
    assert(t.zeroed && abs((int)ak_tip_baseline_mv(&t) - 1650) <= 2);

    /* 供电瞬间的第一个样本很低（输出还没建立）：不影响，窗口重新开始 */
    ak_tip_init(&t, NULL); ak_tip_power(&t, true);
    feed(&t, 300, 1); feed(&t, 1650, AK_TIP_ZERO_SAMPLES + 16);
    assert(t.zeroed && ak_tip_baseline_mv(&t) == 1650);

    /* 断电：马上抬笔并回到未取零；再上电重新取零（基线可以不同） */
    ready(&t, NULL, 1650);
    feed(&t, 1650 + 100, 10);
    assert(t.down && downs == 1);
    assert(ak_tip_power(&t, false) == AK_TIP_EV_UP && !t.down && !t.zeroed && t.pressure == 0 && !t.powered);
    assert(ak_tip_power(&t, false) == AK_TIP_EV_NONE);
    downs = 0; feed(&t, 1650 + 100, 50); assert(downs == 0 && !t.down);
    ak_tip_power(&t, true); feed(&t, 1500, AK_TIP_ZERO_SAMPLES);
    assert(t.zeroed && ak_tip_baseline_mv(&t) == 1500);

    /* 手动取零：落笔中触发会先抬笔，取零期间压力为 0 */
    ready(&t, NULL, 1650);
    feed(&t, 1750, 10); assert(t.down);
    uint8_t e = 0;
    assert(ak_tip_zero(&t, &e) && e == AK_TIP_EV_UP && !t.down && !t.zeroed && t.pressure == 0);
    feed(&t, 1750, AK_TIP_ZERO_SAMPLES + 4);
    assert(t.zeroed && ak_tip_baseline_mv(&t) == 1750 && t.pressure == 0 && !t.down);
}

static void pressure(void)
{
    ak_tip t;
    /* 两个方向的偏移给出同样的压力（磁铁装向不定） */
    for (int sign = -1; sign <= 1; sign += 2) {
        ready(&t, NULL, 1650);
        feed(&t, (unsigned)(1650 + sign * 100), 20);
        assert(abs((int)t.pressure - 512) <= 3 && t.down && downs == 1);
        feed(&t, (unsigned)(1650 + sign * 200), 20);
        assert(t.pressure == 1023);
        feed(&t, (unsigned)(1650 + sign * 600), 20);
        assert(t.pressure == 1023 && !t.saturated);                      /* 超量程封顶，但还没到饱和电压 */
        feed(&t, 1650, 20);
        assert(t.pressure == 0 && !t.down && ups == 1);
    }
    /* 量程改小一半，同样的偏移压力翻倍；基线保留 */
    ready(&t, NULL, 1650);
    feed(&t, 1650 + 50, 20);
    unsigned p200 = t.pressure;
    ak_tip_cfg c = t.cfg; c.full_scale_mv = 100;
    assert(ak_tip_set_cfg(&t, &c) && t.zeroed && ak_tip_baseline_mv(&t) == 1650);
    feed(&t, 1650 + 50, 4);
    assert(abs((int)t.pressure - 2 * (int)p200) <= 2);
    /* 极端量程下也不溢出 */
    c.full_scale_mv = AK_TIP_FULL_SCALE_MIN_MV; ak_tip_set_cfg(&t, &c);
    feed(&t, 3300, 20); assert(t.pressure == 1023);
    c.full_scale_mv = AK_TIP_FULL_SCALE_MAX_MV; ak_tip_set_cfg(&t, &c);
    feed(&t, 1650 + 750, 20); assert(abs((int)t.pressure - 512) <= 2);
}

static void hysteresis(void)
{
    ak_tip t;
    unsigned at_down = mv_for(AK_TIP_DOWN), below_down = mv_for(AK_TIP_DOWN) - 2, above_up = mv_for(AK_TIP_UP) + 1;
    assert(AK_TIP_UP < AK_TIP_DOWN && above_up < at_down && AK_TIP_CONFIRM >= 2);

    /* 没到落笔门限：不落笔 */
    ready(&t, NULL, 1650);
    feed(&t, 1650 + below_down, 400);
    assert(!t.down && downs == 0 && t.pressure < AK_TIP_DOWN && t.pressure > AK_TIP_UP);
    /* 越过落笔门限：落笔一次 */
    feed(&t, 1650 + at_down + 2, 20);
    assert(t.down && downs == 1);
    /* 在两个门限之间来回晃 2 秒：既不抬笔也不重复落笔 */
    for (int i = 0; i < 400; i++) feed(&t, 1650 + (i % 2 ? below_down : above_up), 1);
    assert(t.down && downs == 1 && ups == 0);
    /* 掉到抬笔门限以下：抬笔一次 */
    feed(&t, 1650 + mv_for(AK_TIP_UP) - 2, 20);
    assert(!t.down && ups == 1);
    /* 再回到两个门限之间：保持抬笔 */
    for (int i = 0; i < 400; i++) feed(&t, 1650 + (i % 2 ? below_down : above_up), 1);
    assert(!t.down && downs == 1 && ups == 1);

    /* 单个样本的毛刺：幅度在落笔门限 3 倍以内（默认约 24 mV）不算落笔。
     * 低通系数 1/2 加连续 2 拍确认，理论上限是门限的 4 倍；再大的单拍毛刺会被当成一次很短的落笔。 */
    ready(&t, NULL, 1650);
    for (int i = 0; i < 50; i++) { feed(&t, 1650 + 3 * mv_for(AK_TIP_DOWN), 1); feed(&t, 1650, 20); }
    assert(downs == 0 && !t.down);
    for (int i = 0; i < 50; i++) { feed(&t, 1650 - 3 * mv_for(AK_TIP_DOWN), 1); feed(&t, 1650, 20); }
    assert(downs == 0 && !t.down);
    /* 落笔延迟：从压下到判定不超过 4 个样本（20 ms） */
    ready(&t, NULL, 1650);
    unsigned n = 0;
    while (!t.down) { feed(&t, 1650 + 100, 1); assert(++n <= 4); }
    n = 0;
    while (t.down) { feed(&t, 1650, 1); assert(++n <= 8); }
    assert(downs == 1 && ups == 1);

    /* 自定义门限生效 */
    ak_tip_cfg c; ak_tip_default_cfg(&c); c.down = 500; c.up = 100;
    ready(&t, &c, 1650);
    feed(&t, 1650 + 80, 50); assert(!t.down);                               /* 约 409，不到 500 */
    feed(&t, 1650 + 110, 50); assert(t.down && downs == 1);
    feed(&t, 1650 + 30, 50); assert(t.down);                                /* 约 153，高于抬笔门限 100 */
    feed(&t, 1650 + 10, 50); assert(!t.down && ups == 1);
}

static void drift(void)
{
    ak_tip t;
    /* 抬笔且稳定时，基线跟着慢漂移（每秒 1 mV，共 30 mV）走，不会误落笔 */
    ready(&t, NULL, 1650);
    for (unsigned i = 0; i < 30u * AK_TIP_SAMPLE_HZ; i++) feed(&t, 1650 + i / AK_TIP_SAMPLE_HZ, 1);
    assert(downs == 0 && !t.down && abs((int)ak_tip_baseline_mv(&t) - 1680) <= 4);
    /* 负方向同样 */
    for (unsigned i = 0; i < 30u * AK_TIP_SAMPLE_HZ; i++) feed(&t, 1680 - i / AK_TIP_SAMPLE_HZ, 1);
    assert(downs == 0 && abs((int)ak_tip_baseline_mv(&t) - 1650) <= 4);

    /* 落笔期间不跟踪：按住 5 秒（压力有起伏，不触发卡住保护），基线不动，抬笔后压力回零 */
    ready(&t, NULL, 1650);
    for (int i = 0; i < 1000; i++) feed(&t, 1650 + 100 + (i / 20 % 2 ? 20 : 0), 1);
    assert(t.down && ak_tip_baseline_mv(&t) == 1650);
    feed(&t, 1650, 40);
    assert(!t.down && t.pressure == 0 && ak_tip_baseline_mv(&t) == 1650);

    /* 带 ±1 mV 噪声的慢漂移同样跟得上（基线用 16 位小数，不会卡在整数毫伏上） */
    ready(&t, NULL, 1650);
    for (unsigned i = 0; i < 30u * AK_TIP_SAMPLE_HZ; i++) feed(&t, 1650 + i / AK_TIP_SAMPLE_HZ + (i * 7 % 3) - 1, 1);
    assert(downs == 0 && !t.down && abs((int)ak_tip_baseline_mv(&t) - 1680) <= 4 && t.rezero_count == 0);
    /* 每秒 0.1 mV 的慢漂移：滞后几乎为零 */
    ready(&t, NULL, 1650);
    for (unsigned i = 0; i < 100u * AK_TIP_SAMPLE_HZ; i++) feed(&t, 1650 + i / (10 * AK_TIP_SAMPLE_HZ), 1);
    assert(downs == 0 && abs((int)ak_tip_baseline_mv(&t) - 1660) <= 1 && t.pressure <= 3);

    /* 压在两个门限之间（没落笔但偏离超过抬笔门限）：慢漂移不跟，否则轻压会被慢慢“吃掉” */
    ready(&t, NULL, 1650);
    unsigned mid = (mv_for(AK_TIP_UP) + mv_for(AK_TIP_DOWN)) / 2 + 1;
    feed(&t, 1650 + mid, AK_TIP_STUCK_MS / 4 / STEP_MS - 10);
    assert(!t.down && ak_tip_baseline_mv(&t) == 1650 && t.pressure > AK_TIP_UP && t.rezero_count == 0);
    /* 但卡在那里一动不动满 stuck_ms / 4（基线被一下带偏了）：改零，不然会一直带着一个假压力 */
    feed(&t, 1650 + mid, 20);
    assert(!t.down && ak_tip_baseline_mv(&t) == 1650 + mid && t.pressure == 0 && t.rezero_count == 1 && downs == 0 && ups == 0);

    /* 读数在抖（手里拿着晃，磁铁跟着动）：不跟踪 */
    ready(&t, NULL, 1650);
    for (int i = 0; i < 4000; i++) feed(&t, 1650 + 3 + (i / 3 % 2 ? 9 : -9), 1);
    assert(!t.stable && ak_tip_baseline_mv(&t) == 1650);
}

static void saturation(void)
{
    ak_tip t;
    /* 上电后读数就在饱和区（没焊霍尔、没供上电、磁铁太近）：置标志，取不到零点，不落笔 */
    static const unsigned sat[] = {0, 40, AK_TIP_SAT_LOW_MV, AK_TIP_SAT_HIGH_MV, 3100, 3300};
    for (unsigned k = 0; k < sizeof sat / sizeof sat[0]; k++) {
        ak_tip_init(&t, NULL); ak_tip_power(&t, true);
        now = 0; downs = 0;
        feed(&t, sat[k], 2000);
        assert(t.saturated && !t.zeroed && !t.down && downs == 0 && t.pressure == 0);
    }
    /* 刚好在门限内侧：不算饱和，可以取零 */
    ak_tip_init(&t, NULL); ak_tip_power(&t, true);
    feed(&t, AK_TIP_SAT_LOW_MV + 1, AK_TIP_ZERO_SAMPLES);
    assert(!t.saturated && t.zeroed);
    /* 运行中压到饱和：标志置位，压力封顶，仍算落笔；回到线性区标志清除 */
    ready(&t, NULL, 1650);
    feed(&t, 60, 20);
    assert(t.saturated && t.down && t.pressure == 1023 && downs == 1);
    feed(&t, 1650, 20);
    assert(!t.saturated && !t.down && ups == 1);
    /* 饱和时不更新基线 */
    assert(ak_tip_baseline_mv(&t) == 1650);
    /* 状态帧里的饱和位 */
    uint8_t st[AK_TIP_STATUS_SIZE];
    feed(&t, 3200, 20);
    ak_tip_status(&t, true, st);
    assert((st[6] & 8) && (st[6] & 4) && st[4] == 0xFF && st[5] == 0x03);
}

static void stuck(void)
{
    ak_tip t;
    /* 零点取在了按压状态：松开后读数偏到另一边，看起来像一直落笔。读数 20 秒不变后自动改零并抬笔 */
    ready(&t, NULL, 1750);                       /* 按着取的零 */
    feed(&t, 1650, 10);                          /* 松开 */
    assert(t.down && downs == 1);
    uint32_t t0 = now;
    while (t.down) { feed(&t, 1650, 1); assert(now - t0 <= AK_TIP_STUCK_MS + 100); }
    assert(now - t0 >= AK_TIP_STUCK_MS - 100 && ups == 1 && t.rezero_count == 1);
    assert(ak_tip_baseline_mv(&t) == 1650 && t.pressure == 0);
    /* 之后正常工作 */
    feed(&t, 1750, 10); assert(t.down && downs == 2);
    feed(&t, 1650, 10); assert(!t.down);

    /* 真实书写：压力一直在变（每 2 秒变一次，幅度超过 stable_mv），写 2 分钟也不触发 */
    ready(&t, NULL, 1650);
    for (unsigned i = 0; i < 120u * AK_TIP_SAMPLE_HZ; i++) feed(&t, 1650 + 80 + (i / (2 * AK_TIP_SAMPLE_HZ) % 2 ? 30 : 0), 1);
    assert(t.down && downs == 1 && ups == 0 && t.rezero_count == 0);

    /* 毫秒计数回绕时卡住保护的计时仍然正确 */
    now = 0xFFFFFFFFu - AK_TIP_STUCK_MS / 2;
    ready(&t, NULL, 1750);
    feed(&t, 1650, 10);
    t0 = now;
    while (t.down) { feed(&t, 1650, 1); assert((uint32_t)(now - t0) <= AK_TIP_STUCK_MS + 100); }
    assert((uint32_t)(now - t0) >= AK_TIP_STUCK_MS - 100 && t.rezero_count == 1);
    now = 0;
}

static void status(void)
{
    ak_tip t;
    uint8_t st[AK_TIP_STATUS_SIZE];
    ak_tip_init(&t, NULL);
    ak_tip_status(&t, false, st);
    for (unsigned i = 0; i < 8; i++) assert(st[i] == 0);                    /* 未供电：读数、基线、压力、标志、模式全 0 */
    assert(st[8] == AK_TIP_DOWN && st[10] == AK_TIP_UP && st[12] == (AK_TIP_FULL_SCALE_MV & 255) && st[13] == AK_TIP_FULL_SCALE_MV >> 8);

    ak_tip_cfg c; ak_tip_default_cfg(&c); c.mode = AK_TIP_CLICK; c.haptic = true; c.down = 300; c.up = 260; c.full_scale_mv = 400;
    ready(&t, &c, 1652);
    ak_tip_status(&t, true, st);
    assert(st[0] == (1652 & 255) && st[1] == 1652 >> 8 && st[2] == st[0] && st[3] == st[1] && st[4] == 0 && st[5] == 0);
    assert(st[6] == (1 | 2 | 16 | 32 | 64) && st[7] == AK_TIP_CLICK);       /* 已供电、已取零、振动开、驱动可用、稳定 */
    assert(st[8] == (300 & 255) && st[9] == 1 && st[10] == (260 & 255) && st[11] == 1 && st[12] == (400 & 255) && st[13] == 1);
    assert(st[14] == 0 && st[15] == 0);
    feed(&t, 1652 - 200, 40);
    ak_tip_status(&t, true, st);
    unsigned p = st[4] | st[5] << 8;
    assert(abs((int)p - 512) <= 2 && (st[6] & 4) && (st[0] | st[1] << 8) == 1452 && (st[2] | st[3] << 8) == 1652);
    /* 取零中：基线字段为 0，不把旧值当成有效基线 */
    ak_tip_zero(&t, NULL);
    ak_tip_status(&t, true, st);
    assert(!(st[6] & 2) && !(st[6] & 4) && st[2] == 0 && st[3] == 0 && st[4] == 0);
}

int main(void)
{
    config();
    power_and_zero();
    pressure();
    hysteresis();
    drift();
    saturation();
    stuck();
    status();
    puts("PASS 笔尖压感：自动与手动取零、不分正负的压力换算、回差与确认不抖、基线只在抬笔且稳定时慢跟踪、"
         "饱和置位且取不到零、卡住保护、配置编解码、状态帧布局、毫秒回绕");
    return 0;
}
