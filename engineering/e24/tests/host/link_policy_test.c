/* 链路优先级（移植自 REV A）：USB 优先；USB 挂起时不转蓝牙；换链路释放输入并轮换会话号 */
#include "controller.h"
#include "link_policy.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static ak_link handoff_old = (ak_link)9, handoff_new = (ak_link)9;
static unsigned handoffs, resets;
static void before(void *ctx, ak_link o, ak_link n) { (void)ctx; handoffs++; handoff_old = o; handoff_new = n; }
static void emit(void *ctx, const ak_event *e) { (void)ctx; if (e->type == AK_RESET_INPUT) resets++; }

static ak_link_inputs in(bool usb, bool susp, bool ble, uint32_t gen)
{
    ak_link_inputs i = {usb, susp, ble, gen};
    return i;
}

int main(void)
{
    /* 选择表 */
    assert(ak_link_select(in(true, false, false, 0)) == AK_LINK_USB);
    assert(ak_link_select(in(true, false, true, 0)) == AK_LINK_USB);
    assert(ak_link_select(in(false, true, true, 0)) == AK_LINK_NONE);   /* 电脑睡了：不偷转蓝牙 */
    assert(ak_link_select(in(false, false, true, 0)) == AK_LINK_BLE);
    assert(ak_link_select(in(false, false, false, 0)) == AK_LINK_NONE);

    ak_controller c;
    ak_init(&c, 100, 0, 0, emit, NULL);
    ak_link_policy p;
    memset(&p, 0, sizeof p);
    uint32_t t = 1000;

    /* 什么都没连：不变 */
    assert(!ak_link_update(&p, &c, in(false, false, false, 0), 0, t, before, NULL));
    assert(handoffs == 0 && c.session == 100);

    /* 蓝牙连上：切到蓝牙，会话号轮换 */
    assert(ak_link_update(&p, &c, in(false, false, true, 1), 0, t, before, NULL));
    assert(p.active == AK_LINK_BLE && handoffs == 1 && handoff_old == AK_LINK_NONE && handoff_new == AK_LINK_BLE);
    assert(c.session == 101 && resets == 1);

    /* 同一代号：不变；代号变（重新订阅、电脑挂起又恢复）：再交接一次 */
    assert(!ak_link_update(&p, &c, in(false, false, true, 1), 0, t, before, NULL));
    assert(ak_link_update(&p, &c, in(false, false, true, 2), 0, t, before, NULL));
    assert(p.active == AK_LINK_BLE && handoffs == 2 && c.session == 102);

    /* 主机已接管、按住 L 时插上 USB：USB 抢先，接管被释放，L 要先松开 */
    assert(ak_command(&c, c.session, 1, AK_HELLO, 0, t) == AK_OK);
    assert(ak_command(&c, c.session, 2, AK_CLAIM, 0, t) == AK_OK && c.owner == AK_HOST);
    for (uint32_t k = 0; k < 40; k++) ak_poll(&c, AK_L, t + k);
    t += 40;
    assert(ak_link_update(&p, &c, in(true, false, true, 2), AK_L, t, before, NULL));
    assert(p.active == AK_LINK_USB && handoff_old == AK_LINK_BLE && handoff_new == AK_LINK_USB);
    assert(c.owner == AK_POINTER && !c.host_connected && (c.blocked & AK_L) && c.session == 103);
    assert(c.hid_buttons == 0);

    /* USB 在线时蓝牙代号变化不打扰 USB */
    assert(!ak_link_update(&p, &c, in(true, false, true, 7), 0, t, before, NULL));
    assert(c.session == 103);

    /* 电脑睡了（USB 挂起）：两条都不发，不转蓝牙 */
    assert(ak_link_update(&p, &c, in(false, true, true, 7), 0, t, before, NULL));
    assert(p.active == AK_LINK_NONE && c.session == 104);

    /* 拔线：蓝牙接管 */
    assert(ak_link_update(&p, &c, in(false, false, true, 7), 0, t, before, NULL));
    assert(p.active == AK_LINK_BLE && c.session == 105);

    /* 蓝牙断开：无 */
    assert(ak_link_update(&p, &c, in(false, false, false, 8), 0, t, before, NULL));
    assert(p.active == AK_LINK_NONE && c.session == 106);
    /* 链路是「无」时代号变化不算交接 */
    assert(!ak_link_update(&p, &c, in(false, false, false, 9), 0, t, before, NULL));

    puts("PASS 链路优先级：USB 优先、挂起不转蓝牙、交接释放输入并轮换会话号、按住的键要先松开");
    return 0;
}
