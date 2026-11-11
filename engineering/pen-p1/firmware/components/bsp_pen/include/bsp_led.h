#pragma once
/* RGB 状态灯驱动：共阳，R/G/B 各经 220 Ω 接 GPIO38/39/40，GPIO 拉低点亮。
 * LEDC 输出取反，所以占空比 0 = 引脚恒高 = 灭。哪个颜色接哪个脚见 bsp_pins.h 的 BSP_LED_PIN_*。 */
#include <stdint.h>
#include "esp_err.h"

/* 初始化后三路全灭 */
esp_err_t bsp_led_init(void);
/* rgb：0–255（已含亮度上限）。数值没变时不动硬件 */
void bsp_led_set(const uint8_t rgb[3]);
