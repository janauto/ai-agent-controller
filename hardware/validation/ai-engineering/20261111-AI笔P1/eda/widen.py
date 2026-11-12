#!/usr/bin/env python3
"""电源线加宽：信号线统一 6 mil，电源网络在不碰任何间距的前提下逐段加宽（16 / 12 / 10 mil，能多宽就多宽）。
稳压芯片离主控有五十多毫米，3.3 V 只用 6 mil 的话这一路压降和纹波都偏大。
间距按真实几何算（线段到线段、过孔、焊盘、板边、孔的距离），不靠网格近似；最终仍以嘉立创 DRC 为准。

用法：widen.py <状态.json> <布线结果.json> <输出.json>
"""
import json, math, sys
import maze_router as M

POWER = ("3V3", "VBAT", "VSYS", "VBUS")
WIDTHS = (0.4064, 0.3048, 0.254)
C_TRK, C_PAD, C_EDGE, C_HOLE = 0.125, 0.17, 0.33, 0.33      # 规则是 0.102 / 0.152 / 0.30 / 0.30
state = json.load(open(sys.argv[1])); state = state.get("result", state)
res = json.load(open(sys.argv[2]))
bd = M.Board(M.base_state(state))


def seg_pt(l, px, py):
    dx, dy = l[2] - l[0], l[3] - l[1]; ll = dx * dx + dy * dy
    t = 0 if ll < 1e-12 else max(0, min(1, ((px - l[0]) * dx + (py - l[1]) * dy) / ll))
    return math.hypot(px - l[0] - t * dx, py - l[1] - t * dy)


def seg_seg(a, b):
    def ccw(p, q, r): return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])
    p1, p2, p3, p4 = (a[0], a[1]), (a[2], a[3]), (b[0], b[1]), (b[2], b[3])
    if ccw(p1, p2, p3) * ccw(p1, p2, p4) < 0 and ccw(p3, p4, p1) * ccw(p3, p4, p2) < 0:
        return 0.0
    return min(seg_pt(a, *p3), seg_pt(a, *p4), seg_pt(b, *p1), seg_pt(b, *p2))


def seg_rect(l, x0, x1, y0, y1):
    if x0 <= l[0] <= x1 and y0 <= l[1] <= y1:
        return 0.0
    return min(seg_seg(l, e) for e in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)))


# 障碍：别的网络的线（层、线段、线宽）、过孔、焊盘、孔
segs, vias, pads = [], [], []
for l in M.base_state(state)["lines"]:
    segs.append((l["net"], M.EDA_LAYER[l["layer"]], (l["x1"] * M.MIL, l["y1"] * M.MIL, l["x2"] * M.MIL, l["y2"] * M.MIL), l["w"] * M.MIL))
for v in M.base_state(state)["vias"]:
    vias.append((v["net"], v["x"] * M.MIL, v["y"] * M.MIL, v["dia"] * M.MIL / 2))
for r in res["results"]:
    for l in r["lines"]:
        segs.append([r["net"], l["layer"] - 1, (l["x1"], l["y1"], l["x2"], l["y2"]), l["w"], l])
    for v in r["vias"]:
        vias.append((r["net"], v["x"], v["y"], M.VIA_D / 2))
for net, ps in bd.pads.items():
    for (layers, x0, x1, y0, y1, cx, cy, name) in ps:
        pads.append((net, layers, x0, x1, y0, y1))
for p in state["pads"]:
    if not p["net"]:                                     # 没有网络的焊盘（空脚）不在 bd.pads 里
        s = p["pad"]; cx, cy = p["x"] * M.MIL, p["y"] * M.MIL
        if s[0] == "POLYGON":
            pts = [v for v in s[1] if isinstance(v, (int, float))]
            xs, ys = [v * M.MIL for v in pts[0::2]], [v * M.MIL for v in pts[1::2]]
            box = (min(xs), max(xs), min(ys), max(ys))
        else:
            w, h = s[1] * M.MIL, s[2] * M.MIL
            if s[0] == "OVAL" and s[1] < 5: w = s[1]
            if int(round(p["rot"] or 0)) % 180 == 90: w, h = h, w
            box = (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2)
        pads.append(("", tuple(range(M.NL)) if p["layer"] == 12 else (M.EDA_LAYER[p["layer"]],)) + box)


def fits(net, L, l, w):
    hw = w / 2
    bx0, bx1, by0, by1 = min(l[0], l[2]) - 1.2, max(l[0], l[2]) + 1.2, min(l[1], l[3]) - 1.2, max(l[1], l[3]) + 1.2
    for q in range(11):                                   # 板边、天线净空
        x, y = l[0] + (l[2] - l[0]) * q / 10, l[1] + (l[3] - l[1]) * q / 10
        if M.LAY.half_width(x) - abs(y) < hw + C_EDGE or x - hw < M.LAY.ANT_KEEPOUT_X or x + hw > M.LAY.X1 - C_EDGE:
            return False
    for s in segs:
        if s[0] == net or s[1] != L:
            continue
        o = s[2]
        if max(o[0], o[2]) < bx0 or min(o[0], o[2]) > bx1 or max(o[1], o[3]) < by0 or min(o[1], o[3]) > by1:
            continue
        if seg_seg(l, o) < hw + s[3] / 2 + C_TRK:
            return False
    for vn, vx, vy, vr in vias:
        if vn != net and bx0 < vx < bx1 and by0 < vy < by1 and seg_pt(l, vx, vy) < hw + vr + C_PAD:
            return False
    for pn, layers, x0, x1, y0, y1 in pads:
        if pn != net and L in layers and x1 > bx0 and x0 < bx1 and y1 > by0 and y0 < by1 and seg_rect(l, x0, x1, y0, y1) < hw + C_PAD:
            return False
    for hx, hy, hr in bd.holes:
        if seg_pt(l, hx, hy) < hw + hr + C_HOLE:
            return False
    return True


stat = {}
for s in segs:
    if len(s) < 5 or s[0] not in POWER:
        continue
    net, L, g, w0, ref = s
    for w in WIDTHS:
        if fits(net, L, g, w):
            ref["w"] = w; s[3] = w
            break
    k = (net, round(ref["w"] / 0.0254))
    stat[k] = stat.get(k, 0) + math.hypot(g[2] - g[0], g[3] - g[1])
json.dump(res, open(sys.argv[3], "w"), ensure_ascii=False)
for net in POWER:
    tot = sum(v for (n_, w), v in stat.items() if n_ == net)
    print(net, "总长 %.0f mm：" % tot, "，".join(f"{w} mil {v:.0f} mm" for (n_, w), v in sorted(stat.items(), key=lambda kv: -kv[0][1]) if n_ == net))
