#!/usr/bin/env python3
"""离线核对布线结果的连通性：每个网络的所有焊盘是否被线段和过孔连成一片。
用法：check_routes.py <状态.json> <结果.json>。这是写进嘉立创之前的自查，最终仍以嘉立创 DRC 为准。"""
import json, math, sys
import maze_router as M
state = json.load(open(sys.argv[1])); state = state.get("result", state)
res = json.load(open(sys.argv[2]))
bd = M.Board(M.base_state(state))
bad = []
merged, gnd = [], None
for r in res["results"]:
    if r["net"] == "GND":
        if gnd is None:
            gnd = {"net": "GND", "ok": True, "lines": [], "vias": []}; merged.append(gnd)
        gnd["ok"] = gnd["ok"] and r.get("ok", True); gnd["lines"] += r["lines"]
        gnd["vias"] += [v for v in r["vias"] if not any(abs(v["x"] - w["x"]) < 1e-6 and abs(v["y"] - w["y"]) < 1e-6 for w in gnd["vias"])]
    else:
        merged.append(r)
for r in merged:
    net = r["net"]; pads = bd.pads.get(net, [])
    lines, vias = r["lines"], r["vias"]
    n = len(pads) + len(lines) + len(vias)
    par = list(range(n))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    def uni(a, b): par[find(a)] = find(b)
    def on_seg(px, py, l, tol=0.03):
        dx, dy = l["x2"] - l["x1"], l["y2"] - l["y1"]; ll = dx * dx + dy * dy
        t = 0 if ll < 1e-12 else max(0, min(1, ((px - l["x1"]) * dx + (py - l["y1"]) * dy) / ll))
        return math.hypot(px - (l["x1"] + t * dx), py - (l["y1"] + t * dy)) <= tol
    def crosses(l, m):
        def ccw(ax, ay, bx, by, cx, cy): return (cy - ay) * (bx - ax) - (by - ay) * (cx - ax)
        d1 = ccw(l["x1"], l["y1"], l["x2"], l["y2"], m["x1"], m["y1"]); d2 = ccw(l["x1"], l["y1"], l["x2"], l["y2"], m["x2"], m["y2"])
        d3 = ccw(m["x1"], m["y1"], m["x2"], m["y2"], l["x1"], l["y1"]); d4 = ccw(m["x1"], m["y1"], m["x2"], m["y2"], l["x2"], l["y2"])
        return d1 * d2 < 0 and d3 * d4 < 0
    P, Ln = len(pads), len(lines)
    for a, l in enumerate(lines):
        # 线段只要有一点落在同层的焊盘里就算接上（不只看端点：一条线可以从同网络的另一个焊盘上直接穿过去）
        steps = max(1, int(math.hypot(l["x2"] - l["x1"], l["y2"] - l["y1"]) / 0.04))
        for q in range(steps + 1):
            px, py = l["x1"] + (l["x2"] - l["x1"]) * q / steps, l["y1"] + (l["y2"] - l["y1"]) * q / steps
            for k, pd in enumerate(pads):
                if (l["layer"] - 1) in pd[0] and pd[1] - 0.02 <= px <= pd[2] + 0.02 and pd[3] - 0.02 <= py <= pd[4] + 0.02:
                    uni(P + a, k)
        for (px, py) in ((l["x1"], l["y1"]), (l["x2"], l["y2"])):
            for b, m in enumerate(lines):
                if b != a and m["layer"] == l["layer"] and on_seg(px, py, m):
                    uni(P + a, P + b)
        for b in range(a + 1, len(lines)):                 # 同层两条线中途十字交叉也是连通的
            m = lines[b]
            if m["layer"] == l["layer"] and crosses(l, m):
                uni(P + a, P + b)
        for c, v in enumerate(vias):
            if on_seg(v["x"], v["y"], l):
                uni(P + a, P + Ln + c)
    for c, v in enumerate(vias):
        for k, pd in enumerate(pads):
            if pd[1] <= v["x"] <= pd[2] and pd[3] <= v["y"] <= pd[4]:
                uni(P + Ln + c, k)
    groups = {find(k) for k in range(P)}
    if net == "GND" and M.PLANE:
        # 地靠内层整层铜连通：只要求每个贴片地焊盘自己接到一个过孔（通孔焊盘、带过孔的散热焊盘除外）
        fixed = [(v["x"] * M.MIL, v["y"] * M.MIL) for v in state["vias"] if v["net"] == "GND"]
        has_via = {find(P + Ln + c) for c in range(len(vias))}
        for a, l in enumerate(lines):
            if any(on_seg(fx, fy, l) for fx, fy in fixed):
                has_via.add(find(P + a))
        lone = [pads[k][7] for k in range(P) if len(pads[k][0]) == 1 and not pads[k][7].startswith("U1.57") and find(k) not in has_via]
        if lone or not r.get("ok", True):
            bad.append((net, len(lone), lone))
        continue
    if len(groups) > 1 or not r.get("ok", True):
        bad.append((net, len(groups), [pads[k][7] for k in range(P) if find(k) != find(0)]))
print("网络数", len(merged), "；未连成一片的：", bad if bad else "无")
sys.exit(1 if bad else 0)
