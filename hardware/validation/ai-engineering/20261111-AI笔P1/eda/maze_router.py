#!/usr/bin/env python3
"""补线用的网格寻路布线器（A*，双层，45° 走线）。

嘉立创自动布线在“保留已有走线”模式下不会拆线重布，窄板上最后十来个网络布不通。
这里把板上已有的焊盘、走线、过孔读回来建成障碍图，逐个网络寻路，输出线段和过孔。
它只负责找一条不违反间距的路；是否真的合规以嘉立创 DRC 为准。

用法：
  maze_router.py route <状态.json> <输出.json> 网络1 网络2 …
状态.json 由 12-dump-pcb.js 读回。坐标单位：输入 mil，内部 mm。
"""
import heapq, json, math, os, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import pcb_layout as LAY

MIL = 0.0254
RES = 0.05                       # 网格 0.05 mm：0.4 mm 脚距的焊盘之间也能留出通道
X_MIN, X_MAX, Y_MIN, Y_MAX = 7.5, 158.0, -5.6, 5.6
NX, NY = int(round((X_MAX - X_MIN) / RES)) + 1, int(round((Y_MAX - Y_MIN) / RES)) + 1
TW = 0.1524                      # 信号线宽 6 mil（规则下限 5 mil）。原先用 0.2 mm：在 0.05 mm 网格上线距要取到 0.35，
                                 # 10 mm 宽的板一层只排得下 27 条；改 6 mil 后线距 0.30，多出约六分之一的通道
CLR_PAD, CLR_TRK = 0.165, 0.12   # 规则是 0.152 / 0.102，各留一点余量
VIA_D, VIA_H = 0.508, 0.3048     # 20/12 mil：嘉立创规则允许的最小过孔是 0.5/0.3，但编辑器按 0.1 mil 截断存储，
                                 # 写 0.5 mm 会存成 19.6 mil（0.498），低于下限的过孔在连通性检查里不算数。
                                 # 原先用 0.61 时，主控靠板边那条 1.5 mm 的通道放一个孔就堵死；换小后孔下面还能再过一条线
EDGE = 0.32                      # 铜到板边
# 板层。内部层号：0 顶、1 底、2 内层一、3 内层二。四层板时内层一整层做地，不走线；内层二走线。
NL = int(os.environ.get("PCB_LAYERS", 4))
PLANE = (2,) if NL == 4 else ()
ROUTABLE = tuple(L for L in range(NL) if L not in PLANE)
EDA_LAYER = {1: 0, 2: 1, 15: 2, 16: 3}          # 嘉立创层号 -> 内部层号（15/16 是内层一、二）
LAYER_NAME = ["顶", "底", "内一", "内二"]
K_VIA_EXTRA = 0                  # 过孔离障碍再多留几格。补地孔时设成 1：加宽后的电源线不在网格间距的整数倍上，少这一格会差 0.01 mm
FANOUT_NOVIA = 0.85              # 主控尾侧扇出短线前方的禁孔带长度
GX = X_MIN + np.arange(NX) * RES
GY = Y_MIN + np.arange(NY) * RES
XX, YY = np.meshgrid(GX, GY)


def slots():
    """封装里不属于任何焊盘的孔（麦克风声孔、拨动开关的两个定位柱孔）。位置和半径来自嘉立创回读的包围盒。
    状态回读里只有焊盘，没有这些孔，布线器第一次就把线从孔上穿了过去，DRC 报“槽孔到导线”。"""
    u6, sw5 = LAY.P["U6"], LAY.P["SW5"]
    assert u6[3] == 180 and sw5[3] == 0, "U6/SW5 转了方向，孔位偏移要重新回读"
    j1 = LAY.P["J1"]
    assert j1[3] == 90
    return [(u6[1] - 0.786, u6[2], 0.213), (sw5[1] - 1.5, sw5[2] - 0.55, 0.463), (sw5[1] + 1.5, sw5[2] - 0.55, 0.463),
            (j1[1] - 1.206, 2.9, 0.313), (j1[1] - 1.206, -2.9, 0.313)]      # USB 座的两个定位柱孔（Φ0.63）


