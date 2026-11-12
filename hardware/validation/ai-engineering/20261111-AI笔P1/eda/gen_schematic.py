#!/usr/bin/env python3
"""AI 笔 P1 原理图的唯一数据源。

输出 schematic-plan.json：
  parts    要放置的器件（位号、立创编号、坐标、旋转）
  ops      连线/电源符号/文字/模块框
  expect   期望网表（位号.引脚 -> 网络），供回读比对

坐标单位 0.01 inch，y 向上。旋转按本机 4.1.99 实测：正角度为顺时针，
两脚器件 rot=90 时 1 脚在上。
"""
import json
from pathlib import Path

OUT = Path(__file__).with_name("schematic-plan.json")

POWER = {"3V3", "VBAT", "VSYS", "VBUS"}
WIRE_PAD = {"lib": "97be4eb72ce146b1b2c83b2b56b91851", "uuid": "30785e1b15954c6caac0ae03d3e2c790"}  # 个人库：两焊盘 1.5x2mm，间距 3mm（工程内嵌副本 85dfad3e… 不能用于新建）

# 器件锁定表：立创编号 -> 官方系统库里的确切器件。
# 不能用 getByLcscIds：同一编号会随机命中其他用户上传的器件（实测有的没有封装）。
LOCK = json.load(open(Path(__file__).with_name("device-lock.json")))

parts, ops, expect = [], [], {}
titles = []


def part(ref, lcsc, x, y, rot=0, bom=True, dev=None, note=None):
    p = {"ref": ref, "x": x, "y": y, "rot": rot, "bom": bom}
    if dev:
        p["dev"] = dev
        p["pad"] = True
    else:
        p["lcsc"] = lcsc
        p["dev"] = {"lib": LOCK[lcsc]["lib"], "uuid": LOCK[lcsc]["uuid"]}
    if note:
        p["note"] = note
    parts.append(p)


def net(ref, pin, name):
    key = f"{ref}.{pin}"
    assert key not in expect, key
    expect[key] = name


def flag_of(name):
    if name == "GND":
        return "gnd"
    if name in POWER:
        return "pwr"
    return None


def stub(ref, pin, name, length=30, flag="auto"):
    """引脚向外引一段带网络名的短线；电源/地自动加符号。"""
    net(ref, pin, name)
    f = flag_of(name) if flag == "auto" else flag
    ops.append({"op": "stub", "ref": ref, "pin": str(pin), "len": length, "net": name, "flag": f})


def nc(ref, *pins):
    for p in pins:
        net(ref, p, "")


def trunk(name, x0, y, items, pitch=50, lead=30, label_flag=True):
    """一条横向主干线，器件竖着挂在上面或下面，近端直连主干，远端引出。

    items: (ref, lcsc, 'up'|'down', far_net[, near_pin[, bom]])
    """
    n = len(items)
    x1 = x0 + lead + pitch * (n - 1) + 20
    f = flag_of(name)
    # 电源主干由电源符号定名，线上不再重复显示网络名
    ops.append({"op": "wire", "pts": [[x0, y], [x1, y]], "net": name, "hide": bool(f and label_flag)})
    if f and label_flag:
        ops.append({"op": "flag", "kind": f, "net": name, "x": x0, "y": y})
    for i, it in enumerate(items):
        ref, lcsc, side, far = it[:4]
        near_pin = it[4] if len(it) > 4 else "1"
        bom = it[5] if len(it) > 5 else True
        far_pin = "2" if near_pin == "1" else "1"
        x = x0 + lead + pitch * i
        if side == "down":
            rot = 90 if near_pin == "1" else 270
            cy = y - 40
        else:
            rot = 270 if near_pin == "1" else 90
            cy = y + 40
        part(ref, lcsc, x, cy, rot, bom)
        net(ref, near_pin, name)
        ops.append({"op": "pinwire", "ref": ref, "pin": near_pin, "to": [x, y], "net": name})
        stub(ref, far_pin, far, 15)
    return x1


