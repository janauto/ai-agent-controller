/* E24 蓝牙无线：NimBLE HID over GATT。参考 REV A main/ble_transport.c，改动：
 *   - 控制（报告 2）和配置（报告 3）不再走自定义 GATT 服务，原样放进 HID 报告描述符，
 *     电脑端助手（IOHID）和工作台（WebHID）按 USB 同样的报告号读写；
 *   - 加设备信息服务（PnP ID 与 USB 的 VID/PID 相同），不加电池服务（E24 没有电量计）；
 *   - 配对窗口：未配对开机 120 s、USB 配置 op 0x1B 再开 120 s；窗口外存储满时不挤掉旧绑定；
 *   - 不活跃（USB 在线）时连接保留但静默，拔线即可接管。
 * 本文件没有在实物上运行过。 */
#include "ble_link.h"
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include "ble_pairing.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "host/ble_hs.h"
#include "host/ble_store.h"
#include "host/util/util.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "os/os_mbuf.h"
#include "services/gap/ble_svc_gap.h"
#include "services/gatt/ble_svc_gatt.h"
#include "usb_link.h"

static const char *TAG = "ble";
void ble_store_config_init(void);

#define APPEARANCE_MOUSE 0x03C2
#define MOTION_GAP_MS 8          /* 位移报告最小间隔：攒够再发，不塞满控制器队列 */
#define SECURITY_TIMEOUT_MS 15000 /* 连上后 15 s 还没加密就断开，免得陌生电脑占住唯一的连接 */
#define MIN_MSYS_FREE 4
#define REPORT_MTU (AK_WIRE_SIZE + 3)

/* 报告特征：输入（通知）与输出（写入）。Report Reference = {报告号, 1 输入 / 2 输出} */
enum { R_MOUSE_IN, R_CTRL_IN, R_CTRL_OUT, R_CFG_IN, R_CFG_OUT, R_COUNT };
static const uint8_t s_ref[R_COUNT][2] = {{1, 1}, {2, 1}, {2, 2}, {3, 1}, {3, 2}};
static uint16_t s_handle[R_COUNT];
static atomic_bool s_sub[R_COUNT];

static QueueHandle_t s_commands, s_configs;
static atomic_uint s_conn = BLE_HS_CONN_HANDLE_NONE;
static atomic_uint s_generation, s_mtu;
static atomic_bool s_ok, s_synced, s_encrypted, s_suspended, s_active, s_overflow;
static uint8_t s_own_addr_type;
static uint8_t s_mac_tail[3];
static char s_name[16];
static uint32_t s_last_motion;

static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;   /* 保护下面几项（NimBLE 任务与主循环共用） */
static ak_pairing s_pair;
static bool s_booted;
static ble_addr_t s_peer;   /* 已配对电脑的身份地址（无配对时全 0） */
static uint8_t s_last_state[AK_WIRE_SIZE], s_last_cfg[32];

/* 配对 / 清除配对在 NimBLE 任务里执行，主循环等结果 */
static struct ble_npl_event s_op_event;
static struct ble_npl_callout s_sec_timer;
static SemaphoreHandle_t s_op_done;
static atomic_int s_op_rc;
static atomic_bool s_op_pending;

static int gap_event(struct ble_gap_event *e, void *arg);
static uint32_t now_ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }
static void bump(void) { atomic_fetch_add(&s_generation, 1); }

/* ---------- 绑定 ---------- */
static int bonded_peers(ble_addr_t *out, int max)
{
    int n = 0;
    if (ble_store_util_bonded_peers(out, &n, max)) return 0;
    return n;
}

static bool peer_bonded(const ble_addr_t *a)
{
    ble_addr_t peers[CONFIG_BT_NIMBLE_MAX_BONDS];
    int n = bonded_peers(peers, CONFIG_BT_NIMBLE_MAX_BONDS);
    for (int i = 0; i < n; i++) if (!ble_addr_cmp(&peers[i], a)) return true;
    return false;
}

