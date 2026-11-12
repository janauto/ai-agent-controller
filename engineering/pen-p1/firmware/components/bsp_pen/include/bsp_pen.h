#pragma once
/* AI 笔 P1 板级支持包（L1）。只描述“这块板怎么接线、上电是什么状态”，不含器件协议。
 * 引脚来自 spec/board.json（tools/gen_board.py 生成 bsp_pins.h）。 */
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "esp_system.h"
#include "bsp_pins.h"

#ifdef __cplusplus
extern "C" {
#endif

/* app_main 第一行调用：功放关、马达关、霍尔断电、三路灯灭、I2S 线拉低；四个按键设为输入并开内部上拉
 * （板上没有外部上拉）；VBUS_DET、MIC_DOUT、IMU_INT 设为输入。可重复调用。 */
esp_err_t bsp_early_init(void);

/* 四键原始电平，按下为 1：bit0 L, bit1 R, bit2 V, bit3 S。未去抖。 */
uint8_t bsp_keys_raw(void);

/* GPIO7：VBUS 经 5.1k/10k 分压，高 = 插着 USB。未去抖。 */
bool bsp_vbus_present(void);

/* 校验 Flash 与 PSRAM 实际容量是否等于 board.json 声明值。 */
esp_err_t bsp_check_memory(uint32_t *flash_bytes, uint32_t *psram_bytes);

const char *bsp_reset_reason_str(esp_reset_reason_t reason);

#ifdef __cplusplus
}
#endif
