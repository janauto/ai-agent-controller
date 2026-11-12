/* 由 tools/gen_board.py 从 spec/board.json 生成，不要手改。 */
#pragma once
#define BSP_BOARD_REVISION "AIPEN-P1"
#define BSP_BOARD_MCU "ESP32-S3-PICO-1-N8R8"
#define BSP_FLASH_BYTES 8388608u
#define BSP_PSRAM_BYTES 8388608u

#define BSP_PIN_BOOT_N 0 /* net BOOT_N, strap */
#define BSP_PIN_PRESS_ADC 1 /* net PRESS_ADC, adc */
#define BSP_PIN_VBUS_DET 7 /* net VBUS_DET, in */
#define BSP_PIN_KEY_S 8 /* net KEY_S, in, active low, pull up */
#define BSP_PIN_VBAT_ADC 9 /* net VBAT_ADC, adc */
#define BSP_PIN_I2S_BCLK 10 /* net I2S_BCLK, out */
#define BSP_PIN_I2S_WS 11 /* net I2S_WS, out */
#define BSP_PIN_MIC_DOUT 12 /* net MIC_DOUT, in */
#define BSP_PIN_KEY_L 13 /* net KEY_L, in, active low, pull up */
#define BSP_PIN_KEY_V 14 /* net KEY_V, in, active low, pull up */
#define BSP_PIN_KEY_R 15 /* net KEY_R, in, active low, pull up */
#define BSP_PIN_IMU_INT 16 /* net IMU_INT, in, pull down */
#define BSP_PIN_I2C_SDA 17 /* net I2C_SDA, od */
#define BSP_PIN_I2C_SCL 18 /* net I2C_SCL, od */
#define BSP_PIN_USB_DM 19 /* net USB_DM, usb */
#define BSP_PIN_USB_DP 20 /* net USB_DP, usb */
#define BSP_PIN_SPK_DIN 21 /* net SPK_DIN, out */
#define BSP_PIN_LED_R 38 /* net LED_R, out, active low */
#define BSP_PIN_LED_G 39 /* net LED_G, out, active low */
#define BSP_PIN_LED_B 40 /* net LED_B, out, active low */
#define BSP_PIN_HALL_PWR 41 /* net HALL_PWR, out */
#define BSP_PIN_UART_TX 43 /* net UART_TX, uart */
#define BSP_PIN_UART_RX 44 /* net UART_RX, uart */
#define BSP_PIN_AMP_EN 47 /* net AMP_EN, out */
#define BSP_PIN_MOTOR_EN 48 /* net MOTOR_EN, out */

/* 上电安全态：这些输出在 bsp_early_init() 里第一时间驱动到给定电平（功放关、马达关、灯灭、I2S 静止） */
#define BSP_BOOT_OUTPUTS { {BSP_PIN_I2S_BCLK, 0}, {BSP_PIN_I2S_WS, 0}, {BSP_PIN_SPK_DIN, 0}, {BSP_PIN_LED_R, 1}, {BSP_PIN_LED_G, 1}, {BSP_PIN_LED_B, 1}, {BSP_PIN_HALL_PWR, 0}, {BSP_PIN_AMP_EN, 0}, {BSP_PIN_MOTOR_EN, 0} }
/* 按键顺序与控制核心位图一致：bit0 L, bit1 R, bit2 V, bit3 S；低有效，内部上拉 */
#define BSP_KEY_PINS { BSP_PIN_KEY_L, BSP_PIN_KEY_R, BSP_PIN_KEY_V, BSP_PIN_KEY_S }

#define BSP_I2C_FREQ_HZ 100000u
#define BSP_I2C_TIMEOUT_MS 20
#define BSP_I2C_RETRIES 2
#define BSP_I2C_ADDR_BMI270 0x68 /* 7 位地址 */
#define BSP_I2S_SAMPLE_HZ 32000u
#define BSP_I2S_SLOT_BITS 32u
#define BSP_PCM_OUTPUT_HZ 16000u

/* RGB 状态灯：共阳，GPIO 拉低点亮。颜色与引脚的对应以实物为准，改 board.json 的 led.color_nets 即可重映射 */
#define BSP_LED_PIN_RED BSP_PIN_LED_R
#define BSP_LED_PIN_GREEN BSP_PIN_LED_G
#define BSP_LED_PIN_BLUE BSP_PIN_LED_B
#define BSP_LED_PWM_HZ 4000u
#define BSP_HAPTIC_ERM_PWM_HZ 20000u
#define BSP_HAPTIC_LRA_HZ 235u
#define BSP_HAPTIC_MAX_ON_MS 2000u /* 驱动层硬时限，与模式逻辑无关 */
#define BSP_VBAT_ADC_CHANNEL 8 /* ADC1_CH8 = GPIO9 */
#define BSP_VBAT_SAMPLES 16u
/* 笔尖压感：线性霍尔 DRV5055A3，HALL_PWR 高 = 供电；输出直连 ADC1，与电池电压共用同一个 ADC 单元 */
#define BSP_PRESS_ADC_CHANNEL 0 /* ADC1_CH0 = GPIO1 */
#define BSP_TIP_PERIOD_MS 5u /* 200 Hz */
#define BSP_TIP_OVERSAMPLE 8u
#define BSP_TIP_SETTLE_MS 2u
