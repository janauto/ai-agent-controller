/* 电量纯逻辑：样本滤波、分压换算、百分比曲线、低电回差、关机保护、没接电池。 */
#include "battery.h"
#include "board_config.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* 以电池电压喂一轮（按 2:1 分压换成引脚电压） */
static ak_batt_level feed(ak_batt *b, unsigned batt_mv, bool vbus)
{
    return ak_batt_update(b, (uint16_t)(batt_mv / 2), 4, vbus);
}

static void filter(void)
{
    uint16_t spread = 123;
    assert(ak_batt_filter(NULL, 0, &spread) == 0 && spread == 0);
    uint16_t one[] = {2000};
    assert(ak_batt_filter(one, 1, &spread) == 2000 && spread == 0);

    /* 16 个样本里混 3 个尖峰和 1 个掉零：去掉高低各 4 个后不受影响 */
    uint16_t s[16] = {1995, 1996, 3100, 1994, 1995, 0, 1996, 1995, 3000, 1994, 1996, 1995, 2900, 1995, 1996, 1994};
    uint16_t v = ak_batt_filter(s, 16, &spread);
    assert(v >= 1994 && v <= 1996 && spread == 3100);
    for (int i = 1; i < 16; i++) assert(s[i - 1] <= s[i]);   /* 就地排序 */

    /* 不足 4 个时不丢样本，直接平均（四舍五入） */
    uint16_t three[] = {10, 11, 12};
    assert(ak_batt_filter(three, 3, NULL) == 11);
    uint16_t two[] = {10, 11};
    assert(ak_batt_filter(two, 2, &spread) == 11 && spread == 1);
    /* 全是满量程也不溢出 */
    uint16_t big[64];
    for (int i = 0; i < 64; i++) big[i] = 65535;
    assert(ak_batt_filter(big, 64, &spread) == 65535 && spread == 0);
}

static void convert(void)
{
    ak_batt_cfg c;
    ak_batt_default_cfg(&c);
    assert(c.div_milli == 2000 && AK_BATT_DIV_MILLI == 2000);   /* 1M / 1M */
    assert(ak_batt_pin_to_mv(&c, 2100) == 4200 && ak_batt_pin_to_mv(&c, 1650) == 3300 && ak_batt_pin_to_mv(&c, 0) == 0);
    c.trim_mv = -30;
    assert(ak_batt_pin_to_mv(&c, 2100) == 4170 && ak_batt_pin_to_mv(&c, 10) == 0);   /* 修正后不会变负 */
    c.trim_mv = 25;
    assert(ak_batt_pin_to_mv(&c, 2000) == 4025);
    c.div_milli = 1510; c.trim_mv = 0;                           /* 非整数分压比也按千分比算 */
    assert(ak_batt_pin_to_mv(&c, 1000) == 1510);
    c.div_milli = 65535;
    assert(ak_batt_pin_to_mv(&c, 65535) == 65535);               /* 饱和，不回绕 */
}

static void percent(void)
{
    assert(ak_batt_percent(0) == 0 && ak_batt_percent(3300) == 0 && ak_batt_percent(3299) == 0);
    assert(ak_batt_percent(4200) == 100 && ak_batt_percent(4350) == 100 && ak_batt_percent(65535) == 100);
    assert(ak_batt_percent(3820) == 50 && ak_batt_percent(3980) == 80 && ak_batt_percent(3680) == 10);
    assert(ak_batt_percent(4130) == 95);                         /* 4060–4200 之间线性 */
    for (unsigned mv = 3000; mv < 4400; mv++) {                  /* 单调不减，每 mV 最多跳 1% */
        int d = (int)ak_batt_percent((uint16_t)(mv + 1)) - (int)ak_batt_percent((uint16_t)mv);
        assert(d == 0 || d == 1);
    }
    ak_batt b; ak_batt_init(&b, NULL);
    feed(&b, 3980, false);
    assert(ak_batt_soc_q8(&b) == 80 * 256);                      /* 协议 v1 状态帧的 soc_q8 */
}

