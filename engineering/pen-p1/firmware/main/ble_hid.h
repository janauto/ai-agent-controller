#pragma once
/* BLE HID 鼠标（HID over GATT，NimBLE + IDF 自带的 esp_hid 组件）+ 电池服务 + 设备信息服务。
 * 仅编译通过，未在实物上验证：配对、重连、各系统的兼容性都还没测。
 *
 * 配对方式 Just Works（笔上没有屏幕和键盘），绑定信息存 NVS。
 * 报告：标准 3 键相对鼠标，4 字节（按键、dx、dy、滚轮），没有报告号。
 * 上位机的 v1 控制协议和配置通道只在 USB 上有，这里没有搬过来。 */
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

/* 需要先 nvs_flash_init()。成功后自动开始广播，断开后自动重新广播 */
esp_err_t ble_hid_init(const char *device_name, const char *serial);
/* 已连接且链路已加密：可以发报告 */
bool ble_hid_ready(void);
bool ble_hid_connected(void);
/* 发一帧鼠标报告。未就绪或发送失败返回 false，调用方应保留位移下次再发 */
bool ble_hid_mouse(uint8_t buttons, int8_t dx, int8_t dy);
/* 更新电池服务的电量百分比（0–100） */
void ble_hid_battery(uint8_t percent);
