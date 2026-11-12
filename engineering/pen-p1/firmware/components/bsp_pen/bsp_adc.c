#include "bsp_adc.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

#define ATTEN ADC_ATTEN_DB_12
#define FULL_SCALE_MV 3100       /* 未校准时的线性估算量程 */
#define MAX_CHANNELS 2

struct bsp_adc_chan { adc_channel_t channel; adc_cali_handle_t cal; bool cal_ok, used; };

static adc_oneshot_unit_handle_t s_unit;
static SemaphoreHandle_t s_lock;
static struct bsp_adc_chan s_chans[MAX_CHANNELS];

esp_err_t bsp_adc_open(int adc1_channel, bsp_adc_chan_t *out)
{
    if (!s_lock) {
        s_lock = xSemaphoreCreateMutex();
        if (!s_lock) return ESP_ERR_NO_MEM;
    }
    if (!s_unit) {
        const adc_oneshot_unit_init_cfg_t unit = {.unit_id = ADC_UNIT_1, .ulp_mode = ADC_ULP_MODE_DISABLE};
        esp_err_t err = adc_oneshot_new_unit(&unit, &s_unit);
        if (err != ESP_OK) return err;
    }
    struct bsp_adc_chan *c = NULL;
    for (int i = 0; i < MAX_CHANNELS; i++) {
        if (s_chans[i].used && s_chans[i].channel == (adc_channel_t)adc1_channel) { *out = &s_chans[i]; return ESP_OK; }
        if (!s_chans[i].used && !c) c = &s_chans[i];
    }
    if (!c) return ESP_ERR_NO_MEM;
    const adc_oneshot_chan_cfg_t cfg = {.atten = ATTEN, .bitwidth = ADC_BITWIDTH_DEFAULT};
    esp_err_t err = adc_oneshot_config_channel(s_unit, (adc_channel_t)adc1_channel, &cfg);
    if (err != ESP_OK) return err;
    const adc_cali_curve_fitting_config_t cal = {
        .unit_id = ADC_UNIT_1, .chan = (adc_channel_t)adc1_channel, .atten = ATTEN, .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    c->channel = (adc_channel_t)adc1_channel;
    c->cal_ok = adc_cali_create_scheme_curve_fitting(&cal, &c->cal) == ESP_OK;
    c->used = true;
    *out = c;
    return ESP_OK;
}

bool bsp_adc_calibrated(bsp_adc_chan_t chan) { return chan && chan->cal_ok; }

static esp_err_t read_one(bsp_adc_chan_t c, uint16_t *mv)
{
    int raw = 0, v = 0;
    esp_err_t err = adc_oneshot_read(s_unit, c->channel, &raw);
    if (err != ESP_OK) return err;
    if (c->cal_ok) {
        err = adc_cali_raw_to_voltage(c->cal, raw, &v);
        if (err != ESP_OK) return err;
    } else {
        v = raw * FULL_SCALE_MV / 4095;
    }
    *mv = (uint16_t)(v < 0 ? 0 : v);
    return ESP_OK;
}

esp_err_t bsp_adc_read_mv(bsp_adc_chan_t chan, uint16_t *mv, size_t n, bool discard_first)
{
    if (!chan || !s_unit) return ESP_ERR_INVALID_STATE;
    xSemaphoreTake(s_lock, portMAX_DELAY);
    uint16_t discard;
    esp_err_t err = discard_first ? read_one(chan, &discard) : ESP_OK;
    for (size_t i = 0; err == ESP_OK && i < n; i++) err = read_one(chan, &mv[i]);
    xSemaphoreGive(s_lock);
    return err;
}
