/* 蓝牙配对规则：未配对开机开 120 s 窗口；只记一台；窗口外陌生电脑留不下；时间回绕 */
#include "ble_pairing.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    ak_pairing p;

    /* 未配对开机：窗口 120 s，可被搜索 */
    ak_pairing_boot(&p, false, 1000);
    assert(p.window && !p.bonded);
    assert(ak_pairing_remaining_ms(&p, 1000) == AK_PAIR_WINDOW_MS);
    assert(ak_pairing_adv(&p, false, 1000) == AK_ADV_PAIRING);
    assert(ak_pairing_adv(&p, true, 1000) == AK_ADV_OFF);          /* 连着就不广播 */
    assert(ak_pairing_may_replace(&p, 2000));
    /* 到点：关窗口，停止广播 */
    assert(ak_pairing_remaining_ms(&p, 1000 + AK_PAIR_WINDOW_MS) == 0);
    assert(ak_pairing_adv(&p, false, 1000 + AK_PAIR_WINDOW_MS) == AK_ADV_OFF);
    ak_pairing_tick(&p, 1000 + AK_PAIR_WINDOW_MS);
    assert(!p.window && !ak_pairing_may_replace(&p, 1000 + AK_PAIR_WINDOW_MS));
    /* 窗口外有人加密但没存下绑定：断开 */
    assert(!ak_pairing_encrypted(&p, false, 200000));

    /* 已配对开机：不开窗口，只等这台电脑回连 */
    ak_pairing_boot(&p, true, 5);
    assert(!p.window && p.bonded);
    assert(ak_pairing_adv(&p, false, 10) == AK_ADV_RECONNECT);
    assert(ak_pairing_encrypted(&p, true, 10));                    /* 这台电脑回连 */
    assert(!ak_pairing_encrypted(&p, false, 10));                  /* 陌生电脑：存储满且窗口关着，存不下 */
    assert(!ak_pairing_may_replace(&p, 10));
    assert(p.bonded);

    /* 配对新电脑：旧配对已清，开窗口；新电脑配上就关窗口 */
    ak_pairing_pair(&p, 50000);
    assert(p.window && !p.bonded && ak_pairing_adv(&p, false, 50001) == AK_ADV_PAIRING);
    assert(ak_pairing_encrypted(&p, true, 60000));
    assert(p.bonded && !p.window && ak_pairing_adv(&p, false, 60001) == AK_ADV_RECONNECT);

    /* 清除配对：关窗口、停止广播 */
    ak_pairing_pair(&p, 70000);
    ak_pairing_forget(&p);
    assert(!p.window && !p.bonded && ak_pairing_adv(&p, false, 70001) == AK_ADV_OFF);

    /* 毫秒计数回绕：窗口跨 0 点照样算 */
    ak_pairing_pair(&p, 0xFFFFFF00u);
    assert(ak_pairing_remaining_ms(&p, 0xFFFFFF00u) == AK_PAIR_WINDOW_MS);
    assert(ak_pairing_remaining_ms(&p, 1000) == AK_PAIR_WINDOW_MS - 1000 - 0x100);
    assert(ak_pairing_adv(&p, false, 5000) == AK_ADV_PAIRING);
    assert(ak_pairing_remaining_ms(&p, 0xFFFFFF00u + AK_PAIR_WINDOW_MS) == 0);

    puts("PASS 蓝牙配对规则：开机窗口、只记一台、窗口外拒绝陌生电脑、配对/清除、时间回绕");
    return 0;
}
