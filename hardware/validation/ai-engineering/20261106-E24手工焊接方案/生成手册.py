#!/usr/bin/env python3
"""生成 E24 手工焊接手册（单文件 HTML）。图示全部由 EDA 回读的真实焊盘坐标画出。
用法：生成手册.py <含 all.json / cpads.json / pads.json 的目录>
输入是 2026-11-06 从 PCB fee77b071a08564b 只读回读的 JSON。"""
import html
import json
import sys
from pathlib import Path

SRC = Path(sys.argv[1])
OUT = Path(__file__).resolve().parent / "E24手工焊接手册.html"
ALL = json.load(open(SRC / "all.json"))["result"]
CP = json.load(open(SRC / "cpads.json"))["result"]
PADS = json.load(open(SRC / "pads.json"))["result"]
MM = 0.0254
BW, BH = 24.0, 94.5
HOLE = (4.71, 68.50)

STAGES = {
    1: ("风枪·光板", "U5 U8 U4 U2"),
    2: ("供电链", "F1 U9 L1 C9 C10 C11 C14 C15 C17 C18 C19 C20 R9 J1 D1 R7 R8 C4 C6"),
    3: ("主控", "U1 C3 C21 C5 C7 C8 C16 R1 R2 R4 R6 R10 R11 R12 R13 R14 R15 R16 U10 R17 R18 R19 C22 SW6 SW7 J5 J6 J7 J8"),
    4: ("外设", "U6 C12 C13 R3 R5 R20 J3 J4 C1 C2 SW5"),
    5: ("麦克风", "U3"),
}
ST = {d: k for k, v in STAGES.items() for d in v[1].split()}
assert len(ST) == 64   # BOM 60 个位号 + J5–J8 四组临时按键


def esc(s):
    return html.escape(str(s), quote=True)


def bbox(d):
    p = ALL[d]["p"]
    xs = [q[0] * MM for q in p]
    ys = [q[1] * MM for q in p]
    return min(xs), min(ys), max(xs), max(ys)


def board_fig(stage=None, title=""):
    """两面板图。stage=None 时按阶段着色全部器件；否则高亮本阶段。"""
    gap, top = 5.0, 5.0
    W, H = BW * 2 + gap, BH + top + 1
    o = [f'<svg viewBox="-0.5 0 {W + 1} {H}" class="board" role="img" aria-label="{esc(title)}">']
    for side, ox, name in ((1, 0, "顶面"), (2, BW + gap, "底面（左右翻面看）")):
        o.append(f'<text x="{ox}" y="3.2" class="bt">{name}</text>')
        o.append(f'<rect x="{ox}" y="{top}" width="{BW}" height="{BH}" rx="0.6" class="bd"/>')

        def P(x, y):
            return (ox + (BW - x if side == 2 else x), top + BH - y)
        labels = []
        for d, v in ALL.items():
            if v["l"] != side or d not in ST:
                continue
            x0, y0, x1, y1 = bbox(d)
            ax, ay = P(x0 - .35, y1 + .35)
            bx, by = P(x1 + .35, y0 - .35)
            l, r = sorted((ax, bx))
            s = ST[d]
            if stage is None:
                cls = f"s{s}"
            elif s == stage:
                cls = f"s{s}"
            elif s < stage:
                cls = "done"
            else:
                cls = "todo"
            o.append(f'<rect x="{l:.2f}" y="{ay:.2f}" width="{r - l:.2f}" height="{by - ay:.2f}" class="{cls}"/>')
            if stage is None or s == stage:
                labels.append((d, (l + r) / 2, (ay + by) / 2, d == "U1"))
        hx, hy = P(*HOLE)
        o.append(f'<circle cx="{hx}" cy="{hy}" r="0.75" class="hole"/><path d="M{hx - 1.3} {hy}h2.6M{hx} {hy - 1.3}v2.6" class="holex"/>')
        for d, x, y, big in labels:
            o.append(f'<text x="{x:.2f}" y="{y + .5:.2f}" class="{"lbl big" if big else "lbl"}">{d}</text>')
    o.append("</svg>")
    return "".join(o)


def poly_d(arr):
    pts = [a for a in arr if a != "L"]
    xy = [(pts[i] * MM, pts[i + 1] * MM) for i in range(0, len(pts) - 1, 2)]
    return xy


def find_pad(x_mil, y_mil):
    best = None
    for p in PADS:
        d = abs(p["x"] - x_mil) + abs(p["y"] - y_mil)
        if best is None or d < best[0]:
            best = (d, p)
    return best[1]


def closeup(des, win, mirror=False, labels=None, extra="", cls="", notes=None, rot_side=False, fs=None):
    """真实焊盘放大图。win=(x0,y0,x1,y1) mm；mirror=底面看。labels: {pin: 文本}。"""
    x0, y0, x1, y1 = win
    w, h = x1 - x0, y1 - y0
    fs = fs or w / 24

    def P(x, y):
        return ((x1 - x) if mirror else (x - x0), y1 - y)
    o = [f'<svg viewBox="0 0 {w:.3f} {h:.3f}" class="cu {cls}" role="img" aria-label="{des} 焊盘放大图" style="--fs:{fs:.3f}">']
    o.append(f'<rect width="{w:.3f}" height="{h:.3f}" class="cubg"/>')
    cx = sum(p["x"] for p in CP[des]) / len(CP[des]) * MM
    cy = sum(p["y"] for p in CP[des]) / len(CP[des]) * MM
    for p in CP[des]:
        x, y = p["x"] * MM, p["y"] * MM
        shape = json.loads(p["pad"]) if p["pad"].endswith("]") else None
        c = "pad"
        if labels and p["num"] in labels and labels[p["num"]].startswith("!"):
            c = "pad hot"
        if shape is None:
            q = find_pad(p["x"], p["y"])
            xy = poly_d(q["pad"][1])
            pts = " ".join(f"{P(a, b)[0]:.3f},{P(a, b)[1]:.3f}" for a, b in xy)
            o.append(f'<polygon points="{pts}" class="{c}"/>')
        elif shape[0] == "ELLIPSE":
            X, Y = P(x, y)
            o.append(f'<circle cx="{X:.3f}" cy="{Y:.3f}" r="{shape[1] * MM / 2:.3f}" class="{c}"/>')
        else:
            pw, ph = shape[1] * MM, shape[2] * MM
            if rot_side and rot_side(p, cx, cy):
                pw, ph = ph, pw
            X, Y = P(x, y)
            o.append(f'<rect x="{X - pw / 2:.3f}" y="{Y - ph / 2:.3f}" width="{pw:.3f}" height="{ph:.3f}" class="{c}"/>')
    o.append(extra.replace("{P}", ""))
    if labels:
        for p in CP[des]:
            t = labels.get(p["num"])
            if not t:
                continue
            X, Y = P(p["x"] * MM, p["y"] * MM)
            o.append(f'<text x="{X:.3f}" y="{Y + fs * .36:.3f}" class="pl">{esc(t.lstrip("!"))}</text>')
    if notes:
        for (x, y, t, anchor) in notes:
            X, Y = P(x, y)
            o.append(f'<text x="{X:.3f}" y="{Y:.3f}" class="pn" text-anchor="{anchor}">{esc(t)}</text>')
    o.append("</svg>")
    return "".join(o)


