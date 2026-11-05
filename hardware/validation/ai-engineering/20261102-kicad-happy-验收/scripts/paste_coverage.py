#!/usr/bin/env python3
"""按位号核对锡膏开窗覆盖：从 IPC-356A 取每块焊盘坐标与层，再在 GTP/GBP 坐标点中找最近邻。
用于复核「J5-J8 无锡膏开窗」「R15-R20 有显式锡膏」等制造说明。"""
import re, sys, json, pathlib, collections

def gerber_points(path):
    txt = path.read_text(errors="replace")
    scale = 10 ** int(re.search(r"%FSLAX(\d)(\d)", txt).group(2))
    cx = cy = 0; pts = []
    for ln in txt.splitlines():
        m = re.search(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0?([123])\*", ln.strip())
        if not m: continue
        if m.group(1) is not None: cx = int(m.group(1)) / scale
        if m.group(2) is not None: cy = int(m.group(2)) / scale
        pts.append((cx, cy))
    return pts

def pads_356(path):
    out = []
    for ln in path.read_text(errors="replace").splitlines():
        if ln[:3] not in ("317", "327"): continue
        net = ln[3:20].strip(); rest = ln[20:]
        m = re.match(r"\s*([A-Za-z0-9_$.]*)\s*-\s*([A-Za-z0-9]+)", rest)
        if not m: continue
        rd = (m.group(1) or "").strip(); pin = m.group(2)
        c = re.search(r"X\s*(-?\d+)Y\s*(-?\d+)", rest)
        if not c: continue
        x = int(c.group(1)) / 1000.0; y = int(c.group(2)) / 1000.0   # UNITS CUST 1 = 0.001mm
        side = "B" if ln.rstrip().endswith("S1") or " S1" in ln else "T"
        out.append({"refdes": rd, "pin": pin, "net": net, "x": x, "y": y, "raw_tail": ln[-4:]})
    return out

d = pathlib.Path(sys.argv[1]); n356 = pathlib.Path(sys.argv[2])
gtp = gerber_points(d / "Gerber_TopPasteMaskLayer.GTP")
gbp = gerber_points(d / "Gerber_BottomPasteMaskLayer.GBP")
allp = gtp + gbp
pads = pads_356(n356)

def nearest(x, y, pts):
    best = 1e9
    for px, py in pts:
        dd = (px - x) ** 2 + (py - y) ** 2
        if dd < best: best = dd
    return best ** 0.5

TOL = 0.45  # mm：焊盘中心到任一锡膏图形坐标点的容许距离
per = collections.defaultdict(lambda: {"pads": 0, "with_paste": 0, "max_dist": 0.0})
detail = {}
for p in pads:
    if not p["refdes"] or p["refdes"] == "VIA": continue
    dist = nearest(p["x"], p["y"], allp)
    e = per[p["refdes"]]
    e["pads"] += 1
    if dist <= TOL: e["with_paste"] += 1
    e["max_dist"] = max(e["max_dist"], round(dist, 4))
    detail.setdefault(p["refdes"], []).append((p["pin"], round(dist, 4)))

print("位号 焊盘数 有锡膏 最近距离最大值(mm)")
for rd in sorted(per, key=lambda s: (re.sub(r"\d+", "", s), int(re.sub(r"\D", "", s) or 0))):
    e = per[rd]
    flag = "" if e["with_paste"] == e["pads"] else ("  <== 全部无锡膏" if e["with_paste"] == 0 else "  <== 部分无锡膏")
    print(f"{rd:5s} {e['pads']:3d} {e['with_paste']:3d} {e['max_dist']:8.3f}{flag}")
print()
print("GTP坐标点", len(gtp), " GBP坐标点", len(gbp), " 356A器件焊盘", sum(v['pads'] for v in per.values()))