def two(ref, lcsc, x, y, net1, net2, rot=0, length=20, bom=True):
    """横放两脚器件，两端各引一段带名短线。"""
    part(ref, lcsc, x, y, rot, bom)
    stub(ref, "1", net1, length)
    stub(ref, "2", net2, length)


def text(x, y, s, size=None, bold=False):
    ops.append({"op": "text", "x": x, "y": y, "s": s, "size": size, "bold": bold})


def frame(x, y, w, h, title):
    """x,y 为左下角。"""
    ops.append({"op": "rect", "x": x, "y": y + h, "w": w, "h": h})
    titles.append({"op": "text", "x": x + w / 2, "y": y + 22, "s": title, "size": 14, "bold": True, "center": True})


# ───────────────────────── 1 主控 ─────────────────────────
BX, BY = 100, 760          # 模块左下角
frame(BX, BY, 900, 560, "主控 ESP32-S3-PICO-1（内置晶振 / Flash / PSRAM）· 复位 · 下载")
U1X, U1Y = BX + 330, BY + 320
part("U1", "C7545129", U1X, U1Y)
mcu = {
    1: "RF_IN", 2: "3V3", 3: "3V3", 4: "MCU_EN", 5: "BOOT_N", 6: "PRESS_ADC",
    12: "VBUS_DET", 13: "KEY_S", 14: "VBAT_ADC",
    15: "I2S_BCLK", 16: "I2S_WS", 17: "MIC_DOUT", 18: "KEY_L", 19: "KEY_V",
    20: "3V3", 21: "KEY_R", 22: "IMU_INT", 23: "I2C_SDA", 24: "I2C_SCL",
    25: "USB_DM", 26: "USB_DP", 27: "SPK_DIN",
    36: "MOTOR_EN", 37: "AMP_EN",
    43: "LED_R", 44: "LED_G", 45: "LED_B", 46: "3V3", 47: "HALL_PWR",
    49: "UART_TX", 50: "UART_RX", 55: "3V3", 56: "3V3", 57: "GND",
}
for pin in range(1, 58):
    if pin in mcu:
        stub("U1", pin, mcu[pin], 40, flag=("gnd" if mcu[pin] == "GND" else None))
    else:
        nc("U1", pin)
# 去耦
trunk("3V3", BX + 560, BY + 470, [
    ("C2", "C19702", "down", "GND"), ("C3", "C19702", "down", "GND"),
    ("C4", "C1591", "down", "GND"), ("C5", "C1591", "down", "GND"), ("C6", "C1591", "down", "GND")])
text(BX + 560, BY + 500, "去耦：10uF×2 + 100nF×3，贴近 U1 电源脚", 9)
# 复位：10k 上拉 + 1uF + 按键
trunk("MCU_EN", BX + 560, BY + 270, [
    ("R1", "C25804", "up", "3V3"), ("C1", "C5673", "down", "GND"), ("SW7", "C720477", "down", "GND")], pitch=60)
text(BX + 560, BY + 190, "复位 RST：10k / 1uF 上电延时", 9)
# 下载
trunk("BOOT_N", BX + 780, BY + 270, [("SW6", "C720477", "down", "GND")])
text(BX + 780, BY + 190, "下载 BOOT", 9)
# 调试焊盘
part("J5", None, BX + 610, BY + 110, 0, False, WIRE_PAD)
stub("J5", "1", "UART_TX", 25)
stub("J5", "2", "UART_RX", 25)
part("J6", None, BX + 790, BY + 110, 0, False, WIRE_PAD)
stub("J6", "1", "3V3", 25, flag=None)
stub("J6", "2", "GND", 25, flag=None)
text(BX + 560, BY + 60, "J5 串口日志焊盘 TX/RX        J6 台架供电 / 量测焊盘", 9)

