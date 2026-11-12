#ifndef AIKEY_TIP_H
#define AIKEY_TIP_H
/* 笔尖压感纯逻辑（AI 笔 P1）：不依赖 IDF，可在电脑端单元测试。
 *
 * 硬件：笔芯后端顶着带磁铁的滑块，写字时后退约 0–0.5 mm；线性霍尔 DRV5055A3 的输出电压随位移近似线性变化，
 *   静态输出约 VCC/2。变化方向取决于磁铁装向，所以这里只看“偏离基线的绝对值”，不假设符号。
 * 输入：约 200 Hz 的 ADC 毫伏读数（驱动层已做过采样平均）。输出：压力 0–1023 和落笔状态。
 *
 * 处理步骤（每个样本一次）：
 *   1. 一阶低通（系数 1/2），压掉单点毛刺。
 *   2. 饱和判断：读数低于 sat_low 或高于 sat_high 时置标志（传感器输出到头，或没供上电）。只置标志，不改变落笔判断。
 *   3. 取零点：供电后自动进行，也可以手动触发。连续 zero_samples 个样本的最大最小差不超过 stable_mv、
 *      且没有饱和，才把平均值定为基线；中途不稳就重新开始。取到零点之前压力恒为 0、不会落笔。
 *   4. 压力 = |读数 − 基线| × 1023 / 量程，封顶 1023。
 *   5. 落笔 / 抬笔：压力 ≥ down 连续 confirm 个样本算落笔，≤ up 连续 confirm 个样本算抬笔（回差 + 确认，不抖）。
 *      单拍毛刺幅度在落笔门限 3 倍以内（默认约 24 mV）不会误落笔；更大的单拍毛刺会被当成一次很短的落笔。
 *   6. 基线慢漂移：只在抬笔、最近一段读数稳定、且压力不超过 up 时，以很慢的速度跟随（时间常数约 2.5 s，
 *      能跟上每秒约 1 mV 的漂移）。
 *   7. 卡住保护：压力超过 up 之后读数长时间一点不变（变化不超过 stable_mv），按“基线错了”处理，
 *      把当前读数当成新基线。落笔状态下要连续 stuck_ms（零点取在了按压状态，松开后看起来一直落笔）；
 *      没落笔但卡在两个门限之间（基线被电源变化之类一下带偏了几毫伏，慢漂移又不管这一段）只要 stuck_ms / 4。
 *      真实书写时压力一直在变，不会触发。
 * 注意：霍尔是比例输出（静态约 VCC/2），供电电压变 1%，基线就动约 16 mV；默认落笔门限折合才约 8 mV。
 *   供电不稳会直接表现成误落笔，量程和门限要按实物的磁铁行程重新定。
 * 门限、量程、模式可配置（配置通道 0x1D）并存 NVS；其余常数来自 board.json。全部未在实物上标定。 */
#include <stdbool.h>
#include <stdint.h>

enum { AK_TIP_OFF = 0, AK_TIP_CLICK = 1, AK_TIP_REPORT = 2, AK_TIP_MODE_COUNT };   /* 关 / 落笔即左键 / 只上报 */
enum { AK_TIP_EV_NONE = 0, AK_TIP_EV_DOWN, AK_TIP_EV_UP };
#define AK_TIP_PRESSURE_MAX 1023u
#define AK_TIP_FULL_SCALE_MIN_MV 20u
#define AK_TIP_FULL_SCALE_MAX_MV 1500u
#define AK_TIP_CFG_WIRE 8          /* 配置在 NVS 里的编码长度 */
#define AK_TIP_STATUS_SIZE 16

typedef struct {
    uint8_t mode;              /* AK_TIP_OFF / CLICK / REPORT */
    bool haptic;               /* 落笔瞬间振一下，默认关 */
    uint16_t down, up;         /* 落笔 / 抬笔门限，压力单位 */
    uint16_t full_scale_mv;    /* 压力满量程对应的电压偏移 */
} ak_tip_cfg;