def mark(x, y, win, mirror=False, r=.09):
    x0, y0, x1, y1 = win
    X = (x1 - x) if mirror else (x - x0)
    return f'<circle cx="{X:.3f}" cy="{y1 - y:.3f}" r="{r}" class="dot1"/>'


# ---- 各放大图
w5 = (4.9, 60.75, 7.1, 62.25)
FIG_U5 = closeup("U5", w5, labels={k: k for k in "A1 A2 B1 B2 C1 C2 D1 D2".split()}, fs=.105,
                 extra=mark(5.14, 61.04, w5, r=.06),
                 notes=[(5.14, 60.87, "A1 角", "middle"), (6.0, 62.1, "球距 0.4 mm · 焊盘 Ø0.23", "middle")])

w8 = (12.4, 61.9, 17.6, 66.1)
FIG_U8 = closeup("U8", w8, labels={"1": "1", "5": "5", "6": "6", "10": "10", "11": "PGND"}, fs=.24,
                 extra=mark(17.0, 62.45, w8, r=.13),
                 notes=[(15, 66.0 - .25, "TPS63001 · 脚距 0.5 mm", "middle")])

w4 = (6.2, 39.9, 10.8, 44.1)
side4 = lambda p, cx, cy: abs(p["x"] * MM - cx) > abs(p["y"] * MM - cy) and p["num"] != "17"
FIG_U4 = closeup("U4", w4, labels={"1": "1", "5": "5", "9": "9", "13": "13", "17": "散热"}, rot_side=side4, fs=.21,
                 extra=mark(9.7, 43.9, w4, r=.11))

w2 = (17.0, 39.8, 21.0, 43.2)
FIG_U2 = closeup("U2", w2, mirror=True, labels={"1": "1", "4": "4", "8": "8", "11": "11"}, fs=.17,
                 extra=mark(20.62, 42.72, w2, mirror=True, r=.1),
                 notes=[(19, 43.0, "底面看 · BMI270", "middle")])

w3 = (1.9, 66.7, 6.0, 70.3)
ex = f'<circle cx="{HOLE[0] - w3[0]:.3f}" cy="{w3[3] - HOLE[1]:.3f}" r="0.25" class="sh"/>'
FIG_U3 = closeup("U3", w3, labels=None, extra=ex + mark(2.25, 67.15, w3, r=.09), fs=.16,
                 notes=[(4.71, 68.47, "声孔", "middle"), (2.64, 67.14, "1", "middle"), (3.46, 67.14, "2", "middle"),
                        (3.46, 69.86, "4", "middle"), (2.64, 69.86, "5", "middle"), (2.13, 68.46, "6", "middle")])

w1 = (1.6, 74.6, 22.4, 95.0)
side1 = lambda p, cx, cy: p["y"] * MM < 76.5
FIG_U1 = closeup("U1", w1, rot_side=side1, fs=.85,
                 labels={"1": "!1", "26": "!26", "40": "40", "15": "15", "14": "14", "27": "27", "41": ""},
                 notes=[(10.5, 90.3, "EPAD 9 块：不焊", "middle"), (12, 94.0, "这一端朝板边，是天线端", "middle"),
                        (3.25, 95.0 - 1.9 - 0.0, "", "start")])

wj = (7.9, 6.7, 16.1, 8.95)
FIG_J1 = closeup("J1", wj, mirror=True, fs=.2,
                 labels={"B1-A12": "G", "B4-A9": "V", "A1-B12": "G", "A4-B9": "V", "B5": "C2", "A8": "", "B6": "D+", "A7": "D−",
                         "A6": "D+", "B7": "D−", "A5": "C1", "B8": ""},
                 notes=[(12, 8.5, "底面看 · G=地 V=VBUS C=CC", "middle")])

# 测点图
tp_win = (1.8, 58.0, 22.0, 69.5)
tp = [f'<svg viewBox="0 0 {tp_win[2] - tp_win[0]} {tp_win[3] - tp_win[1]}" class="cu" role="img" aria-label="供电测点" style="--fs:.72">',
      f'<rect width="{tp_win[2] - tp_win[0]}" height="{tp_win[3] - tp_win[1]}" class="cubg"/>']
for d in ("C9", "C10", "C11", "C17", "C18", "C19"):
    for p in CP.get(d, []) or []:
        pass
TP_NET = {}
for d in ("C9", "C10", "C11", "C18"):
    for q in ALL[d]["p"]:
        pp = find_pad(q[0], q[1])
        X, Y = q[0] * MM - tp_win[0], tp_win[3] - q[1] * MM
        c = "tpg" if pp["n"] == "GND" else "tps"
        tp.append(f'<rect x="{X - .45:.2f}" y="{Y - .45:.2f}" width=".9" height=".9" class="{c}"/>')
        TP_NET.setdefault(d, {})[pp["n"]] = (round(q[0] * MM, 2), round(q[1] * MM, 2))
for d, t in (("C9", "C9 ≈ 5 V"), ("C10", "C10 VSYS"), ("C18", "C18 3.3 V"), ("C11", "C11 VBAT")):
    x0, y0, x1, y1 = bbox(d)
    tp.append(f'<text x="{(x0 + x1) / 2 - tp_win[0]:.2f}" y="{tp_win[3] - y1 - 1.0:.2f}" class="pn" text-anchor="middle">{t}</text>')
