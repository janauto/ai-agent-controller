#include "bsp_power.h"
#include "bsp_haptic.h"
#include "bsp_led.h"
#include "bsp_pins.h"
#include "bsp_tip.h"
#include "driver/gpio.h"
#include "driver/rtc_io.h"
#include "esp_sleep.h"

void bsp_power_safe_off(void)
{
    static const uint8_t off[3] = {0, 0, 0};
    bsp_haptic_set(0, false);
    bsp_tip_power(false);
    gpio_set_level(BSP_PIN_AMP_EN, 0);
    bsp_led_set(off);
}

void bsp_power_deep_sleep(bool wake_on_voice_key)
{
    bsp_power_safe_off();
    esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
    /* VBUS_DET 有板上 10k 下拉，不需要内部上下拉 */
    rtc_gpio_pullup_dis(BSP_PIN_VBUS_DET);
    rtc_gpio_pulldown_dis(BSP_PIN_VBUS_DET);
    esp_sleep_enable_ext1_wakeup(1ULL << BSP_PIN_VBUS_DET, ESP_EXT1_WAKEUP_ANY_HIGH);
    if (wake_on_voice_key) {
        rtc_gpio_pullup_en(BSP_PIN_KEY_V);
        rtc_gpio_pulldown_dis(BSP_PIN_KEY_V);
        esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);   /* RTC 上拉要靠这个电源域 */
        esp_sleep_enable_ext0_wakeup(BSP_PIN_KEY_V, 0);
    }
    /* 深睡后数字脚失去驱动：AMP_EN、MOTOR_EN 由板上 100k 下拉保持关，LED 高阻不亮，霍尔没有供电 */
    esp_deep_sleep_start();
}
