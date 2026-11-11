#ifndef AIKEY_BATTERY_H
#define AIKEY_BATTERY_H
/* 电量纯逻辑（AI 笔 P1）：不依赖 IDF，可在电脑端单元测试。
 *
 * 硬件：电池经 1M/1M 分压 + 100 nF 到 ADC1。源阻抗约 500 kΩ，单次采样不可信，
 *   所以每轮取多个样本，去掉高低两端后平均（ak_batt_filter），再乘分压比。
 * 充电由 TP4057 硬件完成，MCU 不知道“是否在充”，只知道 VBUS 是否存在。
 * 百分比只是按开路电压查表的粗略值：带载、充电中都会偏。
 *
 * 判定（阈值来自 board.json）：
 *   低电：连续 confirm 次读数低于 low_mv 进入；连续 confirm 次高于 low_clear_mv 才退出（回差防抖）。
 *     进出都看原始读数，不看平滑值：平滑值滞后，电压刚掉下来时它还停在高处，会把刚报的低电立刻撤掉。
 *   关机保护：没插 USB 且连续 confirm 次低于 cutoff_mv。插着 USB 时不触发。
 *   读数低于 absent_mv：认为没接电池或 ADC 不可信，标为无效，不触发低电和关机。 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum { AK_BATT_UNKNOWN = 0, AK_BATT_OK, AK_BATT_LOW, AK_BATT_CUTOFF, AK_BATT_ABSENT } ak_batt_level;

typedef struct {
    uint16_t div_milli;      /* 分压比 ×1000，1M/1M = 2000 */
    int16_t trim_mv;         /* 万用表标定后的修正量，加在电池电压上 */
    uint16_t low_mv, low_clear_mv, cutoff_mv, absent_mv;
    uint8_t confirm;
} ak_batt_cfg;

typedef struct {
    ak_batt_cfg cfg;
    uint16_t mv;             /* 平滑后的电池电压 */
    uint16_t last_mv;        /* 最近一轮读数 */
    uint16_t pin_mv;         /* 最近一轮 ADC 引脚电压 */
    uint16_t spread_mv;      /* 最近一轮样本的最大最小差（引脚侧），用来判断采样是否稳定 */
    uint8_t percent, level;
    uint8_t low_count, clear_count, cutoff_count, absent_count;
    bool valid, low, vbus;
} ak_batt;

void ak_batt_default_cfg(ak_batt_cfg *cfg);
/* cfg 为 NULL 时用默认值 */
void ak_batt_init(ak_batt *b, const ak_batt_cfg *cfg);
/* 就地排序，去掉最高、最低各 n/4 个后取平均；*spread 输出全部样本的最大最小差。n = 0 返回 0 */
uint16_t ak_batt_filter(uint16_t *samples, size_t n, uint16_t *spread);
uint16_t ak_batt_pin_to_mv(const ak_batt_cfg *cfg, uint16_t pin_mv);
/* 单节锂电开路电压 → 粗略百分比（3.30 V = 0，4.20 V = 100） */
uint8_t ak_batt_percent(uint16_t mv);
/* 喂入一轮滤波后的引脚电压，返回 ak_batt_level */
ak_batt_level ak_batt_update(ak_batt *b, uint16_t pin_mv, uint16_t spread_mv, bool vbus);
/* 协议 v1 状态帧里的 soc_q8：百分比 × 256 */
static inline uint16_t ak_batt_soc_q8(const ak_batt *b) { return (uint16_t)(b->percent * 256u); }
#endif
