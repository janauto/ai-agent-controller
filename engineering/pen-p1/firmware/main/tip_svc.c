#include "tip_svc.h"
#include <stddef.h>
#include "bsp_tip.h"
#include "devcfg.h"
#include "esp_log.h"
#include "ptr_store.h"

static const char *TAG = "tip";
static const char *const MODE_NAME[AK_TIP_MODE_COUNT] = {"关", "落笔即左键", "只上报"};

static ak_tip s_tip;
static bool s_ok, s_was_zeroed;
static uint8_t s_pending;     /* 供电、取零、改配置时产生的抬笔事件，下一次轮询交出去 */

/* 模式不是“关”才给霍尔供电（约 6 mA）；断电时逻辑状态同步回到未取零 */
static void apply_power(void)
{
    bool on = s_ok && s_tip.cfg.mode != AK_TIP_OFF;
    bsp_tip_power(on);
    if (ak_tip_power(&s_tip, on) == AK_TIP_EV_UP) s_pending = AK_TIP_EV_UP;
    if (!on) s_was_zeroed = false;
}

void tip_svc_init(void)
{
    ak_tip_cfg cfg;
    bool stored = tip_store_load(&cfg);
    ak_tip_init(&s_tip, stored ? &cfg : NULL);
    s_ok = bsp_tip_init() == ESP_OK;
    if (!s_ok) ESP_LOGE(TAG, "笔尖压感初始化失败：书写模式不可用");
    ESP_LOGI(TAG, "书写模式 %s（%s）门限 %u/%u 量程 %u mV", MODE_NAME[s_tip.cfg.mode], stored ? "NVS" : "默认",
             s_tip.cfg.down, s_tip.cfg.up, s_tip.cfg.full_scale_mv);
    apply_power();
}

bool tip_svc_ok(void) { return s_ok; }
const ak_tip *tip_svc_state(void) { return &s_tip; }
bool tip_svc_click(void) { return s_tip.cfg.mode == AK_TIP_CLICK && s_tip.down; }

uint8_t tip_svc_poll(uint32_t now_ms)
{
    uint8_t event = s_pending;
    s_pending = AK_TIP_EV_NONE;
    uint16_t mv;
    if (bsp_tip_take(&mv)) {
        uint8_t e = ak_tip_feed(&s_tip, mv, now_ms);
        if (e != AK_TIP_EV_NONE) event = e;
        if (s_tip.zeroed && !s_was_zeroed) ESP_LOGI(TAG, "笔尖零点 %u mV", ak_tip_baseline_mv(&s_tip));
        s_was_zeroed = s_tip.zeroed;
    }
    return event;
}

uint8_t tip_svc_config(const uint8_t a[8], uint8_t status[AK_TIP_STATUS_SIZE])
{
    uint8_t code = AK_DCFG_OK, event = AK_TIP_EV_NONE;
    ak_tip_cfg cfg = s_tip.cfg;
    switch (a[0]) {
    case AK_TIP_SUB_ZERO:
        if (!ak_tip_zero(&s_tip, &event)) code = AK_DCFG_UNAVAILABLE;   /* 模式关着，霍尔没供电 */
        else { s_was_zeroed = false; ESP_LOGI(TAG, "重新取零点：请让笔尖悬空约 0.3 s"); }
        break;
    case AK_TIP_SUB_LEVELS:
        cfg.down = (uint16_t)(a[2] | a[3] << 8);
        cfg.up = (uint16_t)(a[4] | a[5] << 8);
        cfg.full_scale_mv = (uint16_t)(a[6] | a[7] << 8);
        if (!ak_tip_set_cfg(&s_tip, &cfg)) code = AK_DCFG_VALUE;
        break;
    case AK_TIP_SUB_MODE:
        if (a[1] != AK_TIP_OFF && !s_ok) { code = AK_DCFG_UNAVAILABLE; break; }
        cfg.mode = a[1];
        cfg.haptic = a[2] & 1;
        if (!ak_tip_set_cfg(&s_tip, &cfg)) { code = AK_DCFG_VALUE; break; }
        apply_power();
        ESP_LOGI(TAG, "书写模式 %s%s", MODE_NAME[cfg.mode], cfg.haptic ? "，落笔振动开" : "");
        break;
    case AK_TIP_SUB_SAVE:
        if (!tip_store_save(&s_tip.cfg)) code = AK_DCFG_STORAGE;
        break;
    default:
        break;
    }
    if (event == AK_TIP_EV_UP) s_pending = AK_TIP_EV_UP;
    ak_tip_status(&s_tip, s_ok, status);
    return code;
}
