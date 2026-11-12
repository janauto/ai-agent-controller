#!/usr/bin/env python3
"""把协商布线的结果画成图（顶层、底层各一幅），看冲突卡在哪。pf_view.py <状态.json> <结果.json> <x0> <x1> <输出.png> [每毫米像素]"""
import json, sys, colorsys
from PIL import Image, ImageDraw, ImageFont
import maze_router as M
state = json.load(open(sys.argv[1])); state = state.get("result", state)
res = json.load(open(sys.argv[2]))
x0, x1, out = float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
S = float(sys.argv[6]) if len(sys.argv) > 6 else 60
W, Hh = int((x1 - x0) * S), int(11.2 * S)
bad = set(res.get("conflicts", {}))
nets = sorted({r["net"] for r in res["results"]})
col = {n: tuple(int(v * 255) for v in colorsys.hsv_to_rgb(i / len(nets), 0.75, 1.0)) for i, n in enumerate(nets)}
try:
    font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 13)
except Exception:
    font = ImageFont.load_default()
LAYERS = list(M.ROUTABLE)
img = Image.new("RGB", (W, (Hh + 8) * len(LAYERS)), (16, 16, 20))
def P(x, y, L): return ((x - x0) * S, (5.6 - y) * S + LAYERS.index(L) * (Hh + 8))
bd = M.Board(M.base_state(state))
for L in LAYERS:
    d = ImageDraw.Draw(img)
    d.rectangle([0, LAYERS.index(L) * (Hh + 8), W, LAYERS.index(L) * (Hh + 8) + Hh], fill=(26, 28, 34))
    d.text((6, LAYERS.index(L) * (Hh + 8) + Hh - 22), M.LAYER_NAME[L] + "层", fill=(200, 200, 210), font=font)
    for xx in range(int(x0), int(x1) + 1):
        d.line([P(xx, -5.6, L), P(xx, 5.6, L)], fill=(40, 42, 50)); d.text(P(xx + 0.03, 5.55, L), str(xx), fill=(110, 110, 120), font=font)
    for y in (-5, 5):
        d.line([P(x0, y, L), P(x1, y, L)], fill=(160, 60, 160))
    for net, ps in list(bd.pads.items()) + [("", [])]:
        for (layers, a, b, c, e, cx, cy, name) in ps:
            if L in layers and a < x1 and b > x0:
                d.rectangle([P(a, e, L), P(b, c, L)], fill=(90, 90, 96), outline=col.get(net, (200, 200, 200)))
                d.text(P(a, e, L), name.split(".")[0] + "." + name.split(".")[1], fill=(230, 230, 230), font=font)
    for p in state["pads"]:
        if not p["net"]:
            cx, cy = p["x"] * M.MIL, p["y"] * M.MIL
            if x0 < cx < x1 and (p["layer"] == 12 or M.EDA_LAYER[p["layer"]] == L):
                d.ellipse([P(cx - 0.1, cy + 0.1, L), P(cx + 0.1, cy - 0.1, L)], fill=(70, 70, 70))
    for r in res["results"]:
        c = col[r["net"]]
        for l in r["lines"]:
            if l["layer"] - 1 == L and max(l["x1"], l["x2"]) > x0 and min(l["x1"], l["x2"]) < x1:
                d.line([P(l["x1"], l["y1"], L), P(l["x2"], l["y2"], L)], fill=c, width=max(2, int(0.2 * S)))
                if r["net"] in bad:
                    d.line([P(l["x1"], l["y1"], L), P(l["x2"], l["y2"], L)], fill=(255, 255, 255), width=1)
        for v in r["vias"]:
            if x0 < v["x"] < x1:
                d.ellipse([P(v["x"] - M.VIA_D / 2, v["y"] + M.VIA_D / 2, L), P(v["x"] + M.VIA_D / 2, v["y"] - M.VIA_D / 2, L)], outline=c, width=3)
        lab = [l for l in r["lines"] if l["layer"] - 1 == L and x0 < l["x1"] < x1]
        if lab:
            l = max(lab, key=lambda l: abs(l["x2"] - l["x1"]) + abs(l["y2"] - l["y1"]))
            d.text(P((l["x1"] + l["x2"]) / 2, (l["y1"] + l["y2"]) / 2 + 0.12, L), r["net"] + ("!" if r["net"] in bad else ""), fill=c, font=font)
    for l in state["lines"]:
        if l["net"] in M.KEEP_NETS and M.EDA_LAYER[l["layer"]] == L:
            d.line([P(l["x1"] * M.MIL, l["y1"] * M.MIL, L), P(l["x2"] * M.MIL, l["y2"] * M.MIL, L)], fill=(255, 255, 255), width=max(2, int(0.2 * S)))
    for v in state["vias"]:
        d.ellipse([P(v["x"] * M.MIL - 0.3, v["y"] * M.MIL + 0.3, L), P(v["x"] * M.MIL + 0.3, v["y"] * M.MIL - 0.3, L)], outline=(255, 255, 255))
img.save(out); print(out, img.size, "冲突网络", sorted(bad))
