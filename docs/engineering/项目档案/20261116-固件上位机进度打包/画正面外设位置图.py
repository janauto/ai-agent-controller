#!/usr/bin/env python3
"""E24 正面视角：板上器件（真实焊盘）+ MD-R1 结构方案里喇叭、马达、电池、麦克风声道的安装位置。
焊盘来自 20261106-E24手工焊接方案 的 EDA 回读；外设位置来自 20261105-thumb-arc-md/scripts/build_md.py 的 PARAM。"""
import json, pathlib
HERE = pathlib.Path(__file__).resolve().parent
HW = HERE.parents[3] / "hardware/validation/ai-engineering"
SRC = HW / "20261106-E24手工焊接方案"
MM, BW, BH = 0.0254, 24.0, 94.5
P = json.load(open(SRC / "pads.json"))["result"]
A = json.load(open(SRC / "all.json"))["result"]
near = lambda x, y: min(P, key=lambda q: abs(q["x"] - x) + abs(q["y"] - y))
V = lambda x, y: (x, BH - y)          # 正面视角：不翻转，USB 在下

# MD-R1 外设位置（PCB 坐标，mm）
SPK = dict(x=(4.5, 19.5), y=(3.5, 13.5))
MOT = dict(c=(12.0, 86.0), d=8.0)
BAT = dict(x=(2.0, 22.0), y=(8.2, 47.2))
MIC_PORT = (4.71, 68.5)

o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-36 -9 100 118" font-family="PingFang SC, Noto Sans SC, sans-serif">',
     '<rect x="-40" y="-20" width="200" height="160" fill="#fff"/>',
     f'<text x="{BW/2}" y="-5.2" font-size="2.6" text-anchor="middle" font-weight="700" fill="#111">E24 正面 · 板上器件与外设安装位置</text>',
     f'<text x="{BW/2}" y="-2.6" font-size="1.45" text-anchor="middle" fill="#555">正面朝自己、USB-C 口朝下（单位 mm）；虚线框是 MD-R1 结构方案里的位置</text>']
# 背面外设先画（在板下方，灰色虚线）
o.append(f'<rect x="0" y="0" width="{BW}" height="{BH}" rx="0.8" fill="#1f5f3a" fill-opacity="0.92" stroke="#0e3a22" stroke-width="0.3"/>')

def rect(q, fill):
    if isinstance(q["pad"][1], (int, float)) and isinstance(q["pad"][2], (int, float)):
        w, h = q["pad"][1] * MM, q["pad"][2] * MM
        if len(q["pad"]) > 3 and q["pad"][3] in (90, 270): w, h = h, w
    else:  # 多边形焊盘：只标位置
        w = h = 0.6
    cx, cy = V(q["x"] * MM, q["y"] * MM)
    return f'<rect x="{cx-w/2:.2f}" y="{cy-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}"/>'

def bbox(des):
    xs = [x * MM for x, _ in A[des]["p"]]; ys = [y * MM for _, y in A[des]["p"]]
    return min(xs), max(xs), min(ys), max(ys)

TOP = {"U1": "U1 主控模组 ESP32-S3", "U3": "U3 麦克风", "U4": "U4 喇叭功放", "U5": "U5 充电管理", "U6": "U6 马达驱动",
       "J2": "J2 电池", "J3": "J3 喇叭", "J4": "J4 马达"}
for des in TOP:
    for x, y in A[des]["p"]:
        q = near(x, y)
        if q.get("pad"): o.append(rect(q, "#e5484d" if des == "U3" else ("#f2c14e" if des.startswith("J") else "#c9a227")))
# 板上标签
lab = {"U1": (12, 82.0, "middle"), "U4": None, "U5": None, "U6": None}
for des, name in TOP.items():
    x0, x1, y0, y1 = bbox(des)
    cx = (x0 + x1) / 2
    if des == "U1":
        o.append(f'<text x="{cx:.2f}" y="{BH-y0-2.2:.2f}" font-size="1.4" text-anchor="middle" fill="#ffe9a8">{name}</text>')
    elif des.startswith("J"):
        o.append(f'<text x="{cx:.2f}" y="{BH-y1-1.0:.2f}" font-size="1.25" text-anchor="middle" fill="#ffe9a8">{name}</text>')
    elif des == "U3":
        pass
    elif des == "U5":
        o.append(f'<text x="{cx:.2f}" y="{BH-y1-1.0:.2f}" font-size="1.1" text-anchor="middle" fill="#ffe9a8">{name}</text>')
    else:
        o.append(f'<text x="{cx:.2f}" y="{BH-y0+1.9:.2f}" font-size="1.1" text-anchor="middle" fill="#ffe9a8">{name}</text>')