static void refresh_peer(void)
{
    ble_addr_t peers[CONFIG_BT_NIMBLE_MAX_BONDS];
    int n = bonded_peers(peers, CONFIG_BT_NIMBLE_MAX_BONDS);
    portENTER_CRITICAL(&s_mux);
    if (n > 0) s_peer = peers[0]; else memset(&s_peer, 0, sizeof s_peer);
    portEXIT_CRITICAL(&s_mux);
}

/* 存储满（只存一台）：只有配对窗口开着才允许挤掉旧绑定；窗口外陌生电脑的绑定存不进去，加密后会被断开 */
static int store_status(struct ble_store_status_event *e, void *arg)
{
    if (e->event_code == BLE_STORE_EVENT_FULL) return 0;
    if (e->event_code != BLE_STORE_EVENT_OVERFLOW) return BLE_HS_EUNKNOWN;
    portENTER_CRITICAL(&s_mux);
    bool may = ak_pairing_may_replace(&s_pair, now_ms());
    portEXIT_CRITICAL(&s_mux);
    if (!may) {
        ESP_LOGW(TAG, "绑定存储已满且配对窗口没开：不替换已配对的电脑");
        return BLE_HS_ESTORE_CAP;
    }
    return ble_store_util_status_rr(e, arg);
}

/* ---------- GATT ---------- */
static int append(struct ble_gatt_access_ctxt *ctx, const void *v, size_t n)
{
    return os_mbuf_append(ctx->om, v, n) == 0 ? 0 : BLE_ATT_ERR_INSUFFICIENT_RES;
}

static int write_report(int idx, struct ble_gatt_access_ctxt *ctx)
{
    uint8_t buf[AK_WIRE_SIZE + 1];
    uint16_t n = 0;
    uint16_t len = OS_MBUF_PKTLEN(ctx->om);
    if (len != AK_WIRE_SIZE && len != AK_WIRE_SIZE + 1) return BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN;
    if (ble_hs_mbuf_to_flat(ctx->om, buf, sizeof buf, &n) || n != len) return BLE_ATT_ERR_UNLIKELY;
    const uint8_t *p = buf;
    if (n == AK_WIRE_SIZE + 1) {   /* 有的主机把报告号也写进来：首字节必须是本报告号 */
        if (buf[0] != s_ref[idx][0]) return BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN;
        p++;
    }
    if (!atomic_load(&s_active) || !ble_link_connected()) return BLE_ATT_ERR_WRITE_NOT_PERMITTED;   /* USB 在线：不收 */
    if (idx == R_CTRL_OUT) {
        ak_wire_command c;
        if (!ak_decode_command(p, AK_WIRE_SIZE, &c)) return BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN;
        if (xQueueSend(s_commands, &c, 0) != pdTRUE) { atomic_store(&s_overflow, true); return BLE_ATT_ERR_INSUFFICIENT_RES; }
    } else {
        if (xQueueSend(s_configs, p, 0) != pdTRUE) { atomic_store(&s_overflow, true); return BLE_ATT_ERR_INSUFFICIENT_RES; }
    }
    return 0;
}

static int report_access(uint16_t conn, uint16_t attr, struct ble_gatt_access_ctxt *ctx, void *arg)
{
    (void)conn; (void)attr;
    int idx = (int)(intptr_t)arg;
    if (idx < 0 || idx >= R_COUNT) return BLE_ATT_ERR_UNLIKELY;
    switch (ctx->op) {
    case BLE_GATT_ACCESS_OP_READ_DSC:
        return append(ctx, s_ref[idx], 2);
    case BLE_GATT_ACCESS_OP_READ_CHR: {
        uint8_t v[32] = {0};
        size_t n = idx == R_MOUSE_IN ? 5 : 32;
        portENTER_CRITICAL(&s_mux);
        if (idx == R_CTRL_IN) memcpy(v, s_last_state, 32);
        if (idx == R_CFG_IN) memcpy(v, s_last_cfg, 32);
        portEXIT_CRITICAL(&s_mux);
        return append(ctx, v, n);
    }
    case BLE_GATT_ACCESS_OP_WRITE_CHR:
        if (idx == R_CTRL_OUT || idx == R_CFG_OUT) return write_report(idx, ctx);
        return BLE_ATT_ERR_WRITE_NOT_PERMITTED;
    default:
        return BLE_ATT_ERR_UNLIKELY;
    }
}

