#pragma once
/* 笔尖压感服务：把 aikey_core/tip.c（纯逻辑）接到 bsp_tip（霍尔供电 + ADC 采样任务）和 NVS。
 * 只在主循环任务里调用。由 pen_svc 统一初始化和轮询，各档位主程序只用下面的查询函数。 */
#include <stdbool.h>
#include <stdint.h>
#include "tip.h"

/* 读 NVS 里的配置（没有就用默认：模式关）；模式不是“关”时给霍尔上电并自动取零点。
 * 点亮档没有初始化 NVS，读不到配置时就是默认值 */
void tip_svc_init(void);
bool tip_svc_ok(void);
/* 喂入新样本，返回这一轮发生的事件 AK_TIP_EV_DOWN / UP / NONE */
uint8_t tip_svc_poll(uint32_t now_ms);
const ak_tip *tip_svc_state(void);
/* 书写模式 1 且已落笔：鼠标左键应当按下 */
bool tip_svc_click(void);
/* 配置通道 0x1D。args = 请求负载的前 8 个字节（已校验），返回 AK_DCFG_* 结果码并写 16 字节笔尖状态 */
uint8_t tip_svc_config(const uint8_t args[8], uint8_t status[AK_TIP_STATUS_SIZE]);
