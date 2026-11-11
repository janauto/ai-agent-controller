/* 状态灯纯逻辑：优先级、各灯效的时序与颜色、亮度上限、强制显示与到期。 */
#include "ledfx.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static bool dark(const uint8_t c[3]) { return !c[0] && !c[1] && !c[2]; }

static void priority(void)
{
    ak_led_inputs in = {0};
    assert(ak_led_pick(&in) == AK_LED_IDLE);
    in.host = true;                         assert(ak_led_pick(&in) == AK_LED_HOST);
    in.vbus = true;                         assert(ak_led_pick(&in) == AK_LED_CHARGING);
    in.batt_full = true;                    assert(ak_led_pick(&in) == AK_LED_FULL);
    in.calibrating = true;                  assert(ak_led_pick(&in) == AK_LED_CALIBRATING);
    in.low_batt = true;                     assert(ak_led_pick(&in) == AK_LED_CALIBRATING);   /* 插着 USB 不报低电 */
    in.vbus = false;                        assert(ak_led_pick(&in) == AK_LED_LOW);
    in.error = true;                        assert(ak_led_pick(&in) == AK_LED_ERROR);
    in.mic_wait = true;                     assert(ak_led_pick(&in) == AK_LED_MIC_WAIT);
    in.recording = true;                    assert(ak_led_pick(&in) == AK_LED_RECORDING);

    /* 256 种输入组合：录音指示永远不被别的状态盖住；没在录音时绝不显示录音 */
    for (unsigned m = 0; m < 256; m++) {
        ak_led_inputs x = {m & 1, m & 2, m & 4, m & 8, m & 16, m & 32, m & 64, m & 128};
        ak_led_state s = ak_led_pick(&x);
        assert(s > AK_LED_OFF && s < AK_LED_COUNT);
        assert((s == AK_LED_RECORDING) == x.recording);
        if (!x.recording) assert((s == AK_LED_MIC_WAIT) == x.mic_wait);
        if (s == AK_LED_LOW) assert(!x.vbus);
        if (s == AK_LED_CHARGING || s == AK_LED_FULL) assert(x.vbus);
    }
}

static void effects(void)
{
    uint8_t c[3], d[3];
    /* 录音：红色常亮，任何相位都一样 */
    for (uint32_t t = 0; t < 5000; t += 7) { ak_led_render(AK_LED_RECORDING, t, c); assert(c[0] == 255 && !c[1] && !c[2]); }
    /* 等麦克风：红色 100 ms 亮 / 100 ms 灭，从“亮”开始 */
    for (uint32_t t = 0; t < 1000; t++) { ak_led_render(AK_LED_MIC_WAIT, t, c); assert(c[0] == (t % 200 < 100 ? 255 : 0) && !c[1] && !c[2]); }
    /* 低电：每 2 秒亮 200 ms */
    unsigned lit = 0;
    for (uint32_t t = 0; t < 2000; t++) { ak_led_render(AK_LED_LOW, t, c); if (!dark(c)) { lit++; assert(t < 200 && c[0] == 255 && !c[1] && !c[2]); } }
    assert(lit == 200);
    /* 故障：每秒两下，各 100 ms，含蓝色分量（和红色的录音、低电区分开） */
    lit = 0;
    for (uint32_t t = 0; t < 1000; t++) {
        ak_led_render(AK_LED_ERROR, t, c);
        bool on = t < 100 || (t >= 200 && t < 300);
        assert(dark(c) == !on);
        if (on) { lit++; assert(c[0] == 255 && c[1] == 0 && c[2] > 0); }
    }
    assert(lit == 200);
    /* 校准：白色 250 / 250 */
    for (uint32_t t = 0; t < 1000; t++) { ak_led_render(AK_LED_CALIBRATING, t, c); assert(c[0] == c[1] && c[1] == c[2] && c[0] == (t % 500 < 250 ? 255 : 0)); }
    /* 常亮类：不随时间变 */
    static const uint8_t steady[] = {AK_LED_HOST, AK_LED_FULL, AK_LED_OFF};
    for (unsigned i = 0; i < sizeof steady; i++) {
        ak_led_render(steady[i], 0, c);
        for (uint32_t t = 1; t < 5000; t += 13) { ak_led_render(steady[i], t, d); assert(!memcmp(c, d, 3)); }
    }
    ak_led_render(AK_LED_OFF, 123, c); assert(dark(c));
    ak_led_render(AK_LED_FULL, 0, c); assert(!c[0] && c[1] > 0 && !c[2]);
    ak_led_render(AK_LED_COUNT, 0, c); assert(dark(c));           /* 未知状态 = 灭 */
    ak_led_render(200, 0, c); assert(dark(c));

    /* 呼吸类：连续（相邻 1 ms 每通道最多变 2）、周期首尾相接、不全灭、有明显起伏 */
    static const struct { uint8_t state; uint32_t period; unsigned ch; } br[] = {{AK_LED_IDLE, 4000, 2}, {AK_LED_CHARGING, 2000, 0}};
    for (unsigned k = 0; k < 2; k++) {
        uint8_t lo = 255, hi = 0;
        ak_led_render(br[k].state, br[k].period - 1, d);
        for (uint32_t t = 0; t < br[k].period; t++) {
            ak_led_render(br[k].state, t, c);
            for (int i = 0; i < 3; i++) assert(abs((int)c[i] - (int)d[i]) <= 2);
            memcpy(d, c, 3);
            uint8_t v = c[br[k].ch];
            if (v < lo) lo = v;
            if (v > hi) hi = v;
        }
        assert(lo > 0 && lo < 32 && hi >= 250);
        ak_led_render(br[k].state, 0, c); ak_led_render(br[k].state, br[k].period, d); assert(!memcmp(c, d, 3));
        ak_led_render(br[k].state, br[k].period / 2, c); assert(c[br[k].ch] == hi);   /* 半周期处最亮 */
    }
    ak_led_render(AK_LED_CHARGING, 1000, c); assert(c[0] > c[1] && c[1] > 0 && !c[2]);   /* 橙色 */
}

