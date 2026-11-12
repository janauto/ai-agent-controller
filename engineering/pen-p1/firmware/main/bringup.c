/* AI 笔 P1 点亮程序：验证板级基础，不启用 I2S、USB 设备栈和无线。
 * 日志走 USB-Serial-JTAG（idf.py monitor）。验证项见 engineering/pen-p1/README.md 的上板点亮清单。
 *
 * 用到的外设：GPIO（按键内部上拉、VBUS_DET）、ADC（电池电压）、LEDC（状态灯、马达）、I2C（只探测 BMI270 地址）。
 * 上电后马达保持关；不接上位机也能逐项检查：
 *   上电    状态灯依次亮 红 → 绿 → 蓝（顺序不对就改 board.json 的 led.color_nets）
 *   按 L    状态灯切到下一个测试颜色：红 → 绿 → 蓝 → 白 → 回到自动
 *   按 R    振一下“确认”
 *   按 S    振两下“连击”
 *   按 V    振三下“警告”
 *   笔尖    上电后强制进“只上报”模式（不存盘）：霍尔供电、自动取零点，落笔 / 抬笔各打一条日志，心跳里带读数 */
#include <inttypes.h>
#include "app.h"
#include "bsp_i2c.h"
#include "bsp_pen.h"
#include "controller.h"
#include "devcfg.h"
#include "esp_app_desc.h"
#include "esp_chip_info.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "haptic.h"
#include "pen_svc.h"
#include "tip.h"

static const char *TAG = "pen-bringup";

static uint32_t now_ms(void)
{
    return (uint32_t)(esp_timer_get_time() / 1000);
}

static const char *event_name(uint8_t type)
{
    static const char *names[] = {"?", "EDGE", "OWNER", "MIC", "DRAW_STATE", "HAPTIC",
                                  "RESET_INPUT", "CENTER", "ACK", "FAULT"};
    return type < sizeof names / sizeof names[0] ? names[type] : "?";
}

/* 强制状态灯显示一个颜色；index 超出范围时回到自动 */
static void led_test(unsigned index, uint16_t hold_ms)
{
    static const uint8_t colors[][3] = {{255, 0, 0}, {0, 255, 0}, {0, 0, 255}, {255, 255, 255}};
    static const char *names[] = {"红", "绿", "蓝", "白"};
    uint8_t args[8] = {0}, status[16];
    if (index < sizeof colors / sizeof colors[0]) {
        args[0] = 2;
        args[2] = colors[index][0]; args[3] = colors[index][1]; args[4] = colors[index][2];
        args[5] = (uint8_t)hold_ms; args[6] = (uint8_t)(hold_ms >> 8);
        ESP_LOGI(TAG, "状态灯：%s", names[index]);
    } else {
        ESP_LOGI(TAG, "状态灯：自动");
    }
    pen_svc_config(AK_DCFG_LED_SET, args, status, now_ms());
}

/* 控制核心发出的事件：打印，用来确认去抖和“启动时按住的键要先松开”规则在真机上生效；
 * 按下沿顺带触发灯和马达的自检动作。 */
static void on_event(void *ctx, const ak_event *e)
{
    (void)ctx;
    static unsigned led_step;
    ESP_LOGI(TAG, "事件 %-11s 键位 0x%X 值 %u 序号 %" PRIu32 " t=%" PRIu32 "ms",
             event_name(e->type), e->buttons, e->value, e->sequence, e->time_ms);
    if (e->type != AK_EDGE) return;
    uint8_t pressed = e->value & e->buttons;
    if (pressed & AK_L) { led_test(led_step, 0); led_step = (led_step + 1) % 5; }
    if (pressed & AK_R) ESP_LOGI(TAG, "振动 确认 %s", pen_haptic_play(AK_HAP_CLICK, 100, e->time_ms) ? "开始" : "被拒绝");
    if (pressed & AK_SIDE) ESP_LOGI(TAG, "振动 连击 %s", pen_haptic_play(AK_HAP_DOUBLE, 100, e->time_ms) ? "开始" : "被拒绝");
    if (pressed & AK_VOICE) ESP_LOGI(TAG, "振动 警告 %s", pen_haptic_play(AK_HAP_WARN, 100, e->time_ms) ? "开始" : "被拒绝");
}

void app_report_identity(void)
{
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    const esp_app_desc_t *app = esp_app_get_description();
    const esp_partition_t *run = esp_ota_get_running_partition();
    ESP_LOGI(TAG, "板型 %s | 固件 %s %s | IDF %s", BSP_BOARD_REVISION, app->project_name, app->version, app->idf_ver);
    ESP_LOGI(TAG, "芯片 ESP32-S3 rev v%d.%d，%d 核 | 运行分区 %s @0x%" PRIx32,
             chip.revision / 100, chip.revision % 100, chip.cores, run ? run->label : "?", run ? run->address : 0);
    ESP_LOGI(TAG, "复位原因：%s", bsp_reset_reason_str(esp_reset_reason()));

    uint32_t flash = 0, psram = 0;
    esp_err_t err = bsp_check_memory(&flash, &psram);
    ESP_LOGI(TAG, "Flash %" PRIu32 " KB，PSRAM %" PRIu32 " KB -> %s",
             flash / 1024, psram / 1024, err == ESP_OK ? "PASS" : "FAIL");
}

