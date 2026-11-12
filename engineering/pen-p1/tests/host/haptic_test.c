/* 振动样式纯逻辑：各样式的时序、强度缩放、起转助推、连续通电上限与冷却。 */
#include "haptic.h"
#include "board_config.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* 按 1 ms 步进播完一个样式，记录每毫秒的输出 */
static unsigned play(ak_haptic *h, uint32_t *now, uint8_t *out, unsigned cap)
{
    unsigned n = 0;
    while (n < cap) {
        uint8_t level = ak_haptic_poll(h, *now);
        if (!ak_haptic_active(h)) break;
        out[n++] = level;
        (*now)++;
    }
    return n;
}

static void patterns(void)
{
    static const char *names[AK_HAP_COUNT] = {"", "确认", "连击", "警告", "长振", "轻点"};
    assert(ak_haptic_pattern(AK_HAP_COUNT, NULL) == NULL && ak_haptic_pattern_ms(AK_HAP_COUNT) == 0);
    assert(ak_haptic_pattern_ms(AK_HAP_NONE) == 0);
    for (uint8_t p = AK_HAP_CLICK; p < AK_HAP_COUNT; p++) {
        uint8_t count = 0;
        const ak_haptic_seg *s = ak_haptic_pattern(p, &count);
        assert(s && count >= 1);
        assert(s[0].level > 0 && s[count - 1].level > 0);        /* 不以停顿开头或结尾 */
        uint32_t total = 0, run = 0, longest = 0, on_total = 0;
        for (uint8_t i = 0; i < count; i++) {
            assert(s[i].ms >= 20 && s[i].level <= 100);          /* 短于 20 ms 马达来不及反应 */
            if (i) assert((s[i].level > 0) != (s[i - 1].level > 0));   /* 通、停交替 */
            total += s[i].ms;
            if (s[i].level) { run += s[i].ms; on_total += s[i].ms; } else run = 0;
            if (run > longest) longest = run;
        }
        assert(total == ak_haptic_pattern_ms(p));
        assert(longest < AK_HAPTIC_MAX_ON_MS);                   /* 单段通电远低于保护上限 */
        assert(AK_HAPTIC_MAX_ON_MS < AK_HAPTIC_HARD_LIMIT_MS && AK_HAPTIC_HARD_LIMIT_MS <= 2000);   /* 逻辑层先于驱动层硬时限动作，硬时限不超过 2 s */
        assert(total <= 1000);                                   /* 提示性振动不超过 1 秒 */
        printf("  %s：%u 段，总长 %u ms，通电 %u ms，最长连续 %u ms\n", names[p], count, (unsigned)total, (unsigned)on_total, (unsigned)longest);
    }
    assert(ak_haptic_pattern_ms(AK_HAP_TICK) < ak_haptic_pattern_ms(AK_HAP_CLICK));   /* 落笔反馈比“确认”更短 */
    assert(ak_haptic_pattern_ms(AK_HAP_CLICK) < 80);             /* 控制核心 80 ms 后发 HAPTIC 0，确认振动必须先结束 */
}

static void timing(void)
{
    static uint8_t out[4096];
    ak_haptic_cfg cfg; ak_haptic_default_cfg(&cfg);
    assert(cfg.max_on_ms == AK_HAPTIC_MAX_ON_MS && cfg.kick_ms == AK_HAPTIC_ERM_KICK_MS);
    cfg.kick_ms = 0;
    ak_haptic h; ak_haptic_init(&h, &cfg);
    uint32_t now = 0xFFFFFF00u;                                   /* 跨过毫秒计数回绕 */
    assert(ak_haptic_poll(&h, now) == 0 && !ak_haptic_active(&h)); /* 上电后保持关 */

    /* 连击：50 通 / 80 停 / 50 通，逐毫秒核对 */
    assert(ak_haptic_start(&h, AK_HAP_DOUBLE, 100, now));
    unsigned n = play(&h, &now, out, sizeof out);
    assert(n == 180);
    for (unsigned i = 0; i < n; i++) assert(out[i] == ((i < 50 || i >= 130) ? 100 : 0));
    assert(ak_haptic_poll(&h, now) == 0 && ak_haptic_poll(&h, now + 100000) == 0);   /* 播完保持关 */

    /* 强度缩放：长振的基础强度 70，再乘 50% = 35；1% 也不会缩成 0 */
    assert(ak_haptic_start(&h, AK_HAP_LONG, 50, now));
    n = play(&h, &now, out, sizeof out);
    assert(n == 600);
    for (unsigned i = 0; i < n; i++) assert(out[i] == 35);
    assert(ak_haptic_start(&h, AK_HAP_LONG, 1, now) && ak_haptic_poll(&h, now) == 1);
    ak_haptic_stop(&h);
    assert(ak_haptic_poll(&h, now) == 0 && !ak_haptic_active(&h));

    /* 主循环偶尔卡 7 ms：样式总长不变（段的起点按理论时刻累加，不漂移） */
    uint32_t t0 = now;
    assert(ak_haptic_start(&h, AK_HAP_WARN, 100, now));
    while (ak_haptic_active(&h)) { now += 7; ak_haptic_poll(&h, now); }
    assert(now - t0 >= 780 && now - t0 < 780 + 7);

    /* 非法参数 */
    assert(!ak_haptic_start(&h, AK_HAP_NONE, 100, now) && !ak_haptic_start(&h, AK_HAP_COUNT, 100, now));
    assert(!ak_haptic_start(&h, AK_HAP_CLICK, 0, now) && !ak_haptic_start(&h, AK_HAP_CLICK, 101, now));
    assert(!ak_haptic_active(&h));
}