enum { K_MAP = 1, K_INFO, K_CTRL_POINT, K_PNP, K_MFR, K_MODEL };
static int hid_access(uint16_t conn, uint16_t attr, struct ble_gatt_access_ctxt *ctx, void *arg)
{
    (void)conn; (void)attr;
    int kind = (int)(intptr_t)arg;
    if (ctx->op == BLE_GATT_ACCESS_OP_READ_CHR) {
        switch (kind) {
        case K_MAP: {   /* 报告描述符：与 USB 同一份字节 */
            size_t n = 0;
            const uint8_t *d = usb_link_report_descriptor(&n);
            return append(ctx, d, n);
        }
        case K_INFO: {   /* bcdHID 1.11，无国家码，可正常连接（不支持远程唤醒） */
            static const uint8_t info[] = {0x11, 0x01, 0x00, 0x02};
            return append(ctx, info, sizeof info);
        }
        case K_PNP: {    /* 厂商来源 2 = USB-IF；VID/PID/版本与 USB 设备描述符一致 */
            static const uint8_t pnp[] = {0x02, 0xFE, 0xCA, 0x31, 0x40, 0x24, 0x01};
            return append(ctx, pnp, sizeof pnp);
        }
        case K_MFR: return append(ctx, "AI KEY Development", 18);
        case K_MODEL: return append(ctx, "AI KEY E24", 10);
        default: return BLE_ATT_ERR_READ_NOT_PERMITTED;
        }
    }
    if (kind == K_CTRL_POINT && ctx->op == BLE_GATT_ACCESS_OP_WRITE_CHR) {
        /* HID 控制点：0 = 电脑挂起，1 = 恢复。挂起时当作没连上，不往睡着的电脑发东西 */
        uint8_t v = 0;
        if (OS_MBUF_PKTLEN(ctx->om) != 1 || os_mbuf_copydata(ctx->om, 0, 1, &v) || v > 1) return BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN;
        if (atomic_exchange(&s_suspended, v == 0) != (v == 0)) bump();
        return 0;
    }
    return BLE_ATT_ERR_WRITE_NOT_PERMITTED;
}

#define REPORT_CHR(i, fl) \
    {.uuid = BLE_UUID16_DECLARE(0x2A4D), .access_cb = report_access, .arg = (void *)(intptr_t)(i), .val_handle = &s_handle[i], \
     .flags = (fl), \
     .descriptors = (struct ble_gatt_dsc_def[]){{.uuid = BLE_UUID16_DECLARE(0x2908), .att_flags = BLE_ATT_F_READ | BLE_ATT_F_READ_ENC, \
                                                 .access_cb = report_access, .arg = (void *)(intptr_t)(i)}, {0}}}
#define IN_FLAGS (BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_READ_ENC | BLE_GATT_CHR_F_NOTIFY)
#define OUT_FLAGS (BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_READ_ENC | BLE_GATT_CHR_F_WRITE | BLE_GATT_CHR_F_WRITE_NO_RSP | BLE_GATT_CHR_F_WRITE_ENC)

