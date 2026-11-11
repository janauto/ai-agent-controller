#ifndef AIKEY_LEDFX_H
#define AIKEY_LEDFX_H
/* RGB 状态灯纯逻辑（AI 笔 P1）：不依赖 IDF，可在电脑端单元测试。
 *
 * 输入一组布尔状态，按固定优先级选一个灯效，再按时间算出此刻的 R/G/B（0–255，已乘亮度上限）。
 * 共阳、低有效、PWM 这些硬件细节在 bsp_led 里处理。
 *
 * 优先级（高 → 低）与灯效：
 *   RECORDING   红色常亮       麦克风闸门已打开（隐私指示，任何时候都不被别的状态盖住）
 *   MIC_WAIT    红色快闪       已请求录音，麦克风还没稳定
 *   ERROR       品红双闪       硬件故障位（IMU / 音频 / 振动）
 *   LOW         红色慢闪       低电且没插 USB
 *   CALIBRATING 白色闪烁       陀螺仪校准中，请放稳
 *   CHARGING    橙色呼吸       插着 USB 且未满（MCU 读不到充电芯片状态，只按 VBUS 与电压估计）
 *   FULL        绿色常亮       插着 USB 且电压接近满电
 *   HOST        青色常亮       上位机接管中
 *   IDLE        蓝色慢呼吸     待机
 * 颜色与实物引脚的对应以首板为准，接错了改 board.json 的 led.color_nets。 */
#include <stdbool.h>
#include <stdint.h>

typedef enum {
    AK_LED_OFF = 0, AK_LED_IDLE, AK_LED_HOST, AK_LED_FULL, AK_LED_CHARGING, AK_LED_CALIBRATING,
    AK_LED_LOW, AK_LED_ERROR, AK_LED_MIC_WAIT, AK_LED_RECORDING, AK_LED_COUNT
} ak_led_state;

typedef struct { bool error, recording, mic_wait, low_batt, vbus, batt_full, calibrating, host; } ak_led_inputs;

typedef struct {
    uint8_t state;             /* 当前显示的状态 */
    uint32_t since_ms;         /* 进入该状态的时刻，灯效相位从这里算 */
    uint8_t max_percent;       /* 亮度上限 1–100 */
    uint8_t force;             /* 0 自动，1 强制状态，2 强制颜色 */
    uint8_t force_state, force_rgb[3];
    bool force_timed;
    uint32_t force_until_ms;
} ak_ledfx;

ak_led_state ak_led_pick(const ak_led_inputs *in);
/* 某状态在相位 phase_ms 时的颜色，未乘亮度上限 */
void ak_led_render(uint8_t state, uint32_t phase_ms, uint8_t rgb[3]);
void ak_ledfx_init(ak_ledfx *fx, uint8_t max_percent, uint32_t now_ms);
/* 调试用：强制显示某个状态或某个颜色。hold_ms = 0 表示一直保持到 ak_ledfx_auto */
void ak_ledfx_force_state(ak_ledfx *fx, uint8_t state, uint32_t hold_ms, uint32_t now_ms);
void ak_ledfx_force_rgb(ak_ledfx *fx, const uint8_t rgb[3], uint32_t hold_ms, uint32_t now_ms);
void ak_ledfx_auto(ak_ledfx *fx);
/* 每次调用更新状态并输出此刻的颜色（已乘亮度上限） */
void ak_ledfx_update(ak_ledfx *fx, const ak_led_inputs *in, uint32_t now_ms, uint8_t rgb[3]);
#endif