# ───────────────────────── 2 天线 ─────────────────────────
AX, AY = 1040, 1090
frame(AX, AY, 520, 230, "2.4G 陶瓷天线 · 匹配（默认 0Ω 直通，C20 不焊）")
ty = AY + 150
ops.append({"op": "wire", "pts": [[AX + 40, ty], [AX + 150, ty]], "net": "RF_IN"})
# C20 改成 0402：天线挪到板底、给笔芯让出笔尖正中的通道后，匹配位只放得下 0402。原来天线侧的 C21 取消。
part("C20", "C1525", AX + 100, ty - 40, 90, False, note="DNP")
net("C20", "1", "RF_IN")
ops.append({"op": "pinwire", "ref": "C20", "pin": "1", "to": [AX + 100, ty], "net": "RF_IN"})
stub("C20", "2", "GND", 15)
part("R15", "C21189", AX + 170, ty, 0)
net("R15", "1", "RF_IN")
net("R15", "2", "ANT_FEED")
ops.append({"op": "wire", "pts": [[AX + 190, ty], [AX + 335, ty]], "net": "ANT_FEED"})
part("ANT1", "C127629", AX + 360, ty, 0)
net("ANT1", "1", "ANT_FEED")
nc("ANT1", "2")

# ───────────────────────── 3 USB / 充电 ─────────────────────────
UX, UY = 1040, 560
frame(UX, UY, 1160, 500, "USB-C · ESD · 线性充电 100mA · 充电指示灯")
part("J1", "C165948", UX + 190, UY + 400)
for p in ("A4B9", "B4A9"):
    stub("J1", p, "VBUS", 90, flag=None)
for p in ("A1B12", "B1A12"):
    stub("J1", p, "GND", 90, flag=None)
for p in ("1", "2", "3", "4"):
    stub("J1", p, "GND", 15, flag=None)
stub("J1", "A5", "CC1", 90)
stub("J1", "B5", "CC2", 90)
for p in ("A6", "B6"):
    stub("J1", p, "USB_DP", 100)
for p in ("A7", "B7"):
    stub("J1", p, "USB_DM", 100)
nc("J1", "A8", "B8")
trunk("CC1", UX + 80, UY + 150, [("R10", "C23186", "down", "GND")])
trunk("CC2", UX + 200, UY + 150, [("R11", "C23186", "down", "GND")])
text(UX + 80, UY + 175, "CC 下拉 5.1k：声明为受电设备", 9)
part("U5", "C7519", UX + 520, UY + 380)
stub("U5", 1, "USB_DP")
stub("U5", 6, "USB_DP")
stub("U5", 3, "USB_DM")
stub("U5", 4, "USB_DM")
stub("U5", 2, "GND")
stub("U5", 5, "VBUS", flag=None)
text(UX + 440, UY + 300, "USBLC6-2 静电防护", 9)
part("U3", "C12044", UX + 830, UY + 380)
stub("U3", 4, "VBUS", flag=None)
stub("U3", 2, "GND")
stub("U3", 3, "VBAT", flag=None)
stub("U3", 6, "CHG_PROG")
stub("U3", 1, "CHG_LED_K")
nc("U3", 5)
trunk("CHG_PROG", UX + 980, UY + 400, [("R12", "C25804", "down", "GND")])
text(UX + 975, UY + 425, "10k → 100mA", 9)
# 充电灯：VBUS → R13 → LED1 → CHRG
trunk("VBUS", UX + 610, UY + 190, [("C12", "C5673", "down", "GND"), ("R13", "C23186", "down", "CHG_LED_A")], pitch=60)
two("LED1", "C2286", UX + 850, UY + 110, "CHG_LED_A", "CHG_LED_K")  # 系统库符号：1=A 阳极，2=K 阴极
text(UX + 610, UY + 215, "充电中红灯亮（关机也能显示）", 9)
trunk("VBAT", UX + 940, UY + 190, [("C13", "C19702", "down", "GND")])
part("J4", None, UX + 1100, UY + 150, 0, False, WIRE_PAD)
stub("J4", "1", "VBAT", 25, flag=None)
stub("J4", "2", "GND", 25, flag=None)
text(UX + 1030, UY + 90, "J4 电池焊盘 +/-", 9)