static const struct ble_gatt_svc_def s_services[] = {
    {.type = BLE_GATT_SVC_TYPE_PRIMARY, .uuid = BLE_UUID16_DECLARE(0x180A), .characteristics = (struct ble_gatt_chr_def[]){
        {.uuid = BLE_UUID16_DECLARE(0x2A50), .access_cb = hid_access, .arg = (void *)(intptr_t)K_PNP, .flags = BLE_GATT_CHR_F_READ},
        {.uuid = BLE_UUID16_DECLARE(0x2A29), .access_cb = hid_access, .arg = (void *)(intptr_t)K_MFR, .flags = BLE_GATT_CHR_F_READ},
        {.uuid = BLE_UUID16_DECLARE(0x2A24), .access_cb = hid_access, .arg = (void *)(intptr_t)K_MODEL, .flags = BLE_GATT_CHR_F_READ},
        {0}}},
    {.type = BLE_GATT_SVC_TYPE_PRIMARY, .uuid = BLE_UUID16_DECLARE(0x1812), .characteristics = (struct ble_gatt_chr_def[]){
        {.uuid = BLE_UUID16_DECLARE(0x2A4B), .access_cb = hid_access, .arg = (void *)(intptr_t)K_MAP, .flags = BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_READ_ENC},
        {.uuid = BLE_UUID16_DECLARE(0x2A4A), .access_cb = hid_access, .arg = (void *)(intptr_t)K_INFO, .flags = BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_READ_ENC},
        {.uuid = BLE_UUID16_DECLARE(0x2A4C), .access_cb = hid_access, .arg = (void *)(intptr_t)K_CTRL_POINT, .flags = BLE_GATT_CHR_F_WRITE_NO_RSP | BLE_GATT_CHR_F_WRITE_ENC},
        REPORT_CHR(R_MOUSE_IN, IN_FLAGS),
        REPORT_CHR(R_CTRL_IN, IN_FLAGS),
        REPORT_CHR(R_CTRL_OUT, OUT_FLAGS),
        REPORT_CHR(R_CFG_IN, IN_FLAGS),
        REPORT_CHR(R_CFG_OUT, OUT_FLAGS),
        {0}}},
    {0},
};

/* ---------- 广播与连接 ---------- */
static void advertise(void)
{
    if (!atomic_load(&s_synced)) return;
    if (ble_gap_adv_active()) ble_gap_adv_stop();
    uint32_t t = now_ms();
    bool connected = atomic_load(&s_conn) != BLE_HS_CONN_HANDLE_NONE;
    portENTER_CRITICAL(&s_mux);
    ak_pairing_tick(&s_pair, t);
    ak_adv_mode mode = ak_pairing_adv(&s_pair, connected, t);
    uint32_t remain = ak_pairing_remaining_ms(&s_pair, t);
    portEXIT_CRITICAL(&s_mux);
    if (mode == AK_ADV_OFF) return;

    static const ble_uuid16_t hid_uuid[] = {BLE_UUID16_INIT(0x1812)};
    struct ble_hs_adv_fields f;
    memset(&f, 0, sizeof f);
    bool pairing = mode == AK_ADV_PAIRING;
    /* 配对窗口：可被搜索；已配对：可连接但不可被搜索，只等那台电脑回连 */
    f.flags = (uint8_t)((pairing ? BLE_HS_ADV_F_DISC_GEN : 0) | BLE_HS_ADV_F_BREDR_UNSUP);
    f.name = (const uint8_t *)s_name;
    f.name_len = (uint8_t)strlen(s_name);
    f.name_is_complete = 1;
    f.appearance = APPEARANCE_MOUSE;
    f.appearance_is_present = 1;
    f.uuids16 = hid_uuid;
    f.num_uuids16 = 1;
    f.uuids16_is_complete = 1;
    struct ble_gap_adv_params p;
    memset(&p, 0, sizeof p);
    p.conn_mode = BLE_GAP_CONN_MODE_UND;
    p.disc_mode = pairing ? BLE_GAP_DISC_MODE_GEN : BLE_GAP_DISC_MODE_NON;
    p.itvl_min = pairing ? 48 : 160;   /* 0.625 ms 单位：配对时 30–50 ms，回连时 100–150 ms */
    p.itvl_max = pairing ? 80 : 240;
    int rc = ble_gap_adv_set_fields(&f);
    if (!rc) rc = ble_gap_adv_start(s_own_addr_type, NULL, pairing ? (int32_t)remain : BLE_HS_FOREVER, &p, gap_event, NULL);
    if (rc) ESP_LOGE(TAG, "广播失败 %d", rc);
    else if (pairing) ESP_LOGI(TAG, "配对窗口：可被搜索，还剩 %u s", (unsigned)(remain / 1000));
    else ESP_LOGI(TAG, "等已配对的电脑回连");
}

