#include "bsp_led.h"
#include <stdbool.h>
#include <string.h>
#include "bsp_pins.h"
#include "driver/ledc.h"
#include "esp_log.h"

static const char *TAG = "bsp_led";
#define MODE LEDC_LOW_SPEED_MODE
#define TIMER LEDC_TIMER_0
#define RESOLUTION LEDC_TIMER_12_BIT
#define DUTY_MAX 4095u

static const int s_pins[3] = {BSP_LED_PIN_RED, BSP_LED_PIN_GREEN, BSP_LED_PIN_BLUE};
static uint8_t s_last[3];
static bool s_ready;

esp_err_t bsp_led_init(void)
{
    if (s_ready) return ESP_OK;
    const ledc_timer_config_t timer = {
        .speed_mode = MODE, .duty_resolution = RESOLUTION, .timer_num = TIMER,
        .freq_hz = BSP_LED_PWM_HZ, .clk_cfg = LEDC_USE_APB_CLK,
    };
    esp_err_t err = ledc_timer_config(&timer);
    if (err != ESP_OK) return err;
    for (int i = 0; i < 3; i++) {
        const ledc_channel_config_t ch = {
            .gpio_num = s_pins[i], .speed_mode = MODE, .channel = (ledc_channel_t)(LEDC_CHANNEL_0 + i),
            .intr_type = LEDC_INTR_DISABLE, .timer_sel = TIMER, .duty = 0, .hpoint = 0,
            .flags.output_invert = 1,   /* 低有效：占空比 0 → 引脚恒高 → 灭 */
        };
        err = ledc_channel_config(&ch);
        if (err != ESP_OK) return err;
    }
    memset(s_last, 0, sizeof s_last);
    s_ready = true;
    ESP_LOGI(TAG, "状态灯 R=GPIO%d G=GPIO%d B=GPIO%d，%u Hz PWM，低有效，当前灭",
             s_pins[0], s_pins[1], s_pins[2], (unsigned)BSP_LED_PWM_HZ);
    return ESP_OK;
}

void bsp_led_set(const uint8_t rgb[3])
{
    if (!s_ready) return;
    for (int i = 0; i < 3; i++) {
        if (rgb[i] == s_last[i]) continue;
        s_last[i] = rgb[i];
        ledc_set_duty(MODE, (ledc_channel_t)(LEDC_CHANNEL_0 + i), (uint32_t)rgb[i] * DUTY_MAX / 255u);
        ledc_update_duty(MODE, (ledc_channel_t)(LEDC_CHANNEL_0 + i));
    }
}
