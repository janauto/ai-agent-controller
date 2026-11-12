#ifndef AIKEY_DEVCFG_H
#define AIKEY_DEVCFG_H
/* USB 报告 3（配置通道）上的指向/调试命令。与 REV A 的 Wi-Fi/BLE 配置事务（op 1..6）共用帧格式，
 * 操作码从 0x10 起，互不冲突；不占用 v1 控制协议（报告 2）的保留字节。
 * 0x10..0x19 与 E24 完全相同（现有上位机和 e24ctl 照常可用）；0x1A..0x1D 是 AI 笔 P1 新增。
 *
 * 请求帧 32 字节：
 *   [0]=1 版本 [1]=op [2..3]=0 [4..7]=session（与状态报告一致，小端） [8..11]=事务号（原样回显）
 *   [12..27]=16 字节负载 [28..29]=0 [30..31]=CRC16（同协议 v1，覆盖 0..29）
 * 回复帧 32 字节：
 *   [0]=1 [1]=op|0x80 [2]=结果码 [3]=指向状态（0 未校准/1 校准中/2 可用） [4..7]=session [8..11]=事务号
 *   [12..27]=当前生效的指向参数（16 字节编码，见 pointer.h） [28]=bit0 遥测开启 [29]=0 [30..31]=CRC16
 *   音频操作（0x17..0x19）的 [12..27] 改为 16 字节音频状态（下标从 12 算起）：
 *     [0] bit0 时钟运行 bit1 闸门打开 bit2 自检中 bit3 自检结果有效 bit4 播放中 bit5 功放开 bit6 主机在收流 bit7 故障
 *     [1] 左槽非零占比 % [2] 右槽非零占比 % [3]=0 [4..5] RMS 0.01 dBFS（int16） [6..7] 峰值 0.01 dBFS（int16）
 *     [8..11] 自检帧数 [12..13] I2S 读错误数 [14..15] UAC 写溢出数
 *   笔的操作（0x1A..0x1C）的 [12..27] 改为 16 字节笔状态（下标从 12 算起）：
 *     [0..1] 电池电压 mV（平滑后） [2] 粗略百分比
 *     [3] bit0 电量有效 bit1 VBUS 存在 bit2 低电 bit3 到关机门限 bit4 ADC 已校准 bit5 读数过低（没接电池或采样异常）
 *     [4..5] ADC 引脚电压 mV [6..7] 本轮样本最大最小差 mV
 *     [8] bit0 振动播放中 bit1 冷却中（触发了连续通电上限） bit2 当前按 LRA 驱动 bit3 驱动层硬时限动作过 bit4 振动可用
 *     [9] 灯效状态号（ledfx.h） [10] 0 自动 1 强制状态 2 强制颜色 [11] 马达当前强度 %
 *     [12..14] 当前 R G B（0..255，已含亮度上限） [15]=0
 *   笔尖操作（0x1D）的 [12..27] 改为 16 字节笔尖状态（下标从 12 算起，多字节小端；与 tip.h 的 ak_tip_status 一致）：
 *     [0..1] 霍尔读数 mV（低通后） [2..3] 基线 mV（未取零时为 0） [4..5] 压力 0..1023
 *     [6] bit0 已供电 bit1 已取零 bit2 落笔 bit3 饱和 bit4 落笔振动开 bit5 驱动可用 bit6 读数稳定
 *     [7] 模式 0 关 / 1 落笔即左键 / 2 只上报 [8..9] 落笔门限 [10..11] 抬笔门限 [12..13] 量程 mV
 *     [14] 最近 32 个样本的最大最小差 mV（封顶 255） [15] 卡住保护触发次数（封顶 255） */
#include <stdbool.h>
#include <stdint.h>
#include "pointer.h"