tp.append("</svg>")
FIG_TP = "".join(tp)
print(TP_NET)

jw = (1.8, 58.6, 9.4, 66.0)
def _p(x, y):
    return x - jw[0], jw[3] - y
_a, _b = _p(3.4, 61.8), _p(6.0, 64.2)
_g1, _g2 = _p(3.4, 59.8), _p(4.6, 64.2)
FIG_JUMP = (f'<svg viewBox="0 0 {jw[2] - jw[0]:.2f} {jw[3] - jw[1]:.2f}" class="cu" role="img" aria-label="跳过 U5 的临时飞线" style="--fs:.42">'
            f'<rect width="{jw[2] - jw[0]:.2f}" height="{jw[3] - jw[1]:.2f}" class="cubg"/>'
            + "".join(f'<rect x="{x - .4:.2f}" y="{y - .4:.2f}" width=".8" height=".8" class="tpg"/>' for x, y in (_g1, _g2))
            + "".join(f'<rect x="{x - .4:.2f}" y="{y - .4:.2f}" width=".8" height=".8" class="tps"/>' for x, y in (_a, _b))
            + f'<path d="M{_a[0]:.2f} {_a[1]:.2f}C{_a[0] + 1.2:.2f} {_a[1] + .9:.2f} {_b[0] - .2:.2f} {_b[1] + 2.2:.2f} {_b[0]:.2f} {_b[1]:.2f}" class="wire"/>'
            + "".join(f'<rect x="{x - .55:.2f}" y="{y - .55:.2f}" width="1.1" height="1.1" class="u5o"/>' for x, y in (_p(6.0, 61.5),))
            + f'<text x="{_p(6.0, 60.5)[0]:.2f}" y="{_p(6.0, 60.5)[1]:.2f}" class="pn" text-anchor="middle">U5 空着</text>'
            + f'<text x="{_a[0] - .55:.2f}" y="{_a[1] - .75:.2f}" class="pn">C9 VBUS_FUSED 端</text>'
            + f'<text x="{_b[0] + .6:.2f}" y="{_b[1] + .15:.2f}" class="pn">C10 VSYS 端</text></svg>')

# ---- 示意图（不按比例）
SK_SECTION = '''<svg viewBox="0 0 320 170" class="sk" role="img" aria-label="麦克风剖面示意">
<path d="M70 30v22M110 30v22M150 30v22" class="air"/><path d="M64 46l6 8 6-8M104 46l6 8 6-8M144 46l6 8 6-8" class="airh"/>
<text x="178" y="42" class="st">小风量，只吹金属盖</text>
<rect x="56" y="62" width="108" height="30" rx="2" class="lid"/><text x="110" y="82" class="stc">金属盖（无开孔）</text>
<rect x="56" y="92" width="108" height="8" class="sub"/>
<rect x="66" y="100" width="22" height="6" class="sold"/><rect x="118" y="100" width="12" height="6" class="sold"/><rect x="146" y="100" width="12" height="6" class="sold"/>
<rect x="20" y="106" width="115" height="24" class="pcb"/><rect x="141" y="106" width="159" height="24" class="pcb"/>
<text x="220" y="123" class="stc inv">PCB</text>
<rect x="110" y="130" width="62" height="6" class="tape"/>
<text x="178" y="146" class="st">底面胶带：焊完才撕</text>
<path d="M138 168v-24" class="airbad"/><path d="M131 152l7-8 7 8" class="airbadh"/><path d="M126 150l24 16M150 150l-24 16" class="airbad"/>
<text x="20" y="150" class="st bad">绝不从底面吹</text>
<text x="176" y="102" class="st">环形焊锡封住声腔</text>
</svg>'''

SK_EP = '''<svg viewBox="0 0 320 112" class="sk" role="img" aria-label="中间焊盘锡量对比">
<text x="80" y="14" class="stc">对：薄薄一层</text><text x="240" y="14" class="stc bad">错：锡太多</text>
<rect x="44" y="30" width="72" height="16" rx="1" class="chip"/><rect x="62" y="46" width="36" height="5" class="sold"/>
<rect x="34" y="46" width="14" height="5" class="sold"/><rect x="112" y="46" width="14" height="5" class="sold"/>
<rect x="10" y="51" width="140" height="16" class="pcb"/>
<g transform="rotate(0)"><rect x="204" y="20" width="72" height="16" rx="1" class="chip"/><path d="M222 36h36l5 15h-46z" class="sold"/>
<rect x="194" y="46" width="14" height="5" class="sold"/><rect x="272" y="46" width="14" height="5" class="sold"/></g>
<rect x="170" y="51" width="140" height="16" class="pcb"/>
<text x="80" y="88" class="stc">四周引脚都贴住焊盘</text><text x="240" y="88" class="stc bad">芯片被顶起，四周虚焊</text>
</svg>'''

SK_BALL = '''<svg viewBox="0 0 320 104" class="sk" role="img" aria-label="U5 球栅自归位">
<rect x="20" y="26" width="84" height="12" rx="1" class="chip"/>
<circle cx="40" cy="44" r="6" class="sold"/><circle cx="62" cy="44" r="6" class="sold"/><circle cx="84" cy="44" r="6" class="sold"/>
<rect x="16" y="53" width="14" height="3" class="padf"/><rect x="38" y="53" width="14" height="3" class="padf"/><rect x="60" y="53" width="14" height="3" class="padf"/>
<rect x="6" y="56" width="120" height="14" class="pcb"/><text x="66" y="90" class="stc">放下时偏一点没关系</text>
<path d="M136 46h36" class="air"/><path d="M166 40l8 6-8 6" class="airh"/><text x="154" y="32" class="stc">加热</text>
<rect x="198" y="26" width="84" height="12" rx="1" class="chip"/>
<circle cx="218" cy="44" r="6" class="sold"/><circle cx="240" cy="44" r="6" class="sold"/><circle cx="262" cy="44" r="6" class="sold"/>
<rect x="211" y="53" width="14" height="3" class="padf"/><rect x="233" y="53" width="14" height="3" class="padf"/><rect x="255" y="53" width="14" height="3" class="padf"/>
<rect x="184" y="56" width="120" height="14" class="pcb"/><text x="244" y="90" class="stc">熔化后自己对正、下沉</text>
</svg>'''

