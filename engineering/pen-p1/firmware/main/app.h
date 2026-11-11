#pragma once
void app_bringup(void);       /* 点亮档：GPIO / ADC / LEDC，日志走 USB-Serial-JTAG */
void app_link(void);          /* 联调档：TinyUSB 复合设备 + BMI270 指向 + 音频 */
void app_ble(void);           /* 无线档：BLE HID 鼠标 + 电池服务（仅编译通过，未实测） */
void app_report_identity(void);
