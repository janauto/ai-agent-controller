#!/usr/bin/env python3
"""把障碍图的一块区域画成图片，用来看哪里被堵住。maze_debug.py <状态.json> <x0> <x1> <输出.png> [网络名]"""
import json, sys
import numpy as np
from PIL import Image, ImageDraw
import maze_router as M
state = json.load(open(sys.argv[1])); state = state.get("result", state)
x0, x1, out = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
net = sys.argv[5] if len(sys.argv) > 5 else None
bd = M.Board(state)
n = bd.netid.get(net, -99)
a, b = M.ix(x0), M.ix(x1)
S = 6
img = Image.new("RGB", ((b - a) * S, M.NY * S * 2 + 10), (20, 20, 24))
for L in (0, 1):
    blk = bd.block[L][:, a:b]
    rgb = np.zeros(blk.shape + (3,), dtype=np.uint8)
    rgb[blk == 0] = (36, 40, 46)
    rgb[blk == -1] = (90, 30, 30)
    rgb[blk > 0] = (120, 70, 20) if L == 0 else (30, 60, 130)
    rgb[blk == n] = (40, 170, 90)
    rgb[bd.novia[:, a:b] & (blk == 0)] = (60, 60, 70)
    tile = Image.fromarray(rgb[::-1]).resize(((b - a) * S, M.NY * S), Image.NEAREST)
    img.paste(tile, (0, L * (M.NY * S + 10)))
d = ImageDraw.Draw(img)
for L in (0, 1):
    oy = L * (M.NY * S + 10)
    for p in state["pads"]:
        if p["layer"] not in (L + 1, 12): continue
        px = (p["x"] * M.MIL - x0) / M.RES * S; py = oy + (M.Y_MAX - p["y"] * M.MIL) / M.RES * S
        if 0 <= px < img.width: d.text((px - 8, py - 5), f'{p["d"]}.{p["n"]}', fill=(255, 255, 255) if p["net"] == net else (170, 170, 170))
img.save(out); print(out, img.size)
