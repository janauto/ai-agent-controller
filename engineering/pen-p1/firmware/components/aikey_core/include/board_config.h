/* 由 tools/gen_board.py 从 spec/board.json 生成，不要手改。 */
#ifndef AIKEY_BOARD_CONFIG_H
#define AIKEY_BOARD_CONFIG_H
#define AK_BOARD_REVISION "AIPEN-P1"
#define AK_DEBOUNCE_MS 25u
#define AK_VOICE_HOLD_MS 280u
#define AK_VOICE_DOUBLE_MS 300u
#define AK_SIDE_HOLD_MS 180u
#define AK_HOST_LEASE_MS 750u
#define AK_MIC_SETTLE_MS 50u
#define AK_AMP_ON_MS 40u
/* 电量：分压比 = (上臂 + 下臂) / 下臂，按千分比给出避免浮点 */
#define AK_BATT_DIV_MILLI 2000u
#define AK_BATT_TRIM_MV 0
#define AK_BATT_LOW_MV 3300u
#define AK_BATT_LOW_CLEAR_MV 3400u
#define AK_BATT_CUTOFF_MV 3100u
#define AK_BATT_ABSENT_MV 2500u
#define AK_BATT_CONFIRM 3u
#define AK_BATT_PERIOD_MS 2000u
/* 振动 */
#define AK_HAPTIC_DEFAULT_LRA 0
/* 样式逻辑的连续通电上限：比驱动层硬时限（BSP_HAPTIC_MAX_ON_MS）早 logic_margin_ms 动作，正常情况下硬时限用不到 */
#define AK_HAPTIC_MAX_ON_MS 1900u
#define AK_HAPTIC_HARD_LIMIT_MS 2000u
#define AK_HAPTIC_COOLDOWN_MS 500u
#define AK_HAPTIC_ERM_KICK_MS 15u
/* 笔尖压感（默认值；门限、量程、模式可经配置通道 0x1D 改并存 NVS） */
#define AK_TIP_SAMPLE_HZ 200u
#define AK_TIP_ZERO_SAMPLES 64u
#define AK_TIP_STABLE_MV 12u
#define AK_TIP_SAT_LOW_MV 150u
#define AK_TIP_SAT_HIGH_MV 2950u
#define AK_TIP_FULL_SCALE_MV 200u
#define AK_TIP_DOWN 40u
#define AK_TIP_UP 25u
#define AK_TIP_CONFIRM 2u
#define AK_TIP_DRIFT_SHIFT 9u
#define AK_TIP_STUCK_MS 20000u
/* 状态灯亮度上限（百分比） */
#define AK_LED_MAX_PERCENT 40u
#endif
