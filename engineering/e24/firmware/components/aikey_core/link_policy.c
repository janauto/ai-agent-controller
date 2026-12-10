#include "link_policy.h"

ak_link ak_link_select(ak_link_inputs in)
{
    /* USB 挂起仍占着优先权，只是不发输入 */
    if (in.usb_mounted) return AK_LINK_USB;
    if (in.usb_suspended) return AK_LINK_NONE;
    return in.ble_connected ? AK_LINK_BLE : AK_LINK_NONE;
}

bool ak_link_update(ak_link_policy *p, ak_controller *c, ak_link_inputs in, uint8_t raw, uint32_t now,
                    ak_before_handoff before, void *context)
{
    ak_link selected = ak_link_select(in);
    bool changed = selected != p->active || (selected == AK_LINK_BLE && in.ble_generation != p->ble_generation);
    p->ble_generation = in.ble_generation;
    if (!changed) return false;
    if (before) before(context, p->active, selected);
    ak_poll(c, raw, now);
    ak_disconnect(c, now);
    p->active = selected;
    return true;
}
