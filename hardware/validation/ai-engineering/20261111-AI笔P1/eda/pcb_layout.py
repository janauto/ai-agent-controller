#!/usr/bin/env python3
"""AI 笔 P1 主板布局的唯一数据源（笔坐标，单位 mm）。

坐标系：X 沿笔身，笔尖为 0，向笔尾为正；Y 横向；板子上表面朝拇指一侧。
嘉立创 PCB 坐标 = 笔坐标 / 0.0254（mil），原点在笔尖轴线上，Y 向上。

用法：
  pcb_layout.py check      用导入后回读的真实焊盘数据做离线检查（重叠、板边）
  pcb_layout.py plan       输出 pcb-plan.json（放置表 + 板框），供 apply 下发
"""
import json, math, sys
from pathlib import Path

HERE = Path(__file__).parent
EV = HERE.parent / "证据"
MIL = 0.0254

# ── 外形 ────────────────────────────────────────────────
# 第二版前段：笔尖改成 22 mm 长锥（参考 Apple Pencil），板前端从 8 后退到 12，20.5 处才到全宽。
X0, X_TAPER, X1 = 12.0, 20.5, 157.4     # 板前端、收窄结束处、板尾
HW0, HW = 3.0, 5.0                       # 前端半宽、主体半宽
# 笔尾 USB 座的固定脚离 10 mm 板边只有 0.075 mm（规则要求 ≥0.3），所以尾段两侧各加宽 0.25 mm。
# 加宽后板角到轴线 5.86 mm，仍在 Φ11.8 内腔里；外壳在这一段开让位槽。
X_EAR, HW_EAR = 150.9, 5.25
OUTLINE = [(X0, -HW0), (X_TAPER, -HW), (X_EAR - 0.5, -HW), (X_EAR, -HW_EAR), (X1, -HW_EAR),
           (X1, HW_EAR), (X_EAR, HW_EAR), (X_EAR - 0.5, HW), (X_TAPER, HW), (X0, HW0)]
ANT_KEEPOUT_X = 17.2                     # 此线以前两层都不走线不铺铜（天线在板底 12.6–16.6，净空约 6×6 mm）

# 板上没有封装、但占地方的东西（顶面），用于丝印和检查
ZONES = {
    "REFILL": (12.0, 20.1, -1.7, 1.7),   # 笔芯 + 带磁铁的滑块在板上方 0.3 mm 滑动，这条通道里顶面不放器件
    "MOTOR": (60.6, 68.6, -4.0, 4.0),    # Φ8 振动马达，胶粘
    "BATTERY": (69.4, 123.2, -5.0, 5.0), # 4.0×10×≤50 软包 + 保护板
    "SPEAKER": (135.0, 150.0, -5.0, 5.0),
}


def half_width(x):
    if x <= X0:
        return HW0
    if x >= X_EAR:
        return HW_EAR
    if x >= X_TAPER:
        return HW
    return HW0 + (HW - HW0) * (x - X0) / (X_TAPER - X0)


