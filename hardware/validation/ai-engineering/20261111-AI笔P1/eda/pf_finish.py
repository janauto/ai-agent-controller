#!/usr/bin/env python3
"""协商布线的收尾。

协商到最后常剩十来个网络在几处互相压线（多半是必须换层才能错开的交叉）。这里换一种办法：
  1. 没有冲突的网络全部当成固定障碍；
  2. 剩下的网络逐个“硬布”（不许压任何人），顺序随机，多试几次；
  3. 还不行，就让剩下这几个网络自己再协商几轮，看它们卡在哪，把卡点旁边挡路的网络也拆下来一起重布，回到 2。

用法：pf_finish.py <状态.json> <协商结果.json> <输出.json> [随机种子]
"""
import json, math, random, sys, time
import numpy as np
import pathfinder as PFM, maze_router as M

state = json.load(open(sys.argv[1])); state = state.get("result", state)
res = json.load(open(sys.argv[2]))
rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
pf = PFM.PF(state)
stub_n = {n: len(v) for n, v in pf.stubs.items()}
KEY = lambda r: r.get("key", r["net"])
REAL = lambda k: "GND" if k in pf.gnd_pads else k
routes = {KEY(r): {"lines": r["lines"][stub_n.get(r["net"], 0):], "vias": r["vias"]} for r in res["results"]}
bad = [KEY(r) for r in res["results"] if not r["ok"]]
block0, novia0, holes0 = pf.bd.block.copy(), pf.bd.novia.copy(), list(pf.bd.holes)


_cache = {}


def reset_board(fixed):
    """障碍图回到“焊盘 + 预布线 + 扇出短线”，再把 fixed 里的网络加成固定障碍。同一组 fixed 只算一次，之后直接拷回。"""
    key = tuple(fixed)
    if _cache.get("key") != key:
        np.copyto(pf.bd.block, block0); np.copyto(pf.bd.novia, novia0); pf.bd.holes[:] = holes0
        for net in fixed:
            harden(net, routes[net], refresh=False)
        _cache.update(key=key, block=pf.bd.block.copy(), novia=pf.bd.novia.copy(), holes=list(pf.bd.holes))
    np.copyto(pf.bd.block, _cache["block"]); np.copyto(pf.bd.novia, _cache["novia"]); pf.bd.holes[:] = _cache["holes"]
    pf._novia = np.ascontiguousarray(pf.bd.novia.astype(np.uint8))
    pf._holes = np.ascontiguousarray(np.array(pf.bd.holes, dtype=np.float64).reshape(-1, 3))
    pf.occ[:] = 0; pf.occ_gnd[:] = 0; pf.hist[:] = 0; pf.routes = {}


def harden(net, r, refresh=True):
    for l in r["lines"]:
        pf.bd.add_line(REAL(net), l["layer"] - 1, l["x1"], l["y1"], l["x2"], l["y2"], l["w"])
    for v in r["vias"]:
        pf.bd.add_via(REAL(net), v["x"], v["y"])
    if refresh:
        pf._novia = np.ascontiguousarray(pf.bd.novia.astype(np.uint8))
        pf._holes = np.ascontiguousarray(np.array(pf.bd.holes, dtype=np.float64).reshape(-1, 3))


def hard_try(todo, fixed, tries):
    """逐个硬布。返回 (成功的结果 或 None, 各网络失败次数)。"""
    fails = {n: 0 for n in todo}
    for t in range(tries):
        order = todo[:]
        if t:
            rng.shuffle(order)
        else:
            order.sort(key=lambda n: -fails.get(n, 0))
        reset_board(fixed)
        pf.pres = 0.0
        got = {}
        for net in order:
            if not pf.route(net):
                fails[net] += 1; break
            r = pf.routes[net]
            got[net] = {"lines": r["lines"], "vias": r["vias"]}
            pf._apply(net, -1)                      # 硬布阶段不用占用图，直接写进障碍图
            harden(net, got[net])
        if len(got) == len(todo):
            return got, fails
    return None, fails


