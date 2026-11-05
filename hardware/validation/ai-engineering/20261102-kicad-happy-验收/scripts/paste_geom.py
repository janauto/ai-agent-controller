#!/usr/bin/env python3
"""几何法核对锡膏覆盖：把 GTP/GBP 的闪光孔径(C/R/O/RoundRect)与 G36 区域都建成多边形，
再判定每块焊盘中心是否落在锡膏开窗内。比最近邻法可靠。"""
import re, sys, json, pathlib, collections

def build(path):
    txt = path.read_text(errors="replace")
    scale = 10 ** int(re.search(r"%FSLAX(\d)(\d)", txt).group(2))
    ap = {}
    for m in re.finditer(r"%ADD(\d+)([A-Za-z_][\w.]*),?([^*]*)\*%", txt):
        num, typ, raw = m.group(1), m.group(2), m.group(3)
        v = []
        for p in raw.split("X"):
            try: v.append(float(p))
            except ValueError: pass
        ap[num] = (typ, v)
    shapes = []          # (minx,miny,maxx,maxy) 轴对齐包围盒即可判定中心点
    regions = []         # 多边形顶点列表
    cur = None; cx = cy = 0; in_rg = False; poly = []
    for ln in txt.splitlines():
        ln = ln.strip()
        if ln.startswith("G36"):
            in_rg = True; poly = []; continue
        if ln.startswith("G37"):
            in_rg = False
            if len(poly) >= 3: regions.append(poly)
            poly = []; continue
        sd = re.match(r"^(?:G54)?D(\d{2,})\*$", ln)
        if sd: cur = sd.group(1); continue
        m = re.search(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0?([123])\*", ln)
        if not m: continue
        if m.group(1) is not None: cx = int(m.group(1)) / scale
        if m.group(2) is not None: cy = int(m.group(2)) / scale
        d = m.group(3)
        if in_rg:
            poly.append((cx, cy)); continue
        if d == "3" and cur in ap:
            typ, v = ap[cur]
            if typ == "C" and v: w = h = v[0]
            elif typ in ("R", "O") and len(v) >= 2: w, h = v[0], v[1]
            elif typ == "RoundRect" and len(v) >= 5:
                xs = v[1::2]; ys = v[2::2]
                w = (max(xs) - min(xs)) + 2 * v[0]; h = (max(ys) - min(ys)) + 2 * v[0]
            else: w = h = 0.6
            shapes.append((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    return shapes, regions

def in_poly(x, y, poly):
    n = len(poly); ins = False
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: ins = not ins
    return ins

def covered(x, y, shapes, regions):
    for a, b, c, d in shapes:
        if a <= x <= c and b <= y <= d: return True
    for p in regions:
        if in_poly(x, y, p): return True
    return False

d = pathlib.Path(sys.argv[1]); n356 = pathlib.Path(sys.argv[2])
S, R = [], []
for f in ("Gerber_TopPasteMaskLayer.GTP", "Gerber_BottomPasteMaskLayer.GBP"):
    s, r = build(d / f); S += s; R += r
print(f"锡膏图形：闪光 {len(S)} 个、区域 {len(R)} 个，合计 {len(S)+len(R)}", file=sys.stderr)

pads = []
for ln in n356.read_text(errors="replace").splitlines():
    t = ln[:3]
    if t not in ("317", "327"): continue
    rest = ln[20:]
    m = re.match(r"\s*([A-Za-z0-9_$.]*)\s*-\s*([A-Za-z0-9]+)", rest)
    if not m: continue
    rd = (m.group(1) or "").strip()
    if not rd or rd == "VIA": continue
    c = re.search(r"X\s*(-?\d+)Y\s*(-?\d+)", rest)
    if not c: continue
    pads.append((rd, m.group(2), int(c.group(1)) / 1000.0, int(c.group(2)) / 1000.0, t))

per = collections.defaultdict(lambda: {"n": 0, "ok": 0, "miss": []})
for rd, pin, x, y, t in pads:
    e = per[rd]; e["n"] += 1
    if covered(x, y, S, R): e["ok"] += 1
    else: e["miss"].append(f"{pin}({t})")
print("位号 焊盘 有锡膏 缺锡膏引脚")
tot = miss_tot = 0
for rd in sorted(per, key=lambda s: (re.sub(r"\d+", "", s), int(re.sub(r"\D", "", s) or 0))):
    e = per[rd]; tot += e["n"]; miss_tot += len(e["miss"])
    if e["miss"]:
        print(f"{rd:5s} {e['n']:3d} {e['ok']:3d}   {', '.join(e['miss'])}")
print(f"\n合计焊盘 {tot}，缺锡膏 {miss_tot}")
