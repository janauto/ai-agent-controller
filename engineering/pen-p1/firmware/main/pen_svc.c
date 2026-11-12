#include "pen_svc.h"
#include <string.h>
#include "board_config.h"
#include "bsp_battery.h"
#include "bsp_haptic.h"
#include "bsp_led.h"
#include "bsp_pen.h"
#include "devcfg.h"
#include "esp_log.h"
#include "haptic.h"
#include "ledfx.h"
#include "tip_svc.h"

static const char *TAG = "pen";

#define VBUS_DEBOUNCE_MS 20u
#define LED_PERIOD_MS 10u
#define FULL_PERCENT 95u

static ak_batt s_batt;
static ak_haptic s_hap;
static ak_ledfx s_led;
static bool s_batt_ok, s_hap_ok, s_led_ok;
static bool s_vbus, s_vbus_raw, s_mic_busy, s_lra, s_was_low;
static uint8_t s_level, s_rgb[3];
static uint32_t s_vbus_changed_ms, s_last_batt_ms, s_last_led_ms;

static void sample_battery(void)
{
    uint16_t samples[BSP_VBAT_SAMPLES], spread = 0;
    if (bsp_battery_sample(samples, BSP_VBAT_SAMPLES) != ESP_OK) return;
    uint16_t pin = ak_batt_filter(samples, BSP_VBAT_SAMPLES, &spread);
    ak_batt_update(&s_batt, pin, spread, s_vbus);
}

void pen_svc_init(uint32_t now_ms)
{
    ak_batt_init(&s_batt, NULL);
    ak_haptic_init(&s_hap, NULL);
    ak_ledfx_init(&s_led, AK_LED_MAX_PERCENT, now_ms);
    s_lra = AK_HAPTIC_DEFAULT_LRA;
    s_vbus = s_vbus_raw = bsp_vbus_present();
    s_vbus_changed_ms = s_last_batt_ms = s_last_led_ms = now_ms;

    s_hap_ok = bsp_haptic_init() == ESP_OK;
    s_led_ok = bsp_led_init() == ESP_OK;
    s_batt_ok = bsp_battery_init() == ESP_OK;
    if (!s_hap_ok) ESP_LOGE(TAG, "振动初始化失败：马达保持关");
    if (!s_led_ok) ESP_LOGE(TAG, "状态灯初始化失败");
    if (!s_batt_ok) ESP_LOGE(TAG, "电量 ADC 初始化失败：不显示电量，也不做低电保护");
    else sample_battery();
    tip_svc_init();
}

bool pen_svc_haptic_ok(void) { return s_hap_ok; }
bool pen_svc_battery_ok(void) { return s_batt_ok; }
bool pen_svc_led_ok(void) { return s_led_ok; }
const ak_batt *pen_battery(void) { return &s_batt; }
bool pen_vbus(void) { return s_vbus; }
bool pen_haptic_busy(void) { return ak_haptic_active(&s_hap); }
const ak_tip *pen_tip(void) { return tip_svc_state(); }
bool pen_tip_click(void) { return tip_svc_click(); }

void pen_svc_log_power(const char *tag)
{
    if (s_batt.valid)
        ESP_LOGI(tag, "电池 %u mV 约 %u%% | VBUS %s | ADC 脚 %u mV 离散 %u mV%s", s_batt.mv, s_batt.percent,
                 s_vbus ? "存在" : "不存在", s_batt.pin_mv, s_batt.spread_mv, bsp_battery_calibrated() ? "" : "（未校准）");
    else
        ESP_LOGW(tag, "电池读数无效（ADC 脚 %u mV）| VBUS %s", s_batt.pin_mv, s_vbus ? "存在" : "不存在");
}

static bool start(uint8_t pattern, uint8_t strength, bool lra, uint32_t now_ms)
{
    if (!s_hap_ok || s_mic_busy) return false;   /* 录音时不振：马达噪声会进麦克风 */
    s_hap.cfg.kick_ms = lra ? 0 : AK_HAPTIC_ERM_KICK_MS;
    if (!ak_haptic_start(&s_hap, pattern, strength, now_ms)) return false;
    s_lra = lra;
    return true;
}

bool pen_haptic_play(uint8_t pattern, uint8_t strength, uint32_t now_ms)
{
    return start(pattern, strength, AK_HAPTIC_DEFAULT_LRA, now_ms);
}

void pen_haptic_stop(void)
{
    ak_haptic_stop(&s_hap);
    if (s_hap_ok && s_level) { s_level = 0; bsp_haptic_set(0, s_lra); }
}