typedef struct {
    ak_tip_cfg cfg;
    bool powered, zeroed, down, saturated, stable, have_filt, holding;
    uint16_t raw_mv;           /* 低通后的读数 */
    uint16_t pressure;         /* 0–1023 */
    uint8_t noise_mv;          /* 最近 32 个样本的最大最小差，封顶 255 */
    uint8_t rezero_count;      /* 卡住保护触发的次数，封顶 255 */
    uint8_t confirm, blk_count;
    uint16_t zero_count, zero_min, zero_max, blk_min, blk_max, hold_min, hold_max;
    uint32_t filt_q4;          /* 读数 × 16 */
    uint32_t base_q16;         /* 基线 × 65536（小数位留够，慢跟踪才不会卡在整数毫伏上） */
    uint32_t zero_sum, hold_since_ms;
} ak_tip;

void ak_tip_default_cfg(ak_tip_cfg *cfg);
static inline bool ak_tip_levels_ok(unsigned down, unsigned up, unsigned full_scale_mv)
{
    return up >= 1 && up < down && down <= AK_TIP_PRESSURE_MAX &&
           full_scale_mv >= AK_TIP_FULL_SCALE_MIN_MV && full_scale_mv <= AK_TIP_FULL_SCALE_MAX_MV;
}
static inline bool ak_tip_cfg_valid(const ak_tip_cfg *c)
{
    return c->mode < AK_TIP_MODE_COUNT && ak_tip_levels_ok(c->down, c->up, c->full_scale_mv);
}
/* 8 字节编码：[0] 模式 [1] bit0 落笔振动 [2..3] down [4..5] up [6..7] 量程 mV（小端）。解码时非法返回 false */
void ak_tip_cfg_encode(const ak_tip_cfg *cfg, uint8_t out[AK_TIP_CFG_WIRE]);
bool ak_tip_cfg_decode(const uint8_t in[AK_TIP_CFG_WIRE], ak_tip_cfg *cfg);

/* cfg 为 NULL 或非法时用默认值。初始状态：未供电 */
void ak_tip_init(ak_tip *t, const ak_tip_cfg *cfg);
/* 换配置，保留基线。非法配置不生效并返回 false */
bool ak_tip_set_cfg(ak_tip *t, const ak_tip_cfg *cfg);
/* 霍尔供电状态变化。上电后自动开始取零点；断电后压力清零、抬笔。返回 AK_TIP_EV_UP 表示因此抬笔 */
uint8_t ak_tip_power(ak_tip *t, bool on);
/* 手动取零点：没供电时返回 false。取零期间抬笔、压力为 0（*event 得到 AK_TIP_EV_UP 或 NONE） */
bool ak_tip_zero(ak_tip *t, uint8_t *event);
/* 喂一个样本（毫伏）。返回 AK_TIP_EV_DOWN / UP / NONE */
uint8_t ak_tip_feed(ak_tip *t, uint16_t mv, uint32_t now_ms);
static inline uint16_t ak_tip_baseline_mv(const ak_tip *t) { return (uint16_t)((t->base_q16 + 32768u) >> 16); }
/* 配置通道 0x1D 回复里的 16 字节状态（小端）：
 *   [0..1] 读数 mV（低通后） [2..3] 基线 mV [4..5] 压力 0–1023
 *   [6] bit0 已供电 bit1 已取零 bit2 落笔 bit3 饱和 bit4 落笔振动开 bit5 驱动可用 bit6 读数稳定
 *   [7] 模式 [8..9] 落笔门限 [10..11] 抬笔门限 [12..13] 量程 mV
 *   [14] 最近 32 个样本的最大最小差 mV（封顶 255） [15] 卡住保护触发次数（封顶 255） */
void ak_tip_status(const ak_tip *t, bool driver_ok, uint8_t out[AK_TIP_STATUS_SIZE]);
#endif