static void kick(void)
{
    static uint8_t out[1024];
    ak_haptic_cfg cfg; ak_haptic_default_cfg(&cfg);
    cfg.kick_ms = 15;
    ak_haptic h; ak_haptic_init(&h, &cfg);
    uint32_t now = 1000;
    /* ERM 起转助推：每次从停到转的头 15 ms 按 100%，之后才是设定强度 */
    assert(ak_haptic_start(&h, AK_HAP_DOUBLE, 40, now));
    unsigned n = play(&h, &now, out, sizeof out);
    assert(n == 180);
    for (unsigned i = 0; i < n; i++) {
        uint8_t want = (i < 15 || (i >= 130 && i < 145)) ? 100 : ((i < 50 || i >= 130) ? 40 : 0);
        assert(out[i] == want);
    }
}

static void limit(void)
{
    ak_haptic_cfg cfg = {.max_on_ms = 2000, .cooldown_ms = 500, .kick_ms = 0};
    ak_haptic h; ak_haptic_init(&h, &cfg);
    uint32_t now = 5000, on_ms = 0, t_trip = 0;
    /* 上位机每 50 ms 重复触发“长振”，想让马达一直转：连续通电到 2000 ms 被强制关断 */
    for (unsigned i = 0; i < 6000 && !h.tripped; i++) {
        if (i % 50 == 0) ak_haptic_start(&h, AK_HAP_LONG, 100, now);
        if (ak_haptic_poll(&h, now)) on_ms++;
        t_trip = now++;
    }
    assert(h.tripped && on_ms == 2000 && !ak_haptic_active(&h));
    assert(ak_haptic_poll(&h, now) == 0);
    /* 冷却期内拒绝新的样式，输出保持 0 */
    for (uint32_t t = now; t - t_trip < 500; t++) {
        assert(!ak_haptic_start(&h, AK_HAP_CLICK, 100, t));
        assert(ak_haptic_poll(&h, t) == 0);
    }
    /* 冷却结束后恢复 */
    now = t_trip + 500;
    assert(ak_haptic_start(&h, AK_HAP_CLICK, 100, now) && ak_haptic_poll(&h, now) == 100);

    /* 正常间隔的重复触发（每 300 ms 一次确认）不会累计到上限：中间停过，连续通电时间重新算 */
    ak_haptic_init(&h, &cfg);
    now = 0;
    for (unsigned i = 0; i < 20000; i++) {
        if (i % 300 == 0) assert(ak_haptic_start(&h, AK_HAP_CLICK, 100, now));
        ak_haptic_poll(&h, now++);
        assert(!h.tripped);
    }

    /* 上限 100 ms 的配置：长振在 100 ms 处被截断 */
    ak_haptic_cfg tight = {.max_on_ms = 100, .cooldown_ms = 50, .kick_ms = 0};
    ak_haptic_init(&h, &tight);
    assert(ak_haptic_start(&h, AK_HAP_LONG, 100, 0));
    on_ms = 0;
    bool tripped = false;
    for (uint32_t t = 0; t < 600; t++) { if (ak_haptic_poll(&h, t)) on_ms++; tripped |= h.tripped; }
    assert(on_ms == 100 && tripped && !h.tripped && !ak_haptic_active(&h));   /* 冷却早已结束，但不会自己接着振 */
}

int main(void)
{
    patterns();
    timing();
    kick();
    limit();
    puts("PASS 振动：样式表自洽、逐毫秒时序、强度缩放、起转助推、连续通电 2 s 上限与冷却、毫秒回绕");
    return 0;
}