# ── 放置表：位号 -> (面, x, y, 旋转°逆时针) ────────────────
T, B = 1, 2
P = {
    # 笔尖：天线 + π 匹配 + 状态灯
    "ANT1": (B, 14.6, 0.0, 180),         # 天线挪到板底正中：顶面正中要给笔芯让路
        "R15": (B, 18.9, -3.45, 180),
    "C20": (B, 19.55, -1.95, 90),        # 0402，不焊
    "LED2": (T, 47.0, 0.0, 0),           # 状态灯在 L、R 两键之间的平面上（先前放在 35 处，挤占主控尾侧的扇出区）
    # 三颗限流电阻原先围着灯摆在 y=±3.6 / 2.3，板底同一位置又是六轴和它的两颗电容：
    # x=47 这个截面两层加起来 22 条通道、要过 22 个网络，协商布线 47 轮不收敛。
    # 现在电阻收进 L、R 两键焊盘那一排的“影子”里（|y|<2.5 本来就被键的焊盘挡着），板底的电容改到六轴前面。
    "R7": (T, 47.0, 1.6, 0),
    "R8": (T, 47.0, 2.75, 180),
    "R9": (T, 47.0, -1.6, 180),
    "J5": (B, 86.0, 0.0, 270),          # 调试串口焊盘原先紧贴主控尾侧，正好占掉 13 个引脚换层的落点；挪到电池下方和 J6 做伴
    # 笔尖压感：线性霍尔在板底，正对板上方滑块里的磁铁
    "U8": (B, 18.9, 0.6, 0),
    "C22": (B, 18.9, 3.0, 0),
    # 主控
    "U1": (T, 24.0, 0.25, 90),      # 比初稿后移 1 mm、上偏 0.25 mm：下侧 6 个引脚要沿板边出线，把那条道从 0.57 加宽到 0.82 mm
    "C4": (B, 21.2, -2.3, 0),         # 板底这几颗原先压在 y=±4 的板边，正好挡住主控靠边引脚的过孔落点，挪到芯片正下方
    "R1": (B, 30.42, -3.75, 0),
    "C1": (B, 27.9, -3.75, 0),         # 复位阻容从主控正下方挪到尾侧靠边：原位置和 C4 连成一堵墙，把板边那排引脚换层后的出路挡死
    "C2": (B, 21.7, 2.95, 0),
    "C3": (B, 24.3, 2.95, 0),
    "C6": (B, 21.95, 0.6, 90),         # 后移 0.45、下移 0.3 mm：它和霍尔焊盘之间原先只有 0.02 mm 的缝，串口两条线进不了芯片底下；
                                       # 下移后它和 C2 之间能过两条线，串口从散热过孔阵列上方穿到尾侧
    "C5": (B, 26.5, 0.3, 90),          # 原先挡在麦克风三个引脚唯一的出线方向上
    # 麦克风（底面，声孔朝上穿板）
    "U6": (B, 31.78, 0.0, 180),      # 声孔在 x=31.0；三个信号脚朝笔尾
    "C9": (B, 34.25, 0.0, 270),        # 麦克风的电容和下拉电阻从两侧板边收到它尾侧的中线上（“中脊”），板边留作通道
    "R4": (B, 35.45, 0.0, 90),
    "J6": (B, 90.0, 0.0, 90),          # 台架供电/量测焊盘，挪到电池下方的空旷处
    # 按键：顶面 L / R，底面 V / S
    "SW1": (T, 41.0, 0.0, 180),         # L、R 两键转 180°：信号焊盘换到 -Y 一侧，和主控引脚的上下顺序一致，少一次交叉
    "SW3": (B, 40.0, 0.0, 0),           # V 键后移 1 mm，给麦克风和它之间留出 2.9 mm 的走线/过孔空间
    "SW2": (T, 53.0, 0.0, 180),
    "SW4": (B, 55.0, 0.0, 0),
    # 六轴（底面，两个底键之间）
    # 六轴和它的四颗阻容：原先电容在芯片上下两侧、上拉电阻在尾侧，x=47 这个截面板底只剩 12 条通道。
    # 现在四颗料在芯片前面竖排成一列，全部落在 V、S 两键焊盘那一排的“影子”里，不多占通道。
    # 两颗上拉都放在 +Y 半边：六轴的 SDA/SCL 脚都在 +Y 一侧，上拉一上一下的话 SCL 要绕芯片半圈，和 SDA 必然交叉。
    "U2": (B, 48.2, 0.0, 0),
    "R2": (B, 45.22, 1.75, 180),        # SDA 上拉（外侧）
    "R3": (B, 45.22, 0.6, 180),         # SCL 上拉
    "C7": (B, 45.22, -0.6, 180),
    "C8": (B, 45.22, -1.75, 180),
    # 振动：顶面焊盘，底面驱动
    "J3": (T, 58.6, 0.0, 90),
    "Q2": (B, 60.6, 2.8, 0),            # 马达驱动三件挤在 +Y 半边，-Y 半边留作过线；Q2 再靠边会顶到圆形内壁
    "D2": (B, 61.7, 0.2, 0),
    "R6": (B, 63.3, 2.6, 90),
    # 下载 / 复位（底面，壳上开针孔）。2 mm 高的按键靠边会顶到圆形内壁，所以转 90° 排在中线上
    "SW6": (B, 66.2, 0.0, 90),
    "SW7": (B, 70.0, 0.0, 90),
    # 电量采样
    "R17": (B, 73.6, 3.2, 0),
    "R18": (B, 73.6, 2.0, 0),
    "C16": (B, 73.6, 0.8, 0),
    # 3.3V 稳压
    "U4": (B, 79.2, 0.0, 0),
    "C14": (B, 82.4, -1.6, 90),
    "C15": (B, 76.2, -1.6, 90),
    # 功放
    "U7": (B, 113.0, 0.0, 0),
    "C10": (B, 107.9, 0.0, 0),
    "C11": (B, 107.9, -2.4, 0),
    "R5": (B, 107.9, 2.4, 0),
    # 电池焊盘、电源开关、扬声器焊盘（顶面）
    "J4": (T, 124.6, 0.0, 90),
    "SW5": (T, 130.2, -2.6, 0),
    "J2": (T, 130.2, 3.4, 0),
    # 电源路径 + 充电（底面）
    "Q1": (B, 121.0, 2.2, 0),
    "D1": (B, 121.0, -2.6, 0),
    "R14": (B, 125.2, 3.6, 0),
    "R16": (B, 125.2, 2.4, 0),
    "R19": (B, 125.2, 1.2, 0),
    "U3": (B, 129.6, -0.6, 90),
    "R12": (B, 129.6, 3.6, 0),
    "C13": (B, 126.0, -2.2, 90),
    "C12": (B, 133.0, -2.2, 90),
    "R13": (B, 136.4, 3.6, 0),
    "LED1": (B, 139.6, 3.6, 0),
    # USB
    "U5": (B, 143.6, 0.0, 90),
    "R10": (B, 148.2, -3.6, 0),
    "R11": (B, 148.2, 3.6, 0),
    "J1": (T, X1 - 3.9, 0.0, 90),
}