static void clear_link(void)
{
    atomic_store(&s_conn, BLE_HS_CONN_HANDLE_NONE);
    atomic_store(&s_encrypted, false);
    atomic_store(&s_suspended, false);
    atomic_store(&s_mtu, 0);
    for (int i = 0; i < R_COUNT; i++) atomic_store(&s_sub[i], false);
    bump();
}

static void request_conn_params(uint16_t conn)
{
    /* 按 Apple 配件设计指南的 HID 范围请求 15–30 ms、无延迟、4 s 超时；电脑可以不接受，未实测 */
    struct ble_gap_upd_params p = {.itvl_min = 12, .itvl_max = 24, .latency = 0, .supervision_timeout = 400,
                                   .min_ce_len = 0, .max_ce_len = 0};
    int rc = ble_gap_update_params(conn, &p);
    if (rc) ESP_LOGW(TAG, "请求连接参数失败 %d", rc);
}

static int gap_event(struct ble_gap_event *e, void *arg)
{
    (void)arg;
    switch (e->type) {
    case BLE_GAP_EVENT_CONNECT:
        if (e->connect.status) { advertise(); break; }
        atomic_store(&s_conn, e->connect.conn_handle);
        atomic_store(&s_mtu, ble_att_mtu(e->connect.conn_handle));
        bump();
        ESP_LOGI(TAG, "电脑连上，等加密");
        ble_gap_security_initiate(e->connect.conn_handle);
        ble_npl_callout_reset(&s_sec_timer, ble_npl_time_ms_to_ticks32(SECURITY_TIMEOUT_MS));
        break;
    case BLE_GAP_EVENT_DISCONNECT:
        ESP_LOGI(TAG, "断开，原因 0x%x", e->disconnect.reason);
        ble_npl_callout_stop(&s_sec_timer);
        clear_link();
        advertise();
        break;
    case BLE_GAP_EVENT_ENC_CHANGE: {
        struct ble_gap_conn_desc d;
        bool enc = e->enc_change.status == 0 && !ble_gap_conn_find(e->enc_change.conn_handle, &d) && d.sec_state.encrypted;
        bool keep = false;
        if (enc) {
            bool bonded = peer_bonded(&d.peer_id_addr);
            portENTER_CRITICAL(&s_mux);
            keep = ak_pairing_encrypted(&s_pair, bonded, now_ms());
            portEXIT_CRITICAL(&s_mux);
        }
        if (keep) {
            refresh_peer();
            atomic_store(&s_encrypted, true);
            ble_npl_callout_stop(&s_sec_timer);
            ESP_LOGI(TAG, "已加密，是配过对的电脑");
            request_conn_params(e->enc_change.conn_handle);
        } else {
            ESP_LOGW(TAG, "加密失败或不是配过对的电脑（状态 %d）：断开", e->enc_change.status);
            ble_gap_terminate(e->enc_change.conn_handle, BLE_ERR_REM_USER_CONN_TERM);
        }
        bump();
        break;
    }
    case BLE_GAP_EVENT_SUBSCRIBE:
        for (int i = 0; i < R_COUNT; i++) {
            if (e->subscribe.attr_handle != s_handle[i]) continue;
            bool on = e->subscribe.cur_notify;
            if (atomic_exchange(&s_sub[i], on) != on) bump();
        }
        break;
    case BLE_GAP_EVENT_MTU:
        atomic_store(&s_mtu, e->mtu.value);
        ESP_LOGI(TAG, "ATT MTU %u%s", e->mtu.value, e->mtu.value < REPORT_MTU ? "：太小，报告 2/3 发不了" : "");
        break;
    case BLE_GAP_EVENT_ADV_COMPLETE:   /* 配对窗口到时：按新状态重新广播（已配对则转回连，否则停止） */
        advertise();
        break;
    case BLE_GAP_EVENT_REPEAT_PAIRING:  /* 已有绑定的电脑要求重配：不接受，要重配走 USB op 0x1B */
        return BLE_GAP_REPEAT_PAIRING_IGNORE;
    default:
        break;
    }
    return 0;
}

