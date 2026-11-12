/* AI 笔 P1 无线档主程序：BLE HID 鼠标 + 电池服务。仅编译通过，未在实物上验证。
 *
 * 和联调档共用同一套指向核心（pointer.c）、按键去抖（controller.c）、外设服务（pen_svc.c）
 * 和 NVS 里的指向参数（在联调档用 penctl 调好、save 之后，这里直接生效）。
 * 这里没有：USB 设备栈、上位机 v1 协议、配置通道、麦克风、提示音。日志走 USB-Serial-JTAG。
 * L / R = 鼠标左右键；V、S 在本档没有功能（它们的语义要靠上位机协议）。
 * 书写模式 1（落笔即左键）在这里同样生效；模式、门限、量程取自 NVS，要先在联调档用 penctl 设好并 tip save。
 * 不做 USB / BLE 自动切换：烧哪个档位就走哪条通道。 */
#include <inttypes.h>
#include <stdio.h>
#include "app.h"
#include "ble_hid.h"
#include "bsp_i2c.h"
#include "bsp_pen.h"
#include "bsp_power.h"
#include "controller.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "imu_bmi270.h"
#include "nvs_flash.h"
#include "pen_svc.h"
#include "pointer.h"
#include "ptr_store.h"
#include "sdkconfig.h"

static const char *TAG = "pen-ble";
#define REPORT_PERIOD_MS 8u          /* 约 125 Hz；BLE 连接间隔通常 7.5–15 ms，再快也发不出去 */
#define FAULT_IMU 1u

static ak_controller s_ctrl;
static ak_pointer s_ptr;
static SemaphoreHandle_t s_lock;     /* 保护 s_ptr 与位移累加 */
static int32_t s_acc_x, s_acc_y;
static volatile bool s_imu_ok, s_imu_go;
static TaskHandle_t s_imu_task;

static uint32_t now_ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }
static void on_event(void *ctx, const ak_event *e) { (void)ctx; (void)e; }

/* 与联调档 link_app.c 的 imu_task 相同的读数 → 指向核心 → 累加位移，去掉了 USB 遥测 */
static void imu_task(void *arg)
{
    (void)arg;
    uint32_t errors = 0;
    while (!s_imu_go) ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    for (;;) {
        ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(20));
        imu_sample_t s;
        if (imu_read(&s) != ESP_OK) {
            if (++errors == 10) {
                s_imu_ok = false;
                ESP_LOGE(TAG, "IMU 连续读失败，停用指向（重启后恢复）");
                for (;;) ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
            }
            continue;
        }
        errors = 0;
        if (s.dt <= 0) continue;
        int16_t dx = 0, dy = 0;
        xSemaphoreTake(s_lock, portMAX_DELAY);
        if (ak_pointer_feed(&s_ptr, s.gyro_dps, s.accel_g, s.dt, now_ms(), &dx, &dy)) { s_acc_x += dx; s_acc_y += dy; }
        xSemaphoreGive(s_lock);
    }
}

static int8_t take8(int32_t *acc)
{
    int32_t v = *acc > 127 ? 127 : (*acc < -127 ? -127 : *acc);
    *acc -= v;
    return (int8_t)v;
}

