/* 电脑端仿真设备：用固件同一份 devcfg.c / pointer.c / protocol.c 处理配置帧与 IMU 样本，
 * 供 tools/penctl.py 的测试走真实 C 逻辑（避免 Python 自己对自己验证）。
 *
 * 标准输入每行一条命令，标准输出每行一条回复：
 *   status                    -> S <32 字节十六进制状态帧（报告 2，不含报告号）>
 *   session <十六进制>        -> OK            （模拟 USB 重连后 session 变化）
 *   savefail <0|1>            -> OK            （模拟 NVS 写失败）
 *   cfg <32 字节十六进制>     -> R <32 字节十六进制回复帧>（与 link_app.c 一样：成功后 set_cfg）
 *   tip <毫伏> <个数>          -> T <16 字节十六进制笔尖状态>（真实 tip.c，按 200 Hz 喂样本）
 *   feed gx gy gz ax ay az n  -> F <dx 累计> <dy 累计> <指向状态> <水平°/s> <竖直°/s> <静止> <零偏x y z>（传感器坐标，200 Hz）
 *   quit */
#include "controller.h"
#include "devcfg.h"
#include "pointer.h"
#include "protocol.h"
#include "tip.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static ak_controller s_ctrl;
static ak_pointer s_ptr;
static bool s_tel, s_savefail;
static uint32_t s_now = 1000;

static void emit(void *c, const ak_event *e) { (void)c; (void)e; }
static bool do_save(void *c, const uint8_t w[AK_POINTER_WIRE_SIZE]) { (void)c; (void)w; return !s_savefail; }
static void do_cal(void *c) { (void)c; ak_pointer_calibrate(&s_ptr, s_now); }
static void do_tel(void *c, bool on) { (void)c; s_tel = on; }
static void do_dl(void *c) { (void)c; }

/* 固定的音频状态：只验证 penctl 与固件的帧编解码 */
static uint8_t do_audio(void *c, uint8_t op, uint32_t hz, uint32_t ms, uint32_t atten, uint8_t st[16])
{
    (void)c; (void)op; (void)hz; (void)ms; (void)atten;
    static const uint8_t fixed[16] = {0x09, 99, 0, 0, 0x28, 0xEA, 0x10, 0xF2, 0x00, 0x7D, 0, 0, 1, 0, 2, 0};
    memcpy(st, fixed, 16);
    return AK_DCFG_OK;
}

/* 固定的笔状态：3987 mV、80%、有效 + VBUS + ADC 已校准；引脚 1993 mV、离散 6 mV；振动可用；灯效 4（充电）。
 * 试振和设灯把收到的参数回显在 [11..14]，让 penctl 的测试能确认参数真的经过了固件的校验和转发。 */
/* 笔尖：真实的 tip.c。和固件 tip_svc.c 一样处理子命令（模式不是“关”就算霍尔已供电），样本由 tip 命令喂 */
static ak_tip s_tip;
static uint8_t do_tip(const uint8_t a[8], uint8_t st[16])
{
    uint8_t code = AK_DCFG_OK;
    ak_tip_cfg cfg = s_tip.cfg;
    if (a[0] == AK_TIP_SUB_ZERO) {
        if (!ak_tip_zero(&s_tip, NULL)) code = AK_DCFG_UNAVAILABLE;
    } else if (a[0] == AK_TIP_SUB_LEVELS) {
        cfg.down = (uint16_t)(a[2] | a[3] << 8); cfg.up = (uint16_t)(a[4] | a[5] << 8); cfg.full_scale_mv = (uint16_t)(a[6] | a[7] << 8);
        if (!ak_tip_set_cfg(&s_tip, &cfg)) code = AK_DCFG_VALUE;
    } else if (a[0] == AK_TIP_SUB_MODE) {
        cfg.mode = a[1]; cfg.haptic = a[2] & 1;
        if (!ak_tip_set_cfg(&s_tip, &cfg)) code = AK_DCFG_VALUE;
        else ak_tip_power(&s_tip, cfg.mode != AK_TIP_OFF);
    } else if (a[0] == AK_TIP_SUB_SAVE) {
        if (s_savefail) code = AK_DCFG_STORAGE;
    }
    ak_tip_status(&s_tip, true, st);
    return code;
}

