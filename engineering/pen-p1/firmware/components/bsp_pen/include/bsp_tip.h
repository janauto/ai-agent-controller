#pragma once
/* 笔尖压感驱动：线性霍尔 DRV5055A3。
 *   HALL_PWR（GPIO41）高 = 由 GPIO 直接给霍尔供电（约 6 mA）；不书写时拉低断电。
 *   PRESS_ADC（GPIO1，ADC1_CH0）接霍尔输出，板上没有分压和滤波。
 * 供电后等 BSP_TIP_SETTLE_MS 再开始采样（手册上电时间典型约 175 µs）。
 * 采样在独立任务里做，约 200 Hz：每次连续读 BSP_TIP_OVERSAMPLE 个样本，去掉最高最低后平均。
 * 放在独立任务里是为了不占主循环的时间（主循环每毫秒发一帧鼠标报告）。
 * 这里只出毫伏数；基线、压力、落笔判断在 aikey_core/tip.c。 */
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

/* 配置 ADC 通道并建采样任务。初始化后霍尔保持断电 */
esp_err_t bsp_tip_init(void);
/* 开关霍尔供电。断电后不再产生样本 */
void bsp_tip_power(bool on);
/* 取走最新一个还没取过的样本。没有新样本返回 false。只在主循环任务里调用 */
bool bsp_tip_take(uint16_t *mv);
/* ADC 这一路有没有校准数据 */
bool bsp_tip_calibrated(void);