enum {
    AK_DCFG_PTR_GET = 0x10,      /* 读参数 */
    AK_DCFG_PTR_SET = 0x11,      /* 写参数，立即生效，不落盘 */
    AK_DCFG_PTR_SAVE = 0x12,     /* 把当前参数写入 NVS */
    AK_DCFG_GYRO_CAL = 0x13,     /* 开始静置校准（约 1.2 s） */
    AK_DCFG_TELEMETRY = 0x14,    /* 负载[0]=1 开启 CDC 遥测，0 关闭 */
    AK_DCFG_DOWNLOAD = 0x15,     /* 负载[0..3]="DFU!"：重启进 ROM 下载模式 */
    AK_DCFG_PTR_DEFAULTS = 0x16, /* 恢复默认参数（不落盘） */
    AK_DCFG_AUDIO_STATUS = 0x17, /* 读音频状态 */
    AK_DCFG_MIC_TEST = 0x18,     /* 开始约 1 s 的麦克风电平自检：只回统计值，不传波形 */
    AK_DCFG_SPK_TONE = 0x19,     /* 负载[0..3]="SPK!" [4..5]=Hz [6..7]=ms [8]=衰减 dB：播一次提示音 */
    AK_DCFG_PEN_STATUS = 0x1A,   /* 读电量、VBUS、振动和灯的状态 */
    AK_DCFG_HAPTIC_TEST = 0x1B,  /* 负载[0..3]="VIB!" [4]=样式 1..4 [5]=强度 1..100 [6]=驱动 0 默认/1 ERM/2 LRA：振一次 */
    AK_DCFG_LED_SET = 0x1C,      /* 负载[0]=0 自动/1 强制状态/2 强制颜色 [1]=状态号 [2..4]=R G B [5..6]=保持 ms（0 = 一直，最长 60000） */
    AK_DCFG_TIP = 0x1D,          /* 笔尖压感。负载[0]=子命令（见下），其余字段随子命令，没用到的必须为 0 */
};
/* 0x1D 的子命令（负载[0]）：
 *   0 读状态
 *   1 取零点（约 0.3 s，期间要让笔尖悬空别碰；霍尔没供电时回 UNAVAILABLE）
 *   2 设门限与量程：[2..3] 落笔门限 [4..5] 抬笔门限 [6..7] 量程 mV（需 1 ≤ 抬笔 < 落笔 ≤ 1023，量程 20..1500）
 *   3 设模式：[1] 模式 0/1/2 [2] bit0 落笔振动
 *   4 把当前模式、门限、量程存入 NVS（失败回 STORAGE）
 * 2、3 立即生效但不落盘。 */
enum { AK_TIP_SUB_STATUS = 0, AK_TIP_SUB_ZERO, AK_TIP_SUB_LEVELS, AK_TIP_SUB_MODE, AK_TIP_SUB_SAVE, AK_TIP_SUB_COUNT };
#define AK_DCFG_LED_HOLD_MAX_MS 60000u
enum { AK_DCFG_OK = 0, AK_DCFG_FRAME, AK_DCFG_SESSION, AK_DCFG_VALUE, AK_DCFG_STORAGE, AK_DCFG_BUSY, AK_DCFG_UNAVAILABLE };

typedef struct {
    void *ctx;
    bool (*save)(void *ctx, const uint8_t cfg[AK_POINTER_WIRE_SIZE]);
    void (*calibrate)(void *ctx);
    void (*telemetry)(void *ctx, bool on);
    void (*download)(void *ctx);   /* 回复发出后再执行 */
    /* 参数已校验。写 16 字节状态到 status，返回 AK_DCFG_* 结果码；为空时音频操作回 UNAVAILABLE */
    uint8_t (*audio)(void *ctx, uint8_t op, uint32_t hz, uint32_t ms, uint32_t atten_db, uint8_t status[16]);
    /* 笔的操作，参数已校验。args：HAPTIC_TEST = {样式, 强度, 驱动}；LED_SET = {方式, 状态号, R, G, B, 保持低字节, 保持高字节}；
     * TIP = 负载的前 8 个字节原样（子命令在 args[0]）。
     * 写 16 字节状态到 status（TIP 是笔尖状态，其余是笔状态），返回 AK_DCFG_* 结果码；为空时回 UNAVAILABLE */
    uint8_t (*pen)(void *ctx, uint8_t op, const uint8_t args[8], uint8_t status[16]);
} ak_devcfg_io;

static inline bool ak_devcfg_owns(const uint8_t *in, unsigned len)
{
    return in && len == 32 && in[1] >= AK_DCFG_PTR_GET && in[1] <= AK_DCFG_TIP;
}

/* 处理一帧。*cfg 为当前生效参数；SET/DEFAULTS 成功时改写 *cfg 并把 *apply 置 true。
 * *download_after 置 true 表示回复发出后应调用 io.download。 */
void ak_devcfg_process(ak_pointer_cfg *cfg, uint8_t pointer_state, bool telemetry_on, uint32_t session,
                       const uint8_t *in, unsigned len, ak_devcfg_io io,
                       uint8_t out[32], bool *apply, bool *download_after);
#endif