SK_FLIP = '''<svg viewBox="0 0 320 84" class="sk" role="img" aria-label="翻面架空">
<rect x="36" y="30" width="248" height="10" class="pcb"/>
<rect x="36" y="40" width="16" height="26" class="stand"/><rect x="268" y="40" width="16" height="26" class="stand"/>
<rect x="90" y="40" width="20" height="7" class="chip"/><rect x="150" y="40" width="28" height="7" class="chip"/><rect x="210" y="40" width="14" height="7" class="chip"/>
<rect x="10" y="66" width="300" height="4" class="padf"/>
<text x="160" y="20" class="stc">垫板边，下面的元件悬空</text>
</svg>'''


def stage_section(n, intro, parts_top, parts_bot, steps, figs, check):
    chk = "".join(
        f'<li><label><input type="checkbox" id="s{n}-{i}" data-s="{n}"><span>{c}</span></label></li>'
        for i, c in enumerate(check))
    st = "".join(f"<li>{s}</li>" for s in steps)
    return f'''<section class="stage st{n}" id="stage-{n}">
<header class="sh2"><span class="num">{"①②③④⑤"[n - 1]}</span><div><h2>{STAGES[n][0]}</h2><p>{intro}</p></div></header>
<div class="cols"><figure class="bf">{board_fig(n, STAGES[n][0])}<figcaption>彩色是本阶段，实心灰是已焊，空心是待焊。圆圈是声孔。</figcaption></figure>
<div class="txt"><dl class="parts"><dt>顶面</dt><dd>{parts_top}</dd><dt>底面</dt><dd>{parts_bot}</dd></dl>
<ol class="steps">{st}</ol>
{figs}
<h3>完成确认 <span class="cnt" data-c="{n}"></span></h3><ul class="chk">{chk}</ul></div></div></section>'''


def F(svg, cap):
    return f'<figure class="fig">{svg}<figcaption>{cap}</figcaption></figure>'


S1 = stage_section(
    1, "这一阶段需要风枪和助焊膏。周围还没有元件时做，风枪角度自由。先焊最难的 U5，失败时损失最小。没有风枪就先看“只有烙铁时”。",
    "U5 → U8 → U4", "U2（顶面三颗焊完后翻面）",
    ["<b>U5</b>：焊盘涂一层薄助焊膏，<b>不用再上锡</b>，芯片自带锡球。对准 A1 角放下，风枪小风量加热，看到芯片下沉归位就停，不要按压。",
     "<b>U8</b>：用焊锡丝给四周和中间焊盘上一层薄锡，用吸锡线拉平，涂助焊膏后放好，风枪加热。中间焊盘接 PGND，要焊上。",
     "<b>U4</b>：方法同 U8。中间焊盘内部不连接，只用于散热，锡更少也没关系。",
     "翻面架空，<b>U2</b>：用焊锡丝上薄锡并拉平，涂助焊膏，对准第 1 脚角，风枪加热。背面 4 mm 内没有元件。",
     "每焊完一颗就放大检查，再量相邻脚是否短路。这一步修起来最便宜。"],
    F(SK_BALL, "U5 靠锡球表面张力自己对正，所以不要按压。")
    + F(FIG_U5, "U5 BQ25180，真实焊盘。圆点是芯片 A1 标记应在的位置。")
    + '<div class="g2">' + F(FIG_U8, "U8：圆点标第 1 脚。") + F(FIG_U4, "U4：圆点标第 1 脚。") + "</div>"
    + F(SK_EP, "U8、U4 的中间焊盘，锡多比锡少更糟。")
    + F(FIG_U2, "U2 BMI270，从底面看。圆点标第 1 脚。")
    + F(SK_FLIP, "翻面时不要压在已焊的元件上。"),
    ["U5 四边缝隙均匀，A1 方向正确", "U5 相邻焊盘无短路（A2 与 B2、C1 与 D1 等）", "U8、U4 四周无连锡，芯片没有被顶起", "U2 第 1 脚方向正确，四周无连锡"])

S2 = stage_section(
    2, "沿电流方向往后焊，焊完先确认 3.3 V，再放模组。",
    "F1、U9、L1、C9、C10、C11、C14、C15、C17、C18、C19、C20、R9", "J1、D1、R7、R8、C4、C6",
    ["先焊 <b>J1</b>。只用烙铁，塑胶件不要用风枪。用大刀头从顶面焊 4 个固定脚，它们接大片地。",
     "再用助焊膏拖焊 12 个信号脚，<b>重点查 D+/D− 和 CC 是否连锡</b>。A8、B8 空脚不接网络。",
     "焊 D1、F1、U9、R7、R8。D1 有极性，按丝印方向。",
     "焊 C9、C11、R9、C20 和全部 VSYS、3V3 电容。C17、C18、C19 接大铜皮，要换大烙铁头。",
     "L1 底部焊盘不好上烙铁时，改用风枪局部加热。",
     "通电前先量 C9、C10、C11、C18 对地无短路。接 USB，最好经过限流电源或 USB 电流表。"],
    F(FIG_J1, "J1 信号脚，从底面看，脚距 0.5 mm。相邻的 D+、D− 最容易连锡。")
    + F(FIG_TP, "测点。蓝色方块是测量端，灰色方块是地。")
    + '<table class="t"><tr><th>测点</th><th>期望</th></tr><tr><td>C9（VBUS_FUSED）</td><td>约 5 V</td></tr><tr><td>C10（VSYS）</td><td>有稳定输出。手册写无电池时最低约 3.8 V，默认模式未核</td></tr><tr><td>C18（3V3）</td><td>3.3 V</td></tr></table>'
    + '<p class="stop">3V3 不对，不要往下焊。电流异常立刻断电。</p>',
    ["J1 信号脚无连锡，固定脚焊透", "通电前四处测点对地无短路", "C9 约 5 V", "C10 有稳定输出", "C18 为 3.3 V"])

