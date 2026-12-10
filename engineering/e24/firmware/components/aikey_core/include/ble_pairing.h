#ifndef AIKEY_BLE_PAIRING_H
#define AIKEY_BLE_PAIRING_H
/* 蓝牙配对规则（纯逻辑，可在电脑上单测；协议栈调用在 main/ble_link.c）。
 *
 *   - 只记一台电脑。JustWorks + LE Secure Connections，不做 MITM（手柄没有屏幕和键盘）。
 *   - 未配对开机：自动开 120 s 配对窗口（可被搜索）；过了窗口就停止广播。
 *   - 配对新电脑（USB 配置 op 0x1B）：调用方先清掉旧配对，再开 120 s 窗口。
 *   - 清除配对（op 0x1C）：清掉、关窗口、停止广播。
 *   - 已配对：可连接但不可被搜索，只留这台电脑；陌生电脑的新绑定存不进去（存储满且窗口关着），
 *     加密完成后发现它不在绑定里就断开。
 * 时间是毫秒，允许回绕。 */
#include <stdbool.h>
#include <stdint.h>

#define AK_PAIR_WINDOW_MS 120000u

typedef enum { AK_ADV_OFF = 0, AK_ADV_RECONNECT, AK_ADV_PAIRING } ak_adv_mode;
typedef struct { bool bonded, window; uint32_t window_end_ms; } ak_pairing;

void ak_pairing_boot(ak_pairing *p, bool bonded, uint32_t now_ms);
void ak_pairing_pair(ak_pairing *p, uint32_t now_ms);     /* 旧配对已清：开窗口 */
void ak_pairing_forget(ak_pairing *p);                    /* 配对已清：关窗口 */
void ak_pairing_tick(ak_pairing *p, uint32_t now_ms);     /* 窗口到时关掉 */
uint32_t ak_pairing_remaining_ms(const ak_pairing *p, uint32_t now_ms);
ak_adv_mode ak_pairing_adv(const ak_pairing *p, bool connected, uint32_t now_ms);
/* 加密完成。peer_bonded：存储里有这台电脑的绑定。返回 false 表示要断开；配对成功时关窗口。 */
bool ak_pairing_encrypted(ak_pairing *p, bool peer_bonded, uint32_t now_ms);
/* 写新绑定时存储满了：只有窗口开着才允许挤掉旧绑定 */
bool ak_pairing_may_replace(const ak_pairing *p, uint32_t now_ms);
#endif
