#!/usr/bin/env python3
"""先布若干网络，再把某个网络面对的障碍图画出来：maze_view.py <状态.json> <x0> <x1> <输出前缀> <目标网络> [先布的网络…]"""
import json, sys
import numpy as np
from PIL import Image, ImageDraw
import maze_router as M
state = json.load(open(sys.argv[1])); state = state.get("result", state)
x0, x1, out, net = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
bd = M.Board(M.base_state(state))
M.fanout(bd, state)
routed = []
for pre in sys.argv[6:]:
    r = M.route_net(bd, pre); routed.append(pre)
    print(pre, r["ok"], [(l["layer"], l["x1"], l["y1"], l["x2"], l["y2"]) for l in r.get("lines", [])], r.get("vias"))
n = bd.nid(net)
print(net, "pads", [(p[7], p[0], [round(v, 2) for v in p[1:5]]) for p in bd.pads[net]])
a, b = M.ix(x0), M.ix(x1); S = 8
for L in (0, 1):
    blk = bd.block[L][:, a:b]; rgb = np.zeros(blk.shape + (3,), dtype=np.uint8)
    rgb[blk == 0] = (40, 44, 50); rgb[blk == -1] = (110, 30, 30); rgb[blk > 0] = (140, 85, 25) if L == 0 else (35, 70, 150); rgb[blk == n] = (40, 190, 100)
    for pre in routed: rgb[blk == bd.netid[pre]] = (190, 50, 190)
    rgb[bd.novia[:, a:b] & (blk == 0)] = (70, 70, 82)
    img = Image.fromarray(rgb[::-1]).resize(((b - a) * S, M.NY * S), Image.NEAREST)
    d = ImageDraw.Draw(img)
    for p in state["pads"]:
        if p["layer"] not in (L + 1, 12): continue
        px = (p["x"] * M.MIL - x0) / M.RES * S; py = (M.Y_MAX - p["y"] * M.MIL) / M.RES * S
        if 0 <= px < img.width: d.text((px - 8, py - 5), f'{p["d"]}.{p["n"]}', fill=(255, 255, 255))
    h = img.height
    img.crop((0, int(h * 0.22), img.width, int(h * 0.78))).save(f"{out}-L{L + 1}.png")
