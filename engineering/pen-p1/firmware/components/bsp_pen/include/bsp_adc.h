#pragma once
/* ADC1 公共部分。电池电压（ADC1_CH8）和笔尖霍尔（ADC1_CH0）共用同一个 ADC1 单元：
 * 单元只创建一次；两路可能在不同任务里读（电量在主循环，笔尖在采样任务），所以一次突发读取用互斥锁包住。
 * IDF 的 adc_oneshot_read 在单元被占用时不等待、直接返回超时，不加这把锁就会偶发读失败。 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

typedef struct bsp_adc_chan *bsp_adc_chan_t;

/* 配置一路：12 dB 衰减（量程约 0–3.1 V）+ 曲线拟合校准。首次调用时创建 ADC1 单元。可在任意任务里调用一次 */
esp_err_t bsp_adc_open(int adc1_channel, bsp_adc_chan_t *out);
/* 这一路有没有用上芯片 eFuse 里的校准数据；没有时按满量程线性估算 */
bool bsp_adc_calibrated(bsp_adc_chan_t chan);
/* 连续读 n 个样本（毫伏）。discard_first：先丢弃一次读数。整段持有互斥锁 */
esp_err_t bsp_adc_read_mv(bsp_adc_chan_t chan, uint16_t *mv, size_t n, bool discard_first);