static void security_timeout(struct ble_npl_event *ev)
{
    (void)ev;
    uint16_t c = (uint16_t)atomic_load(&s_conn);
    if (c != BLE_HS_CONN_HANDLE_NONE && !atomic_load(&s_encrypted)) {
        ESP_LOGW(TAG, "连上 %d s 仍未加密：断开", SECURITY_TIMEOUT_MS / 1000);
        ble_gap_terminate(c, BLE_ERR_REM_USER_CONN_TERM);
    }
}

/* 在 NimBLE 任务里执行配对 / 清除配对：先解绑所有电脑（会断开连接），再清存储，最后按新状态广播 */
static void op_on_host(struct ble_npl_event *ev)
{
    uint8_t op = (uint8_t)(uintptr_t)ble_npl_event_get_arg(ev);
    ble_addr_t peers[CONFIG_BT_NIMBLE_MAX_BONDS];
    int n = bonded_peers(peers, CONFIG_BT_NIMBLE_MAX_BONDS);
    for (int i = 0; i < n; i++) ble_gap_unpair(&peers[i]);
    int rc = ble_store_clear();
    portENTER_CRITICAL(&s_mux);
    if (op == AK_DCFG_BLE_PAIR) ak_pairing_pair(&s_pair, now_ms());
    else ak_pairing_forget(&s_pair);
    memset(&s_peer, 0, sizeof s_peer);
    portEXIT_CRITICAL(&s_mux);
    uint16_t c = (uint16_t)atomic_load(&s_conn);
    if (c != BLE_HS_CONN_HANDLE_NONE) ble_gap_terminate(c, BLE_ERR_REM_USER_CONN_TERM);   /* 断开后在 DISCONNECT 里重新广播 */
    else advertise();
    if (op == AK_DCFG_BLE_PAIR) ESP_LOGI(TAG, "已清除旧配对，开 120 s 配对窗口（存储清理 %d）", rc);
    else ESP_LOGI(TAG, "已清除配对，停止广播（存储清理 %d）", rc);
    atomic_store(&s_op_rc, rc);
    atomic_store(&s_op_pending, false);
    xSemaphoreGive(s_op_done);
}

static void on_reset(int reason)
{
    atomic_store(&s_synced, false);
    clear_link();
    ESP_LOGE(TAG, "蓝牙协议栈复位，原因 %d", reason);
}

static void on_sync(void)
{
    if (ble_hs_util_ensure_addr(0) || ble_hs_id_infer_auto(0, &s_own_addr_type)) {
        ESP_LOGE(TAG, "拿不到蓝牙地址");
        return;
    }
    ble_addr_t peers[CONFIG_BT_NIMBLE_MAX_BONDS];
    bool bonded = bonded_peers(peers, CONFIG_BT_NIMBLE_MAX_BONDS) > 0;
    refresh_peer();
    portENTER_CRITICAL(&s_mux);
    if (!s_booted) { ak_pairing_boot(&s_pair, bonded, now_ms()); s_booted = true; }   /* 只在上电时开一次窗口 */
    else s_pair.bonded = bonded;
    portEXIT_CRITICAL(&s_mux);
    atomic_store(&s_synced, true);
    ESP_LOGI(TAG, "蓝牙就绪：%s，%s", s_name, bonded ? "已配对" : "未配对");
    advertise();
}

