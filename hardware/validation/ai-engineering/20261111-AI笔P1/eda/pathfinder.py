#!/usr/bin/env python3
"""整板布线：协商拥塞（PathFinder）。

思路：每个网络先各自找最短路，允许暂时互相挤占；被挤占的格子逐轮涨价（当轮罚金 + 历史罚金），
直到所有网络自己错开、不再有冲突。比“按顺序逐个布、布不通就调顺序”稳得多：
后者在 10 mm 宽的板上会在两三个网络之间来回震荡。

固定障碍（焊盘、手工预布的射频线、板边、主控引脚扇出短线）沿用 maze_router.Board，是硬约束；
只有“本轮各网络新布的线和过孔”参与协商。结果仍以嘉立创 DRC 为准。

用法：pathfinder.py <状态.json> <输出.json> [最多轮数]
"""
import heapq, json, math, os, random, sys, time
import numpy as np
import maze_router as M

NX, NY, RES = M.NX, M.NY, M.RES
NCELL = NX * NY
TW = M.TW
R_TRK = TW / 2 + M.CLR_TRK + TW / 2          # 两条线中心线的最小间距
R_VIA = M.VIA_D / 2 + M.CLR_PAD + TW / 2     # 过孔中心到别的线中心线
K_VIA = int(math.ceil((M.VIA_D / 2 - TW / 2 + 0.02) / RES))
DIRS = [(1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10), (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14)]
VIA_BASE = 420
TIP_FENCE_X = 18.7
GROW, CAP, HIST = float(os.environ.get('PF_GROW', 1.45)), float(os.environ.get('PF_CAP', 400)), float(os.environ.get('PF_HIST', 0.35))
SEED = int(os.environ.get('PF_SEED', 0))
# 过孔落在别人占着的地方要罚多少。原先是 60：比“直接压着别人的线穿过去”（约 70）便宜不了多少，
# 于是需要换层才能错开的两条线宁可一直互相压着。调低以后，线会先把孔打下去，再由旁边的线自己让开一点。
POWER = ("3V3", "VBAT", "VSYS", "VBUS")
W_POWER = float(os.environ.get('PF_WPOWER', 0.3048))    # 协商时给电源线预留的宽度（布完由 widen.py 实际加宽）
VIA_K = float(os.environ.get('PF_VIAK', 60))

# 寻路内核有一份 C 版本（pfcore.c），算法相同；没编译时退回纯 Python。
import ctypes, os
LIB = None
_so = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pfcore.dylib")
if os.path.exists(_so) and not os.environ.get("PF_PURE_PYTHON"):
    LIB = ctypes.CDLL(_so)
    LIB.pf_astar.restype = ctypes.c_long
    _P = ctypes.c_void_p
    LIB.pf_astar.argtypes = [_P, _P, _P, _P, ctypes.c_int, ctypes.c_int, ctypes.c_int, _P, ctypes.c_int, ctypes.c_double,
                             _P, ctypes.c_long, _P, ctypes.c_long, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             _P, ctypes.c_int, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
                             ctypes.c_int, ctypes.c_double, ctypes.c_long, _P, ctypes.c_long, ctypes.c_int, ctypes.c_double, ctypes.c_int, _P, ctypes.c_long]
_PATH = np.zeros(400_000, dtype=np.int32)


