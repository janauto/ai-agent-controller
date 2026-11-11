#include "ledfx.h"
#include <string.h>

ak_led_state ak_led_pick(const ak_led_inputs *in)
{
    if (in->recording) return AK_LED_RECORDING;
    if (in->mic_wait) return AK_LED_MIC_WAIT;
    if (in->error) return AK_LED_ERROR;
    if (in->low_batt && !in->vbus) return AK_LED_LOW;
    if (in->calibrating) return AK_LED_CALIBRATING;
    if (in->vbus) return in->batt_full ? AK_LED_FULL : AK_LED_CHARGING;
    if (in->host) return AK_LED_HOST;
    return AK_LED_IDLE;
}

/* 呼吸：三角波平方（低亮度段变化更细），最低保留约 8% 不全灭。返回 0–255 */
static uint8_t breathe(uint32_t phase_ms, uint32_t period_ms)
{
    uint32_t p = phase_ms % period_ms, half = period_ms / 2;
    uint32_t tri = p < half ? p * 255u / half : (period_ms - p) * 255u / half;
    return (uint8_t)(20u + tri * tri / 255u * 235u / 255u);
}

static void set(uint8_t rgb[3], uint8_t r, uint8_t g, uint8_t b, uint8_t level)
{
    rgb[0] = (uint8_t)((unsigned)r * level / 255u);
    rgb[1] = (uint8_t)((unsigned)g * level / 255u);
    rgb[2] = (uint8_t)((unsigned)b * level / 255u);
}

void ak_led_render(uint8_t state, uint32_t t, uint8_t rgb[3])
{
    switch (state) {
    case AK_LED_IDLE:        set(rgb, 0, 80, 255, breathe(t, 4000)); break;
    case AK_LED_HOST:        set(rgb, 0, 200, 255, 128); break;
    case AK_LED_FULL:        set(rgb, 0, 255, 0, 128); break;
    case AK_LED_CHARGING:    set(rgb, 255, 90, 0, breathe(t, 2000)); break;
    case AK_LED_CALIBRATING: set(rgb, 255, 255, 255, t % 500 < 250 ? 255 : 0); break;
    case AK_LED_LOW:         set(rgb, 255, 0, 0, t % 2000 < 200 ? 255 : 0); break;
    case AK_LED_ERROR: {     /* 每秒两下：亮 100 灭 100 亮 100 灭 700 */
        uint32_t p = t % 1000;
        set(rgb, 255, 0, 160, (p < 100 || (p >= 200 && p < 300)) ? 255 : 0);
        break;
    }
    case AK_LED_MIC_WAIT:    set(rgb, 255, 0, 0, t % 200 < 100 ? 255 : 0); break;
    case AK_LED_RECORDING:   set(rgb, 255, 0, 0, 255); break;
    default:                 set(rgb, 0, 0, 0, 0); break;
    }
}

void ak_ledfx_init(ak_ledfx *fx, uint8_t max_percent, uint32_t now_ms)
{
    memset(fx, 0, sizeof *fx);
    fx->max_percent = max_percent < 1 ? 1 : (max_percent > 100 ? 100 : max_percent);
    fx->state = AK_LED_OFF;
    fx->since_ms = now_ms;
}

static void force(ak_ledfx *fx, uint8_t kind, uint32_t hold_ms, uint32_t now_ms)
{
    fx->force = kind;
    fx->force_timed = hold_ms != 0;
    fx->force_until_ms = now_ms + hold_ms;
}

void ak_ledfx_force_state(ak_ledfx *fx, uint8_t state, uint32_t hold_ms, uint32_t now_ms)
{
    fx->force_state = state < AK_LED_COUNT ? state : AK_LED_OFF;
    force(fx, 1, hold_ms, now_ms);
}

void ak_ledfx_force_rgb(ak_ledfx *fx, const uint8_t rgb[3], uint32_t hold_ms, uint32_t now_ms)
{
    memcpy(fx->force_rgb, rgb, 3);
    force(fx, 2, hold_ms, now_ms);
}

void ak_ledfx_auto(ak_ledfx *fx) { fx->force = 0; }

void ak_ledfx_update(ak_ledfx *fx, const ak_led_inputs *in, uint32_t now_ms, uint8_t rgb[3])
{
    /* 到期判断用差值的符号，毫秒计数回绕时也成立 */
    if (fx->force && fx->force_timed && (int32_t)(now_ms - fx->force_until_ms) >= 0) fx->force = 0;

    if (fx->force == 2) {
        memcpy(rgb, fx->force_rgb, 3);
    } else {
        uint8_t want = fx->force == 1 ? fx->force_state : (uint8_t)ak_led_pick(in);
        if (want != fx->state) { fx->state = want; fx->since_ms = now_ms; }   /* 换状态时相位归零：闪烁类从“亮”开始 */
        ak_led_render(fx->state, now_ms - fx->since_ms, rgb);
    }
    for (unsigned i = 0; i < 3; i++) rgb[i] = (uint8_t)((unsigned)rgb[i] * fx->max_percent / 100u);
}