def ix(x): return int(round((x - X_MIN) / RES))
def iy(y): return int(round((y - Y_MIN) / RES))


class Board:
    def __init__(self, state):
        self.block = np.zeros((NL, NY, NX), dtype=np.int32)   # 0 空；>0 该网络占用；-1 谁都不能走
        self.novia = np.zeros((NY, NX), dtype=bool)
        self.netid, self.names = {}, {}
        self.holes = []                                      # (x, y, 半径)
        self.pads = {}                                       # 网络 -> [(层集合, x0, x1, y0, y1, cx, cy, 位号.脚)]
        hw = np.vectorize(LAY.half_width)(GX)
        inside = (np.abs(YY) <= (hw[None, :] - EDGE - TW / 2)) & (XX >= LAY.X0 + EDGE + TW / 2) & (XX <= LAY.X1 - EDGE - TW / 2)
        inside &= XX >= LAY.ANT_KEEPOUT_X + TW / 2            # 天线净空区
        for L in range(NL):
            self.block[L][~inside] = -1
        for p in state["pads"]:
            self._pad(p)
        for sx, sy, sr in slots():                           # 封装自带的非金属化孔：线和过孔都要离开 0.3 mm
            m = np.hypot(XX - sx, YY - sy) <= sr + 0.32 + TW / 2
            for L in range(NL):
                self.block[L][m] = -1
            self.holes.append((sx, sy, sr))
        for l in state["lines"]:
            self.add_line(l["net"], EDA_LAYER[l["layer"]], l["x1"] * MIL, l["y1"] * MIL, l["x2"] * MIL, l["y2"] * MIL, l["w"] * MIL)
        for v in state["vias"]:
            self.add_via(v["net"], v["x"] * MIL, v["y"] * MIL, v["dia"] * MIL, v["hole"] * MIL)

    def nid(self, net):
        if not net:
            return -1
        if net not in self.netid:
            self.netid[net] = len(self.netid) + 1
            self.names[self.netid[net]] = net
        return self.netid[net]

    def _mark(self, L, mask, n):
        b = self.block[L]
        clash = mask & (b != 0) & (b != n)
        free = mask & (b == 0)
        b[free] = n
        b[clash] = -1

    def _rect_mask(self, x0, x1, y0, y1):
        m = np.zeros((NY, NX), dtype=bool)
        a, b_, c, d = max(0, ix(x0)), min(NX - 1, ix(x1)), max(0, iy(y0)), min(NY - 1, iy(y1))
        if a <= b_ and c <= d:
            m[c:d + 1, a:b_ + 1] = True
        return m

    def _pad(self, p):
        s = p["pad"]
        cx, cy = p["x"] * MIL, p["y"] * MIL
        if s[0] == "POLYGON":
            pts = [v for v in s[1] if isinstance(v, (int, float))]
            xs, ys = [v * MIL for v in pts[0::2]], [v * MIL for v in pts[1::2]]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        else:
            w, h = s[1] * MIL, s[2] * MIL
            if s[0] == "OVAL" and s[1] < 5:              # 本机实测：带槽孔的椭圆焊盘宽度是 mm，高度是 mil
                w = s[1]
            if int(round(p["rot"] or 0)) % 180 == 90:
                w, h = h, w
            x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
        layers = tuple(range(NL)) if p["layer"] == 12 else (EDA_LAYER[p["layer"]],)
        n = self.nid(p["net"])
        m = CLR_PAD + TW / 2
        mask = self._rect_mask(x0 - m, x1 + m, y0 - m, y1 + m)
        for L in layers:
            self._mark(L, mask, n)
        self.novia |= self._rect_mask(x0 - 0.45, x1 + 0.45, y0 - 0.45, y1 + 0.45)
        if p["hole"]:
            self.holes.append((cx, cy, 0.9))             # 槽孔/声孔：按 0.9 mm 半径避让
            for L in range(NL):
                self.block[L][self._rect_mask(cx - 1.0, cx + 1.0, cy - 1.3, cy + 1.3)] = -1 if n < 0 else self.block[L][self._rect_mask(cx - 1.0, cx + 1.0, cy - 1.3, cy + 1.3)]
        if p["net"]:
            self.pads.setdefault(p["net"], []).append((layers, x0, x1, y0, y1, cx, cy, f'{p["d"]}.{p["n"]}'))

    def add_line(self, net, L, x1, y1, x2, y2, w):
        r = w / 2 + CLR_TRK + TW / 2
        a, b_ = max(0, ix(min(x1, x2) - r)), min(NX - 1, ix(max(x1, x2) + r))
        c, d = max(0, iy(min(y1, y2) - r)), min(NY - 1, iy(max(y1, y2) + r))
        if a > b_ or c > d:
            return
        sx, sy = XX[c:d + 1, a:b_ + 1], YY[c:d + 1, a:b_ + 1]
        dx, dy = x2 - x1, y2 - y1
        ll = dx * dx + dy * dy
        t = np.clip(((sx - x1) * dx + (sy - y1) * dy) / ll, 0, 1) if ll > 1e-12 else 0
        dist = np.hypot(sx - (x1 + t * dx), sy - (y1 + t * dy))
        mask = np.zeros((NY, NX), dtype=bool)
        mask[c:d + 1, a:b_ + 1] = dist <= r
        self._mark(L, mask, self.nid(net))

    def add_via(self, net, x, y, dia=VIA_D, hole=VIA_H):
        r = dia / 2 + CLR_PAD + TW / 2
        mask = np.hypot(XX - x, YY - y) <= r
        for L in range(NL):
            self._mark(L, mask, self.nid(net))
        self.holes.append((x, y, hole / 2))
        self.novia |= np.hypot(XX - x, YY - y) <= dia + 0.2

    # ── 过孔能不能放 ──
    def via_ok(self, n, j, i, cache={}):
        key = (n, j, i)
        if key in cache:
            return cache[key]
        ok = not self.novia[j, i]
        if ok:
            k = int(math.ceil((VIA_D / 2 - TW / 2 + 0.02) / RES)) + K_VIA_EXTRA
            a, b_, c, d = i - k, i + k, j - k, j + k
            if a < 0 or c < 0 or b_ >= NX or d >= NY:
                ok = False
            else:
                for L in range(NL):
                    sub = self.block[L][c:d + 1, a:b_ + 1]
                    if np.any((sub != 0) & (sub != n)):
                        ok = False; break
        if ok:
            x, y = GX[i], GY[j]
            for hx, hy, hr in self.holes:
                if (x - hx) ** 2 + (y - hy) ** 2 < (hr + VIA_H / 2 + 0.32) ** 2:
                    ok = False; break
        cache[key] = ok
        return ok