bx0, by0 = V(BAT["x"][0], BAT["y"][1]); o.append(f'<rect x="{bx0}" y="{by0}" width="{BAT["x"][1]-BAT["x"][0]}" height="{BAT["y"][1]-BAT["y"][0]}" fill="none" stroke="#d9d9d9" stroke-width="0.35" stroke-dasharray="1 0.7"/>')
# 正面外设：喇叭（橙色虚线）
sx0, sy0 = V(SPK["x"][0], SPK["y"][1])
o.append(f'<rect x="{sx0}" y="{sy0}" width="15" height="10" fill="#ff8a3d" fill-opacity="0.25" stroke="#ff8a3d" stroke-width="0.45" stroke-dasharray="1.2 0.6"/>')
o.append(f'<text x="{BW/2}" y="{sy0+4.6}" font-size="1.45" text-anchor="middle" font-weight="700" fill="#fff">喇叭 1510（15×10）</text>')
o.append(f'<text x="{BW/2}" y="{sy0+6.6}" font-size="1.05" text-anchor="middle" fill="#fff">正面，在独立音腔里</text>')
# 喇叭线 → J3
j3 = V(12.0, 54.0); o.append(f'<path d="M{V(12,13.5)[0]} {V(12,13.5)[1]} L{V(3.0,20)[0]} {V(3.0,20)[1]} L{V(3.0,50)[0]} {V(3.0,50)[1]} L{j3[0]} {j3[1]+1.8}" fill="none" stroke="#ff8a3d" stroke-width="0.3" stroke-dasharray="0.8 0.5"/>')
# 马达（紫色虚线，背面）
mx, my = V(*MOT["c"])
o.append(f'<circle cx="{mx}" cy="{my}" r="4" fill="#a855f7" fill-opacity="0.18" stroke="#a855f7" stroke-width="0.45" stroke-dasharray="1.2 0.6"/>')
j4 = V(19.5, 54.0); o.append(f'<path d="M{mx+4} {my} L{V(23.2,86)[0]} {V(23.2,86)[1]} L{V(23.2,56)[0]} {V(23.2,56)[1]} L{j4[0]} {j4[1]-0.2}" fill="none" stroke="#a855f7" stroke-width="0.3" stroke-dasharray="0.8 0.5"/>')
# 电池线 → J2
j2 = V(4.5, 55.0); o.append(f'<path d="M{V(4.5,47.2)[0]} {V(4.5,47.2)[1]} L{j2[0]} {j2[1]+1.8}" fill="none" stroke="#8a8a8a" stroke-width="0.3" stroke-dasharray="0.8 0.5"/>')
# 麦克风声道 → 左侧壳孔
px, py = V(*MIC_PORT)
o.append(f'<circle cx="{px}" cy="{py}" r="0.45" fill="#fff" stroke="#e5484d" stroke-width="0.2"/>')
o.append(f'<path d="M{px-0.5} {py} L-1.2 {py}" stroke="#e5484d" stroke-width="0.35" marker-end="url(#ar)"/>')
o.insert(1, '<defs><marker id="ar" viewBox="0 0 6 6" refX="5" refY="3" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L6 3L0 6z" fill="#e5484d"/></marker></defs>')

# 右侧/左侧引线说明
def note(y, side, title, lines, color):
    x = BW + 2.5 if side == "r" else -3.0
    anchor = "start" if side == "r" else "end"
    o.append(f'<text x="{x}" y="{y}" font-size="1.65" font-weight="700" text-anchor="{anchor}" fill="{color}">{title}</text>')
    for i, t in enumerate(lines):
        o.append(f'<text x="{x}" y="{y + 2.0 + i*1.75:.2f}" font-size="1.2" text-anchor="{anchor}" fill="#333">{t}</text>')
note(my - 1.5, "r", "马达 LD0832AA（Ø8×3.2）", ["在背面：贴在后盖内壁的马达座里", "中心约 X12 / Y86，靠头部", "线从右侧绕到正面插 J4"], "#7c3aed")
note(BH - 50, "r", "J2 / J3 / J4 插口", ["正面一排，Y≈52–57", "J3、J4 是 SH1.0 两针插座", "J2 是 SH1.0 三针（电池）"], "#9a6b00")
note(py - 5.2, "l", "麦克风 U3（ICS-43434）", ["焊在正面，底部进声", "声孔穿过板子到背面 (4.7, 68.5)", "硅胶套把声音导到左侧 Ø0.8 孔"], "#c2272d")
note(BH - 30, "l", "电池 20×39×6（灰虚线）", ["在背面电池托里，Y 8–47", "线从左轨开口绕到正面插 J2", "电池参数没批准前不要接"], "#555")
note(BH - 7.5, "r", "喇叭 1510（8 Ω 1 W）", ["在正面，板上方约 6.6 mm", "Y 3.5–13.5，靠 USB 端", "从正面下部 55 个小孔出声", "线沿正面左侧走到 J3"], "#d9600f")
ly = BH + 4
o.append(f'<text x="0" y="{ly}" font-size="1.15" fill="#555">实色是板上焊盘（真实坐标），虚线是结构方案 MD-R1 的安装位置。MD-R1 只是 EVT 前的结构提案，</text>')
o.append(f'<text x="0" y="{ly+1.8}" font-size="1.15" fill="#555">用的是占位外形，FDM/PLA 试装，未做声学、装配实测。正式位置以后续 MD 为准。</text>')
o.append("</svg>")
out = HERE / "正面外设安装位置.svg"
out.write_text("".join(o), encoding="utf-8"); print(out)