S3 = stage_section(
    3, "模组放在 3V3 验证之后，电源出问题也不会烧掉它。",
    "U1、U10、C3、C21", "C5、C7、C8、C16、C22、R1、R2、R4、R6、R10–R19、SW6、SW7、J5–J8 临时按键",
    ["U1 全程只用烙铁，不用风枪。先确认拆袋没超过 168 小时，超过要烘烤。",
     "天线端朝板边放好，四周焊盘都对齐。先焊第 1 脚，再查对齐，然后焊对角的第 26 脚。",
     "逐边焊完。手册写明中间 EPAD 不是必须焊接，这里<b>不焊</b>，也不要往中间加锡。",
     "焊底面阻容和 U10。R15、R16 是 USB 串联电阻，漏焊时 USB 不通。",
     "焊 SW6、SW7：<b>≤350 °C、≤3 秒</b>（ALPS 手册值）。",
     "接四个临时按键：R7 板上没有 L、R、V、S 键，下一步烧录要用。每键两根线，分别焊到下表的信号焊盘和 GND 焊盘，另一头接常开轻触开关。开关先用万用表通断档找出真正按下才导通的两脚。没有开关时，可以用镊子短接同一组的两个焊盘代替一次按下。",
     "烧点亮档，按 <code>engineering/e24/README.md</code> 的 M1 清单核对。"],
    F(FIG_U1, "U1 真实焊盘。红色是先焊的定位脚：第 1 脚和对角的第 26 脚。")
    + '<table class="t"><tr><th>按键</th><th>位号</th><th>信号（第 1 脚）</th><th>GND（第 2 脚）</th></tr><tr><td>L 左键</td><td>J5</td><td>X 18.0 / Y 75.3</td><td>X 21.0 / Y 75.3</td></tr><tr><td>R 右键</td><td>J6</td><td>X 21.1 / Y 66.6</td><td>X 21.1 / Y 69.6</td></tr><tr><td>V 语音</td><td>J7</td><td>X 21.2 / Y 59.7</td><td>X 21.2 / Y 56.7</td></tr><tr><td>S 圈画</td><td>J8</td><td>X 4.5 / Y 41.0</td><td>X 4.5 / Y 38.0</td></tr></table>'
    + '<p>都在底面，焊盘约 1.5 × 2.0 mm，坐标单位 mm。线要固定住，别让焊盘受力。</p>'
    + '<pre class="cmd">E24_PROFILE=bringup tools/idf.sh -p /dev/cu.usbmodemXXXX flash monitor</pre>',
    ["U1 四周焊点完整，无连锡", "3V3 仍为 3.3 V", "烧录成功", "日志显示 Flash 8192 KB、PSRAM 8192 KB", "SW6、SW7 按键有响应", "日志显示 VBUS 存在（不通过不要烧联调档，USB 不会枚举）", "L、R、V、S 按下和松开各出现一条 EDGE"])

S4 = stage_section(
    4, "都是有引脚的器件和阻容，用烙铁就够。接插件怕热，放到这里。",
    "U6、C12、C13、R3、R5、R20、J3、J4", "C1、C2、SW5",
    ["U6：先焊对角两脚定位，再用助焊膏拖焊，吸锡线清掉多余的锡。",
     "焊 C12、C13、R3、R5、R20，翻面焊 C1、C2。",
     "J3、J4 用烙铁，焊固定脚再焊信号脚，时间要短。SW5 同样 ≤350 °C、≤3 秒。",
     "烧联调档，看日志。"],
    '<pre class="cmd">tools/idf.sh -p /dev/cu.usbmodemXXXX flash</pre>',
    ["U6 无连锡", "日志里 I²C 三个地址都 ACK", "日志出现 BMI270 就绪", "转动手柄光标能动", "按 L、R 能左右键点击"])

S5 = stage_section(
    5, "需要风枪。麦克风耐得住回流焊，怕的是气流和异物进声孔。它的焊盘在器件下方，烙铁够不到，所以用风枪，但只吹顶部金属盖。",
    "U3", "无（保留声孔胶带）",
    ["其他工序全部完成，周围擦干净。",
     "撕掉顶面胶带，透光确认声孔通畅。<b>底面胶带保留</b>。",
     "用细尖烙铁和焊锡丝，给 5 个信号焊盘和 4 段环形焊盘各上一层薄锡，高度尽量一致，否则器件会歪。环上可以略多一点，但<b>不要碰到环的内缘</b>。",
     "再透光看一次声孔。如果堵了，用吸锡线清掉。",
     "用针尖点一点助焊膏，只点在信号焊盘和环的外侧，不要靠近声孔。",
     "用镊子夹器件侧面放下，不要用力按，不要用吸笔碰底面。对准第 1 脚和声孔。",
     "风枪小风量，从金属盖上方画圈加热。看到器件轻微下沉归位就停。",
     "自然冷却。不用液体冲洗周围，慢慢撕掉底面胶带。"],
    F(SK_SECTION, "剖面示意，不按比例。")
    + F(FIG_U3, "U3 真实焊盘，圆点标第 1 脚。环形焊盘分 4 段，见下方提醒。")
    + '<table class="t"><tr><th>手册限制</th><th>有铅</th><th>无铅</th></tr><tr><td>峰值</td><td>215 °C</td><td>260 °C</td></tr><tr><td>熔点以上</td><td>45–75 秒</td><td>约 50 秒</td></tr><tr><td>室温到峰值</td><td colspan="2">不超过 5 分钟</td></tr></table>'
    + '<p class="warn"><b>焊盘与手册不一致。</b>手册的铜皮是完整圆环，只有钢网才分 4 段。R7 的铜皮和阻焊也分了 4 段，缝宽约 0.2 mm，可能漏气。环上的锡略多一点，音频固件做好后实测，灵敏度或低频明显偏低时再沿器件外缘补胶。</p>',
    ["第 1 脚方向正确", "器件平贴，没有歪斜", "VDD 与 GND 无短路", "3V3 仍为 3.3 V", "底面胶带已慢慢撕掉"])