static void host_task(void *arg)
{
    (void)arg;
    nimble_port_run();
    nimble_port_freertos_deinit();
}

esp_err_t ble_link_init(void)
{
    s_commands = xQueueCreate(16, sizeof(ak_wire_command));
    s_configs = xQueueCreate(4, 32);
    s_op_done = xSemaphoreCreateBinary();
    if (!s_commands || !s_configs || !s_op_done) return ESP_ERR_NO_MEM;
    uint8_t mac[6];
    esp_err_t err = esp_read_mac(mac, ESP_MAC_WIFI_STA);   /* 与 USB 序列号同源 */
    if (err != ESP_OK) return err;
    memcpy(s_mac_tail, mac + 3, 3);
    snprintf(s_name, sizeof s_name, "AIKEY-%02X%02X%02X", mac[3], mac[4], mac[5]);

    err = nimble_port_init();
    if (err != ESP_OK) return err;
    ble_hs_cfg.reset_cb = on_reset;
    ble_hs_cfg.sync_cb = on_sync;
    ble_hs_cfg.store_status_cb = store_status;
    ble_hs_cfg.sm_io_cap = BLE_HS_IO_NO_INPUT_OUTPUT;   /* JustWorks */
    ble_hs_cfg.sm_bonding = 1;
    ble_hs_cfg.sm_sc = 1;
    ble_hs_cfg.sm_mitm = 0;
    ble_hs_cfg.sm_our_key_dist = BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
    ble_hs_cfg.sm_their_key_dist = BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
    ble_svc_gap_init();
    ble_svc_gatt_init();
    if (ble_svc_gap_device_name_set(s_name) || ble_svc_gap_device_appearance_set(APPEARANCE_MOUSE) ||
        ble_gatts_count_cfg(s_services) || ble_gatts_add_svcs(s_services) || ble_att_set_preferred_mtu(64))
        return ESP_FAIL;
    ble_store_config_init();
    ble_npl_event_init(&s_op_event, op_on_host, NULL);
    ble_npl_callout_init(&s_sec_timer, nimble_port_get_dflt_eventq(), security_timeout, NULL);
    nimble_port_freertos_init(host_task);
    atomic_store(&s_ok, true);
    return ESP_OK;
}

/* ---------- 给主循环用 ---------- */
bool ble_link_connected(void)
{
    return atomic_load(&s_conn) != BLE_HS_CONN_HANDLE_NONE && atomic_load(&s_encrypted) && !atomic_load(&s_suspended);
}
uint32_t ble_link_generation(void) { return atomic_load(&s_generation); }
void ble_link_set_active(bool active) { atomic_store(&s_active, active); }
bool ble_link_ready(void)
{
    return atomic_load(&s_active) && ble_link_connected() && os_msys_num_free() >= MIN_MSYS_FREE;
}
bool ble_link_pop_command(ak_wire_command *out) { return s_commands && xQueueReceive(s_commands, out, 0) == pdTRUE; }
bool ble_link_pop_config(uint8_t out[32]) { return s_configs && xQueueReceive(s_configs, out, 0) == pdTRUE; }
bool ble_link_take_overflow(void) { return atomic_exchange(&s_overflow, false); }
void ble_link_flush(void)
{
    if (s_commands) xQueueReset(s_commands);
    if (s_configs) xQueueReset(s_configs);
    atomic_store(&s_overflow, false);
}

/* 发一个输入报告。返回 false 只表示「现在发不了，稍后重试」；电脑没订阅或 MTU 不够时丢掉并返回 true，
 * 免得主循环卡在这一帧上（订阅变化会触发链路重新交接，按键状态会重发）。 */
