#pragma once
/* 笔的外设服务：电量与 VBUS、振动、RGB 状态灯、笔尖压感。
 *
 * 逻辑在 aikey_core 的 battery.c / haptic.c / ledfx.c / tip.c（纯 C，电脑端有单元测试），
 * 硬件在 bsp_pen 的 bsp_battery / bsp_haptic / bsp_led / bsp_tip，这里只把两边接起来（笔尖那部分在 tip_svc.c）。
 * 所有函数只在主循环任务里调用，不加锁。主循环每 1–5 ms 调一次 pen_svc_poll。 */
#include <stdbool.h>
#include <stdint.h>
#include "battery.h"
#include "esp_err.h"
#include "tip.h"

/* 业务状态里和状态灯有关的部分，由各档位的主循环填 */
typedef struct { bool error, recording, mic_wait, calibrating, host; } pen_status_t;

/* 初始化三个外设并立刻读一次电量。单个外设失败不影响其余，结果用下面三个函数查 */
void pen_svc_init(uint32_t now_ms);
bool pen_svc_haptic_ok(void);
bool pen_svc_battery_ok(void);
bool pen_svc_led_ok(void);

/* 返回 true 表示电池到了关机门限且没插 USB：调用方收尾后应调用 bsp_power_deep_sleep(false) */
bool pen_svc_poll(uint32_t now_ms, const pen_status_t *status);

/* 按 board.json 的默认驱动方式振一次。录音中、冷却中或振动不可用时返回 false */
bool pen_haptic_play(uint8_t pattern, uint8_t strength, uint32_t now_ms);
void pen_haptic_stop(void);
bool pen_haptic_busy(void);

const ak_batt *pen_battery(void);
bool pen_vbus(void);
/* 一行启动日志：电池电压、百分比、VBUS */
void pen_svc_log_power(const char *tag);

/* 笔尖压感：当前状态（压力、落笔、基线、配置），以及“书写模式 1 且已落笔 = 鼠标左键应按下” */
const ak_tip *pen_tip(void);
bool pen_tip_click(void);

/* 配置通道 0x1A–0x1D 的入口，返回 AK_DCFG_* 结果码并写 16 字节状态（0x1D 是笔尖状态，其余是笔状态，格式见 devcfg.h） */
uint8_t pen_svc_config(uint8_t op, const uint8_t args[8], uint8_t status[16], uint32_t now_ms);
