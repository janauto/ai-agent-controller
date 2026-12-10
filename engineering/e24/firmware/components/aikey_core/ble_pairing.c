#include "ble_pairing.h"

static bool before_end(const ak_pairing *p, uint32_t now) { return (int32_t)(p->window_end_ms - now) > 0; }

void ak_pairing_tick(ak_pairing *p, uint32_t now)
{
    if (p->window && !before_end(p, now)) p->window = false;
}

static void open_window(ak_pairing *p, uint32_t now)
{
    p->window = true;
    p->window_end_ms = now + AK_PAIR_WINDOW_MS;
}

void ak_pairing_boot(ak_pairing *p, bool bonded, uint32_t now)
{
    p->bonded = bonded;
    p->window = false;
    p->window_end_ms = now;
    if (!bonded) open_window(p, now);
}

void ak_pairing_pair(ak_pairing *p, uint32_t now)
{
    p->bonded = false;
    open_window(p, now);
}

void ak_pairing_forget(ak_pairing *p)
{
    p->bonded = false;
    p->window = false;
}

uint32_t ak_pairing_remaining_ms(const ak_pairing *p, uint32_t now)
{
    return p->window && before_end(p, now) ? p->window_end_ms - now : 0;
}

ak_adv_mode ak_pairing_adv(const ak_pairing *p, bool connected, uint32_t now)
{
    if (connected) return AK_ADV_OFF;   /* 只开一个连接 */
    if (ak_pairing_remaining_ms(p, now)) return AK_ADV_PAIRING;
    return p->bonded ? AK_ADV_RECONNECT : AK_ADV_OFF;
}

bool ak_pairing_encrypted(ak_pairing *p, bool peer_bonded, uint32_t now)
{
    ak_pairing_tick(p, now);
    if (!peer_bonded) return false;   /* 没存下绑定：陌生电脑或不绑定的配对 */
    p->bonded = true;
    p->window = false;                /* 配上了就关窗口 */
    return true;
}

bool ak_pairing_may_replace(const ak_pairing *p, uint32_t now)
{
    return ak_pairing_remaining_ms(p, now) != 0;
}