# ───────────────────────── 4 电源路径 / 3.3V ─────────────────────────
PX, PY = 1600, 1090
frame(PX, PY, 600, 230, "附：电量采样（1M/1M 分压，待机约 2uA）")
trunk("VBAT", PX + 60, PY + 170, [("R17", "C22935", "down", "VBAT_ADC")])
trunk("VBAT_ADC", PX + 250, PY + 170, [("R18", "C22935", "down", "GND"), ("C16", "C1591", "down", "GND")])

QX, QY = 100, 180
frame(QX, QY, 900, 540, "电源路径（插 USB 自动切换）· 3.3V 稳压 · 电源开关")
part("Q1", "C15127", QX + 150, QY + 400)
stub("Q1", 1, "VBUS", 30, flag=None)
stub("Q1", 2, "VSYS", 30, flag=None)
stub("Q1", 3, "VBAT", 30, flag=None)
text(QX + 60, QY + 300, "Q1 P 沟道：没插 USB 时电池供电", 9)
two("D1", "C8598", QX + 150, QY + 220, "VSYS", "VBUS")
text(QX + 60, QY + 170, "D1：插 USB 时由 USB 供电", 9)
trunk("VBUS", QX + 330, QY + 440, [("R14", "C23186", "down", "VBUS_DIV")])
trunk("VBUS_DIV", QX + 330, QY + 300, [("R16", "C25804", "down", "GND")])
# R19：分压点到主控之间串 100k。电源开关关着、插 USB 充电时主控没电，
# 不串的话分压点会经 GPIO 保护二极管向 3V3 轨倒灌约 0.8 mA（固件移植时复核发现）。
two("R19", "C25803", QX + 430, QY + 150, "VBUS_DIV", "VBUS_DET", length=25)
text(QX + 300, QY + 190, "VBUS 检测分压，兼作 Q1 栅极下拉", 9)
part("U4", "C427602", QX + 620, QY + 400)
stub("U4", 1, "VSYS", 30, flag=None)
stub("U4", 2, "GND")
stub("U4", 3, "PWR_EN")
stub("U4", 5, "3V3", 30, flag=None)
nc("U4", 4)
trunk("VSYS", QX + 500, QY + 280, [("C14", "C19702", "down", "GND")])
trunk("3V3", QX + 640, QY + 280, [("C15", "C19702", "down", "GND")])
part("SW5", "C431540", QX + 800, QY + 180)
stub("SW5", 1, "VSYS", 25, flag=None)
stub("SW5", 2, "PWR_EN", 25)
stub("SW5", 3, "GND", 25, flag=None)
stub("SW5", 4, "GND", 25, flag=None)
text(QX + 730, QY + 120, "SW5 拨动开关：控制稳压使能", 9)

# ───────────────────────── 5 六轴 ─────────────────────────
IX, IY = 1040, 60
frame(IX, IY, 560, 460, "六轴姿态传感器 BMI270（I2C 0x68）")
part("U2", "C2836813", IX + 180, IY + 330)
stub("U2", 1, "GND")
stub("U2", 4, "IMU_INT")
stub("U2", 5, "3V3", flag=None)
stub("U2", 6, "GND", flag=None)
stub("U2", 7, "GND", flag=None)
stub("U2", 8, "3V3", flag=None)
stub("U2", 12, "3V3", flag=None)
stub("U2", 13, "I2C_SCL")
stub("U2", 14, "I2C_SDA")
nc("U2", 2, 3, 9, 10, 11)
trunk("3V3", IX + 60, IY + 190, [
    ("C7", "C1591", "down", "GND"), ("C8", "C1591", "down", "GND"),
    ("R2", "C23162", "down", "I2C_SDA"), ("R3", "C23162", "down", "I2C_SCL")], pitch=70)
text(IX + 330, IY + 210, "I2C 上拉 4.7k", 9)

