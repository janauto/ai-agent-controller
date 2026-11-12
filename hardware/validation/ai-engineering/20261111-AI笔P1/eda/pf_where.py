#!/usr/bin/env python3
"""协商布线没收敛时，列出剩下的冲突各在板上哪里、是谁和谁。
用法：pf_where.py <状态.json> <结果.json>"""
import json, sys, collections
import numpy as np
import pathfinder as PFM, maze_router as M

state = json.load(open(sys.argv[1])); state = state.get("result", state)
res = json.load(open(sys.argv[2]))
pf = PFM.PF(state)
stub_n = {n: len(v) for n, v in pf.stubs.items()}
for r in res["results"]:
    lines = r["lines"][stub_n.get(r["net"], 0):]
    cells = []
    for l in lines:
        n = max(1, int(round(max(abs(l["x2"] - l["x1"]), abs(l["y2"] - l["y1"])) / M.RES)))
        for q in range(n + 1):
            cells.append((l["layer"] - 1, M.iy(l["y1"] + (l["y2"] - l["y1"]) * q / n), M.ix(l["x1"] + (l["x2"] - l["x1"]) * q / n)))
    pf.routes[r["net"]] = {"lines": lines, "vias": r["vias"], "cells": cells, "ok": True}
    pf._apply(r["net"], +1)
conf = pf.conflicts()
names = sorted(pf.routes)
spots = collections.defaultdict(lambda: [0, set()])
for net in conf:
    r = pf.routes[net]
    pf._apply(net, -1)
    bad = [c for c in r["cells"] if pf.occ[c] > 0]
    for v in r["vias"]:
        j, i = M.iy(v["y"]), M.ix(v["x"])
        if pf.occ[:, max(0, j - PFM.K_VIA):j + PFM.K_VIA + 1, max(0, i - PFM.K_VIA):i + PFM.K_VIA + 1].max() > 0:
            bad.append((9, j, i))
    for other in conf:
        if other == net:
            continue
        before = [int(pf.occ[c]) if c[0] < 9 else int(pf.occ[:, c[1] - PFM.K_VIA:c[1] + PFM.K_VIA + 1, c[2] - PFM.K_VIA:c[2] + PFM.K_VIA + 1].max()) for c in bad]
        pf._apply(other, -1)
        for c, b in zip(bad, before):
            now = int(pf.occ[c]) if c[0] < 9 else int(pf.occ[:, c[1] - PFM.K_VIA:c[1] + PFM.K_VIA + 1, c[2] - PFM.K_VIA:c[2] + PFM.K_VIA + 1].max())
            if now < b:
                k = (round(float(M.GX[c[2]])), round(float(M.GY[c[1]])), (M.LAYER_NAME + [""] * 5 + ["孔"])[c[0]])
                spots[k][0] += 1; spots[k][1] |= {net, other}
        pf._apply(other, +1)
    pf._apply(net, +1)
print("冲突网络：", conf)
for k, (n, nets) in sorted(spots.items()):
    print(f"  x≈{k[0]} y≈{k[1]} {k[2]}  {n:3d} 格  {' / '.join(sorted(nets))}")