static void machine(void)
{
    ak_ledfx fx; uint8_t c[3];
    ak_led_inputs in = {0};
    uint32_t now = 0xFFFFFE00u;                                   /* 跨过毫秒计数回绕 */
    ak_ledfx_init(&fx, 40, now);
    assert(fx.state == AK_LED_OFF && fx.max_percent == 40);

    /* 亮度上限：任何状态、任何时刻都不超过 255 × 40% */
    for (unsigned m = 0; m < 256; m++) {
        ak_led_inputs x = {m & 1, m & 2, m & 4, m & 8, m & 16, m & 32, m & 64, m & 128};
        for (int k = 0; k < 50; k++) { now += 37; ak_ledfx_update(&fx, &x, now, c); for (int i = 0; i < 3; i++) assert(c[i] <= 102); }
    }

    /* 换状态时相位归零：不管什么时候切到“等麦克风”，第一帧都是亮的 */
    for (uint32_t off = 0; off < 400; off += 37) {
        ak_ledfx_init(&fx, 100, now);
        ak_ledfx_update(&fx, &in, now, c);
        now += 1000 + off;
        in.mic_wait = true;
        ak_ledfx_update(&fx, &in, now, c);
        assert(fx.state == AK_LED_MIC_WAIT && fx.since_ms == now && c[0] == 255);
        ak_ledfx_update(&fx, &in, now + 150, c); assert(dark(c));
        ak_ledfx_update(&fx, &in, now + 250, c); assert(c[0] == 255);
        in.mic_wait = false; in.recording = true;                 /* 闸门打开：马上常亮 */
        ak_ledfx_update(&fx, &in, now + 260, c); assert(fx.state == AK_LED_RECORDING && c[0] == 255);
        in.recording = false;
        ak_ledfx_update(&fx, &in, now + 300, c); assert(fx.state == AK_LED_IDLE && !c[0]);
        now += 300;
    }
    /* 状态没变时相位不重置 */
    ak_ledfx_init(&fx, 100, now);
    in.mic_wait = true;
    ak_ledfx_update(&fx, &in, now, c);
    uint32_t since = fx.since_ms;
    for (int i = 1; i < 500; i++) ak_ledfx_update(&fx, &in, now + (uint32_t)i, c);
    assert(fx.since_ms == since);
    in.mic_wait = false;

    /* 强制状态：限时，到期回自动 */
    now += 1000;
    ak_ledfx_force_state(&fx, AK_LED_FULL, 300, now);
    ak_ledfx_update(&fx, &in, now, c); assert(fx.state == AK_LED_FULL && fx.force == 1 && c[1] > 0 && !c[0]);
    ak_ledfx_update(&fx, &in, now + 299, c); assert(fx.state == AK_LED_FULL);
    ak_ledfx_update(&fx, &in, now + 300, c); assert(fx.state == AK_LED_IDLE && fx.force == 0);
    /* 强制颜色：同样受亮度上限约束；不限时的要手动回自动 */
    ak_ledfx_init(&fx, 40, now);
    const uint8_t white[3] = {255, 255, 255};
    ak_ledfx_force_rgb(&fx, white, 0, now);
    for (uint32_t t = 0; t < 200000; t += 9973) { ak_ledfx_update(&fx, &in, now + t, c); assert(c[0] == 102 && c[1] == 102 && c[2] == 102 && fx.force == 2); }
    ak_ledfx_auto(&fx);
    ak_ledfx_update(&fx, &in, now, c); assert(fx.force == 0 && fx.state == AK_LED_IDLE);
    /* 强制期间真实状态照常被盖住，但到期后立即反映当前输入 */
    ak_ledfx_force_state(&fx, AK_LED_OFF, 100, now);
    in.recording = true;
    ak_ledfx_update(&fx, &in, now + 50, c); assert(dark(c));
    ak_ledfx_update(&fx, &in, now + 100, c); assert(fx.state == AK_LED_RECORDING && c[0] == 102);
    /* 越界的状态号按“灭”处理；亮度上限越界被夹住 */
    ak_ledfx_force_state(&fx, 200, 0, now); assert(fx.force_state == AK_LED_OFF);
    ak_ledfx_init(&fx, 0, now); assert(fx.max_percent == 1);
    ak_ledfx_init(&fx, 250, now); assert(fx.max_percent == 100);
}

int main(void)
{
    priority();
    effects();
    machine();
    puts("PASS 状态灯：优先级（录音指示不被覆盖）、闪烁与呼吸时序、亮度上限、换状态相位归零、强制显示与到期、毫秒回绕");
    return 0;
}