DIRS = [(1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10), (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14)]
VIA_COST = 500


def astar(bd, n, starts, target_cells, bbox):
    """starts: {(L,j,i)}；target_cells: set((L,j,i))；bbox 用于启发函数。"""
    tx0, tx1, ty0, ty1 = bbox
    def h(j, i):
        dx = 0 if tx0 <= i <= tx1 else min(abs(i - tx0), abs(i - tx1))
        dy = 0 if ty0 <= j <= ty1 else min(abs(j - ty0), abs(j - ty1))
        return 12 * max(dx, dy) + 5 * min(dx, dy)      # 略微放大启发值，长线快很多
    openq, g, came = [], {}, {}
    for s in starts:
        g[s] = 0
        heapq.heappush(openq, (h(s[1], s[2]), 0, s, None))
    blk = bd.block
    seen = set()
    steps = 0
    while openq:
        f, gc, cur, prevdir = heapq.heappop(openq)
        if cur in seen:
            continue
        seen.add(cur)
        if cur in target_cells:
            path = [cur]
            while path[-1] in came:
                path.append(came[path[-1]])
            return path[::-1], steps
        steps += 1
        if steps > 6_000_000:
            return None, steps
        L, j, i = cur
        b = blk[L]
        for dj, di, c in DIRS:
            nj, ni = j + dj, i + di
            if nj < 0 or ni < 0 or nj >= NY or ni >= NX:
                continue
            v = b[nj, ni]
            if v != 0 and v != n:
                continue
            if dj and di:                               # 斜走不能从两个障碍格之间穿过去
                v1, v2 = b[j, ni], b[nj, i]
                if (v1 != 0 and v1 != n) or (v2 != 0 and v2 != n):
                    continue
            nxt = (L, nj, ni)
            ng = gc + c + (3 if prevdir is not None and prevdir != (dj, di) else 0)
            if ng < g.get(nxt, 1 << 60):
                g[nxt] = ng; came[nxt] = cur
                heapq.heappush(openq, (ng + h(nj, ni), ng, nxt, (dj, di)))
        for o in ROUTABLE:
            if o == L:
                continue
            vo = blk[o][j, i]
            if (vo == 0 or vo == n) and bd.via_ok(n, j, i):
                nxt = (o, j, i)
                ng = gc + VIA_COST
                if ng < g.get(nxt, 1 << 60):
                    g[nxt] = ng; came[nxt] = cur
                    heapq.heappush(openq, (ng + h(j, i), ng, nxt, None))
    return None, steps


