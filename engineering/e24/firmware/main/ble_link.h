#pragma once
/* 蓝牙无线（蓝牙档 CONFIG_E24_BLE）：NimBLE HID over GATT。
 *
 *   报告描述符与 USB 同一份字节：报告 1 = 标准鼠标（5 字节），2 = 32 字节控制/状态，3 = 32 字节配置通道。
 *   设备信息服务的 PnP ID 填 USB-IF / 0xCAFE / 0x4031，电脑上看到的 VID/PID 与 USB 相同。
 *   蓝牙名 AIKEY-xxxxxx（Wi-Fi STA MAC 后 3 字节 = USB 序列号后 6 位）。
 *   JustWorks + LE Secure Connections，不做 MITM；只存一台电脑；配对规则见 aikey_core/ble_pairing.h。
 *
 * 链路选择不在这里：link_app.c 用 link_policy 决定 USB 还是蓝牙，再用 ble_link_set_active 告诉本模块。
 * 不活跃时连接保留，但不发任何通知、不收控制与配置写入。 */
#include <stdbool.h>
#include <stdint.h>
#include "devcfg.h"
#include "esp_err.h"
#include "protocol.h"

esp_err_t ble_link_init(void);
/* 已连上、已加密、确认是配过对的那台电脑、电脑没挂起 */
bool ble_link_connected(void);
/* 连接代号：连上、断开、加密、订阅变化、电脑挂起/恢复时加一；link_policy 据此重新交接 */
uint32_t ble_link_generation(void);
void ble_link_set_active(bool active);
bool ble_link_ready(void);                  /* 活跃、已连接、有发送缓冲 */
bool ble_link_mouse(uint8_t buttons, int8_t x, int8_t y);
bool ble_link_state(const uint8_t packet[AK_WIRE_SIZE]);
bool ble_link_config_reply(const uint8_t packet[32]);
bool ble_link_pop_command(ak_wire_command *out);
bool ble_link_pop_config(uint8_t out[32]);
bool ble_link_take_overflow(void);
void ble_link_flush(void);
/* 配置通道 op 0x1A 读状态 / 0x1B 配对新电脑 / 0x1C 清除配对。填 *status（link 字段由调用方填），返回 AK_DCFG_* */
uint8_t ble_link_config(uint8_t op, ak_ble_status *status);