static bool notify(int idx, const void *p, size_t n)
{
    if (!ble_link_ready()) return false;
    if (!atomic_load(&s_sub[idx])) return true;
    uint16_t c = (uint16_t)atomic_load(&s_conn);
    if (ble_att_mtu(c) < n + 3) return true;
    struct os_mbuf *om = ble_hs_mbuf_from_flat(p, (uint16_t)n);
    if (!om) return false;
    int rc = ble_gatts_notify_custom(c, s_handle[idx], om);   /* om 由协议栈接管，失败也一样 */
    return rc != BLE_HS_ENOMEM;
}

bool ble_link_mouse(uint8_t buttons, int8_t x, int8_t y)
{
    uint32_t t = now_ms();
    if ((x || y) && t - s_last_motion < MOTION_GAP_MS) return false;
    const uint8_t r[5] = {buttons, (uint8_t)x, (uint8_t)y, 0, 0};
    if (!notify(R_MOUSE_IN, r, sizeof r)) return false;
    if (x || y) s_last_motion = t;
    return true;
}

bool ble_link_state(const uint8_t p[AK_WIRE_SIZE])
{
    portENTER_CRITICAL(&s_mux);
    memcpy(s_last_state, p, AK_WIRE_SIZE);
    portEXIT_CRITICAL(&s_mux);
    uint32_t t = now_ms();
    bool motion = p[1] == 0x81;
    if (motion && t - s_last_motion < MOTION_GAP_MS) return false;
    if (!notify(R_CTRL_IN, p, AK_WIRE_SIZE)) return false;
    if (motion) s_last_motion = t;
    return true;
}

bool ble_link_config_reply(const uint8_t p[32])
{
    portENTER_CRITICAL(&s_mux);
    memcpy(s_last_cfg, p, 32);
    portEXIT_CRITICAL(&s_mux);
    return notify(R_CFG_IN, p, 32);
}

uint8_t ble_link_config(uint8_t op, ak_ble_status *st)
{
    uint8_t code = AK_DCFG_OK;
    bool ok = atomic_load(&s_ok);
    if (!ok) code = AK_DCFG_UNAVAILABLE;
    else if (op == AK_DCFG_BLE_PAIR || op == AK_DCFG_BLE_FORGET) {
        if (!atomic_load(&s_synced) || atomic_exchange(&s_op_pending, true)) code = AK_DCFG_BUSY;
        else {
            (void)xSemaphoreTake(s_op_done, 0);
            ble_npl_event_set_arg(&s_op_event, (void *)(uintptr_t)op);
            ble_npl_eventq_put(nimble_port_get_dflt_eventq(), &s_op_event);
            if (xSemaphoreTake(s_op_done, pdMS_TO_TICKS(500)) != pdTRUE) code = AK_DCFG_BUSY;   /* 还在做，稍后读状态 */
            else if (atomic_load(&s_op_rc) != 0) code = AK_DCFG_STORAGE;
        }
    }

    uint16_t c = (uint16_t)atomic_load(&s_conn);
    uint32_t t = now_ms();
    portENTER_CRITICAL(&s_mux);
    uint32_t remain = ak_pairing_remaining_ms(&s_pair, t);
    st->bonded = s_pair.bonded;
    ble_addr_t peer = s_peer;
    portEXIT_CRITICAL(&s_mux);
    st->available = ok && atomic_load(&s_synced);
    st->fault = !ok;
    st->connected = ble_link_connected();
    st->window = remain != 0;
    st->window_s = (uint8_t)((remain + 999) / 1000 > 255 ? 255 : (remain + 999) / 1000);
    st->active = atomic_load(&s_active);
    st->subscribed = atomic_load(&s_sub[R_CTRL_IN]);
    unsigned mtu = c != BLE_HS_CONN_HANDLE_NONE ? atomic_load(&s_mtu) : 0;
    st->mtu = (uint8_t)(mtu > 255 ? 255 : mtu);
    st->mtu_ok = mtu >= REPORT_MTU;
    if (st->bonded) { memcpy(st->peer, peer.val, 6); st->peer_type = peer.type; }
    memcpy(st->name_tail, s_mac_tail, 3);
    return code;
}
