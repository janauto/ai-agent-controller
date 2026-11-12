#include "bsp_pen.h"
#include "driver/gpio.h"
#include "esp_flash.h"
#include "esp_log.h"
#include "esp_psram.h"
#include "esp_rom_sys.h"

static const char *TAG = "bsp";

typedef struct { gpio_num_t pin; int level; } boot_output_t;

esp_err_t bsp_early_init(void)
{
    /* 1. 输出脚：先写电平再切方向，避免切换瞬间出现错误电平。
     *    AMP_EN 低 = NS4168 关断；MOTOR_EN 低 = N 管截止；LED 高 = 灭（共阳）；HALL_PWR 低 = 霍尔断电；
     *    I2S 三根线静止为低。
     *    复位到这里之前这些脚是高阻：AMP_EN、MOTOR_EN 靠板上 100k 下拉保持关，LED 没有电流通路。 */
    static const boot_output_t outs[] = BSP_BOOT_OUTPUTS;
    uint64_t out_mask = 0;
    for (size_t i = 0; i < sizeof outs / sizeof outs[0]; i++) {
        ESP_ERROR_CHECK(gpio_set_level(outs[i].pin, outs[i].level));
        out_mask |= 1ULL << outs[i].pin;
    }
    const gpio_config_t out_cfg = {
        .pin_bit_mask = out_mask,
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&out_cfg));
    for (size_t i = 0; i < sizeof outs / sizeof outs[0]; i++) {
        ESP_ERROR_CHECK(gpio_set_level(outs[i].pin, outs[i].level));
    }

    /* 2. 四个按键：按键到地，板上没有外部上拉，必须开内部上拉（约 45 kΩ）。 */
    static const gpio_num_t keys[] = BSP_KEY_PINS;
    uint64_t key_mask = 0;
    for (size_t i = 0; i < sizeof keys / sizeof keys[0]; i++) key_mask |= 1ULL << keys[i];
    const gpio_config_t key_cfg = {
        .pin_bit_mask = key_mask,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&key_cfg));

    /* 3. 有外部分压/下拉的输入：VBUS_DET（R14 5.1k / R16 10k）、MIC_DOUT（R4 100k 下拉）。 */
    const gpio_config_t in_cfg = {
        .pin_bit_mask = (1ULL << BSP_PIN_VBUS_DET) | (1ULL << BSP_PIN_MIC_DOUT),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&in_cfg));

    /* 4. IMU_INT 没有外部上下拉；BMI270 驱动配置成推挽前先用内部下拉避免悬空。 */
    const gpio_config_t imu_cfg = {
        .pin_bit_mask = 1ULL << BSP_PIN_IMU_INT,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_ENABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&imu_cfg));

    /* VBAT_ADC（GPIO9）、PRESS_ADC（GPIO1）不在这里配置：保持上电默认的高阻，由 bsp_adc_open 交给 ADC。 */

    esp_rom_delay_us(500);   /* 等内部上拉把按键线拉到高电平，随后的第一次读键才可信 */
    ESP_LOGI(TAG, "%s 安全初始态：AMP_EN=0 MOTOR_EN=0 HALL_PWR=0 LED 灭，I2S 静止，按键内部上拉", BSP_BOARD_REVISION);
    return ESP_OK;
}

uint8_t bsp_keys_raw(void)
{
    static const gpio_num_t keys[] = BSP_KEY_PINS;
    uint8_t mask = 0;
    for (unsigned i = 0; i < sizeof keys / sizeof keys[0]; i++) {
        if (gpio_get_level(keys[i]) == 0) {  /* 低有效 */
            mask |= (uint8_t)(1u << i);
        }
    }
    return mask;
}

bool bsp_vbus_present(void)
{
    return gpio_get_level(BSP_PIN_VBUS_DET) != 0;
}

esp_err_t bsp_check_memory(uint32_t *flash_bytes, uint32_t *psram_bytes)
{
    uint32_t flash = 0;
    esp_err_t err = esp_flash_get_size(NULL, &flash);
    size_t psram = esp_psram_is_initialized() ? esp_psram_get_size() : 0;
    if (flash_bytes) *flash_bytes = flash;
    if (psram_bytes) *psram_bytes = (uint32_t)psram;
    if (err != ESP_OK) return err;
    if (flash != BSP_FLASH_BYTES || psram != BSP_PSRAM_BYTES) {
        ESP_LOGE(TAG, "容量不符：Flash %lu/%u，PSRAM %u/%u",
                 (unsigned long)flash, BSP_FLASH_BYTES, (unsigned)psram, BSP_PSRAM_BYTES);
        return ESP_ERR_INVALID_SIZE;
    }
    return ESP_OK;
}

const char *bsp_reset_reason_str(esp_reset_reason_t r)
{
    switch (r) {
    case ESP_RST_POWERON:   return "上电";
    case ESP_RST_EXT:       return "外部复位";
    case ESP_RST_SW:        return "软件复位";
    case ESP_RST_PANIC:     return "异常崩溃";
    case ESP_RST_INT_WDT:   return "中断看门狗";
    case ESP_RST_TASK_WDT:  return "任务看门狗";
    case ESP_RST_WDT:       return "其他看门狗";
    case ESP_RST_DEEPSLEEP: return "深睡唤醒";
    case ESP_RST_BROWNOUT:  return "掉电保护";
    case ESP_RST_USB:       return "USB 复位";
    case ESP_RST_JTAG:      return "JTAG 复位";
    default:                return "未知";
    }
}
