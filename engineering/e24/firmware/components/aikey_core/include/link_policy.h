#ifndef AIKEY_LINK_POLICY_H
#define AIKEY_LINK_POLICY_H
/* USB / 蓝牙选哪条链路（移植自 REV A core/link_policy.c，逻辑不变，只加了 ak_ 前缀）。
 *
 *   USB 已枚举                      → USB
 *   USB 插着电脑但电脑睡了（挂起）  → 无：不偷偷转到蓝牙
 *   USB 没枚举，蓝牙已连上并加密    → 蓝牙
 *   其他                            → 无
 *
 * 换链路（或蓝牙那边的连接代号变了：重连、加密、订阅、电脑挂起）时：先回调 before，
 * 再释放所有输入、轮换会话号（ak_disconnect）。调用方收到 true 后要清空各链路队列。 */
#include "controller.h"

typedef enum { AK_LINK_NONE = 0, AK_LINK_USB = 1, AK_LINK_BLE = 2 } ak_link;
typedef struct { bool usb_mounted, usb_suspended, ble_connected; uint32_t ble_generation; } ak_link_inputs;
typedef struct { ak_link active; uint32_t ble_generation; } ak_link_policy;
typedef void (*ak_before_handoff)(void *context, ak_link old_link, ak_link new_link);

ak_link ak_link_select(ak_link_inputs inputs);
/* 返回 true 表示链路换了（或蓝牙连接代号变了），会话号已轮换 */
bool ak_link_update(ak_link_policy *p, ak_controller *c, ak_link_inputs inputs, uint8_t raw_keys, uint32_t now_ms,
                    ak_before_handoff before, void *context);
#endif
