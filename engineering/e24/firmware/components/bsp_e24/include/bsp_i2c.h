#pragma once
/* E24 I2C 总线（GPIO8/9，外部 4.7k 上拉）。IDF 5.2 新驱动 i2c_master；不要与旧 i2c 驱动混用。 */
#include <stdbool.h>
#include <stdint.h>
#include "driver/i2c_master.h"
#include "esp_err.h"

esp_err_t bsp_i2c_init(void);
i2c_master_bus_handle_t bsp_i2c_bus(void);
esp_err_t bsp_i2c_add(uint8_t addr7, i2c_master_dev_handle_t *dev);
/* 只发地址看 ACK，不读写寄存器 */
bool bsp_i2c_probe(uint8_t addr7);

/* 建总线前的清总线结果：复位（EN）不会给 BMI270 断电，复位打断一次读取时从机可能一直拉低 SDA */
typedef struct {
    bool sda_low_before;   /* 清之前 SDA 被拉低 */
    bool scl_low_before;   /* 清之前 SCL 被拉低（多半是短路或焊接问题，时钟救不了） */
    int clocks;            /* 打了几个时钟 SDA 才放开 */
    bool sda_high_after;
    bool scl_high_after;
} bsp_i2c_recovery_t;
const bsp_i2c_recovery_t *bsp_i2c_recovery(void);
/* 已建好的总线再清一次（IMU 初始化重试前用） */
esp_err_t bsp_i2c_reset_bus(void);
