#!/usr/bin/env python3
"""由 spec/board.json 生成板级头文件。引脚只在 board.json 里改，生成文件不要手改。

输出：
  firmware/components/bsp_pen/include/bsp_pins.h         BSP 引脚、I2C 地址、ADC/LEDC 硬件参数
  firmware/components/aikey_core/include/board_config.h  纯逻辑用的时序与阈值（按键、电量、振动、状态灯）

--check：只比对，不写文件；生成结果与磁盘不一致时返回 1（用于构建前检查）。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "spec/board.json"
OUT_PINS = ROOT / "firmware/components/bsp_pen/include/bsp_pins.h"
OUT_CORE = ROOT / "firmware/components/aikey_core/include/board_config.h"

# ESP32-S3-PICO-1-N8R8：GPIO0–21、26、33–48 有焊盘；26（SPICS1）和 33–37 接内部 Octal PSRAM，27–32 接内部 Flash
VALID = set(range(0, 22)) | set(range(26, 49))
MODULE_INTERNAL = set(range(26, 38))
STRAPPING = {0, 3, 45, 46}
RTC_GPIO = set(range(0, 22))          # 可做深睡唤醒、可用 RTC 上下拉
ADC1_GPIO = set(range(1, 11))         # ADC1_CH0–9 = GPIO1–10（ADC2 与无线共用，不用）
DIRS = {"in", "out", "od", "usb", "strap", "adc", "uart"}
COLORS = ("red", "green", "blue")


def validate(b):
    pins = b["pins"]
    errors = []
    seen = {}
    for name, p in pins.items():
        g = p["gpio"]
        if g not in VALID:
            errors.append(f"{name}: GPIO{g} 不存在")
        if g in MODULE_INTERNAL:
            errors.append(f"{name}: GPIO{g} 被 SiP 内部 Flash/PSRAM 占用")
        if g in b["reserved_gpio"] and p["dir"] != "strap":
            errors.append(f"{name}: GPIO{g} 在保留列表中")
        if g in STRAPPING and p["dir"] != "strap":
            errors.append(f"{name}: GPIO{g} 是启动脚，必须标为 strap")
        if g in seen:
            errors.append(f"{name}: GPIO{g} 与 {seen[g]} 冲突")
        seen[g] = name
        if p["dir"] not in DIRS:
            errors.append(f"{name}: 未知方向 {p['dir']}")
        if p["dir"] == "out" and p.get("boot_level") not in (0, 1):
            errors.append(f"{name}: 输出脚必须写明 boot_level")
        if p["dir"] == "out" and p.get("active_low") and p.get("boot_level") != 1:
            errors.append(f"{name}: 低有效输出的上电安全态应为 1（不动作）")
        if p["dir"] == "adc" and g not in ADC1_GPIO:
            errors.append(f"{name}: GPIO{g} 不是 ADC1 通道")
        if p.get("pull") not in (None, "up", "down"):
            errors.append(f"{name}: pull 只能是 up/down")
        if p.get("netlist_pending") not in (None, True):
            errors.append(f"{name}: netlist_pending 只能写 true，核对完就删掉这个字段")
    if pins.get("USB_DM", {}).get("gpio") != 19 or pins.get("USB_DP", {}).get("gpio") != 20:
        errors.append("USB D-/D+ 必须是 GPIO19/20")
    if pins.get("UART_TX", {}).get("gpio") != 43 or pins.get("UART_RX", {}).get("gpio") != 44:
        errors.append("调试串口必须是 U0TXD/U0RXD（GPIO43/44）")
    for must_off in ("AMP_EN", "MOTOR_EN", "HALL_PWR"):
        if pins.get(must_off, {}).get("boot_level") != 0:
            errors.append(f"{must_off} 上电必须为 0")
    for k in b["keys"]:
        p = pins.get(k)
        if not p or p["dir"] != "in" or not p.get("active_low") or p.get("pull") != "up":
            errors.append(f"{k}: 按键必须是低有效输入并开内部上拉（板上没有外部上拉）")
        elif p["gpio"] not in RTC_GPIO:
            errors.append(f"{k}: GPIO{p['gpio']} 不是 RTC 脚，深睡时无法保持上拉或唤醒")
    if len(b["keys"]) != 4:
        errors.append("keys 必须是 4 个：L、R、V、S（与控制核心位图一致）")
    if pins.get("VBUS_DET", {}).get("gpio") not in RTC_GPIO:
        errors.append("VBUS_DET 必须是 RTC 脚（深睡时靠它唤醒）")
    nets = b["led"]["color_nets"]
    if sorted(nets) != sorted(COLORS) or len(set(nets.values())) != 3 or any(
            pins.get(n, {}).get("dir") != "out" or not pins[n].get("active_low") for n in nets.values()):
        errors.append("led.color_nets 必须把 red/green/blue 各映射到一个不同的低有效输出脚")
    if not 1 <= b["led"]["max_percent"] <= 100:
        errors.append("led.max_percent 需在 1–100")
    h = b["haptic"]
    if h["default_mode"] not in ("erm", "lra"):
        errors.append("haptic.default_mode 只能是 erm 或 lra")
    if not 100 <= h["max_on_ms"] <= 2000:
        errors.append("haptic.max_on_ms 需在 100–2000（单次通电上限）")
    if not 20 <= h["logic_margin_ms"] <= h["max_on_ms"] - 100:
        errors.append("haptic.logic_margin_ms 需不小于 20，且留给样式的时间不少于 100 ms")
    if not 50 <= h["lra_hz"] <= 500:
        errors.append("haptic.lra_hz 需在 50–500")
    if pins.get("PRESS_ADC", {}).get("dir") != "adc" or pins["PRESS_ADC"]["gpio"] == pins["VBAT_ADC"]["gpio"]:
        errors.append("PRESS_ADC 必须是 ADC1 通道，且不能和 VBAT_ADC 同一个脚")
    tp = b["tip"]
    if not 50 <= tp["sample_hz"] <= 500 or 1000 % tp["sample_hz"]:
        errors.append("tip.sample_hz 需在 50–500 且能整除 1000（按毫秒节拍采样）")
    if not 3 <= tp["oversample"] <= 16:
        errors.append("tip.oversample 需在 3–16（去掉最高最低后平均）")
    if not 1 <= tp["power_settle_ms"] <= 50:
        errors.append("tip.power_settle_ms 需在 1–50（DRV5055 上电时间典型 175 µs）")
    if not 1 <= tp["up"] < tp["down"] <= 1023:
        errors.append("tip 门限需满足 1 ≤ up < down ≤ 1023")
    if not 20 <= tp["full_scale_mv"] <= 1500:
        errors.append("tip.full_scale_mv 需在 20–1500")
    if not 0 < tp["sat_low_mv"] < tp["sat_high_mv"] <= 3100:
        errors.append("tip 饱和门限需满足 0 < sat_low < sat_high ≤ 3100（ADC 12 dB 档量程）")
    if not 8 <= tp["zero_samples"] <= 255 or not 1 <= tp["confirm"] <= 8 or not 4 <= tp["drift_shift"] <= 14:
        errors.append("tip.zero_samples 需在 8–255，confirm 1–8，drift_shift 4–14")
    bt = b["battery"]
    if not bt["cutoff_mv"] < bt["low_mv"] < bt["low_clear_mv"] < 4200:
        errors.append("battery 阈值需满足 cutoff < low < low_clear < 4200")
    if not bt["absent_below_mv"] < bt["cutoff_mv"]:
        errors.append("battery.absent_below_mv 必须低于 cutoff_mv")
    if not 4 <= bt["samples"] <= 64:
        errors.append("battery.samples 需在 4–64")
    top, bot = bt["divider_top_ohm"], bt["divider_bottom_ohm"]
    if 4300 * bot / (top + bot) > 3100:
        errors.append("电池满电时分压后超过 ADC 12 dB 档量程（约 3.1 V）")
    return errors


def render(b):
    pins = b["pins"]
    h = [
        "/* 由 tools/gen_board.py 从 spec/board.json 生成，不要手改。 */",
        "#pragma once",
        f'#define BSP_BOARD_REVISION "{b["revision"]}"',
        f'#define BSP_BOARD_MCU "{b["mcu"]}"',
        f"#define BSP_FLASH_BYTES {b['flash_bytes']}u",
        f"#define BSP_PSRAM_BYTES {b['psram_bytes']}u",
        "",
    ]
    for name, p in pins.items():
        extra = (", active low" if p.get("active_low") else "") + (f", pull {p['pull']}" if p.get("pull") else "")
        extra += "；待网表核对" if p.get("netlist_pending") else ""
        h.append(f"#define BSP_PIN_{name} {p['gpio']} /* net {p['net']}, {p['dir']}{extra} */")
    h.append("")
    outs = [(n, p) for n, p in pins.items() if p["dir"] == "out"]
    h.append("/* 上电安全态：这些输出在 bsp_early_init() 里第一时间驱动到给定电平（功放关、马达关、灯灭、I2S 静止） */")
    h.append("#define BSP_BOOT_OUTPUTS { " + ", ".join(f"{{BSP_PIN_{n}, {p['boot_level']}}}" for n, p in outs) + " }")
    h.append("/* 按键顺序与控制核心位图一致：bit0 L, bit1 R, bit2 V, bit3 S；低有效，内部上拉 */")
    h.append("#define BSP_KEY_PINS { " + ", ".join(f"BSP_PIN_{k}" for k in b["keys"]) + " }")
    h.append("")
    i2c = b["i2c"]
    h.append(f"#define BSP_I2C_FREQ_HZ {i2c['frequency_hz']}u")
    h.append(f"#define BSP_I2C_TIMEOUT_MS {i2c['timeout_ms']}")
    h.append(f"#define BSP_I2C_RETRIES {i2c['retries']}")
    for dev, addr in i2c["addr7"].items():
        h.append(f"#define BSP_I2C_ADDR_{dev} 0x{addr:02X} /* 7 位地址 */")
    a = b["audio"]
    h.append(f"#define BSP_I2S_SAMPLE_HZ {a['i2s_sample_hz']}u")
    h.append(f"#define BSP_I2S_SLOT_BITS {a['slot_bits']}u")
    h.append(f"#define BSP_PCM_OUTPUT_HZ {a['pcm_output_hz']}u")
    h.append("")
    led = b["led"]
    h.append("/* RGB 状态灯：共阳，GPIO 拉低点亮。颜色与引脚的对应以实物为准，改 board.json 的 led.color_nets 即可重映射 */")
    for color in COLORS:
        h.append(f"#define BSP_LED_PIN_{color.upper()} BSP_PIN_{led['color_nets'][color]}")
    h.append(f"#define BSP_LED_PWM_HZ {led['pwm_hz']}u")
    hp = b["haptic"]
    h.append(f"#define BSP_HAPTIC_ERM_PWM_HZ {hp['erm_pwm_hz']}u")
    h.append(f"#define BSP_HAPTIC_LRA_HZ {hp['lra_hz']}u")
    h.append(f"#define BSP_HAPTIC_MAX_ON_MS {hp['max_on_ms']}u /* 驱动层硬时限，与模式逻辑无关 */")
    bt = b["battery"]
    h.append(f"#define BSP_VBAT_ADC_CHANNEL {pins['VBAT_ADC']['gpio'] - 1} /* ADC1_CH{pins['VBAT_ADC']['gpio'] - 1} = GPIO{pins['VBAT_ADC']['gpio']} */")
    h.append(f"#define BSP_VBAT_SAMPLES {bt['samples']}u")
    tp = b["tip"]
    h.append("/* 笔尖压感：线性霍尔 DRV5055A3，HALL_PWR 高 = 供电；输出直连 ADC1，与电池电压共用同一个 ADC 单元 */")
    h.append(f"#define BSP_PRESS_ADC_CHANNEL {pins['PRESS_ADC']['gpio'] - 1} /* ADC1_CH{pins['PRESS_ADC']['gpio'] - 1} = GPIO{pins['PRESS_ADC']['gpio']} */")
    h.append(f"#define BSP_TIP_PERIOD_MS {1000 // tp['sample_hz']}u /* {tp['sample_hz']} Hz */")
    h.append(f"#define BSP_TIP_OVERSAMPLE {tp['oversample']}u")
    h.append(f"#define BSP_TIP_SETTLE_MS {tp['power_settle_ms']}u")
    h.append("")

    top, bot = bt["divider_top_ohm"], bt["divider_bottom_ohm"]
    c = [
        "/* 由 tools/gen_board.py 从 spec/board.json 生成，不要手改。 */",
        "#ifndef AIKEY_BOARD_CONFIG_H",
        "#define AIKEY_BOARD_CONFIG_H",
        f'#define AK_BOARD_REVISION "{b["revision"]}"',
    ]
    c += [f"#define AK_{k.upper()}_MS {v}u" for k, v in b["timing_ms"].items()]
    c += [
        f"#define AK_MIC_SETTLE_MS {a['settle_ms']}u",
        f"#define AK_AMP_ON_MS {a['amp_on_ms']}u",
        "/* 电量：分压比 = (上臂 + 下臂) / 下臂，按千分比给出避免浮点 */",
        f"#define AK_BATT_DIV_MILLI {round(1000 * (top + bot) / bot)}u",
        f"#define AK_BATT_TRIM_MV {bt['trim_mv']}",
        f"#define AK_BATT_LOW_MV {bt['low_mv']}u",
        f"#define AK_BATT_LOW_CLEAR_MV {bt['low_clear_mv']}u",
        f"#define AK_BATT_CUTOFF_MV {bt['cutoff_mv']}u",
        f"#define AK_BATT_ABSENT_MV {bt['absent_below_mv']}u",
        f"#define AK_BATT_CONFIRM {bt['confirm_count']}u",
        f"#define AK_BATT_PERIOD_MS {bt['period_ms']}u",
        "/* 振动 */",
        f"#define AK_HAPTIC_DEFAULT_LRA {1 if hp['default_mode'] == 'lra' else 0}",
        "/* 样式逻辑的连续通电上限：比驱动层硬时限（BSP_HAPTIC_MAX_ON_MS）早 logic_margin_ms 动作，正常情况下硬时限用不到 */",
        f"#define AK_HAPTIC_MAX_ON_MS {hp['max_on_ms'] - hp['logic_margin_ms']}u",
        f"#define AK_HAPTIC_HARD_LIMIT_MS {hp['max_on_ms']}u",
        f"#define AK_HAPTIC_COOLDOWN_MS {hp['cooldown_ms']}u",
        f"#define AK_HAPTIC_ERM_KICK_MS {hp['erm_kick_ms']}u",
        "/* 笔尖压感（默认值；门限、量程、模式可经配置通道 0x1D 改并存 NVS） */",
        f"#define AK_TIP_SAMPLE_HZ {tp['sample_hz']}u",
        f"#define AK_TIP_ZERO_SAMPLES {tp['zero_samples']}u",
        f"#define AK_TIP_STABLE_MV {tp['stable_mv']}u",
        f"#define AK_TIP_SAT_LOW_MV {tp['sat_low_mv']}u",
        f"#define AK_TIP_SAT_HIGH_MV {tp['sat_high_mv']}u",
        f"#define AK_TIP_FULL_SCALE_MV {tp['full_scale_mv']}u",
        f"#define AK_TIP_DOWN {tp['down']}u",
        f"#define AK_TIP_UP {tp['up']}u",
        f"#define AK_TIP_CONFIRM {tp['confirm']}u",
        f"#define AK_TIP_DRIFT_SHIFT {tp['drift_shift']}u",
        f"#define AK_TIP_STUCK_MS {tp['stuck_ms']}u",
        "/* 状态灯亮度上限（百分比） */",
        f"#define AK_LED_MAX_PERCENT {led['max_percent']}u",
        "#endif",
        "",
    ]
    return "\n".join(h), "\n".join(c)


def main():
    check = "--check" in sys.argv
    b = json.loads(BOARD.read_text())
    errors = validate(b)
    if errors:
        print("board.json 校验失败：\n  " + "\n  ".join(errors))
        return 1
    pins_h, core_h = render(b)
    stale = [p for p, t in ((OUT_PINS, pins_h), (OUT_CORE, core_h)) if not p.exists() or p.read_text() != t]
    if check:
        if stale:
            print("生成文件已过期，请运行 tools/gen_board.py：" + ", ".join(str(p.relative_to(ROOT)) for p in stale))
            return 1
        pending = [n for n, p in b["pins"].items() if p.get("netlist_pending")]
        print(f"OK {len(b['pins'])} 个引脚，生成文件与 board.json 一致" + (f"（{'、'.join(pending)} 待网表核对）" if pending else ""))
        return 0
    OUT_PINS.write_text(pins_h)
    OUT_CORE.write_text(core_h)
    print(f"已生成 {OUT_PINS.relative_to(ROOT)}、{OUT_CORE.relative_to(ROOT)}（{len(b['pins'])} 个引脚）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