# ───────────────────────── 6 麦克风 ─────────────────────────
MX, MY = 1640, 60
frame(MX, MY, 560, 460, "数字麦克风 ICS-43434（I2S，左声道）")
part("U6", "C5656610", MX + 180, MY + 330)
stub("U6", 1, "I2S_WS")
stub("U6", 2, "GND", flag=None)
stub("U6", 3, "GND")
stub("U6", 4, "I2S_BCLK")
stub("U6", 5, "3V3", flag=None)
stub("U6", 6, "MIC_DOUT")
trunk("3V3", MX + 60, MY + 190, [("C9", "C1591", "down", "GND")])
trunk("MIC_DOUT", MX + 250, MY + 190, [("R4", "C25803", "down", "GND")])
text(MX + 250, MY + 215, "100k 下拉：停时钟时数据线不悬空", 9)

# ───────────────────────── 7 功放 / 振动 ─────────────────────────
SX, SY = 2240, 760
frame(SX, SY, 700, 560, "I2S 功放 NS4168 + 小扬声器 · 振动马达")
part("U7", "C910588", SX + 190, SY + 420)
stub("U7", 1, "AMP_EN")
stub("U7", 2, "I2S_WS")
stub("U7", 3, "I2S_BCLK")
stub("U7", 4, "SPK_DIN")
stub("U7", 5, "SPK_N")
stub("U7", 6, "VBAT", flag=None)
stub("U7", 7, "GND")
stub("U7", 8, "SPK_P")
stub("U7", 9, "GND", flag=None)
part("J2", None, SX + 560, SY + 420, 0, False, WIRE_PAD)
stub("J2", "1", "SPK_P", 25)
stub("J2", "2", "SPK_N", 25)
text(SX + 500, SY + 340, "J2 扬声器 8Ω", 9)
trunk("AMP_EN", SX + 60, SY + 280, [("R5", "C25803", "down", "GND")])
trunk("VBAT", SX + 250, SY + 280, [("C10", "C77074", "down", "GND"), ("C11", "C1591", "down", "GND")])
text(SX + 60, SY + 305, "CTRL 高=右声道开，低=关断；功放直接吃电池", 9)
part("Q2", "C20917", SX + 150, SY + 120)
stub("Q2", 1, "MOTOR_EN")
stub("Q2", 2, "GND")
stub("Q2", 3, "MOT_N")
trunk("MOTOR_EN", SX + 280, SY + 150, [("R6", "C25803", "down", "GND")])
two("D2", "C8598", SX + 480, SY + 150, "VBAT", "MOT_N")
part("J3", None, SX + 600, SY + 110, 0, False, WIRE_PAD)
stub("J3", "1", "VBAT", 25, flag=None)
stub("J3", "2", "MOT_N", 25)
text(SX + 420, SY + 60, "D2 续流；J3 马达焊盘", 9)

# ───────────────────────── 8 按键 / 状态灯 ─────────────────────────
KX, KY = 2240, 60
frame(KX, KY, 700, 660, "四个按键（内部上拉，可唤醒）· RGB 状态灯")
keys = [("SW1", "C115351", "KEY_L", "L 左键 · 顶面前"), ("SW2", "C115351", "KEY_R", "R 右键 · 顶面后"),
        ("SW3", "C202424", "KEY_V", "V 语音扳机 · 底面前"), ("SW4", "C202424", "KEY_S", "S 圈画键 · 底面后")]
