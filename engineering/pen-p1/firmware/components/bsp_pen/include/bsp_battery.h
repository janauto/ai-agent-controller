#pragma once
/* 电池电压采样：ADC1_CH8（GPIO9），电池经 1M/1M 分压 + 100 nF。
 * 这里只负责把 ADC 读成引脚毫伏；滤波、分压换算、阈值判断在 aikey_core/battery.c（可在电脑端测试）。 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

/* oneshot + 曲线拟合校准，12 dB 衰减（量程约 0–3.1 V，满电时引脚约 2.1 V）。ADC1 单元与笔尖霍尔共用，见 bsp_adc.h。 */
esp_err_t bsp_battery_init(void);
/* 芯片 eFuse 里有校准数据时为 true；否则按满量程线性估算，误差可到 ±10% */
bool bsp_battery_calibrated(void);
/* 连续采 n 个样本，写入引脚电压（mV）。先丢弃一次读数。 */
esp_err_t bsp_battery_sample(uint16_t *pin_mv, size_t n);
