#!/usr/bin/env python3
"""从 E24 焊接方案里 EDA 回读的真实焊盘坐标，画底面 J5–J8 临时按键点位图（左右翻面看，USB-C 在下）。"""
import json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parents[3] / "hardware/validation/ai-engineering/20261106-E24手工焊接方案"
MM, BW, BH = 0.0254, 24.0, 94.5
P = json.load(open(SRC / "pads.json"))["result"]
A = json.load(open(SRC / "all.json"))["result"]

def near(x, y):
    return min(P, key=lambda q: abs(q["x"] - x) + abs(q["y"] - y))

def V(x, y):  # 底面视角：左右翻面，USB 在下
    return BW - x, BH - y

PAD = 3.0  # 画布四周留白（mm）
o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-PAD-30} {-PAD-6} {BW+2*PAD+62} {BH+2*PAD+15}" font-family="PingFang SC, Noto Sans SC, sans-serif">',
     '<rect x="-40" y="-20" width="200" height="140" fill="#ffffff"/>',
     f'<text x="{BW/2}" y="-3.2" font-size="2.6" text-anchor="middle" font-weight="700" fill="#111">E24 底面 · J5–J8 临时按键</text>',
     f'<text x="{BW/2}" y="-0.6" font-size="1.5" text-anchor="middle" fill="#555">把板子左右翻面、USB-C 口朝下看（单位 mm）</text>',
     f'<rect x="0" y="0" width="{BW}" height="{BH}" rx="0.8" fill="#1f5f3a" stroke="#0e3a22" stroke-width="0.3"/>']

def pads_of(des):
    return [near(x, y) for x, y in A[des]["p"]]

def rect(q, fill, stroke="none"):
    w, h = q["pad"][1] * MM, q["pad"][2] * MM
    cx, cy = V(q["x"] * MM, q["y"] * MM)
    return f'<rect x="{cx-w/2:.2f}" y="{cy-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="0.15"/>'

# 参照物：USB-C、SW6 BOOT、SW7 复位、U2 陀螺仪、两个安装孔
for des, name in (("J1", "J1 USB-C 口"), ("SW6", "SW6 BOOT"), ("SW7", "SW7 复位"), ("U2", "U2 陀螺仪")):
    qs = [q for q in pads_of(des) if q.get("pad")]
    xs = [V(q["x"] * MM, q["y"] * MM)[0] for q in qs]; ys = [V(q["x"] * MM, q["y"] * MM)[1] for q in qs]
    for q in qs:
        o.append(rect(q, "#c9a227"))
    cx, top = (min(xs) + max(xs)) / 2, min(ys)
    if des in ("SW6", "SW7"):  # 两排焊盘中间，避免与上方 J7 重叠
        ty = (min(ys) + max(ys)) / 2 + 0.5
    elif des == "J1":
        ty = max(ys) + 2.6
    else:
        ty = top - 1.6
    o.append(f'<text x="{cx:.2f}" y="{ty:.2f}" font-size="1.35" text-anchor="middle" fill="#ffe9a8">{name}</text>')
for q in P:
    if q["num"] in ("H1", "H2") and q.get("hole"):
        cx, cy = V(q["x"] * MM, q["y"] * MM)
        o.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{q["hole"][1]*MM/2:.2f}" fill="#ffffff" stroke="#0e3a22" stroke-width="0.2"/>')

# J5–J8：第 1 脚信号（红），第 2 脚 GND（蓝），右侧引线标注
KEYS = (("J5", "L 左键"), ("J6", "R 右键"), ("J7", "V 语音"), ("J8", "S 圈画"))
for des, key in KEYS:
    qs = pads_of(des)
    sig = next(q for q in qs if q["n"].startswith("KEY_"))
    gnd = next(q for q in qs if q["n"] == "GND")
    o.append(rect(sig, "#e5484d", "#ffffff")); o.append(rect(gnd, "#3b82f6", "#ffffff"))
    sx, sy = V(sig["x"] * MM, sig["y"] * MM); gx, gy = V(gnd["x"] * MM, gnd["y"] * MM)
    mx, my = (sx + gx) / 2, (sy + gy) / 2
    left = mx < BW / 2
    lx = -2.0 if left else BW + 2.0
    anchor = "end" if left else "start"
    o.append(f'<path d="M{mx:.2f} {my:.2f} L{lx:.2f} {my:.2f}" stroke="#111" stroke-width="0.2"/>')
    raw = lambda q: f'X {q["x"]*MM:.1f} / Y {q["y"]*MM:.1f}'
    o.append(f'<text x="{lx + (-0.6 if left else 0.6):.2f}" y="{my-0.6:.2f}" font-size="1.7" font-weight="700" text-anchor="{anchor}" fill="#111">{des}  {key}</text>')
    o.append(f'<text x="{lx + (-0.6 if left else 0.6):.2f}" y="{my+1.4:.2f}" font-size="1.15" text-anchor="{anchor}" fill="#444">{sig["n"]}（1 脚）· GND（2 脚）</text>')

# 图例
ly = BH + 3.6
o.append(f'<rect x="0" y="{ly-1.1}" width="1.4" height="1.4" fill="#e5484d"/><text x="2" y="{ly}" font-size="1.3" fill="#111">按键信号（第 1 脚）</text>')
o.append(f'<rect x="14" y="{ly-1.1}" width="1.4" height="1.4" fill="#3b82f6"/><text x="16" y="{ly}" font-size="1.3" fill="#111">GND（第 2 脚）</text>')
o.append(f'<text x="0" y="{ly+2.2}" font-size="1.15" fill="#555">黄色是参照器件焊盘，白圈是安装孔。焊盘约 1.5 × 2.0 mm，每键两脚相距 3 mm。</text>')
o.append(f'<text x="0" y="{ly+4.0}" font-size="1.15" fill="#555">坐标来自 EDA 回读，是顶面视角的 X/Y（USB 端 Y≈0），和焊接方案表格一致；</text>')
o.append(f'<text x="0" y="{ly+5.8}" font-size="1.15" fill="#555">翻到底面看时左右颠倒，所以 X 大的点在图里靠左。</text>')
o.append("</svg>")
out = HERE / "J5-J8按键点位-底面.svg"
out.write_text("".join(o), encoding="utf-8")
print(out)