for i, (ref, lcsc, name, cap) in enumerate(keys):
    x = KX + 130 + (i % 2) * 320
    y = KY + 540 - (i // 2) * 170
    part(ref, lcsc, x, y)
    stub(ref, 1, name, 25)
    stub(ref, 2, name, 25)
    stub(ref, 3, "GND", 25, flag=None)
    stub(ref, 4, "GND", 25, flag=None)
    text(x - 70, y + 60, cap, 9)
part("LED2", "C434430", KX + 180, KY + 150)
stub("LED2", 4, "3V3", 30, flag=None)
stub("LED2", 1, "LED_K1", 30)
stub("LED2", 2, "LED_K2", 30)
stub("LED2", 3, "LED_K3", 30)
two("R7", "C22962", KX + 470, KY + 200, "LED_K1", "LED_R", length=25)
two("R8", "C22962", KX + 470, KY + 150, "LED_K2", "LED_G", length=25)
two("R9", "C22962", KX + 470, KY + 100, "LED_K3", "LED_B", length=25)
text(KX + 60, KY + 60, "共阳 RGB，GPIO 拉低点亮；颜色顺序以实物为准，固件可重映射", 9)

# ───────────────────────── 9 笔尖压感 ─────────────────────────
HX, HY = 2240, 1360
frame(HX, HY, 700, 250, "笔尖压感：线性霍尔读笔芯后退量（磁铁装在笔芯后的滑块上）")
part("U8", "C266128", HX + 300, HY + 150)
stub("U8", 1, "HALL_PWR")
stub("U8", 2, "PRESS_ADC")
stub("U8", 3, "GND")
trunk("HALL_PWR", HX + 480, HY + 190, [("C22", "C1591", "down", "GND")])
text(HX + 40, HY + 60, "由 GPIO 供电（约 6 mA），不写字时断电", 9)

ops.extend(titles)
text(100, 1350, "AI 笔 P1 · 智慧呆毛笔形控制器 · 原理图", 22, True)
text(100, 1328, "ESP32-S3-PICO-1 · 细圆笔 Φ14 · 手焊友好：无 BGA，阻容 0603 · 2026-11-11", 10)

# 引脚名断言：下发前与回读的符号引脚名比对，防止极性/功能脚接反
PINNAME = {
    "LED1": {"1": "A", "2": "K"}, "D1": {"1": "-", "2": "+"}, "D2": {"1": "-", "2": "+"},
    "Q1": {"1": "G", "2": "S", "3": "D"}, "Q2": {"1": "G", "2": "S", "3": "D"},
    "U3": {"1": "CHRG", "2": "GND", "3": "BAT", "4": "VCC", "5": "STDBY", "6": "PROG"},
    "U4": {"1": "VIN", "2": "VSS", "3": "CE", "5": "VOUT"},
    "U6": {"1": "WS", "2": "LR", "3": "GND", "4": "SCK", "5": "VDD", "6": "SD"},
    "U7": {"1": "CTRL", "2": "LRCLK", "3": "BCLK", "4": "SDATA", "5": "VON", "6": "VDD", "7": "GND", "8": "VOP", "9": "EP"},
    "U2": {"1": "SDO", "4": "INT1", "5": "VDDIO", "6": "GNDIO", "7": "GND", "8": "VDD", "12": "CSB", "13": "SCX", "14": "SDX"},
    "LED2": {"4": "A", "1": "K", "2": "K", "3": "K"},
    "U8": {"1": "VCC", "2": "OUT", "3": "GND"},
    "J1": {"A4B9": "VBUS", "B4A9": "VBUS", "A1B12": "GND", "B1A12": "GND", "A5": "CC1", "B5": "CC2", "A6": "DP1", "B6": "DP2", "A7": "DN1", "B7": "DN2"},
    "U1": {"1": "LNA_IN", "4": "CHIP_PU", "5": "GPIO0", "12": "GPIO7", "13": "GPIO8", "14": "GPIO9", "15": "GPIO10", "19": "GPIO14",
           "21": "XTAL_32K_P", "22": "XTAL_32K_N", "23": "GPIO17", "25": "GPIO19", "26": "GPIO20", "27": "GPIO21",
           "36": "SPICLK_N", "37": "SPICLK_P", "43": "GPIO38", "44": "MTCK", "45": "MTDO", "49": "U0TXD", "50": "U0RXD", "57": "EP"},
}
json.dump({"parts": parts, "ops": ops, "expect": expect, "pinname": PINNAME}, OUT.open("w"), ensure_ascii=False, indent=1)
refs = [p["ref"] for p in parts]
assert len(refs) == len(set(refs)), "位号重复"
nets = sorted(set(v for v in expect.values() if v))
print(f"器件 {len(parts)}，连线/图元操作 {len(ops)}，引脚 {len(expect)}，网络 {len(nets)}")
single = [n for n in nets if sum(1 for v in expect.values() if v == n) < 2]
print("只有一个引脚的网络：", single)