void app_bringup(void)
{
    ESP_ERROR_CHECK(bsp_early_init());
    app_report_identity();

    uint8_t raw = bsp_keys_raw();
    if (raw) {
        ESP_LOGW(TAG, "启动时有键按住 0x%X：松开前不会产生动作（四个键都读成按下 = 内部上拉没起作用）", raw);
    }

    pen_svc_init(now_ms());
    pen_svc_log_power(TAG);
    ESP_LOGI(TAG, "外设：振动 %s | 状态灯 %s | 电量 ADC %s", pen_svc_haptic_ok() ? "就绪" : "失败",
             pen_svc_led_ok() ? "就绪" : "失败", pen_svc_battery_ok() ? "就绪" : "失败");

    /* I2C 上只有 BMI270：只发地址看应答，不写寄存器 */
    if (bsp_i2c_init() == ESP_OK) {
        ESP_LOGI(TAG, "I2C 探测：BMI270 0x%02X %s", BSP_I2C_ADDR_BMI270, bsp_i2c_probe(BSP_I2C_ADDR_BMI270) ? "ACK" : "无应答");
    } else {
        ESP_LOGE(TAG, "I2C 初始化失败");
    }

    /* 状态灯自检：红、绿、蓝各 400 ms。马达不自检，按键才动。 */
    const pen_status_t idle = {0};
    ESP_LOGI(TAG, "状态灯自检：接下来依次应为 红、绿、蓝");
    for (unsigned i = 0; i < 3; i++) {
        led_test(i, 400);
        for (int k = 0; k < 40; k++) { pen_svc_poll(now_ms(), &idle); vTaskDelay(pdMS_TO_TICKS(10)); }
    }

    /* 笔尖压感：点亮档不读 NVS，直接开“只上报”，方便装好笔芯后看数值 */
    uint8_t tip_args[8] = {AK_TIP_SUB_MODE, AK_TIP_REPORT}, tip_status[AK_TIP_STATUS_SIZE];
    uint8_t tip_code = pen_svc_config(AK_DCFG_TIP, tip_args, tip_status, now_ms());
    ESP_LOGI(TAG, "笔尖压感：%s。取零点约 0.3 s，期间笔尖悬空别碰", tip_code == AK_DCFG_OK ? "霍尔已供电" : "不可用");
    bool tip_down = false;

    static ak_controller ctrl;
    ak_init(&ctrl, esp_random(), raw, now_ms(), on_event, NULL);

    uint8_t last_raw = raw;
    uint32_t last_beat = now_ms();
    bool cutoff_warned = false;
    for (;;) {
        uint32_t t = now_ms();
        raw = bsp_keys_raw();
        if (raw != last_raw) {
            ESP_LOGD(TAG, "原始电平 0x%X -> 0x%X t=%" PRIu32 "ms", last_raw, raw, t);
            last_raw = raw;
        }
        ak_poll(&ctrl, raw, t);

        /* 点亮档只提示，不进深睡：首板的分压和 ADC 还没核对过，避免读数异常时板子看起来像坏了 */
        if (pen_svc_poll(t, &idle) && !cutoff_warned) {
            cutoff_warned = true;
            ESP_LOGE(TAG, "电池到关机门限（%u mV）：点亮档只提示，联调档会进深睡", pen_battery()->mv);
        }

        const ak_tip *tip = pen_tip();
        if (tip->down != tip_down) {
            tip_down = tip->down;
            ESP_LOGI(TAG, "笔尖 %s 压力 %u 读数 %u mV 基线 %u mV", tip_down ? "落笔" : "抬笔", tip->pressure, tip->raw_mv, ak_tip_baseline_mv(tip));
        }

        if (t - last_beat >= 5000) {
            last_beat = t;
            const ak_batt *b = pen_battery();
            ESP_LOGI(TAG, "笔尖 读数 %u mV 基线 %u mV 压力 %u 抖动 %u mV%s%s", tip->raw_mv, tip->zeroed ? ak_tip_baseline_mv(tip) : 0,
                     tip->pressure, tip->noise_mv, tip->zeroed ? "" : " 未取零", tip->saturated ? " 饱和" : "");
            ESP_LOGI(TAG, "心跳 键位 0x%X | 电池 %u mV %u%%%s | VBUS %s | 内部堆 %u KB | PSRAM 空闲 %u KB", ctrl.buttons,
                     b->mv, b->percent, b->valid ? "" : "（无效）", pen_vbus() ? "有" : "无",
                     (unsigned)(heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024),
                     (unsigned)(heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024));
        }
        vTaskDelay(pdMS_TO_TICKS(2));
    }
}