CSS = '''
:root{--bg:#f2f4f0;--fg:#17211c;--mut:#5b6861;--line:#cdd5ce;--panel:#fff;--band:#0f4c3a;--bandfg:#eef6f1;--gold:#a97e12;
--s1:#c8372f;--s2:#c9730f;--s3:#2565b8;--s4:#1f8a5b;--s5:#7c3fb0;--board:#e3e9e2;--edge:#6e7c74;--done:#a4b0a8;--cu:#c98a2b;--cubg:#10392c;--cufg:#f1f7f3;
--sk-pcb:#1c6a50;--sk-chip:#39423e;--sk-sold:#a9b4b8;--tape:#d7a11c;--bad:#c8372f;--ok:#1f8a5b;
--sans:"Noto Sans SC","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;--mono:"JetBrains Mono",ui-monospace,Menlo,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#101613;--fg:#e4ebe6;--mut:#9aa8a0;--line:#2f3b35;--panel:#18211c;--band:#0c3a2d;--bandfg:#e4f1ea;--gold:#d9ae3f;
--s1:#ef6b62;--s2:#eb9a3b;--s3:#6aa5ee;--s4:#4cc08c;--s5:#b784e4;--board:#232d28;--edge:#7f8f86;--done:#55635b;--sk-pcb:#2a7f62;--sk-chip:#7c8782;--sk-sold:#c4ccd0;--bad:#ef6b62;--ok:#4cc08c;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#101613;--fg:#e4ebe6;--mut:#9aa8a0;--line:#2f3b35;--panel:#18211c;--band:#0c3a2d;--bandfg:#e4f1ea;--gold:#d9ae3f;
--s1:#ef6b62;--s2:#eb9a3b;--s3:#6aa5ee;--s4:#4cc08c;--s5:#b784e4;--board:#232d28;--edge:#7f8f86;--done:#55635b;--sk-pcb:#2a7f62;--sk-chip:#7c8782;--sk-sold:#c4ccd0;--bad:#ef6b62;--ok:#4cc08c;color-scheme:dark}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--fg);font:15px/1.7 var(--sans);padding-block:0 48px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
.wrap{max-width:1040px;margin:0 auto;display:grid;gap:40px}
.top{background:var(--band);color:var(--bandfg);margin-left:calc(-1*max(16px,env(safe-area-inset-left,0px)));margin-right:calc(-1*max(16px,env(safe-area-inset-right,0px)));padding:32px max(16px,env(safe-area-inset-right,0px)) 28px max(16px,env(safe-area-inset-left,0px))}
.top>div{max-width:1040px;margin:0 auto}
.top h1{font-size:30px;line-height:1.25;margin:0 0 8px;text-wrap:balance}
.top p{margin:0;max-width:60ch;opacity:.92}
.id{font:12px/1.4 var(--mono);letter-spacing:.06em;opacity:.8;margin-bottom:10px}
nav{position:sticky;top:env(safe-area-inset-top,0px);z-index:5;background:var(--bg);border-bottom:1px solid var(--line);display:flex;gap:6px;overflow-x:auto;padding:8px 0;margin-bottom:-16px}
nav a{flex:none;color:var(--fg);text-decoration:none;font-size:13px;padding:3px 10px;border:1px solid var(--line);border-radius:3px;background:var(--panel)}
nav a:focus-visible,input:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
h2{font-size:22px;line-height:1.3;margin:0}
h3{font-size:15px;margin:20px 0 6px}
section>h2{margin-bottom:12px}
.lead{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px;align-items:start}
.rules{margin:0;padding:0;list-style:none;display:grid;gap:8px}
.rules li{border-left:3px solid var(--gold);padding-left:10px}
.t{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0;font-variant-numeric:tabular-nums}
.t th,.t td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
.t th{color:var(--mut);font-weight:500}
.tw{overflow-x:auto}
.stage{--c:var(--s1);border-top:3px solid var(--c);padding-top:14px}
.st2{--c:var(--s2)}.st3{--c:var(--s3)}.st4{--c:var(--s4)}.st5{--c:var(--s5)}
.sh2{display:flex;gap:12px;align-items:flex-start;margin-bottom:16px}
.sh2 p{margin:2px 0 0;color:var(--mut);max-width:62ch}
.num{font-size:30px;line-height:1;color:var(--c)}
.cols{display:grid;grid-template-columns:minmax(0,340px) minmax(0,1fr);gap:28px;align-items:start}
.bf{margin:0;position:sticky;top:52px}
.txt{min-width:0}
.parts{display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 10px;margin:0 0 10px;font-size:14px}
.parts dt{color:var(--mut)}.parts dd{margin:0;font-family:var(--mono);font-size:13px}
.steps{margin:0;padding-left:22px;display:grid;gap:7px}
.fig{margin:14px 0 0;min-width:0}
figcaption{font-size:13px;color:var(--mut);margin-top:4px}
.g2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}
svg{display:block;width:100%;height:auto;max-width:100%}
.board{max-height:640px}
.cu{border-radius:3px}
.chk{list-style:none;margin:0;padding:0;display:grid;gap:3px}
.chk label{display:flex;gap:8px;align-items:flex-start;cursor:pointer}
.chk input{margin-top:6px;accent-color:var(--c);flex:none}
.cnt{color:var(--mut);font-weight:400;font-size:13px}
.stop,.warn{margin:12px 0 0;padding:8px 12px;border-left:4px solid var(--bad);background:var(--panel)}
.stop{font-weight:600}.warn{border-left-color:var(--gold)}
pre.cmd{font:12.5px/1.5 var(--mono);background:var(--panel);border:1px solid var(--line);padding:8px 10px;overflow-x:auto;margin:10px 0 0}
code{font:13px var(--mono)}
.bt{font-size:2.3px;fill:var(--fg);font-family:var(--sans)}
.bd{fill:var(--board);stroke:var(--edge);stroke-width:.2}
.s1{fill:var(--s1)}.s2{fill:var(--s2)}.s3{fill:var(--s3)}.s4{fill:var(--s4)}.s5{fill:var(--s5)}
.done{fill:var(--done)}.todo{fill:none;stroke:var(--done);stroke-width:.12}
.hole{fill:none;stroke:var(--fg);stroke-width:.28}.holex{stroke:var(--fg);stroke-width:.1;fill:none}
.lbl{font:600 1.45px var(--mono);text-anchor:middle;fill:var(--fg);stroke:var(--board);stroke-width:.42px;paint-order:stroke}
.lbl.big{font-size:2.6px}
.cubg{fill:var(--cubg)}.pad{fill:var(--cu)}.pad.hot{fill:#e0483e}
.pl{font:600 calc(var(--fs)*1px) var(--mono);text-anchor:middle;fill:#10231b}
.pn{font:500 calc(var(--fs)*1px) var(--sans);fill:var(--cufg)}
.dot1{fill:#fff}.sh{fill:var(--cubg);stroke:var(--cufg);stroke-width:.03}.paste{fill:#ffe27a;stroke:#10231b;stroke-width:.012}
.wire{fill:none;stroke:#ff5a4f;stroke-width:.14}.u5o{fill:none;stroke:var(--cufg);stroke-width:.05;stroke-dasharray:.14 .1}.t td.y{color:var(--ok)}.t td.m{color:var(--gold)}.t td.n{color:var(--bad)}
.tpg{fill:#aab5ae}.tps{fill:#62a8ff}
.sk{background:var(--panel);border:1px solid var(--line);border-radius:3px}
.sk .pcb{fill:var(--sk-pcb)}.sk .chip,.sk .lid{fill:var(--sk-chip)}.sk .sub{fill:var(--sk-chip);opacity:.7}.sk .sold{fill:var(--sk-sold)}.sk .padf{fill:var(--cu)}
.sk .stand{fill:var(--done)}.sk .tape{fill:var(--tape)}
.sk .air{stroke:var(--ok);stroke-width:2.4;fill:none}.sk .airh{stroke:var(--ok);stroke-width:2.4;fill:none}
.sk .airbad,.sk .airbadh{stroke:var(--bad);stroke-width:2.4;fill:none}
.sk text{font:12px var(--sans);fill:var(--fg)}.sk .stc{text-anchor:middle}.sk .bad{fill:var(--bad)}.sk .inv{fill:#fff}
.sk .lid~.stc{fill:#fff}
@media (max-width:760px){.cols,.lead{grid-template-columns:minmax(0,1fr)}.bf{position:static}.board{max-height:none}.top h1{font-size:25px}}
@media print{nav{display:none}.bf{position:static}.stage{break-before:page}.board{max-height:215mm}figure,table,.stop,.warn{break-inside:avoid}body{font-size:11.5pt}}
'''