def xform(layer, cx, cy, rot, lx, ly):
    """封装局部坐标 -> 笔坐标。底面先对 Y 取镜像，再逆时针旋转（本机实测）。"""
    if layer == B:
        ly = -ly
    a = math.radians(rot)
    return cx + lx * math.cos(a) - ly * math.sin(a), cy + lx * math.sin(a) + ly * math.cos(a)


def load_footprints():
    """从导入后的回读里取每个位号的焊盘局部几何（导入时全部在顶面、0°）。"""
    r = json.load(open(EV / "pcb-导入后回读.json"))["result"]
    r = [c for c in r if c["d"] not in ("C20", "C21")]            # 这两个在加压感那一版换了封装/取消
    r += json.load(open(EV / "pcb-新增封装回读.json"))["result"]   # 后加的 U8、C22 和 0402 的 C20
    fps = {}
    for c in r:
        pads = []
        for p in c["pads"]:
            lx, ly = (p["x"] - c["x"]) * MIL, (p["y"] - c["y"]) * MIL
            s = p["pad"]
            if s[0] in ("RECT", "OVAL", "ELLIPSE") and isinstance(s[1], (int, float)):
                w, h = s[1] * MIL, s[2] * MIL
                if p["rot"] in (90, 270):
                    w, h = h, w
            else:                                   # 多边形焊盘：取顶点包围盒
                pts = [v for v in s[1] if isinstance(v, (int, float))]
                xs, ys = pts[0::2], pts[1::2]
                w, h = (max(xs) - min(xs)) * MIL, (max(ys) - min(ys)) * MIL
            w, h = max(w, 0.3), max(h, 0.3)
            pads.append((p["n"], lx, ly, w, h, p["net"], bool(p["hole"]) and p["layer"] == 12))
        fps[c["d"]] = pads
    for ref in P:                                   # 导入之后才加的器件（R19）：借同类封装的焊盘几何
        if ref not in fps:
            donor = {"R19": "R1"}[ref]
            fps[ref] = [(n, lx, ly, w, h, "", th) for n, lx, ly, w, h, _net, th in fps[donor]]
    return fps


# 器件本体半尺寸（局部，mm），只列比焊盘包络大的
BODY = {"SW1": (2.6, 2.6), "SW2": (2.6, 2.6), "SW3": (2.6, 2.6), "SW4": (2.6, 2.6), "U1": (3.5, 3.5),
        "U7": (2.45, 1.95), "SW6": (1.95, 1.5), "SW7": (1.95, 1.5), "D1": (1.35, 0.8), "D2": (1.35, 0.8),
        "U6": (1.75, 1.33), "J1": (4.47, 3.3), "SW5": (3.35, 1.4), "U2": (1.5, 1.25),
        "U3": (1.45, 0.8), "U5": (1.45, 0.8), "U4": (0.85, 1.45), "Q1": (0.65, 1.45), "Q2": (0.65, 1.45)}


def boxes(ref, fps):
    layer, cx, cy, rot = P[ref]
    out = []
    for n, lx, ly, w, h, net, th in fps[ref]:
        x, y = xform(layer, cx, cy, rot, lx, ly)
        if rot in (90, 270):
            w, h = h, w
        out.append((x - w / 2, x + w / 2, y - h / 2, y + h / 2, n, net, th))
    return out


def envelope(ref, fps):
    bs = boxes(ref, fps)
    x0, x1 = min(b[0] for b in bs), max(b[1] for b in bs)
    y0, y1 = min(b[2] for b in bs), max(b[3] for b in bs)
    if ref in BODY:
        layer, cx, cy, rot = P[ref]
        bx, by = BODY[ref]
        if rot in (90, 270):
            bx, by = by, bx
        x0, x1, y0, y1 = min(x0, cx - bx), max(x1, cx + bx), min(y0, cy - by), max(y1, cy + by)
    return x0, x1, y0, y1


