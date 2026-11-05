#include "devcfg.h"
#include "protocol.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static int saved, cals, tele = -1, dl;
static uint8_t last_saved[AK_POINTER_WIRE_SIZE];
static bool do_save(void *c, const uint8_t w[AK_POINTER_WIRE_SIZE]) { (void)c; saved++; memcpy(last_saved, w, sizeof last_saved); return true; }
static void do_cal(void *c) { (void)c; cals++; }
static void do_tele(void *c, bool on) { (void)c; tele = on; }
static void do_dl(void *c) { (void)c; dl++; }

static void frame(uint8_t b[32], uint8_t op, uint32_t session, const uint8_t *payload)
{
    memset(b, 0, 32);
    b[0] = 1; b[1] = op;
    for (int i = 0; i < 4; i++) { b[4 + i] = (uint8_t)(session >> (8 * i)); b[8 + i] = (uint8_t)(0x55 + i); }
    if (payload) memcpy(b + 12, payload, 16);
    uint16_t c = ak_crc16(b, 30); b[30] = (uint8_t)c; b[31] = (uint8_t)(c >> 8);
}

static void check_reply(const uint8_t r[32], uint8_t op, uint8_t code)
{
    uint16_t c = ak_crc16(r, 30);
    assert(r[30] == (uint8_t)c && r[31] == (uint8_t)(c >> 8));
    assert(r[0] == 1 && r[1] == (op | 0x80) && r[2] == code);
    assert(r[8] == 0x55 && r[11] == 0x58);
}

int main(void)
{
    ak_devcfg_io io = {NULL, do_save, do_cal, do_tele, do_dl};
    ak_pointer_cfg cfg; ak_pointer_default_cfg(&cfg);
    uint8_t in[32], out[32]; bool apply, after;
    const uint32_t S = 0x12345678;

    frame(in, AK_DCFG_PTR_GET, S, NULL);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    check_reply(out, AK_DCFG_PTR_GET, AK_DCFG_OK);
    assert(!apply && out[3] == 2);
    ak_pointer_cfg got; assert(ak_pointer_cfg_decode(out + 12, &got) && got.click_freeze_ms == cfg.click_freeze_ms);

    ak_pointer_cfg next = cfg; next.counts_per_deg = 40; next.invert_y = true;
    uint8_t w[16]; ak_pointer_cfg_encode(&next, w);
    frame(in, AK_DCFG_PTR_SET, S, w);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    check_reply(out, AK_DCFG_PTR_SET, AK_DCFG_OK);
    assert(apply && cfg.counts_per_deg == 40 && cfg.invert_y);

    frame(in, AK_DCFG_PTR_SAVE, S, NULL);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    check_reply(out, AK_DCFG_PTR_SAVE, AK_DCFG_OK);
    assert(saved == 1 && last_saved[0] == (uint8_t)4000 && last_saved[1] == (uint8_t)(4000 >> 8));

    frame(in, AK_DCFG_GYRO_CAL, S, NULL);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(cals == 1);

    uint8_t on[16] = {1};
    frame(in, AK_DCFG_TELEMETRY, S, on);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    check_reply(out, AK_DCFG_TELEMETRY, AK_DCFG_OK);
    assert(tele == 1 && out[28] == 1);

    uint8_t dfu[16] = {'D', 'F', 'U', '!'};
    frame(in, AK_DCFG_DOWNLOAD, S, dfu);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(after && dl == 0);  /* 由调用方在回复发出后执行 */

    /* 反例：错 session、坏 CRC、非法参数、下载口令不对、保留字节非零 */
    frame(in, AK_DCFG_PTR_GET, S + 1, NULL);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(out[2] == AK_DCFG_SESSION);
    frame(in, AK_DCFG_PTR_GET, S, NULL); in[30] ^= 1;
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(out[2] == AK_DCFG_FRAME);
    uint8_t bad[16]; memcpy(bad, w, 16); bad[15] = 1;
    frame(in, AK_DCFG_PTR_SET, S, bad);
    float before = cfg.counts_per_deg;
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(out[2] == AK_DCFG_VALUE && !apply && cfg.counts_per_deg == before);
    uint8_t nope[16] = {'D', 'F', 'U', '?'};
    frame(in, AK_DCFG_DOWNLOAD, S, nope);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(out[2] == AK_DCFG_VALUE && !after);
    frame(in, AK_DCFG_PTR_GET, S, NULL); in[28] = 1; { uint16_t c = ak_crc16(in, 30); in[30] = (uint8_t)c; in[31] = (uint8_t)(c >> 8); }
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(out[2] == AK_DCFG_FRAME);
    assert(!ak_devcfg_owns(in, 31));
    frame(in, 3, S, NULL); assert(!ak_devcfg_owns(in, 32));  /* REV A 的 op 留给原配置事务 */

    frame(in, AK_DCFG_PTR_DEFAULTS, S, NULL);
    ak_devcfg_process(&cfg, 2, false, S, in, 32, io, out, &apply, &after);
    assert(apply && cfg.counts_per_deg == 28.0f && !cfg.invert_y);

    puts("PASS 配置通道：读/写/保存/校准/遥测/下载口令/默认值；错 session/CRC/参数/口令/保留字节均拒绝");
    return 0;
}