bool pen_svc_poll(uint32_t now_ms, const pen_status_t *st)
{
    /* VBUS：去抖后才算数 */
    bool raw = bsp_vbus_present();
    if (raw != s_vbus_raw) { s_vbus_raw = raw; s_vbus_changed_ms = now_ms; }
    if (s_vbus != s_vbus_raw && now_ms - s_vbus_changed_ms >= VBUS_DEBOUNCE_MS) {
        s_vbus = s_vbus_raw;
        ESP_LOGI(TAG, "VBUS %s", s_vbus ? "插入" : "拔出");
    }

    /* 振动 */
    s_mic_busy = st->recording || st->mic_wait;
    if (s_mic_busy && ak_haptic_active(&s_hap)) ak_haptic_stop(&s_hap);

    /* 笔尖压感：落笔瞬间可选一次很短的振动（默认关） */
    if (tip_svc_poll(now_ms) == AK_TIP_EV_DOWN && tip_svc_state()->cfg.haptic) start(AK_HAP_TICK, 100, AK_HAPTIC_DEFAULT_LRA, now_ms);

    if (s_hap_ok) {
        uint8_t level = ak_haptic_poll(&s_hap, now_ms);
        if (level != s_level) { s_level = level; bsp_haptic_set(level, s_lra); }
    }

    /* 电量：马达转的时候电池电压会被拉低，等它停了再采 */
    bool sleep = false;
    if (s_batt_ok && now_ms - s_last_batt_ms >= AK_BATT_PERIOD_MS && !ak_haptic_active(&s_hap)) {
        s_last_batt_ms = now_ms;
        sample_battery();
        bool low = s_batt.level == AK_BATT_LOW || s_batt.level == AK_BATT_CUTOFF;
        if (low && !s_was_low) {
            ESP_LOGW(TAG, "电量低：%u mV", s_batt.mv);
            if (!s_vbus) start(AK_HAP_WARN, 100, AK_HAPTIC_DEFAULT_LRA, now_ms);
        }
        s_was_low = low;
        sleep = s_batt.level == AK_BATT_CUTOFF;
    }

    /* 状态灯 */
    if (s_led_ok && now_ms - s_last_led_ms >= LED_PERIOD_MS) {
        s_last_led_ms = now_ms;
        const ak_led_inputs in = {
            .error = st->error, .recording = st->recording, .mic_wait = st->mic_wait,
            .low_batt = s_batt.valid && s_batt.low, .vbus = s_vbus,
            .batt_full = s_batt.valid && s_batt.percent >= FULL_PERCENT,
            .calibrating = st->calibrating, .host = st->host,
        };
        ak_ledfx_update(&s_led, &in, now_ms, s_rgb);
        bsp_led_set(s_rgb);
    }
    return sleep;
}

static void encode_status(uint8_t st[16])
{
    memset(st, 0, 16);
    st[0] = (uint8_t)s_batt.mv; st[1] = (uint8_t)(s_batt.mv >> 8);
    st[2] = s_batt.percent;
    st[3] = (uint8_t)((s_batt.valid ? 1 : 0) | (s_vbus ? 2 : 0) | (s_batt.low ? 4 : 0) |
                      (s_batt.level == AK_BATT_CUTOFF ? 8 : 0) | (s_batt_ok && bsp_battery_calibrated() ? 16 : 0) |
                      (s_batt.level == AK_BATT_ABSENT ? 32 : 0));
    st[4] = (uint8_t)s_batt.pin_mv; st[5] = (uint8_t)(s_batt.pin_mv >> 8);
    st[6] = (uint8_t)s_batt.spread_mv; st[7] = (uint8_t)(s_batt.spread_mv >> 8);
    st[8] = (uint8_t)((ak_haptic_active(&s_hap) ? 1 : 0) | (s_hap.tripped ? 2 : 0) | (s_lra ? 4 : 0) |
                      (s_hap_ok && bsp_haptic_limit_fired() ? 8 : 0) | (s_hap_ok ? 16 : 0));
    st[9] = s_led.state;
    st[10] = s_led.force;
    st[11] = s_level;
    memcpy(st + 12, s_rgb, 3);
}

uint8_t pen_svc_config(uint8_t op, const uint8_t a[8], uint8_t status[16], uint32_t now_ms)
{
    uint8_t code = AK_DCFG_OK;
    if (op == AK_DCFG_TIP) return tip_svc_config(a, status);
    if (op == AK_DCFG_HAPTIC_TEST) {
        bool lra = a[2] == 0 ? AK_HAPTIC_DEFAULT_LRA : a[2] == 2;
        if (!s_hap_ok) code = AK_DCFG_UNAVAILABLE;
        else if (!start(a[0], a[1], lra, now_ms)) code = AK_DCFG_BUSY;   /* 录音中或冷却中 */
        else ESP_LOGI(TAG, "试振 样式 %u 强度 %u%% %s", a[0], a[1], lra ? "LRA" : "ERM");
    } else if (op == AK_DCFG_LED_SET) {
        uint32_t hold = (uint32_t)a[5] | (uint32_t)a[6] << 8;
        if (!s_led_ok) code = AK_DCFG_UNAVAILABLE;
        else if (a[0] == 1) ak_ledfx_force_state(&s_led, a[1], hold, now_ms);
        else if (a[0] == 2) ak_ledfx_force_rgb(&s_led, a + 2, hold, now_ms);
        else ak_ledfx_auto(&s_led);
    }
    encode_status(status);
    return code;
}
