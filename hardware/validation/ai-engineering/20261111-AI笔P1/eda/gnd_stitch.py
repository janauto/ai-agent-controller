#!/usr/bin/env python3
"""地网络缝合：信号线布完后，给每个地焊盘就近打一个过孔（焊盘 → 短线 → 过孔），再沿板子补一些缝合过孔。
两面铺铜在 10 mm 宽的板上会被信号线切成很多小块，靠这些过孔把两面的地连成一片。结果仍以嘉立创 DRC 的连接性检查为准。

用法：gnd_stitch.py <布线后的状态.json> <输出.json> [只处理这些焊盘，如 U6.2,C9.2]
"""
import json, math, sys
from collections import deque
import numpy as np
import maze_router as M

state = json.load(open(sys.argv[1])); state = state.get("result", state)
only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
bd = M.Board(state)
g = bd.nid("GND")
REACH = int(5.0 / M.RES)
M.K_VIA_EXTRA = 1
lines, vias, miss = [], [], []
gnd_vias = [(v["x"] * M.MIL, v["y"] * M.MIL) for v in state["vias"] if v["net"] == "GND"]


def near_via(x, y, r):
    return any(math.hypot(x - a, y - b) < r for a, b in gnd_vias)


def spaced(x, y, r=0.75):
    return not any(math.hypot(x - a, y - b) < r for a, b in gnd_vias)


def bfs(L, cells):
    """从焊盘格子出发，在本层找最近的“地”：已有的地过孔（直接接上去），或者一个能新打过孔的位置。"""
    seen = {c: None for c in cells}
    q = deque(cells)
    blk = bd.block[L]
    j0 = sum(c[0] for c in cells) / len(cells); i0 = sum(c[1] for c in cells) / len(cells)
    while q:
        j, i = q.popleft()
        hit = (j, i) in via_cell
        if hit or (bd.via_ok(g, j, i) and spaced(float(M.GX[i]), float(M.GY[j]))):
            path = [(j, i)]
            while seen[path[-1]] is not None:
                path.append(seen[path[-1]])
            return path[::-1], not hit
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nj, ni = j + dj, i + di
            if (nj, ni) in seen or not (0 <= nj < M.NY and 0 <= ni < M.NX):
                continue
            if abs(nj - j0) > REACH or abs(ni - i0) > REACH:
                continue
            if blk[nj, ni] not in (0, g):
                continue
            if dj and di and (blk[j, ni] not in (0, g) or blk[nj, i] not in (0, g)):
                continue
            seen[(nj, ni)] = (j, i); q.append((nj, ni))
    return None, False


via_cell = {(M.iy(b), M.ix(a)) for a, b in gnd_vias}
reused = 0
STITCH_ONLY = bool(M.PLANE)          # 四层板：地焊盘的过孔已经在布线时一起做了，这里只补缝合过孔
for (layers, x0, x1, y0, y1, cx, cy, name) in bd.pads.get("GND", []):
    if STITCH_ONLY or (only and name not in only):
        continue
    if len(layers) > 1 or name.startswith("U1.57"):          # 通孔焊盘本身连通各层；主控散热焊盘自带 9 个过孔
        continue
    L = layers[0]
    cells = [(j, i) for j in range(M.iy(y0), M.iy(y1) + 1) for i in range(M.ix(x0), M.ix(x1) + 1)]
    if any(c in via_cell for c in cells):
        continue
    path, fresh = bfs(L, cells)
    if not path:
        miss.append(name); continue
    pts = [(L, j, i) for j, i in path]
    segs, _ = M.simplify(pts)
    vx, vy = round(float(M.GX[path[-1][1]]), 3), round(float(M.GY[path[-1][0]]), 3)
    for _, p in segs:
        for (a, b), (c, d) in zip(p, p[1:]):
            lines.append({"net": "GND", "layer": L + 1, "x1": a, "y1": b, "x2": c, "y2": d, "w": M.TW})
            bd.add_line("GND", L, a, b, c, d, M.TW)
    if fresh:
        vias.append({"net": "GND", "x": vx, "y": vy}); bd.add_via("GND", vx, vy); gnd_vias.append((vx, vy)); via_cell.add((path[-1][0], path[-1][1]))
    else:
        reused += 1

extra = 0
if not only:                                                # 沿板长每 3 mm、上中下三排补缝合过孔（能放才放）
    x = M.LAY.ANT_KEEPOUT_X + 1.0
    while x < M.LAY.X1 - 1.0:
        for y in (-4.2, -2.1, 0.0, 2.1, 4.2):
            best = None
            for dj in range(-12, 13):
                for di in range(-20, 21):
                    j, i = M.iy(y) + dj, M.ix(x) + di
                    if 0 <= j < M.NY and 0 <= i < M.NX and bd.via_ok(g, j, i):
                        d = dj * dj + di * di
                        if best is None or d < best[0]:
                            best = (d, j, i)
            if best:
                vx, vy = round(float(M.GX[best[2]]), 3), round(float(M.GY[best[1]]), 3)
                if not near_via(vx, vy, 2.0) and spaced(vx, vy):
                    vias.append({"net": "GND", "x": vx, "y": vy}); bd.add_via("GND", vx, vy); gnd_vias.append((vx, vy)); extra += 1
        x += 3.0
json.dump({"ok": True, "results": [{"net": "GND", "ok": True, "lines": lines, "vias": vias}], "miss": miss}, open(sys.argv[2], "w"), ensure_ascii=False)
print(f"地焊盘：新打过孔 {len(vias) - extra} 个，接到已有地过孔 {reused} 个，短线 {len(lines)} 段；另补缝合过孔 {extra} 个；找不到路的焊盘：{miss}")
