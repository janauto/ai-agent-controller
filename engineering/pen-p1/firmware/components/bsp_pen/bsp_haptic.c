#include "bsp_haptic.h"
#include <stdatomic.h>
#include "bsp_pins.h"
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "esp_log.h"
#include "esp_timer.h"

static const char *TAG = "bsp_haptic";
#define MODE LEDC_LOW_SPEED_MODE
#define TIMER LEDC_TIMER_1           /* LEDC_TIMER_0 给状态灯 */
#define CHANNEL LEDC_CHANNEL_3       /* 通道 0–2 给状态灯 */
#define RESOLUTION LEDC_TIMER_10_BIT
#define DUTY_MAX 1023u

static esp_timer_handle_t s_guard;
static bool s_ready, s_on, s_lra;
static atomic_bool s_blocked, s_fired;

static void force_off(void) { ledc_stop(MODE, CHANNEL, 0); }   /* 空闲电平 0 = N 管截止 */

static void on_guard(void *arg)
{
    (void)arg;
    atomic_store(&s_blocked, true);
    atomic_store(&s_fired, true);
    force_off();
}

esp_err_t bsp_haptic_init(void)
{
    if (s_ready) return ESP_OK;
    gpio_set_level(BSP_PIN_MOTOR_EN, 0);
    /* 低速模式的定时器共用一个时钟源：和状态灯一样明确用 APB（80 MHz），不用自动选择 */
    const ledc_timer_config_t timer = {
        .speed_mode = MODE, .duty_resolution = RESOLUTION, .timer_num = TIMER,
        .freq_hz = BSP_HAPTIC_ERM_PWM_HZ, .clk_cfg = LEDC_USE_APB_CLK,
    };
    esp_err_t err = ledc_timer_config(&timer);
    if (err != ESP_OK) return err;
    const ledc_channel_config_t ch = {
        .gpio_num = BSP_PIN_MOTOR_EN, .speed_mode = MODE, .channel = CHANNEL,
        .intr_type = LEDC_INTR_DISABLE, .timer_sel = TIMER, .duty = 0, .hpoint = 0,
    };
    err = ledc_channel_config(&ch);
    if (err != ESP_OK) return err;
    force_off();
    const esp_timer_create_args_t guard = {.callback = on_guard, .name = "haptic_guard"};
    err = esp_timer_create(&guard, &s_guard);
    if (err != ESP_OK) return err;
    s_ready = true;
    ESP_LOGI(TAG, "马达 GPIO%d：ERM %u Hz PWM / LRA %u Hz，单次通电上限 %u ms，当前关",
             BSP_PIN_MOTOR_EN, (unsigned)BSP_HAPTIC_ERM_PWM_HZ, (unsigned)BSP_HAPTIC_LRA_HZ, (unsigned)BSP_HAPTIC_MAX_ON_MS);
    return ESP_OK;
}

void bsp_haptic_set(uint8_t level, bool lra)
{
    if (!s_ready) return;
    if (level == 0) {
        force_off();
        if (s_on) { esp_timer_stop(s_guard); s_on = false; }
        atomic_store(&s_blocked, false);
        return;
    }
    if (atomic_load(&s_blocked)) return;   /* 硬时限动作后，回到 0 之前不再开 */
    if (level > 100) level = 100;
    if (!s_on || lra != s_lra) {
        ledc_set_freq(MODE, TIMER, lra ? BSP_HAPTIC_LRA_HZ : BSP_HAPTIC_ERM_PWM_HZ);
        s_lra = lra;
    }
    if (!s_on) {
        s_on = true;
        esp_timer_start_once(s_guard, (uint64_t)BSP_HAPTIC_MAX_ON_MS * 1000u);
    }
    uint32_t duty = lra ? (uint32_t)level * (DUTY_MAX / 2u) / 100u : (uint32_t)level * DUTY_MAX / 100u;
    ledc_set_duty(MODE, CHANNEL, duty);
    ledc_update_duty(MODE, CHANNEL);
    if (atomic_load(&s_blocked)) force_off();   /* 定时器恰好在上面几行之间触发：以关为准 */
}

bool bsp_haptic_limit_fired(void) { return atomic_load(&s_fired); }
