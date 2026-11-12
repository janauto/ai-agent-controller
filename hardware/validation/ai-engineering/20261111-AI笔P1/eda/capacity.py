#!/usr/bin/env python3
"""沿笔长方向的走线容量核算：每个截面上，两层各能并排过几条线、有多少网络必须穿过。
协商布线不收敛时先看这张表：需求超过容量的截面，换什么算法都布不通，只能改布局。

用法：capacity.py <状态.json> [x0 x1 步长]
"""
import json, sys
import numpy as np
import maze_router as M

state = json.load(open(sys.argv[1])); state = state.get("result", state)
x0, x1, step = (float(v) for v in (sys.argv[2:5] + ["17", "158", "1"])[:3]) if len(sys.argv) > 2 else (17.0, 158.0, 1.0)
B = M.Board(state)
import math
PITCH = math.ceil((M.TW + M.CLR_TRK) / M.RES - 1e-9) * M.RES      # 线距要落在网格上
span = {}
for net, pads in B.pads.items():
    if net == "GND" or len(pads) < 2:
        continue
    xs = [p[5] for p in pads]
    span[net] = (min(xs), max(xs))


def lanes(L, x):
    """这一列上能并排放几条线的中心（取前后 0.3 mm 内最窄处，避免把缝隙当通道）"""
    best = None
    for dx in (-0.3, -0.15, 0, 0.15, 0.3):
        col = B.block[L][:, M.ix(x + dx)] == 0
        n, run = 0, 0
        for v in list(col) + [False]:
            if v:
                run += 1
            elif run:
                n += int((run - 1) * M.RES / PITCH) + 1
                run = 0
        best = n if best is None else min(best, n)
    return best


rows = []
x = x0
while x <= x1 + 1e-9:
    need = sorted(n for n, (a, b) in span.items() if a < x - 0.3 and b > x + 0.3)
    t, b = lanes(0, x), lanes(1, x)
    rows.append((x, t, b, len(need), need))
    x += step
print("  x     顶层 底层 合计 需求  余量")
for x, t, b, n, need in rows:
    flag = "  ←不够" if n > t + b else ("  ←紧" if n > 0.7 * (t + b) else "")
    print(f"{x:6.1f}  {t:3d}  {b:3d}  {t + b:3d}  {n:3d}  {t + b - n:4d}{flag}")
worst = sorted(rows, key=lambda r: r[1] + r[2] - r[3])[:6]
print("\n最紧的截面：")
for x, t, b, n, need in worst:
    print(f"x={x:.1f} 容量 {t}+{b} 需求 {n}: {' '.join(need)}")