JS = '''
(function(){var K='e24-solder-v1',st={};try{st=JSON.parse(localStorage.getItem(K)||'{}')}catch(e){}
var bs=[].slice.call(document.querySelectorAll('.chk input'));
function upd(){[1,2,3,4,5].forEach(function(n){var a=bs.filter(function(b){return b.dataset.s==n}),d=a.filter(function(b){return b.checked}).length,e=document.querySelector('.cnt[data-c="'+n+'"]');if(e)e.textContent=d+'/'+a.length})}
bs.forEach(function(b){b.checked=!!st[b.id];b.addEventListener('change',function(){st[b.id]=b.checked;try{localStorage.setItem(K,JSON.stringify(st))}catch(e){}upd()})});upd()})();
'''

PAGE = f'''<title>E24 手工焊接手册</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;600&family=Noto+Sans+SC:wght@400;500;700&display=swap">
<style>{CSS}</style>
<div class="top"><div><div class="id">E24 · R7 · 94.5 × 24 mm · 双面贴装 · 60 个位号</div>
<h1>E24 手工焊接手册</h1>
<p>全程用焊锡丝，不需要锡膏。先用风枪焊光板上的无引脚芯片，再用烙铁沿供电链往后焊，每段通电验证，麦克风放到最后。</p></div></div>
<div class="wrap">
<nav aria-label="章节"><a href="#prep">准备</a><a href="#iron">只有烙铁时</a><a href="#stage-1">① 风枪</a><a href="#stage-2">② 供电链</a><a href="#stage-3">③ 主控</a><a href="#stage-4">④ 外设</a><a href="#stage-5">⑤ 麦克风</a><a href="#fix">出问题时</a><a href="#limits">未验证</a></nav>
<section id="prep"><h2>开工前</h2>
<div class="lead"><div>
<h3>四条规则</h3><ul class="rules">
<li>全程局部加热。这是双面板，整板加热会影响另一面。</li>
<li>风枪不碰 J1、J3、J4、SW5–7、U1，也不从底面对着声孔吹。</li>
<li>U5、U2 必须在显微镜或 10 倍以上放大镜下做。</li>
<li>每段验证通过再往下走。</li></ul>
<h3>动手前</h3><ul class="chk">
<li><label><input type="checkbox" id="p-0" data-s="0"><span>核对实物和本手册一致（本手册未与订单文件比对）</span></label></li>
<li><label><input type="checkbox" id="p-1" data-s="0"><span>透光确认声孔通畅，声孔两面贴高温胶带</span></label></li>
<li><label><input type="checkbox" id="p-2" data-s="0"><span>光板量 C9、C10、C11、C18 焊盘对地无短路</span></label></li>
<li><label><input type="checkbox" id="p-3" data-s="0"><span>U1 拆袋未超过 168 小时</span></label></li>
<li><label><input type="checkbox" id="p-4" data-s="0"><span>在废板上试过风枪参数</span></label></li></ul>
<h3>参数起点</h3><p style="margin:0;color:var(--mut);font-size:13px">经验值，不是手册值。不同风枪差别很大，先在废板上试。</p>
<div class="tw"><table class="t"><tr><th>项目</th><th>起点</th></tr>
<tr><td>烙铁</td><td>有铅 320–340 °C；大铜皮 350–380 °C，换大头，时间要短</td></tr>
<tr><td>风枪，已上锡的芯片</td><td>300–330 °C，小风量，距板 15–25 mm，3–5 mm 风嘴</td></tr>
<tr><td>风枪，U5</td><td>340–360 °C，小风量（锡球约 217 °C 熔化）</td></tr>
<tr><td>预热台</td><td>120–150 °C，只在光板时直接用，底面有元件后要架空</td></tr>
<tr><td>焊料</td><td>全程用焊锡丝预上锡，不需要锡膏。有铅丝更好操作</td></tr></table></div>
<h3>工具</h3><p style="margin:0">放大设备、细尖和刀头烙铁头、风枪、尖头镊子、助焊膏、吸锡线、高温胶带、万用表、异丙醇，最好加限流电源或 USB 电流表。</p>
</div><figure class="bf" style="position:static;margin:0">{board_fig(None, "全部阶段总览")}<figcaption>全部 60 个位号和 J5–J8 临时按键按阶段着色：红 ① 、橙 ② 、蓝 ③ 、绿 ④ 、紫 ⑤。色块是焊盘范围，不是器件外形。</figcaption></figure></div></section>
<section id="iron"><h2>只有烙铁时</h2>
<p style="margin:0 0 8px;max-width:65ch">60 个位号里有 53 个只用烙铁和焊锡丝就能焊。U5、U2、U3 的焊盘全在器件下方，烙铁够不到。焊锡丝里的松香很快烧完，所以助焊膏和吸锡线要先买。</p>
<div class="tw"><table class="t"><tr><th>器件</th><th>烙铁 + 焊锡丝</th><th>再加助焊膏</th><th>再加风枪</th></tr>
<tr><td>阻容、U1、U9、U10、D1、F1、L1、J3、J4、按键（53 个）</td><td class="y">能焊</td><td class="y">能焊</td><td class="y">能焊</td></tr>
<tr><td>U6、J1（脚距 0.5 mm）</td><td class="m">容易连锡</td><td class="y">能焊</td><td class="y">能焊</td></tr>
<tr><td>U8、U4（QFN）</td><td class="n">不建议</td><td class="m">边缘补焊，中间焊盘焊不上</td><td class="y">能焊</td></tr>
<tr><td>U5、U2、U3（焊盘全在底下）</td><td class="n">焊不了</td><td class="n">焊不了</td><td class="y">能焊</td></tr></table></div>
<h3>少了它们会怎样</h3>
<div class="tw"><table class="t"><tr><th>器件</th><th>影响</th><th>临时办法</th></tr>
<tr><td>U5 充电管理</td><td>整板没电，USB 要经过它才到 VSYS</td><td>下面的飞线</td></tr>
<tr><td>U8 升降压</td><td>没有 3.3 V</td><td>边缘补焊；不行就从 C18 两端接外部 3.3 V</td></tr>
<tr><td>U2 陀螺仪</td><td>光标不能动，按键和点击还能用</td><td>没有，需要风枪</td></tr>
<tr><td>U3 麦克风</td><td>不能录音</td><td>先空着，音频固件还没做</td></tr>
<tr><td>U4 功放</td><td>没有声音</td><td>先空着，音频固件还没做</td></tr></table></div>
<h3>先让板子跑起来</h3>
<div class="lead"><div><ol class="steps">
<li>按 ② 焊供电链，U5 空着。</li>
<li>U8：用焊锡丝给四周焊盘上薄锡，涂助焊膏，对准第 1 脚，镊子压住。细尖烙铁逐脚点焊盘露出的外端，让锡流到芯片下面。焊盘只露出约 0.2 mm，要用放大镜。</li>
<li>飞线：C9 的 VBUS_FUSED 端接到 C10 的 VSYS 端，见右图。</li>
<li>通电量 C10 约 5 V，C18 为 3.3 V。通过后再按 ③ ④ 焊其余器件，U2、U3、U4 空着。</li>
<li>烧固件。I²C 里 BQ25180、BMI270 无应答，日志报 IMU 不可用，这时都是正常的。</li></ol>
<p class="stop">飞线期间不要接电池。补焊 U5 前先拆掉飞线。</p>
<p class="warn">U8 中间焊盘没焊时散热变差，手册要求焊接，这只能作轻载调试。有风枪后要重焊。</p></div>
{F(FIG_JUMP, "临时飞线绕过 U5。蓝色方块是飞线两端，灰色方块是地，不要接错。")}</div>
<h3>要补的工具</h3>
<ul class="rules"><li><b>助焊膏、吸锡线</b>：必须有，没有它们 0.5 mm 脚距很难不连锡。</li>
<li><b>放大镜或显微镜</b>：U8、U6、J1 都要用。</li>
<li><b>风枪</b>：要用陀螺仪、充电和麦克风就绕不开。也可以把 U5、U2、U3 交给有风枪的人焊，其余自己焊。</li></ul></section>
{S1}{S2}{S3}{S4}{S5}
<section id="fix"><h2>出问题时</h2><div class="tw"><table class="t"><tr><th>现象</th><th>先查</th><th>处理</th></tr>
<tr><td>相邻脚连锡</td><td>放大看，万用表量</td><td>加助焊膏，烙铁带走，或用吸锡线。不要在没有助焊剂时反复加热</td></tr>
<tr><td>QFN 芯片一侧翘起</td><td>中间焊盘锡太多</td><td>风枪取下，吸平中间焊盘，重焊</td></tr>
<tr><td>C9 没有 5 V</td><td>J1 VBUS 脚、F1、D1 方向</td><td>重焊 J1 的 VBUS 脚，确认 F1 导通</td></tr>
<tr><td>C9 有 5 V，C10 没有</td><td>U5 虚焊或短路</td><td>断电量 A2、B2 对地，补焊或换 U5</td></tr>
<tr><td>C10 有，C18 不是 3.3 V</td><td>U8 中间焊盘、L1、R9、C20</td><td>断电查短路，补焊 U8 四周，必要时重焊</td></tr>
<tr><td>电脑认不到 USB</td><td>D+/D− 连锡，R15、R16，R7、R8</td><td>量 J1 到 U1 第 13、14 脚的通断</td></tr>
<tr><td>I²C 某地址无应答</td><td>对应芯片的 SDA、SCL 和 R1、R2</td><td>BMI270 看 U2，BQ25180 看 U5，DRV2605L 看 U6</td></tr>
<tr><td>U8 边缘补焊后 3.3 V 不稳</td><td>某脚虚焊，中间焊盘没焊</td><td>断电补焊四周；有风枪后重焊</td></tr>
<tr><td>麦克风焊坏</td><td>不要反复返修</td><td>直接换新的。建议备 2 颗以上</td></tr></table></div></section>
<section id="limits"><h2>未验证</h2><ul style="margin:0;padding-left:20px;max-width:65ch">
<li>图示来自 EDA 回读和 R7 Gerber，未与板厂订单文件比对。</li>
<li>温度和风量未在这块板上实测，也没有实物试焊。</li>
<li>板面处理（沉金或喷锡）未确认，会影响上锡手感。</li>
<li>VSYS 无电池时的具体电压未核，表里只写手册最低值。</li>
<li>麦克风目前没有固件能验证，音频在 M3 才做，焊后只能查短路和供电。</li>
<li>J2 电池线等电池参数批准后再接。J5–J8 的临时按键在装壳试配时换成正式开关。</li></ul></section>
</div><script>{JS}</script>'''
OUT.write_text(PAGE)
print(OUT, len(PAGE))
