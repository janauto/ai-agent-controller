#!/usr/bin/env python3
"""整板布线：协商拥塞（PathFinder）。

思路：每个网络先各自找最短路，允许暂时互相挤占；被挤占的格子逐轮涨价（当轮罚金 + 历史罚金），
直到所有网络自己错开、不再有冲突。比“按顺序逐个布、布不通就调顺序”稳得多：
后者在 10 mm 宽的板上会在两三个网络之间来回震荡。

固定障碍（焊盘、手工预布的射频线、板边、主控引脚扇出短线）沿用 maze_router.Board，是硬约束；
只有“本轮各网络新布的线和过孔”参与协商。结果仍以嘉立创 DRC 为准。

用法：pathfinder.py <状态.json> <输出.json> [最多轮数]
"""
import heapq, json, math, sys, time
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


class PF:
    def __init__(self, state):
        self.state = M.base_state(state)
        self.bd = M.Board(self.state)
        self.stubs = M.fanout(self.bd, state)
        self.occ = np.zeros((2, NY, NX), dtype=np.int16)
        self.hist = np.zeros((2, NY, NX), dtype=np.float32)
        self.routes = {}                         # 网络 -> {"lines": [...], "vias": [...], "cells": [(L,j,i)…]}
        self.pres = 0.6

    # ── 占用图增减 ──
    def _seg(self, L, x1, y1, x2, y2, r, sign):
        a, b = max(0, M.ix(min(x1, x2) - r)), min(NX - 1, M.ix(max(x1, x2) + r))
        c, d = max(0, M.iy(min(y1, y2) - r)), min(NY - 1, M.iy(max(y1, y2) + r))
        sx, sy = M.XX[c:d + 1, a:b + 1], M.YY[c:d + 1, a:b + 1]
        dx, dy = x2 - x1, y2 - y1
        ll = dx * dx + dy * dy
        t = np.clip(((sx - x1) * dx + (sy - y1) * dy) / ll, 0, 1) if ll > 1e-12 else 0
        m = np.hypot(sx - (x1 + t * dx), sy - (y1 + t * dy)) <= r
        self.occ[L][c:d + 1, a:b + 1] += (sign * m).astype(np.int16)

    def _apply(self, net, sign):
        r = self.routes.get(net)
        if not r:
            return
        for l in r["lines"]:
            self._seg(l["layer"] - 1, l["x1"], l["y1"], l["x2"], l["y2"], R_TRK, sign)
        for v in r["vias"]:
            for L in (0, 1):
                self._seg(L, v["x"], v["y"], v["x"], v["y"], R_VIA, sign)

    # ── 单网络寻路 ──
    def route(self, net):
        bd = self.bd
        pads = bd.pads.get(net, [])
        n = bd.nid(net)
        self._apply(net, -1)
        self.routes.pop(net, None)
        hard = memoryview(np.ascontiguousarray(bd.block).tobytes()).cast("i")
        occ = memoryview(np.ascontiguousarray(self.occ).tobytes()).cast("h")
        hist = memoryview(np.ascontiguousarray(self.hist).tobytes()).cast("f")
        pres = self.pres
        order = [0]; rest = set(range(1, len(pads)))
        while rest:
            k = min(rest, key=lambda q: min(math.hypot(pads[q][5] - pads[o][5], pads[q][6] - pads[o][6]) for o in order))
            order.append(k); rest.discard(k)
        tree, _ = M.pad_cells(pads[order[0]])
        for l in self.stubs.get(net, []):                     # 扇出短线也是这棵树的一部分
            for q in range(0, 21):
                x = l["x1"] + (l["x2"] - l["x1"]) * q / 20; y = l["y1"] + (l["y2"] - l["y1"]) * q / 20
                tree.add((0, M.iy(y), M.ix(x)))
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
            target, (ta, tb, tc, td) = M.pad_cells(pads[k])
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

    def conflicts(self):
        """每个网络：它自己的中心线格子里，有多少落在别的网络的占用范围内。顺带统计冲突集中在板子哪一段。"""
        out = {}
        self.hot = {}
        for net, r in self.routes.items():
            self._apply(net, -1)
            c = 0
            for (L, j, i) in r["cells"]:
                if self.occ[L, j, i] > 0:
                    c += 1
                    k = (int(M.GX[i] // 2) * 2, L)
                    self.hot.setdefault(k, {}); self.hot[k][net] = self.hot[k].get(net, 0) + 1
            for v in r["vias"]:
                j, i = M.iy(v["y"]), M.ix(v["x"])
                if self.occ[:, max(0, j - K_VIA):j + K_VIA + 1, max(0, i - K_VIA):i + K_VIA + 1].max() > 0:
                    c += 50
            self._apply(net, +1)
            if c or not r.get("ok", True):
                out[net] = c if r.get("ok", True) else -1
        return out


def run(state, order, max_iter=60, log=print):
    pf = PF(state)
    nets = [n for n in order if n in pf.bd.pads and len(pf.bd.pads[n]) > 1]
    t0 = time.time()
    hist_log = []
    conf = {}
    for it in range(1, max_iter + 1):
        # 第一轮全部布；之后只拆掉有冲突的网络重布，没冲突的保持不动（快，而且不会把已经让开的线又搅乱）
        todo = nets if it == 1 else [n for n in nets if n in conf]
        for net in todo:
            pf.route(net)
        conf = pf.conflicts()
        hot = sorted(pf.hot.items(), key=lambda kv: -sum(kv[1].values()))[:3]
        log("    热点：" + "；".join(f"x{k[0]}–{k[0] + 2}{'顶' if k[1] == 0 else '底'} {sum(v.values())}格 {'/'.join(sorted(v, key=v.get, reverse=True)[:5])}" for k, v in hot), flush=True)
        dead = [n for n, c in conf.items() if c < 0]
        total = sum(c for c in conf.values() if c > 0)
        log(f"第 {it} 轮：冲突网络 {len(conf)} 个，冲突格 {total}，封死 {dead}，罚金系数 {pf.pres:.2f}，用时 {time.time() - t0:.0f}s", flush=True)
        hist_log.append({"iter": it, "conflict_nets": sorted(conf), "cells": total, "dead": dead})
        if not conf:
            break
        over = pf.occ > 1
        pf.hist[over] += 0.35 * (pf.occ[over] - 1)
        pf.pres = min(pf.pres * 1.45, 400)
    conf = pf.conflicts()
    results = []
    for net in nets:
        r = pf.routes[net]
        lines = pf.stubs.get(net, []) + r["lines"]
        results.append({"net": net, "ok": bool(r.get("ok", True)) and net not in conf, "lines": lines, "vias": r["vias"],
                        "length_mm": round(sum(math.hypot(l["x2"] - l["x1"], l["y2"] - l["y1"]) for l in lines), 1)})
    return {"ok": not conf, "conflicts": conf, "results": results, "history": hist_log, "seconds": round(time.time() - t0)}


if __name__ == "__main__":
    state = json.load(open(sys.argv[1])); state = state.get("result", state)
    out = run(state, M.ORDER0, int(sys.argv[3]) if len(sys.argv) > 3 else 60)
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)
    nl = sum(len(r["lines"]) for r in out["results"]); nv = sum(len(r["vias"]) for r in out["results"])
    print(("全部布通" if out["ok"] else f"未收敛，剩余冲突 {out['conflicts']}") + f"：{len(out['results'])} 个网络，{nl} 段线，{nv} 个过孔，{out['seconds']} 秒")
    sys.exit(0 if out["ok"] else 1)