static void low_and_cutoff(void)
{
    assert(AK_BATT_CUTOFF_MV < AK_BATT_LOW_MV && AK_BATT_LOW_MV < AK_BATT_LOW_CLEAR_MV && AK_BATT_CONFIRM >= 2);
    ak_batt b; ak_batt_init(&b, NULL);
    assert(b.level == AK_BATT_UNKNOWN && !b.valid);
    assert(feed(&b, 3900, false) == AK_BATT_OK && b.valid && b.mv == 3900 && b.percent > 60);

    /* 单次跌落（马达或喇叭带载）不算低电 */
    assert(feed(&b, 3250, false) == AK_BATT_OK && !b.low);
    assert(feed(&b, 3900, false) == AK_BATT_OK);
    assert(feed(&b, 3250, false) == AK_BATT_OK && feed(&b, 3250, false) == AK_BATT_OK);
    assert(feed(&b, 3900, false) == AK_BATT_OK && !b.low);       /* 中间断了要重新数 */

    /* 连续 confirm 次低于 low_mv 才进入低电 */
    for (unsigned i = 0; i + 1 < AK_BATT_CONFIRM; i++) assert(feed(&b, AK_BATT_LOW_MV - 10, false) == AK_BATT_OK);
    assert(feed(&b, AK_BATT_LOW_MV - 10, false) == AK_BATT_LOW && b.low);
    /* 回差：回到 low 与 low_clear 之间仍然是低电，不来回跳 */
    for (int i = 0; i < 20; i++) assert(feed(&b, AK_BATT_LOW_MV + 50, false) == AK_BATT_LOW);
    /* 刚好等于 low_clear 不算高于 */
    for (int i = 0; i < 20; i++) assert(feed(&b, AK_BATT_LOW_CLEAR_MV, false) == AK_BATT_LOW);
    /* 连续 confirm 次高于 low_clear 才退出；中间断一次要重新数 */
    for (unsigned i = 0; i + 1 < AK_BATT_CONFIRM; i++) assert(feed(&b, AK_BATT_LOW_CLEAR_MV + 100, false) == AK_BATT_LOW);
    assert(feed(&b, AK_BATT_LOW_MV + 50, false) == AK_BATT_LOW);
    for (unsigned i = 0; i + 1 < AK_BATT_CONFIRM; i++) assert(feed(&b, AK_BATT_LOW_CLEAR_MV + 100, false) == AK_BATT_LOW);
    assert(feed(&b, AK_BATT_LOW_CLEAR_MV + 100, false) == AK_BATT_OK && !b.low);

    /* 回归：从高电压突然掉到低电时，平滑值还停在 low_clear 之上，低电不能因此被立刻撤销 */
    ak_batt_init(&b, NULL);
    feed(&b, 4100, false);
    for (unsigned i = 0; i < AK_BATT_CONFIRM; i++) feed(&b, AK_BATT_LOW_MV - 10, false);
    assert(b.low && b.mv > AK_BATT_LOW_CLEAR_MV);
    assert(feed(&b, AK_BATT_LOW_MV + 50, false) == AK_BATT_LOW && b.mv > AK_BATT_LOW_CLEAR_MV);

    /* 关机保护：没插 USB 且连续 confirm 次低于 cutoff */
    ak_batt_init(&b, NULL);
    for (unsigned i = 0; i + 1 < AK_BATT_CONFIRM; i++) assert(feed(&b, AK_BATT_CUTOFF_MV - 20, false) != AK_BATT_CUTOFF);
    assert(feed(&b, AK_BATT_CUTOFF_MV - 20, false) == AK_BATT_CUTOFF);
    /* 刚好等于门限不算低于 */
    ak_batt_init(&b, NULL);
    for (int i = 0; i < 10; i++) assert(feed(&b, AK_BATT_CUTOFF_MV, false) == AK_BATT_LOW || i + 1 < (int)AK_BATT_CONFIRM);
    assert(b.level == AK_BATT_LOW);

    /* 插着 USB 时永远不触发关机，只报低电；拔掉后要重新数满 confirm 次 */
    ak_batt_init(&b, NULL);
    for (int i = 0; i < 50; i++) assert(feed(&b, AK_BATT_CUTOFF_MV - 100, true) != AK_BATT_CUTOFF);
    assert(b.level == AK_BATT_LOW && b.vbus);
    for (unsigned i = 0; i + 1 < AK_BATT_CONFIRM; i++) assert(feed(&b, AK_BATT_CUTOFF_MV - 100, false) == AK_BATT_LOW);
    assert(feed(&b, AK_BATT_CUTOFF_MV - 100, false) == AK_BATT_CUTOFF);
    /* 这时插上 USB：马上撤销 */
    assert(feed(&b, AK_BATT_CUTOFF_MV - 100, true) == AK_BATT_LOW);
}

static void absent(void)
{
    /* 没接电池或采样坏了（读数低于 absent_mv）：标为无效，不报低电，更不能进深睡 */
    ak_batt b; ak_batt_init(&b, NULL);
    for (int i = 0; i < 100; i++) {
        ak_batt_level l = feed(&b, 300, false);
        assert(l != AK_BATT_CUTOFF && l != AK_BATT_LOW);
    }
    assert(b.level == AK_BATT_ABSENT && !b.valid && !b.low && b.percent == 0);

    /* 正常运行中偶发一次掉零（confirm 次以内）：保持原来的判断 */
    ak_batt_init(&b, NULL);
    feed(&b, 3900, false);
    assert(feed(&b, 0, false) == AK_BATT_OK && b.valid && b.mv == 3900);
    assert(feed(&b, 3900, false) == AK_BATT_OK && b.absent_count == 0);
    /* 持续读不到：转为无效 */
    for (unsigned i = 0; i < AK_BATT_CONFIRM; i++) feed(&b, 0, false);
    assert(b.level == AK_BATT_ABSENT && !b.valid);
    /* 恢复后第一轮直接取读数，不被旧的平滑值拖住 */
    assert(feed(&b, 4000, false) == AK_BATT_OK && b.valid && b.mv == 4000);

    /* 平滑：阶跃 3900 → 3700，四分之一步长，逐步收敛且不越过目标 */
    ak_batt_init(&b, NULL);
    feed(&b, 3900, false);
    uint16_t prev = b.mv;
    for (int i = 0; i < 30; i++) { feed(&b, 3700, false); assert(b.mv <= prev && b.mv >= 3700); prev = b.mv; }
    assert(b.mv <= 3702 && b.last_mv == 3700);

    /* confirm = 0 的配置按 1 处理，不会永远不触发 */
    ak_batt_cfg c; ak_batt_default_cfg(&c); c.confirm = 0;
    ak_batt_init(&b, &c);
    assert(feed(&b, c.cutoff_mv - 1, false) == AK_BATT_CUTOFF);
}

int main(void)
{
    filter();
    convert();
    percent();
    low_and_cutoff();
    absent();
    puts("PASS 电量：去极值平均、分压与修正、百分比单调、低电确认与回差、关机保护（插 USB 不触发）、没接电池不误判");
    return 0;
}
