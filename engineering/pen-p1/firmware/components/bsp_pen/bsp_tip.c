#include "bsp_tip.h"
#include <stdatomic.h>
#include "bsp_adc.h"
#include "bsp_pins.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "bsp_tip";

static bsp_adc_chan_t s_chan;
static TaskHandle_t s_task;
static atomic_bool s_on;
static atomic_uint s_latest;      /* 高 16 位序号，低 16 位毫伏 */
static uint16_t s_taken_seq;
static atomic_uint s_on_tick;

/* 去掉一个最高、一个最低后平均 */
static uint16_t trimmed_mean(const uint16_t *v, unsigned n)
{
    uint32_t sum = 0;
    uint16_t lo = v[0], hi = v[0];
    for (unsigned i = 0; i < n; i++) {
        sum += v[i];
        if (v[i] < lo) lo = v[i];
        if (v[i] > hi) hi = v[i];
    }
    return (uint16_t)((sum - lo - hi + (n - 2) / 2) / (n - 2));
}

static void sample_task(void *arg)
{
    (void)arg;
    uint16_t buf[BSP_TIP_OVERSAMPLE], seq = 0;
    TickType_t last = xTaskGetTickCount();
    for (;;) {
        if (!atomic_load(&s_on)) {              /* 断电时睡着，上电时被唤醒 */
            ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
            last = xTaskGetTickCount();
            continue;
        }
        /* 供电后先等霍尔输出稳定（多等一个节拍，保证不少于 BSP_TIP_SETTLE_MS） */
        if ((TickType_t)(xTaskGetTickCount() - (TickType_t)atomic_load(&s_on_tick)) > pdMS_TO_TICKS(BSP_TIP_SETTLE_MS)) {
            if (bsp_adc_read_mv(s_chan, buf, BSP_TIP_OVERSAMPLE, false) == ESP_OK) {
                uint16_t mv = trimmed_mean(buf, BSP_TIP_OVERSAMPLE);
                if (atomic_load(&s_on)) atomic_store(&s_latest, (unsigned)(++seq) << 16 | mv);   /* 采样途中被断电：这份作废 */
            }   /* 读失败：这一拍不出样本，下一拍再读 */
        }
        vTaskDelayUntil(&last, pdMS_TO_TICKS(BSP_TIP_PERIOD_MS));
    }
}

esp_err_t bsp_tip_init(void)
{
    if (s_task) return ESP_OK;
    gpio_set_level(BSP_PIN_HALL_PWR, 0);
    gpio_set_drive_capability(BSP_PIN_HALL_PWR, GPIO_DRIVE_CAP_3);   /* 最强驱动档，减小 6 mA 负载下的压降 */
    esp_err_t err = bsp_adc_open(BSP_PRESS_ADC_CHANNEL, &s_chan);
    if (err != ESP_OK) return err;
    /* 优先级低于 IMU（10）和音频（8），放在核 1，不和主循环抢核 0 */
    if (xTaskCreatePinnedToCore(sample_task, "tip", 3072, NULL, 6, &s_task, 1) != pdPASS) return ESP_ERR_NO_MEM;
    ESP_LOGI(TAG, "笔尖霍尔：供电 GPIO%d（当前断电），输出 ADC1_CH%d GPIO%d，%u ms 一次 × %u 个样本，校准%s",
             BSP_PIN_HALL_PWR, BSP_PRESS_ADC_CHANNEL, BSP_PIN_PRESS_ADC, (unsigned)BSP_TIP_PERIOD_MS,
             (unsigned)BSP_TIP_OVERSAMPLE, bsp_adc_calibrated(s_chan) ? "可用" : "不可用");
    return ESP_OK;
}

void bsp_tip_power(bool on)
{
    if (!s_task || on == atomic_load(&s_on)) return;
    s_taken_seq = (uint16_t)(atomic_load(&s_latest) >> 16);   /* 之前留下的样本不再交出去 */
    gpio_set_level(BSP_PIN_HALL_PWR, on);
    if (on) atomic_store(&s_on_tick, (unsigned)xTaskGetTickCount());
    atomic_store(&s_on, on);
    if (on) xTaskNotifyGive(s_task);
}

bool bsp_tip_take(uint16_t *mv)
{
    if (!atomic_load(&s_on)) return false;
    unsigned v = atomic_load(&s_latest);
    uint16_t seq = (uint16_t)(v >> 16);
    if (seq == s_taken_seq) return false;
    s_taken_seq = seq;
    *mv = (uint16_t)v;
    return true;
}

bool bsp_tip_calibrated(void) { return bsp_adc_calibrated(s_chan); }
