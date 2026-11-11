#include "ble_hid.h"
#include <stdatomic.h>
#include <string.h>
#include "esp_hidd.h"
#include "esp_log.h"
#include "host/ble_hs.h"
#include "host/util/util.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "services/gap/ble_svc_gap.h"

static const char *TAG = "ble_hid";

/* 标准 3 键相对鼠标，无报告号：按键 1 字节，X / Y / 滚轮各 int8 */
static const uint8_t s_report_map[] = {
    0x05, 0x01, 0x09, 0x02, 0xa1, 0x01, 0x09, 0x01, 0xa1, 0x00,
    0x05, 0x09, 0x19, 0x01, 0x29, 0x03, 0x15, 0x00, 0x25, 0x01, 0x95, 0x03, 0x75, 0x01, 0x81, 0x02,
    0x95, 0x01, 0x75, 0x05, 0x81, 0x03,
    0x05, 0x01, 0x09, 0x30, 0x09, 0x31, 0x09, 0x38, 0x15, 0x81, 0x25, 0x7f, 0x75, 0x08, 0x95, 0x03, 0x81, 0x06,
    0xc0, 0xc0,
};
static esp_hid_raw_report_map_t s_maps[] = {{.data = s_report_map, .len = sizeof s_report_map}};

static esp_hidd_dev_t *s_dev;
static atomic_bool s_connected, s_encrypted;
static const char *s_name;
static uint8_t s_own_addr_type;

void ble_store_config_init(void);   /* NimBLE 自带的绑定存储（NVS），没有公开头文件 */
static int on_gap(struct ble_gap_event *event, void *arg);

static void advertise(void)
{
    static const ble_uuid16_t hid_uuid = BLE_UUID16_INIT(0x1812);
    struct ble_hs_adv_fields fields = {0};
    fields.flags = BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP;
    fields.appearance = ESP_HID_APPEARANCE_MOUSE;
    fields.appearance_is_present = 1;
    fields.name = (const uint8_t *)s_name;
    fields.name_len = (uint8_t)strlen(s_name);
    fields.name_is_complete = 1;
    fields.uuids16 = &hid_uuid;
    fields.num_uuids16 = 1;
    fields.uuids16_is_complete = 1;
    int rc = ble_gap_adv_set_fields(&fields);
    if (rc) { ESP_LOGE(TAG, "设置广播数据失败 rc=%d", rc); return; }

    struct ble_gap_adv_params params = {0};
    params.conn_mode = BLE_GAP_CONN_MODE_UND;
    params.disc_mode = BLE_GAP_DISC_MODE_GEN;
    params.itvl_min = BLE_GAP_ADV_ITVL_MS(30);
    params.itvl_max = BLE_GAP_ADV_ITVL_MS(50);
    rc = ble_gap_adv_start(s_own_addr_type, NULL, BLE_HS_FOREVER, &params, on_gap, NULL);
    if (rc && rc != BLE_HS_EALREADY) ESP_LOGE(TAG, "开始广播失败 rc=%d", rc);
    else ESP_LOGI(TAG, "广播中：%s", s_name);
}

static int on_gap(struct ble_gap_event *event, void *arg)
{
    (void)arg;
    struct ble_gap_conn_desc desc;
    switch (event->type) {
    case BLE_GAP_EVENT_CONNECT:
        ESP_LOGI(TAG, "连接%s status=%d", event->connect.status == 0 ? "建立" : "失败", event->connect.status);
        if (event->connect.status != 0) advertise();
        return 0;
    case BLE_GAP_EVENT_ADV_COMPLETE:
        advertise();
        return 0;
    case BLE_GAP_EVENT_ENC_CHANGE:
        ESP_LOGI(TAG, "加密状态变化 status=%d", event->enc_change.status);
        atomic_store(&s_encrypted, event->enc_change.status == 0);
        return 0;
    case BLE_GAP_EVENT_REPEAT_PAIRING:
        /* 对端已有旧绑定却重新配对（例如电脑上“忽略此设备”后再连）：删掉旧绑定，接受新的 */
        if (ble_gap_conn_find(event->repeat_pairing.conn_handle, &desc) == 0) ble_store_util_delete_peer(&desc.peer_id_addr);
        return BLE_GAP_REPEAT_PAIRING_RETRY;
    default:
        return 0;
    }
}

