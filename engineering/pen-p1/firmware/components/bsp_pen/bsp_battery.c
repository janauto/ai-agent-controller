#include "bsp_battery.h"
#include "bsp_pins.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"

static const char *TAG = "bsp_batt";
#define ATTEN ADC_ATTEN_DB_12
#define FULL_SCALE_MV 3100       /* 未校准时的线性估算量程 */

static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cal;
static bool s_cal_ok;

esp_err_t bsp_battery_init(void)
{
    if (s_adc) return ESP_OK;
    const adc_oneshot_unit_init_cfg_t unit = {.unit_id = ADC_UNIT_1, .ulp_mode = ADC_ULP_MODE_DISABLE};
    esp_err_t err = adc_oneshot_new_unit(&unit, &s_adc);
    if (err != ESP_OK) return err;
    const adc_oneshot_chan_cfg_t chan = {.atten = ATTEN, .bitwidth = ADC_BITWIDTH_DEFAULT};
    err = adc_oneshot_config_channel(s_adc, BSP_VBAT_ADC_CHANNEL, &chan);
    if (err != ESP_OK) return err;
    const adc_cali_curve_fitting_config_t cal = {
        .unit_id = ADC_UNIT_1, .chan = BSP_VBAT_ADC_CHANNEL, .atten = ATTEN, .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    s_cal_ok = adc_cali_create_scheme_curve_fitting(&cal, &s_cal) == ESP_OK;
    if (!s_cal_ok) ESP_LOGW(TAG, "ADC 没有校准数据：电池电压按线性估算，仅供参考");
    ESP_LOGI(TAG, "VBAT ADC1_CH%d GPIO%d，12 dB，校准%s", BSP_VBAT_ADC_CHANNEL, BSP_PIN_VBAT_ADC, s_cal_ok ? "可用" : "不可用");
    return ESP_OK;
}

bool bsp_battery_calibrated(void) { return s_cal_ok; }

static esp_err_t read_mv(uint16_t *mv)
{
    int raw = 0, v = 0;
    esp_err_t err = adc_oneshot_read(s_adc, BSP_VBAT_ADC_CHANNEL, &raw);
    if (err != ESP_OK) return err;
    if (s_cal_ok) {
        err = adc_cali_raw_to_voltage(s_cal, raw, &v);
        if (err != ESP_OK) return err;
    } else {
        v = raw * FULL_SCALE_MV / 4095;
    }
    *mv = (uint16_t)(v < 0 ? 0 : v);
    return ESP_OK;
}

esp_err_t bsp_battery_sample(uint16_t *pin_mv, size_t n)
{
    if (!s_adc) return ESP_ERR_INVALID_STATE;
    uint16_t discard;
    esp_err_t err = read_mv(&discard);
    for (size_t i = 0; err == ESP_OK && i < n; i++) err = read_mv(&pin_mv[i]);
    return err;
}