class PF:
    def __init__(self, state):
        self.state = M.base_state(state)
        self.bd = M.Board(self.state)
        self.stubs = M.fanout(self.bd, state)
        self.occ = np.zeros((M.NL, NY, NX), dtype=np.int16)
        self.hist = np.zeros((M.NL, NY, NX), dtype=np.float32)
        self.routes = {}                         # 网络 -> {"lines": [...], "vias": [...], "cells": [(L,j,i)…]}
        self.pres = 0.6
        self.occ_gnd = np.zeros((M.NL, NY, NX), dtype=np.int16)     # 其中由地焊盘引线/过孔贡献的部分（地和地之间不算冲突）
        self.gnd_pads = {}                                           # 伪网络名 -> 焊盘。每个贴片地焊盘单独协商，被挤了只重布它自己
        if M.PLANE:
            for k, pad in enumerate(self.bd.pads.get("GND", [])):
                if len(pad[0]) == 1 and not pad[7].startswith("U1.57"):
                    self.gnd_pads[f"GND#{pad[7]}#{k}"] = pad
        assert self.bd.block.dtype == np.int32 and self.bd.block.flags.c_contiguous
        self._novia = np.ascontiguousarray(self.bd.novia.astype(np.uint8))
        self._routable = np.array([1 if L in M.ROUTABLE else 0 for L in range(M.NL)], dtype=np.int32)
        assert LIB is not None or M.NL == 2, "多层板只支持 C 内核"
        self._holes = np.ascontiguousarray(np.array(self.bd.holes, dtype=np.float64).reshape(-1, 3))

    # ── 占用图增减 ──
    def _seg(self, L, x1, y1, x2, y2, r, sign, arr=None):
        a, b = max(0, M.ix(min(x1, x2) - r)), min(NX - 1, M.ix(max(x1, x2) + r))
        c, d = max(0, M.iy(min(y1, y2) - r)), min(NY - 1, M.iy(max(y1, y2) + r))
        sx, sy = M.XX[c:d + 1, a:b + 1], M.YY[c:d + 1, a:b + 1]
        dx, dy = x2 - x1, y2 - y1
        ll = dx * dx + dy * dy
        t = np.clip(((sx - x1) * dx + (sy - y1) * dy) / ll, 0, 1) if ll > 1e-12 else 0
        m = np.hypot(sx - (x1 + t * dx), sy - (y1 + t * dy)) <= r
        (self.occ if arr is None else arr)[L][c:d + 1, a:b + 1] += (sign * m).astype(np.int16)

    def _apply(self, net, sign):
        r = self.routes.get(net)
        if not r:
            return
        rt = R_TRK + ((W_POWER - TW) / 2 if net in POWER else 0)     # 电源线按加宽后的宽度占位，别的线自己离远一点
        targets = (self.occ, self.occ_gnd) if net in self.gnd_pads else (self.occ,)
        for arr in targets:
            for l in r["lines"]:
                self._seg(l["layer"] - 1, l["x1"], l["y1"], l["x2"], l["y2"], rt, sign, arr)
            for v in r["vias"]:
                for L in range(M.NL):
                    self._seg(L, v["x"], v["y"], v["x"], v["y"], R_VIA, sign, arr)

    # ── 单网络寻路 ──
    def route(self, net):
        bd = self.bd
        pads = bd.pads.get(net, [])
        n = bd.nid(net)
        self._apply(net, -1)
        self.routes.pop(net, None)
        if net in self.gnd_pads:
            return self.route_gnd(net)
        hard = memoryview(np.ascontiguousarray(bd.block).tobytes()).cast("i")
        occ = memoryview(np.ascontiguousarray(self.occ).tobytes()).cast("h")
        hist = memoryview(np.ascontiguousarray(self.hist).tobytes()).cast("f")
        pres = self.pres
        order = [0]; rest = set(range(1, len(pads)))
        while rest:
            k = min(rest, key=lambda q: min(math.hypot(pads[q][5] - pads[o][5], pads[q][6] - pads[o][6]) for o in order))
            order.append(k); rest.discard(k)
        def cells_of(pad):
            """焊盘自己的格子，加上从它引出的扇出短线。
            早先把所有短线一股脑并进起点的树里：起点不是主控那个脚时，主控脚会被当成“已经连上”，
            结果协商显示收敛，实际那个网络根本没布（嘉立创 DRC 报未连通才发现）。"""
            cells, (a_, b_, c_, d_) = M.pad_cells(pad)
            for l in self.stubs.get(net, []):
                # 还要同层：板底的电容正好压在顶层两个引脚的正下方时，只比 XY 会把引脚的短线算到电容头上
                if (l["layer"] - 1) in pad[0] and pad[1] - 0.01 <= l["x1"] <= pad[2] + 0.01 and pad[3] - 0.01 <= l["y1"] <= pad[4] + 0.01:
                    for q in range(0, 21):
                        i_ = M.ix(l["x1"] + (l["x2"] - l["x1"]) * q / 20); j_ = M.iy(l["y1"] + (l["y2"] - l["y1"]) * q / 20)
                        cells.add((l["layer"] - 1, j_, i_))
                        a_, b_, c_, d_ = min(a_, i_), max(b_, i_), min(c_, j_), max(d_, j_)
            return cells, (a_, b_, c_, d_)
        tree, _ = cells_of(pads[order[0]])
        # 天线净空线后面 1.5 mm 以内，只让本来就在笔尖的网络进去。不加这条，串口和灯的线会贴着天线绕一大圈去笔尾
        i_min = M.ix(TIP_FENCE_X) if min(p[1] for p in pads) > TIP_FENCE_X + 1.3 else 0
        lines, vias, allcells = [], [], set()
        via_cache = {}

        def via_pen(j, i):
            key = (j, i)
            if key in via_cache:
                return via_cache[key]
            if not bd.via_ok(n, j, i):
                via_cache[key] = None; return None
            sub = self.occ[:, max(0, j - K_VIA):j + K_VIA + 1, max(0, i - K_VIA):i + K_VIA + 1]
            v = VIA_BASE + pres * 60 * float(sub.max())
            via_cache[key] = v
            return v

        for k in order[1:]:
            target, (ta, tb, tc, td) = cells_of(pads[k])
            if LIB is not None:
                # 孔到孔 0.3 mm 的规则不分网络：本网络前面几段已经打下的过孔也要避开
                holes_now = np.ascontiguousarray(np.vstack([self._holes] + [np.array([[v["x"], v["y"], M.VIA_H / 2]]) for v in vias])) if vias else self._holes
                src = np.fromiter((c[0] * NCELL + c[1] * NX + c[2] for c in tree), dtype=np.int32, count=len(tree))
                tgt = np.fromiter((c[0] * NCELL + c[1] * NX + c[2] for c in target), dtype=np.int32, count=len(target))
                ln = LIB.pf_astar(bd.block.ctypes.data, self.occ.ctypes.data, self.hist.ctypes.data, self._novia.ctypes.data,
                                  NX, NY, M.NL, self._routable.ctypes.data, n, float(pres), src.ctypes.data, len(src), tgt.ctypes.data, len(tgt), ta, tb, tc, td,
                                  holes_now.ctypes.data, len(holes_now), M.X_MIN, M.Y_MIN, RES, M.VIA_H / 2 + 0.32,
                                  K_VIA, float(VIA_BASE), 4_000_000, _PATH.ctypes.data, len(_PATH), i_min, VIA_K, -1, None, 0)
                assert ln != -2, "路径缓冲不够"
                found = None if ln < 0 else True
                cpath = [(int(c) // NCELL, (int(c) % NCELL) // NX, int(c) % NX) for c in _PATH[:max(ln, 0)]]
            else:
                g, came, openq, seen = {}, {}, [], set()
                for s in tree:
                    g[s] = 0.0
                    dx = 0 if ta <= s[2] <= tb else min(abs(s[2] - ta), abs(s[2] - tb)); dy = 0 if tc <= s[1] <= td else min(abs(s[1] - tc), abs(s[1] - td))
                    heapq.heappush(openq, (11 * max(dx, dy) + 4 * min(dx, dy), 0.0, s, 0))
                found = None
                steps = 0
                while openq:
                    f, gc, cur, pd = heapq.heappop(openq)
                    if cur in seen:
                        continue
                    seen.add(cur)
                    if cur in target:
                        found = cur; break
                    steps += 1
                    if steps > 4_000_000:
                        break
                    L, j, i = cur
                    base = L * NCELL
                    for d_i, (dj, di, c) in enumerate(DIRS, 1):
                        nj, ni = j + dj, i + di
                        if nj < 0 or ni < 0 or nj >= NY or ni >= NX:
                            continue
                        idx = base + nj * NX + ni
                        hv = hard[idx]
                        if hv != 0 and hv != n:
                            continue
                        if dj and di:
                            h1, h2 = hard[base + j * NX + ni], hard[base + nj * NX + i]
                            if (h1 != 0 and h1 != n) or (h2 != 0 and h2 != n):
                                continue
                        ng = gc + c * (1.0 + hist[idx]) + pres * 10 * occ[idx] + (3 if pd and pd != d_i else 0)
                        nxt = (L, nj, ni)
                        if ng < g.get(nxt, 1e18):
                            g[nxt] = ng; came[nxt] = cur
                            dx = 0 if ta <= ni <= tb else (ta - ni if ni < ta else ni - tb); dy = 0 if tc <= nj <= td else (tc - nj if nj < tc else nj - td)
                            heapq.heappush(openq, (ng + 11 * max(dx, dy) + 4 * min(dx, dy), ng, nxt, d_i))
                    o = 1 - L
                    hv = hard[o * NCELL + j * NX + i]
                    if hv == 0 or hv == n:
                        vp = via_pen(j, i)
                        if vp is not None:
                            ng = gc + vp
                            nxt = (o, j, i)
                            if ng < g.get(nxt, 1e18):
                                g[nxt] = ng; came[nxt] = cur
                                dx = 0 if ta <= i <= tb else (ta - i if i < ta else i - tb); dy = 0 if tc <= j <= td else (tc - j if j < tc else j - td)
                                heapq.heappush(openq, (ng + 11 * max(dx, dy) + 4 * min(dx, dy), ng, nxt, 0))
            if found is None:
                self.routes[net] = {"lines": lines, "vias": vias, "cells": list(allcells), "ok": False, "why": f"到 {pads[k][7]} 没有路（硬障碍封死）"}
                self._apply(net, +1)
                return False
            if LIB is not None:
                path = cpath
            else:
                path = [found]
                while path[-1] in came:
                    path.append(came[path[-1]])
                path.reverse()
            segs, vs = M.simplify(path)
            for L, pts in segs:
                for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                    lines.append({"net": net, "layer": L + 1, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": TW})
            for x, y in vs:
                vias.append({"net": net, "x": x, "y": y})
            allcells |= set(path)
            tree |= set(path) | target
        self.routes[net] = {"lines": lines, "vias": vias, "cells": list(allcells), "ok": True}
        self._apply(net, +1)
        return True

    def route_gnd(self, key):
        """一个贴片地焊盘：就近打一个孔接到内层的整层地（或者走一小段接到别的地过孔上）。
        把这件事也放进协商里，信号线才会给地焊盘留出打孔的位置（先布信号、后补地孔时，有十来个地焊盘被线围死）。"""
        bd = self.bd
        pad = self.gnd_pads[key]
        n = bd.nid("GND")
        others = [(v["x"], v["y"]) for k2, r2 in self.routes.items() if k2 in self.gnd_pads for v in r2["vias"]]
        own = [(v["x"] * M.MIL, v["y"] * M.MIL) for v in self.state["vias"] if v["net"] == "GND"] + others
        cells, _ = M.pad_cells(pad)
        src = np.fromiter((c[0] * NCELL + c[1] * NX + c[2] for c in cells), dtype=np.int32, count=len(cells))
        free = np.array([M.iy(y) * NX + M.ix(x) for x, y in own], dtype=np.int32) if own else np.zeros(1, dtype=np.int32)
        holes_now = np.ascontiguousarray(np.vstack([self._holes, np.array([[x, y, M.VIA_H / 2] for x, y in others])])) if others else self._holes
        occ = np.ascontiguousarray(self.occ - self.occ_gnd)             # 别的地引线不算拥挤
        ln = LIB.pf_astar(bd.block.ctypes.data, occ.ctypes.data, self.hist.ctypes.data, self._novia.ctypes.data,
                          NX, NY, M.NL, self._routable.ctypes.data, n, float(self.pres), src.ctypes.data, len(src), src.ctypes.data, 0, 0, NX - 1, 0, NY - 1,
                          holes_now.ctypes.data, len(holes_now), M.X_MIN, M.Y_MIN, RES, M.VIA_H / 2 + 0.32,
                          K_VIA, float(VIA_BASE), 400_000, _PATH.ctypes.data, len(_PATH), 0, VIA_K, M.PLANE[0], free.ctypes.data, len(own))
        if ln < 0:
            self.routes[key] = {"lines": [], "vias": [], "cells": [], "ok": False, "why": f"{pad[7]} 到不了地层"}
            return False
        path = [(int(c) // NCELL, (int(c) % NCELL) // NX, int(c) % NX) for c in _PATH[:ln]]
        segs, vs = M.simplify(path)
        lines = [{"net": "GND", "layer": L + 1, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": TW}
                 for L, pts in segs for (x1, y1), (x2, y2) in zip(pts, pts[1:])]
        nfix = len(own) - len(others)                   # 正好落在已有的固定地过孔（主控散热焊盘那 9 个）上的，不再新建
        vias = [{"net": "GND", "x": x, "y": y} for x, y in vs if not any(abs(x - a) < 0.06 and abs(y - b) < 0.06 for a, b in own[:nfix])]
        self.routes[key] = {"lines": lines, "vias": vias, "cells": path[:-1], "ok": True}
        self._apply(key, +1)
        return True

    def conflicts(self):
        """每个网络：它自己的中心线格子里，有多少落在别的网络的占用范围内。顺带统计冲突集中在板子哪一段。"""
        out = {}
        self.hot = {}
        for net, r in self.routes.items():
            self._apply(net, -1)
            c = 0
            og = self.occ_gnd if net in self.gnd_pads else None
            for (L, j, i) in r["cells"]:
                if (self.occ[L, j, i] if og is None else self.occ[L, j, i] - og[L, j, i]) > 0:
                    c += 1
                    k = (int(M.GX[i] // 2) * 2, L)
                    self.hot.setdefault(k, {}); self.hot[k][net] = self.hot[k].get(net, 0) + 1
            for v in r["vias"]:
                j, i = M.iy(v["y"]), M.ix(v["x"])
                win = (slice(None), slice(max(0, j - K_VIA), j + K_VIA + 1), slice(max(0, i - K_VIA), i + K_VIA + 1))
                if (self.occ[win] if og is None else self.occ[win] - og[win]).max() > 0:
                    c += 50
            self._apply(net, +1)
            if c or not r.get("ok", True):
                out[net] = c if r.get("ok", True) else -1
        return out


def run(state, order, max_iter=60, log=print):
    pf = PF(state)
    nets = [n for n in order if n in pf.bd.pads and len(pf.bd.pads[n]) > 1]
    nets += list(pf.gnd_pads)
    t0 = time.time()
    hist_log = []
    conf = {}
    best = None
    rng = random.Random(SEED)
    for it in range(1, max_iter + 1):
        # 第一轮全部布；之后只拆掉有冲突的网络重布，没冲突的保持不动（快，而且不会把已经让开的线又搅乱）
        todo = nets if it == 1 else [n for n in nets if n in conf]
        if SEED and it > 1:
            rng.shuffle(todo)                 # 每轮换个重布顺序，打破“你让我、我让你”的循环
        for net in todo:
            pf.route(net)
        conf = pf.conflicts()
        hot = sorted(pf.hot.items(), key=lambda kv: -sum(kv[1].values()))[:3]
        log("    热点：" + "；".join(f"x{k[0]}–{k[0] + 2}{M.LAYER_NAME[k[1]]} {sum(v.values())}格 {'/'.join(sorted(v, key=v.get, reverse=True)[:5])}" for k, v in hot), flush=True)
        dead = [n for n, c in conf.items() if c < 0]
        total = sum(c for c in conf.values() if c > 0)
        log(f"第 {it} 轮：冲突网络 {len(conf)} 个，冲突格 {total}，封死 {dead}，罚金系数 {pf.pres:.2f}，用时 {time.time() - t0:.0f}s", flush=True)
        hist_log.append({"iter": it, "conflict_nets": sorted(conf), "cells": total, "dead": dead})
        score = (len(conf), total)
        if best is None or score < best[0]:            # 协商不一定单调变好：记下冲突最少的那一轮，收不拢时从它出发做收尾
            best = (score, it, {n: dict(r) for n, r in pf.routes.items()}, dict(conf))
        if not conf:
            break
        over = pf.occ > 1
        pf.hist[over] += HIST * (pf.occ[over] - 1)
        pf.pres = min(pf.pres * GROW, CAP)
    conf = pf.conflicts()
    if conf and best is not None:
        _, bit, broutes, conf = best
        log(f"未收敛：取第 {bit} 轮的结果（冲突网络 {len(conf)} 个）")
        pf.routes = broutes
    results = []
    for net in nets:
        r = pf.routes[net]
        lines = pf.stubs.get(net, []) + r["lines"]
        vias = list({(v["x"], v["y"]): v for v in r["vias"]}.values())      # 同一网络在同一点换两次层只要一个孔
        results.append({"net": "GND" if net in pf.gnd_pads else net, "key": net, "ok": bool(r.get("ok", True)) and net not in conf, "lines": lines, "vias": vias,
                        "length_mm": round(sum(math.hypot(l["x2"] - l["x1"], l["y2"] - l["y1"]) for l in lines), 1)})
    return {"ok": not conf, "conflicts": conf, "results": results, "history": hist_log, "seconds": round(time.time() - t0)}


if __name__ == "__main__":
    state = json.load(open(sys.argv[1])); state = state.get("result", state)
    out = run(state, M.ORDER0, int(sys.argv[3]) if len(sys.argv) > 3 else 60)
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)
    nl = sum(len(r["lines"]) for r in out["results"]); nv = sum(len(r["vias"]) for r in out["results"])
    print(("全部布通" if out["ok"] else f"未收敛，剩余冲突 {out['conflicts']}") + f"：{len(out['results'])} 个网络，{nl} 段线，{nv} 个过孔，{out['seconds']} 秒")
    sys.exit(0 if out["ok"] else 1)