static uint8_t do_pen(void *c, uint8_t op, const uint8_t args[8], uint8_t st[16])
{
    (void)c;
    if (op == AK_DCFG_TIP) return do_tip(args, st);
    static const uint8_t fixed[16] = {0x93, 0x0F, 80, 0x13, 0xC9, 0x07, 6, 0, 0x10, 4, 0, 0, 0, 0, 0, 0};
    memcpy(st, fixed, 16);
    if (op == AK_DCFG_HAPTIC_TEST) { st[8] |= 1 | (args[2] == 2 ? 4 : 0); st[11] = args[1]; st[12] = args[0]; }
    if (op == AK_DCFG_LED_SET) { st[10] = args[0]; if (args[0] == 1) st[9] = args[1]; memcpy(st + 12, args + 2, 3); }
    return AK_DCFG_OK;
}

static void hex_out(const char *tag, const uint8_t *b, unsigned n)
{
    printf("%s ", tag);
    for (unsigned i = 0; i < n; i++) printf("%02x", b[i]);
    printf("\n");
}

static bool hex_in(const char *s, uint8_t *b, unsigned n)
{
    if (strlen(s) < 2 * n) return false;
    for (unsigned i = 0; i < n; i++) {
        unsigned v;
        if (sscanf(s + 2 * i, "%2x", &v) != 1) return false;
        b[i] = (uint8_t)v;
    }
    return true;
}

int main(void)
{
    ak_init(&s_ctrl, 0x12345678u, 0, s_now, emit, NULL);
    ak_pointer_init(&s_ptr, NULL);
    ak_tip_init(&s_tip, NULL);
    ak_devcfg_io io = {NULL, do_save, do_cal, do_tel, do_dl, do_audio, do_pen};
    char line[512];
    setvbuf(stdout, NULL, _IOLBF, 0);
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        if (!strncmp(line, "status", 6)) {
            uint8_t out[AK_WIRE_SIZE];
            s_ctrl.calibrated = ak_pointer_calibrated(&s_ptr);
            ak_encode_state(&s_ctrl, NULL, out);
            hex_out("S", out, AK_WIRE_SIZE);
        } else if (!strncmp(line, "session ", 8)) {
            s_ctrl.session = (uint32_t)strtoul(line + 8, NULL, 16);
            printf("OK\n");
        } else if (!strncmp(line, "savefail ", 9)) {
            s_savefail = atoi(line + 9) != 0;
            printf("OK\n");
        } else if (!strncmp(line, "cfg ", 4)) {
            uint8_t in[32], out[32];
            if (!hex_in(line + 4, in, 32)) { printf("ERR hex\n"); continue; }
            ak_pointer_cfg c = s_ptr.cfg;
            bool apply = false, after = false;
            ak_devcfg_process(&c, (uint8_t)s_ptr.state, s_tel, s_ctrl.session, in, 32, io, out, &apply, &after);
            if (apply) ak_pointer_set_cfg(&s_ptr, &c);
            hex_out("R", out, 32);
        } else if (!strncmp(line, "tip ", 4)) {
            unsigned mv, n;
            if (sscanf(line + 4, "%u %u", &mv, &n) != 2) { printf("ERR tip\n"); continue; }
            for (unsigned i = 0; i < n; i++) { s_now += 5; ak_tip_feed(&s_tip, (uint16_t)mv, s_now); }
            uint8_t st[AK_TIP_STATUS_SIZE];
            ak_tip_status(&s_tip, true, st);
            hex_out("T", st, sizeof st);
        } else if (!strncmp(line, "feed ", 5)) {
            float g[3], a[3];
            int n;
            if (sscanf(line + 5, "%f %f %f %f %f %f %d", &g[0], &g[1], &g[2], &a[0], &a[1], &a[2], &n) != 7) {
                printf("ERR feed\n");
                continue;
            }
            long sx = 0, sy = 0;
            for (int i = 0; i < n; i++) {
                int16_t dx, dy;
                s_now += 5;
                ak_pointer_feed(&s_ptr, g, a, 0.005f, s_now, &dx, &dy);
                sx += dx; sy += dy;
            }
            float h, v;
            ak_pointer_last_rates(&s_ptr, &h, &v);
            printf("F %ld %ld %d %.3f %.3f %d %.3f %.3f %.3f\n", sx, sy, (int)s_ptr.state, h, v, s_ptr.still ? 1 : 0,
                   s_ptr.bias[0], s_ptr.bias[1], s_ptr.bias[2]);
        } else if (!strncmp(line, "quit", 4)) {
            break;
        } else {
            printf("ERR cmd\n");
        }
    }
    return 0;
}
