#pragma once
/* 电源相关：电源开关是硬件拨动开关（控制稳压器使能），固件管不了开关机，
 * 这里只有“低电保护进深睡”这一条路。充电由 TP4057 硬件完成。 */
#include <stdbool.h>

/* 功放关、马达关、霍尔断电、灯灭。进深睡或出故障前调用 */
void bsp_power_safe_off(void);
/* 进深睡，不返回。插上 USB（VBUS_DET 变高）唤醒，唤醒后等同重新上电。
 * wake_on_voice_key = true 时另外允许按 V 键唤醒：按键没有外部上拉，深睡期间改用 RTC 上拉保持高电平。
 * 低电保护不要开按键唤醒，否则电池耗尽时会反复开机。 */
void bsp_power_deep_sleep(bool wake_on_voice_key) __attribute__((noreturn));
