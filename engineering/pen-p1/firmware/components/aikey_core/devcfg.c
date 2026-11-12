#include "devcfg.h"
#include "audio_dsp.h"
#include "haptic.h"
#include "ledfx.h"
#include "protocol.h"
#include "tip.h"
#include <string.h>

static uint32_t get32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
static void put32(uint8_t *p, uint32_t v) { for (unsigned i = 0; i < 4; i++) p[i] = (uint8_t)(v >> (8 * i)); }
static bool zero(const uint8_t *p, unsigned n) { for (unsigned i = 0; i < n; i++) if (p[i]) return false; return true; }

void ak_devcfg_process(ak_pointer_cfg *cfg, uint8_t state, bool telemetry_on, uint32_t session,
                       const uint8_t *in, unsigned len, ak_devcfg_io io,
                       uint8_t out[32], bool *apply, bool *download_after)
{
    *apply = false;
    *download_after = false;
    uint8_t code = AK_DCFG_OK;
    uint8_t audio[16];   /* 音频状态、笔状态或笔尖状态，取代回复里的指向参数 */
    bool audio_reply = false;
    uint8_t op = in && len > 1 ? in[1] : 0;
    uint32_t tx = in && len == 32 ? get32(in + 8) : 0;
    const uint8_t *pl = in ? in + 12 : NULL;

    bool frame = in && len == 32 && in[0] == 1 && ak_devcfg_owns(in, len) && !in[2] && !in[3] && !in[28] && !in[29];
    if (frame) {
        uint16_t crc = ak_crc16(in, 30);
        frame = in[30] == (uint8_t)crc && in[31] == (uint8_t)(crc >> 8);
    }
    if (!frame) code = AK_DCFG_FRAME;
    else if (get32(in + 4) != session) code = AK_DCFG_SESSION;
    else switch (op) {
    case AK_DCFG_PTR_GET:
    case AK_DCFG_PTR_DEFAULTS:
    case AK_DCFG_GYRO_CAL:
    case AK_DCFG_PTR_SAVE:
        if (!zero(pl, 16)) { code = AK_DCFG_VALUE; break; }
        if (op == AK_DCFG_PTR_DEFAULTS) { ak_pointer_default_cfg(cfg); *apply = true; }
        if (op == AK_DCFG_GYRO_CAL && io.calibrate) io.calibrate(io.ctx);
        if (op == AK_DCFG_PTR_SAVE) {
            uint8_t w[AK_POINTER_WIRE_SIZE];
            ak_pointer_cfg_encode(cfg, w);
            if (!io.save || !io.save(io.ctx, w)) code = AK_DCFG_STORAGE;
        }
        break;
    case AK_DCFG_PTR_SET: {
        ak_pointer_cfg next;
        if (!ak_pointer_cfg_decode(pl, &next)) { code = AK_DCFG_VALUE; break; }
        *cfg = next;
        *apply = true;
        break;
    }
    case AK_DCFG_TELEMETRY:
        if (pl[0] > 1 || !zero(pl + 1, 15)) { code = AK_DCFG_VALUE; break; }
        telemetry_on = pl[0] == 1;
        if (io.telemetry) io.telemetry(io.ctx, telemetry_on);
        break;
    case AK_DCFG_DOWNLOAD:
        if (memcmp(pl, "DFU!", 4) || !zero(pl + 4, 12)) { code = AK_DCFG_VALUE; break; }
        *download_after = io.download != NULL;
        break;
    case AK_DCFG_AUDIO_STATUS:
    case AK_DCFG_MIC_TEST:
    case AK_DCFG_SPK_TONE: {
        uint32_t hz = 0, ms = 0, atten = 0;
        if (op == AK_DCFG_SPK_TONE) {
            hz = (uint32_t)pl[4] | (uint32_t)pl[5] << 8;
            ms = (uint32_t)pl[6] | (uint32_t)pl[7] << 8;
            atten = pl[8];
            if (memcmp(pl, "SPK!", 4) || !zero(pl + 9, 7) || !ak_tone_params_ok(hz, ms, atten)) { code = AK_DCFG_VALUE; break; }
        } else if (!zero(pl, 16)) { code = AK_DCFG_VALUE; break; }
        if (!io.audio) { code = AK_DCFG_UNAVAILABLE; break; }
        code = io.audio(io.ctx, op, hz, ms, atten, audio);
        audio_reply = true;
        break;
    }
    case AK_DCFG_PEN_STATUS:
    case AK_DCFG_HAPTIC_TEST:
    case AK_DCFG_LED_SET:
    case AK_DCFG_TIP: {
        uint8_t args[8] = {0};
        if (op == AK_DCFG_HAPTIC_TEST) {
            if (memcmp(pl, "VIB!", 4) || !zero(pl + 7, 9) || !ak_haptic_args_ok(pl[4], pl[5]) || pl[6] > 2) { code = AK_DCFG_VALUE; break; }
            memcpy(args, pl + 4, 3);
        } else if (op == AK_DCFG_LED_SET) {
            uint32_t hold = (uint32_t)pl[5] | (uint32_t)pl[6] << 8;
            bool ok = pl[0] <= 2 && hold <= AK_DCFG_LED_HOLD_MAX_MS && zero(pl + 7, 9);
            if (ok && pl[0] == 0) ok = zero(pl + 1, 6);                        /* 自动：其余字段必须为零 */
            if (ok && pl[0] == 1) ok = pl[1] < AK_LED_COUNT && zero(pl + 2, 3); /* 强制状态：不带颜色 */
            if (ok && pl[0] == 2) ok = pl[1] == 0;                             /* 强制颜色：不带状态号 */
            if (!ok) { code = AK_DCFG_VALUE; break; }
            memcpy(args, pl, 7);
        } else if (op == AK_DCFG_TIP) {
            bool ok = pl[0] < AK_TIP_SUB_COUNT && zero(pl + 8, 8);
            if (ok && pl[0] == AK_TIP_SUB_LEVELS)
                ok = !pl[1] && ak_tip_levels_ok((unsigned)pl[2] | (unsigned)pl[3] << 8, (unsigned)pl[4] | (unsigned)pl[5] << 8,
                                                (unsigned)pl[6] | (unsigned)pl[7] << 8);
            else if (ok && pl[0] == AK_TIP_SUB_MODE) ok = pl[1] < AK_TIP_MODE_COUNT && pl[2] <= 1 && zero(pl + 3, 5);
            else if (ok) ok = zero(pl + 1, 7);                                 /* 读状态、取零点、保存：不带参数 */
            if (!ok) { code = AK_DCFG_VALUE; break; }
            memcpy(args, pl, 8);
        } else if (!zero(pl, 16)) { code = AK_DCFG_VALUE; break; }
        if (!io.pen) { code = AK_DCFG_UNAVAILABLE; break; }
        code = io.pen(io.ctx, op, args, audio);
        audio_reply = true;
        break;
    }
    default:
        code = AK_DCFG_FRAME;
        break;
    }

    memset(out, 0, 32);
    out[0] = 1;
    out[1] = (uint8_t)(op | 0x80);
    out[2] = code;
    out[3] = state;
    put32(out + 4, session);
    put32(out + 8, tx);
    if (audio_reply) memcpy(out + 12, audio, 16);
    else ak_pointer_cfg_encode(cfg, out + 12);
    out[28] = telemetry_on ? 1 : 0;
    uint16_t crc = ak_crc16(out, 30);
    out[30] = (uint8_t)crc;
    out[31] = (uint8_t)(crc >> 8);
}