def negotiate(todo, fixed, iters=40):
    """只让 todo 里的网络互相协商，其余固定。返回最后仍冲突的位置 [(x, y)]。"""
    reset_board(fixed)
    pf.pres = 0.6
    conf = {}
    for it in range(iters):
        for net in (todo if it == 0 else [n for n in todo if n in conf]):
            pf.route(net)
        conf = pf.conflicts()
        if not conf:
            return {n: {"lines": pf.routes[n]["lines"], "vias": pf.routes[n]["vias"]} for n in todo}, []
        over = pf.occ > 1
        pf.hist[over] += PFM.HIST * (pf.occ[over] - 1)
        pf.pres = min(pf.pres * PFM.GROW, PFM.CAP)
    spots = []
    for net in conf:
        r = pf.routes[net]
        pf._apply(net, -1)
        spots += [(float(M.GX[c[2]]), float(M.GY[c[1]])) for c in r["cells"] if pf.occ[c] > 0]
        pf._apply(net, +1)
    return None, spots


def near(net, spots, d=1.3):
    for l in routes[net]["lines"]:
        for sx, sy in spots[::3]:
            dx, dy = l["x2"] - l["x1"], l["y2"] - l["y1"]
            ll = dx * dx + dy * dy
            t = max(0, min(1, ((sx - l["x1"]) * dx + (sy - l["y1"]) * dy) / ll)) if ll > 1e-9 else 0
            if math.hypot(sx - l["x1"] - t * dx, sy - l["y1"] - t * dy) < d:
                return True
    return False


t0 = time.time()
todo = bad[:]
got = None
for rnd in range(1, 13):
    fixed = [n for n in routes if n not in todo]
    print(f"第 {rnd} 轮收尾：重布 {len(todo)} 个 {todo}", flush=True)
    got, fails = hard_try(todo, fixed, 40 if len(todo) <= 12 else 25)
    if got:
        print("  逐个硬布成功"); break
    print("  硬布失败次数：", {n: c for n, c in sorted(fails.items(), key=lambda kv: -kv[1]) if c}, flush=True)
    got, spots = negotiate(todo, fixed)
    if got:
        print("  小范围协商成功"); break
    if not spots:                                   # 不是互相压线，而是被固定的线围死：从布不出去的那些焊盘周围找挡路的
        for n in todo:
            if fails.get(n):
                pads = [pf.gnd_pads[n]] if n in pf.gnd_pads else pf.bd.pads.get(n, [])
                spots += [(p[5], p[6]) for p in pads] * 3
    add = [n for n in fixed if n not in M.KEEP_NETS and near(n, spots)]
    cx = sorted({(round(x), round(y)) for x, y in spots})
    print(f"  卡点 {cx[:12]}；拆掉旁边的 {add}", flush=True)
    if not add:
        add = [n for n in fixed if near(n, spots, 2.5)]
        if not add:
            break
    todo += add
if not got:
    print("收尾失败"); sys.exit(1)
routes.update(got)
out = []
for r in res["results"]:
    net = KEY(r)
    lines = pf.stubs.get(net, []) + routes[net]["lines"]
    out.append({"net": r["net"], "key": net, "ok": True, "lines": lines, "vias": list({(v["x"], v["y"]): v for v in routes[net]["vias"]}.values()),
                "length_mm": round(sum(math.hypot(l["x2"] - l["x1"], l["y2"] - l["y1"]) for l in lines), 1)})
json.dump({"ok": True, "conflicts": {}, "results": out, "history": res.get("history", [])}, open(sys.argv[3], "w"), ensure_ascii=False)
print(f"全部布通：{len(out)} 个网络，{sum(len(r['lines']) for r in out)} 段线，{sum(len(r['vias']) for r in out)} 个过孔，收尾用时 {time.time() - t0:.0f}s")