def pad_cells(pad):
    layers, x0, x1, y0, y1 = pad[:5]
    cells = set()
    a, b_, c, d = ix(x0 + 0.06), ix(x1 - 0.06), iy(y0 + 0.06), iy(y1 - 0.06)
    if a > b_: a = b_ = ix((x0 + x1) / 2)
    if c > d: c = d = iy((y0 + y1) / 2)
    for L in layers:
        for j in range(c, d + 1):
            for i in range(a, b_ + 1):
                cells.add((L, j, i))
    return cells, (a, b_, c, d)


def simplify(path):
    """格点路径 -> [(层, [(x,y),…])] 线段组 + 过孔位置。"""
    segs, vias, cur = [], [], [path[0]]
    for p, q in zip(path, path[1:]):
        if p[0] != q[0]:
            segs.append(cur); vias.append((GX[p[2]], GY[p[1]])); cur = [q]
        else:
            cur.append(q)
    segs.append(cur)
    out = []
    for s in segs:
        if len(s) < 2:
            continue
        pts = [s[0]]
        for a, b_, c in zip(s, s[1:], s[2:]):
            if (b_[1] - a[1], b_[2] - a[2]) != (c[1] - b_[1], c[2] - b_[2]):
                pts.append(b_)
        pts.append(s[-1])
        out.append((s[0][0], [(round(float(GX[p[2]]), 3), round(float(GY[p[1]]), 3)) for p in pts]))
    return out, [(round(float(x), 3), round(float(y), 3)) for x, y in vias]