static void on_hidd(void *handler_args, esp_event_base_t base, int32_t id, void *event_data)
{
    (void)handler_args; (void)base; (void)event_data;
    switch ((esp_hidd_event_t)id) {
    case ESP_HIDD_START_EVENT:      /* NimBLE 主机与控制器同步完成 */
        if (ble_hs_id_infer_auto(0, &s_own_addr_type) != 0) s_own_addr_type = BLE_OWN_ADDR_PUBLIC;
        advertise();
        break;
    case ESP_HIDD_CONNECT_EVENT:
        atomic_store(&s_connected, true);
        ESP_LOGI(TAG, "HID 主机已连接");
        break;
    case ESP_HIDD_DISCONNECT_EVENT:
        atomic_store(&s_connected, false);
        atomic_store(&s_encrypted, false);
        ESP_LOGI(TAG, "HID 主机已断开，重新广播");
        advertise();
        break;
    default:
        break;
    }
}

static void host_task(void *param)
{
    (void)param;
    nimble_port_run();              /* nimble_port_stop() 之后才返回 */
    nimble_port_freertos_deinit();
}

esp_err_t ble_hid_init(const char *device_name, const char *serial)
{
    s_name = device_name;
    esp_err_t err = nimble_port_init();     /* 控制器 + NimBLE 主机 */
    if (err != ESP_OK) return err;

    /* 笔上没有屏幕和键盘：Just Works 配对，绑定并分发密钥，重连时不用再配 */
    ble_hs_cfg.sm_io_cap = BLE_SM_IO_CAP_NO_IO;
    ble_hs_cfg.sm_bonding = 1;
    ble_hs_cfg.sm_mitm = 0;
    ble_hs_cfg.sm_sc = 1;
    ble_hs_cfg.sm_our_key_dist = BLE_SM_PAIR_KEY_DIST_ID | BLE_SM_PAIR_KEY_DIST_ENC;
    ble_hs_cfg.sm_their_key_dist = BLE_SM_PAIR_KEY_DIST_ID | BLE_SM_PAIR_KEY_DIST_ENC;
    ble_hs_cfg.store_status_cb = ble_store_util_status_rr;

    /* VID/PID/版本与 USB 一致（开发标识），写进设备信息服务的 PnP ID */
    static esp_hid_device_config_t config = {
        .vendor_id = 0xcafe, .product_id = 0x4031, .version = 0x0201,
        .manufacturer_name = "AI KEY Development",
        .report_maps = s_maps, .report_maps_len = 1,
    };
    config.device_name = device_name;
    config.serial_number = serial;
    err = esp_hidd_dev_init(&config, ESP_HID_TRANSPORT_BLE, on_hidd, &s_dev);   /* 注册 HID、电池、设备信息服务 */
    if (err != ESP_OK) return err;
    ble_svc_gap_device_name_set(device_name);
    ble_svc_gap_device_appearance_set(ESP_HID_APPEARANCE_MOUSE);

    ble_store_config_init();
    nimble_port_freertos_init(host_task);
    return ESP_OK;
}

bool ble_hid_connected(void) { return atomic_load(&s_connected); }
bool ble_hid_ready(void) { return atomic_load(&s_connected) && atomic_load(&s_encrypted); }

bool ble_hid_mouse(uint8_t buttons, int8_t dx, int8_t dy)
{
    if (!ble_hid_ready()) return false;
    uint8_t report[4] = {buttons, (uint8_t)dx, (uint8_t)dy, 0};
    return esp_hidd_dev_input_set(s_dev, 0, 0, report, sizeof report) == ESP_OK;
}

void ble_hid_battery(uint8_t percent)
{
    if (s_dev) esp_hidd_dev_battery_set(s_dev, percent > 100 ? 100 : percent);
}