void app_ble(void)
{
    ESP_ERROR_CHECK(bsp_early_init());
    esp_err_t nv = nvs_flash_init();
    if (nv != ESP_OK) ESP_LOGE(TAG, "NVS 初始化失败 %s：蓝牙绑定和指向参数都存不了，不自动擦除", esp_err_to_name(nv));
    app_report_identity();
    ESP_LOGW(TAG, "无线档仅编译通过，未在实物上验证");

    s_lock = xSemaphoreCreateMutex();
    ak_pointer_cfg pcfg;
    if (!ptr_store_load(&pcfg)) { ak_pointer_default_cfg(&pcfg); ESP_LOGI(TAG, "指向参数：默认值"); }
    else ESP_LOGI(TAG, "指向参数：已从 NVS 读取");
    ak_pointer_init(&s_ptr, &pcfg);
    ak_init(&s_ctrl, esp_random() | 1u, bsp_keys_raw(), now_ms(), on_event, NULL);

    pen_svc_init(now_ms());
    pen_svc_log_power(TAG);

    if (bsp_i2c_init() != ESP_OK) ESP_LOGE(TAG, "I2C 初始化失败");
    xTaskCreatePinnedToCore(imu_task, "imu", 4096, NULL, 10, &s_imu_task, 1);
    if (imu_init(CONFIG_PEN_IMU_ODR_HZ, s_imu_task) == ESP_OK) {
        s_imu_ok = true;
        s_imu_go = true;
        xTaskNotifyGive(s_imu_task);
        ESP_LOGI(TAG, "陀螺仪：请静置约 1.2 s 完成上电校准");
    } else {
        ESP_LOGE(TAG, "IMU 不可用：保留按键，停用指向");
    }

    static char serial[13];
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_BT);
    snprintf(serial, sizeof serial, "%02X%02X%02X%02X%02X%02X", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    bool ble_ok = nv == ESP_OK && ble_hid_init("AI PEN P1", serial) == ESP_OK;
    if (!ble_ok) ESP_LOGE(TAG, "蓝牙初始化失败：只剩本地功能");

    uint8_t last_buttons = s_ctrl.buttons, sent_buttons = 0, sent_percent = 0xff;
    bool was_ready = false, was_cal = false, tip_blocked = false;
    uint32_t last_report = 0;
    for (;;) {
        uint32_t t = now_ms();
        ak_poll(&s_ctrl, bsp_keys_raw(), t);
        if (s_ctrl.buttons != last_buttons) {   /* 点击稳定 */
            last_buttons = s_ctrl.buttons;
            xSemaphoreTake(s_lock, portMAX_DELAY); ak_pointer_button_edge(&s_ptr, t); xSemaphoreGive(s_lock);
        }
        bool cal = ak_pointer_calibrated(&s_ptr);
        if (cal != was_cal) { was_cal = cal; ESP_LOGI(TAG, "陀螺仪%s", cal ? "已校准" : "未校准"); }

        bool ready = ble_ok && ble_hid_ready();
        if (ready != was_ready) {
            was_ready = ready;
            sent_buttons = 0;
            sent_percent = 0xff;
        }
        if (!ready) {   /* 没连上时不攒位移，连上瞬间光标不跳 */
            xSemaphoreTake(s_lock, portMAX_DELAY); s_acc_x = s_acc_y = 0; ak_pointer_recenter(&s_ptr); xSemaphoreGive(s_lock);
        }

        /* 书写模式 1：没连上时落的笔不算，连上后要先抬笔再落笔才按下左键 */
        bool tip_click = pen_tip_click();
        if (!tip_click) tip_blocked = false;
        else if (!ready) tip_blocked = true;

        /* 状态灯：已连接 = 青色常亮（借用“上位机接管”的灯效），广播中 = 待机呼吸 */
        const pen_status_t status = {
            .error = !s_imu_ok || !ble_ok,
            .calibrating = s_imu_ok && !cal,
            .host = ready,
        };
        if (pen_svc_poll(t, &status)) {
            ESP_LOGE(TAG, "电池 %u mV 低于关机门限且没插 USB：进深睡保护，插 USB 唤醒", pen_battery()->mv);
            vTaskDelay(pdMS_TO_TICKS(100));
            bsp_power_deep_sleep(false);
        }

        if (ready) {
            const ak_batt *batt = pen_battery();
            if (batt->valid && batt->percent != sent_percent) { sent_percent = batt->percent; ble_hid_battery(sent_percent); }

            /* bit0 左键 bit1 右键，与 HID 鼠标按键位一致；书写模式 1 落笔时并入左键 */
            uint8_t buttons = (uint8_t)(s_ctrl.hid_buttons | (tip_click && !tip_blocked ? AK_L : 0));
            xSemaphoreTake(s_lock, portMAX_DELAY);
            bool moved = s_acc_x || s_acc_y;
            xSemaphoreGive(s_lock);
            if ((buttons != sent_buttons || moved) && t - last_report >= REPORT_PERIOD_MS) {
                xSemaphoreTake(s_lock, portMAX_DELAY);
                int8_t x = take8(&s_acc_x), y = take8(&s_acc_y);
                xSemaphoreGive(s_lock);
                if (ble_hid_mouse(buttons, x, y)) {
                    sent_buttons = buttons;
                } else {   /* 没发出去：位移放回去，下次再发 */
                    xSemaphoreTake(s_lock, portMAX_DELAY); s_acc_x += x; s_acc_y += y; xSemaphoreGive(s_lock);
                }
                last_report = t;
            }
        }
        vTaskDelay(1);
    }
}
