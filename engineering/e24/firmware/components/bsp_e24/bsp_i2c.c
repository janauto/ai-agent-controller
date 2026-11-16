#include "bsp_i2c.h"
#include "bsp_pins.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_rom_sys.h"

static const char *TAG = "bsp_i2c";
static i2c_master_bus_handle_t s_bus;
static bsp_i2c_recovery_t s_rec;

/* 按 I2C 规范的总线恢复：SDA 被从机拉低时，用 GPIO 开漏方式打最多 9 个 SCL 时钟让它把字节吐完，
 * 再发一个 STOP。外部 4.7k 上拉，所以“释放”就是输出 1。 */
static void bus_clear(void)
{
    const gpio_num_t sda = BSP_PIN_I2C_SDA, scl = BSP_PIN_I2C_SCL;
    const gpio_config_t c = {
        .pin_bit_mask = (1ULL << sda) | (1ULL << scl),
        .mode = GPIO_MODE_INPUT_OUTPUT_OD,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&c);
    gpio_set_level(scl, 1);
    gpio_set_level(sda, 1);
    esp_rom_delay_us(20);
    s_rec.sda_low_before = gpio_get_level(sda) == 0;
    s_rec.scl_low_before = gpio_get_level(scl) == 0;
    s_rec.clocks = 0;
    while (gpio_get_level(sda) == 0 && s_rec.clocks < 9) {
        gpio_set_level(scl, 0); esp_rom_delay_us(5);
        gpio_set_level(scl, 1); esp_rom_delay_us(5);
        s_rec.clocks++;
    }
    /* STOP：SCL 高时 SDA 由低变高 */
    gpio_set_level(scl, 0); esp_rom_delay_us(5);
    gpio_set_level(sda, 0); esp_rom_delay_us(5);
    gpio_set_level(scl, 1); esp_rom_delay_us(5);
    gpio_set_level(sda, 1); esp_rom_delay_us(5);
    s_rec.sda_high_after = gpio_get_level(sda) != 0;
    s_rec.scl_high_after = gpio_get_level(scl) != 0;
}

const bsp_i2c_recovery_t *bsp_i2c_recovery(void) { return &s_rec; }

esp_err_t bsp_i2c_reset_bus(void) { return s_bus ? i2c_master_bus_reset(s_bus) : ESP_ERR_INVALID_STATE; }

esp_err_t bsp_i2c_init(void)
{
    if (s_bus) return ESP_OK;
    bus_clear();
    if (s_rec.sda_low_before || s_rec.scl_low_before || !s_rec.sda_high_after || !s_rec.scl_high_after) {
        ESP_LOGW(TAG, "清总线：SDA 原%s、SCL 原%s，打了 %d 个时钟，之后 SDA %s、SCL %s",
                 s_rec.sda_low_before ? "低" : "高", s_rec.scl_low_before ? "低" : "高", s_rec.clocks,
                 s_rec.sda_high_after ? "高" : "低", s_rec.scl_high_after ? "高" : "低");
    }
    const i2c_master_bus_config_t cfg = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = BSP_PIN_I2C_SDA,
        .scl_io_num = BSP_PIN_I2C_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = false,   /* 板上 R1/R2 4.7k */
    };
    esp_err_t err = i2c_new_master_bus(&cfg, &s_bus);
    if (err == ESP_OK) ESP_LOGI(TAG, "I2C SDA=%d SCL=%d %u Hz", BSP_PIN_I2C_SDA, BSP_PIN_I2C_SCL, (unsigned)BSP_I2C_FREQ_HZ);
    return err;
}

i2c_master_bus_handle_t bsp_i2c_bus(void) { return s_bus; }

esp_err_t bsp_i2c_add(uint8_t addr7, i2c_master_dev_handle_t *dev)
{
    const i2c_device_config_t d = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = addr7,
        .scl_speed_hz = BSP_I2C_FREQ_HZ,
    };
    return i2c_master_bus_add_device(s_bus, &d, dev);
}

bool bsp_i2c_probe(uint8_t addr7)
{
    return s_bus && i2c_master_probe(s_bus, addr7, BSP_I2C_TIMEOUT_MS) == ESP_OK;
}