def route_net(bd, net):
    pads = bd.pads.get(net, [])
    if len(pads) < 2:
        return {"net": net, "ok": False, "why": "焊盘不足"}
    n = bd.nid(net)
    order = [0]
    rest = set(range(1, len(pads)))
    while rest:                                          # Prim：每次连离已连集合最近的焊盘
        k = min(rest, key=lambda r: min(math.hypot(pads[r][5] - pads[o][5], pads[r][6] - pads[o][6]) for o in order))
        order.append(k); rest.discard(k)
    tree, _ = pad_cells(pads[order[0]])
    lines, vias, log = [], [], []
    for k in order[1:]:
        target, bbox = pad_cells(pads[k])
        path, steps = astar(bd, n, tree, target, bbox)
        if path is None:
            return {"net": net, "ok": False, "why": f"到 {pads[k][7]} 找不到路", "steps": steps, "lines": lines, "vias": vias}
        segs, vs = simplify(path)
        for L, pts in segs:
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                lines.append({"net": net, "layer": L + 1, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": TW})
                bd.add_line(net, L, x1, y1, x2, y2, TW)
        for x, y in vs:
            vias.append({"net": net, "x": x, "y": y})
            bd.add_via(net, x, y)
        tree |= set(path) | target
        log.append((pads[k][7], steps, len(path)))
    length = sum(math.hypot(l["x2"] - l["x1"], l["y2"] - l["y1"]) for l in lines)
    return {"net": net, "ok": True, "lines": lines, "vias": vias, "length_mm": round(length, 1), "log": log}


ORDER0 = """UART_RX UART_TX LED_R LED_G LED_B LED_K1 LED_K2 LED_K3 MCU_EN 3V3 BOOT_N VBAT_ADC KEY_S VBUS_DET
HALL_PWR PRESS_ADC MIC_DOUT I2S_BCLK I2S_WS KEY_L KEY_V KEY_R IMU_INT I2C_SDA I2C_SCL USB_DM USB_DP SPK_DIN AMP_EN MOTOR_EN MOT_N
VBUS_DIV VBUS VSYS VBAT PWR_EN CC1 CC2 CHG_PROG CHG_LED_K CHG_LED_A SPK_P SPK_N""".split()   # 不含 GND：地靠两面铺铜和缝合过孔
KEEP_NETS = ("RF_IN", "ANT_FEED")


def base_state(state):
    """整板重布的起点：只留手工预布的射频线和主控封装自带的散热过孔。"""
    st = dict(state)
    st["lines"] = [l for l in state["lines"] if l["net"] in KEEP_NETS]
    st["vias"] = [v for v in state["vias"] if v["net"] in KEEP_NETS or (abs(v["x"] * MIL - LAY.P["U1"][1]) < 2.0 and abs(v["y"] * MIL) < 2.0)]
    return st


def fanout(bd, state):
    """主控每个用到的引脚先向外引一小段直线（扇出），把各自的出口占住。
    不这样做的话，先布的网络会把过孔贴着引脚尖端放下，正好堵死相邻引脚（0.4 mm 脚距）。"""
    cx, cy = LAY.P["U1"][1], LAY.P["U1"][2]
    out = {}
    for p in state["pads"]:
        if p["d"] != "U1" or not p["net"] or p["net"] in KEEP_NETS or p["n"] == "57":
            continue
        px, py = p["x"] * MIL, p["y"] * MIL
        dx, dy = px - cx, py - cy
        if abs(dx) > abs(dy):
            ux, uy, reach = (1 if dx > 0 else -1), 0, 0.335 + 0.8
        else:
            continue          # 上下两边离板边只有 1 mm 左右，扇出短线会把仅有的走线道占掉，不预留
        x2, y2 = round(px + ux * reach, 3), round(py + uy * reach, 3)
        line = {"net": p["net"], "layer": 1, "x1": round(px, 3), "y1": round(py, 3), "x2": x2, "y2": y2, "w": TW}
        bd.add_line(p["net"], 0, line["x1"], line["y1"], x2, y2, TW)
        out.setdefault(p["net"], []).append(line)
    # 朝笔尾一排（13 个相邻引脚）的扇出短线范围内不许放过孔：0.4 mm 脚距下，一个过孔会挡住左右各一条线。
    # 早先这条禁孔带留了 2.3 mm，一直伸到麦克风跟前，等于把主控尾侧唯一的换层空地封掉了；现在只封到短线末端。
    tip = 3.41 + 0.335
    bd.novia |= bd._rect_mask(cx + tip, cx + tip + FANOUT_NOVIA, cy - 3.2, cy + 3.2)
    # USB 座的 12 个信号/电源焊盘（0.5 mm 脚距）同理：先向板内引一小段，前方留禁孔带
    jx = LAY.P["J1"][1]
    for p in state["pads"]:
        if p["d"] != "J1" or not p["net"] or p["net"] == "GND" or p["hole"] or p["layer"] != 1:
            continue
        px, py = p["x"] * MIL, p["y"] * MIL
        line = {"net": p["net"], "layer": 1, "x1": round(px, 3), "y1": round(py, 3), "x2": round(px - 1.5, 3), "y2": round(py, 3), "w": TW}
        bd.add_line(p["net"], 0, line["x1"], line["y1"], line["x2"], line["y2"], TW)
        out.setdefault(p["net"], []).append(line)
    bd.novia |= bd._rect_mask(jx - 2.474 - 0.65 - 2.4, jx - 2.474 + 0.7, -3.9, 3.9)
    return out


def route_all(state, order, max_rounds=40, log=print):
    """按顺序整板布线；某个网络布不通就把它提前，从头再来。"""
    order = list(order)
    history = []
    for rnd in range(max_rounds):
        bd = Board(base_state(state))
        stubs = fanout(bd, state)
        results, failed = [], None
        for net in order:
            if net not in bd.pads:
                continue
            r = route_net(bd, net)
            if r["ok"]:
                r["lines"] = stubs.get(net, []) + r["lines"]
            results.append(r)
            if not r["ok"]:
                failed = net; break
        done = sum(1 for r in results if r["ok"])
        log(f"第 {rnd + 1} 轮：布通 {done} 个" + (f"，卡在 {failed}（{results[-1].get('why')}）" if failed else "，全部布通"), flush=True)
        history.append({"round": rnd + 1, "routed": done, "failed": failed})
        if failed is None:
            return {"ok": True, "order": order, "results": results, "history": history}
        i = order.index(failed)
        fails = [h["failed"] for h in history]
        # 两个网络来回互相卡（A 先布 B 不通、B 先布 A 不通）说明是空间不够，换顺序没用
        if i == 0 or (len(fails) >= 4 and fails[-1] == fails[-3] and fails[-2] == fails[-4] and fails[-1] != fails[-2] and len(fails) >= 6 and fails[-5] == fails[-1]):
            return {"ok": False, "order": order, "results": results, "history": history}
        # 提前到最前面过于激进会连环挤占；往前挪约一半的位置
        order.insert(max(0, i - max(1, (i + 1) // 2)), order.pop(i))
    return {"ok": False, "order": order, "results": results, "history": history}


if __name__ == "__main__":
    mode = sys.argv[1]
    state = json.load(open(sys.argv[2]))
    state = state.get("result", state)
    if mode == "all":
        # maze_router.py all <状态.json> <输出.json>
        out = route_all(state, ORDER0)
        json.dump(out, open(sys.argv[3], "w"), ensure_ascii=False)
        if out["ok"]:
            nl = sum(len(r["lines"]) for r in out["results"]); nv = sum(len(r["vias"]) for r in out["results"])
            print(f"完成：{len(out['results'])} 个网络，{nl} 段线，{nv} 个过孔，总长 {sum(r['length_mm'] for r in out['results']):.0f} mm")
        sys.exit(0 if out["ok"] else 1)
    # maze_router.py route <状态.json> <输出.json> [--ripup 网络,网络] 网络1 网络2 …
    args = sys.argv[4:]
    ripup = []
    if args and args[0] == "--ripup":
        ripup = args[1].split(","); args = args[2:]
    removed = {"lines": [l["id"] for l in state["lines"] if l["net"] in ripup], "vias": [v["id"] for v in state["vias"] if v["net"] in ripup]}
    state["lines"] = [l for l in state["lines"] if l["net"] not in ripup]
    state["vias"] = [v for v in state["vias"] if v["net"] not in ripup]
    bd = Board(state)
    results = []
    for net in args:
        r = route_net(bd, net)
        results.append(r)
        print(net, "OK" if r["ok"] else "失败 " + r.get("why", ""), r.get("length_mm", ""), "mm", len(r.get("vias", [])), "孔", flush=True)
    json.dump({"ripup": ripup, "removed": removed, "results": results}, open(sys.argv[3], "w"), ensure_ascii=False, indent=1)