def check():
    fps = load_footprints()
    missing = sorted(set(fps) - set(P)); extra = sorted(set(P) - set(fps))
    print("未放置：", missing, " 多余：", extra)
    env = {r: envelope(r, fps) for r in P if r in fps}
    bad = 0
    GAP = 0.25
    refs = sorted(env)
    for i, a in enumerate(refs):
        la = P[a][0]
        ax0, ax1, ay0, ay1 = env[a]
        # 板边
        for x, y in ((ax0, ay0), (ax0, ay1), (ax1, ay0), (ax1, ay1)):
            lim = half_width(x) - 0.3
            if abs(y) > lim + 1e-6 or x < X0 + 0.3 or (x > X1 - 0.3 and a != "J1"):
                print(f"  板边: {a} 角点 ({x:.2f},{y:.2f}) 超出 ±{lim:.2f}"); bad += 1; break
        through = any(b[6] for b in boxes(a, fps))
        for b in refs[i + 1:]:
            if P[b][0] != la and not through and not any(q[6] for q in boxes(b, fps)):
                continue
            bx0, bx1, by0, by1 = env[b]
            if ax0 < bx1 + GAP and bx0 < ax1 + GAP and ay0 < by1 + GAP and by0 < ay1 + GAP:
                print(f"  间距: {a} 与 {b} 包络间隙不足 {GAP}mm  {a}={[round(v, 2) for v in env[a]]} {b}={[round(v, 2) for v in env[b]]}"); bad += 1
        if la == T:
            for zn, (zx0, zx1, zy0, zy1) in ZONES.items():
                if ax0 < zx1 and zx0 < ax1 and ay0 < zy1 and zy0 < ay1:
                    print(f"  占位: {a} 落在顶面 {zn} 区内"); bad += 1
    print("问题数：", bad)
    return bad


def plan():
    out = {"outline": OUTLINE, "ant_keepout_x": ANT_KEEPOUT_X, "zones": ZONES,
           "parts": {r: {"layer": v[0], "x": round(v[1] / MIL, 3), "y": round(v[2] / MIL, 3), "rot": v[3], "mm": [v[1], v[2]]} for r, v in P.items()}}
    json.dump(out, open(HERE / "pcb-plan.json", "w"), ensure_ascii=False, indent=1)
    print("写出 pcb-plan.json：", len(P), "个器件")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        sys.exit(1 if check() else 0)
    if cmd == "plan":
        plan()


# ── 三维净空：圆形内腔里放不放得下 ─────────────────────────
Z_TOP, Z_BOT = -1.6, -2.6          # 板上表面、下表面相对笔轴线的高度
R_BORE = 5.9                       # 内腔半径（外径 14，壁厚 1.1）
HEIGHT = {"U8": 1.15, "R": 0.55, "C": 0.85, "C10": 1.35, "D": 1.15, "Q": 1.15, "U3": 1.25, "U4": 1.25, "U5": 1.25, "LED": 0.65,
          "SW1": 1.5, "SW2": 1.5, "SW3": 1.5, "SW4": 1.5, "SW6": 2.0, "SW7": 2.0, "SW5": 1.4, "U1": 1.3, "U2": 0.85,
          "U6": 1.0, "U7": 1.65, "J1": 3.26, "ANT1": 1.2, "J": 0.15}
EXTRA = {"MOTOR": (T, 60.6, 68.6, -4.0, 4.0, 3.3), "BATTERY": (T, 69.4, 123.2, -5.0, 5.0, 4.2), "SPEAKER": (T, 135.0, 150.0, -5.0, 5.0, 3.6)}


def height_of(ref):
    if ref in HEIGHT:
        return HEIGHT[ref]
    for k in ("LED", "SW", "R", "C", "D", "Q", "J", "U"):
        if ref.startswith(k) and k in HEIGHT:
            return HEIGHT[k]
    raise KeyError(ref)


def check3d(margin=0.2):
    fps = load_footprints()
    bad = 0
    items = [(r, P[r][0]) + tuple(envelope(r, fps)) + (height_of(r),) for r in P]
    items += [(n,) + v for n, v in EXTRA.items()]
    for ref, layer, x0, x1, y0, y1, h in items:
        z = Z_TOP + h if layer == T else Z_BOT - h
        worst = max(math.hypot(y, z) for y in (y0, y1))
        if worst > R_BORE - margin:
            print(f"  内腔: {ref} {'顶' if layer == T else '底'}面 高 {h}  y[{y0:.2f},{y1:.2f}] z={z:.2f} → 最远 {worst:.2f} > {R_BORE - margin:.2f}"); bad += 1
    print("三维净空问题数：", bad)
    return bad


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "check3d":
    sys.exit(1 if check3d() else 0)
