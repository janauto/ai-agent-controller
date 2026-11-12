#include "bsp_battery.h"
#include "bsp_adc.h"
#include "bsp_pins.h"
#include "esp_log.h"

static const char *TAG = "bsp_batt";
static bsp_adc_chan_t s_chan;

esp_err_t bsp_battery_init(void)
{
    if (s_chan) return ESP_OK;
    esp_err_t err = bsp_adc_open(BSP_VBAT_ADC_CHANNEL, &s_chan);
    if (err != ESP_OK) return err;
    if (!bsp_adc_calibrated(s_chan)) ESP_LOGW(TAG, "ADC 没有校准数据：电池电压按线性估算，仅供参考");
    ESP_LOGI(TAG, "VBAT ADC1_CH%d GPIO%d，12 dB，校准%s", BSP_VBAT_ADC_CHANNEL, BSP_PIN_VBAT_ADC,
             bsp_adc_calibrated(s_chan) ? "可用" : "不可用");
    return ESP_OK;
}

bool bsp_battery_calibrated(void) { return bsp_adc_calibrated(s_chan); }

esp_err_t bsp_battery_sample(uint16_t *pin_mv, size_t n)
{
    return bsp_adc_read_mv(s_chan, pin_mv, n, true);
}
