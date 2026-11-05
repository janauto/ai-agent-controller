#!/usr/bin/env python3
"""分面核对锡膏覆盖 + CPL 层/位号与 IPC-356A 访问面一致性对账。
IPC-356A 访问码 PA01=顶面, PA02=底面, PA00=贯通。"""
import re, sys, csv, pathlib, collections, io
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from paste_geom import build, in_poly

d = pathlib.Path(sys.argv[1]); n356 = pathlib.Path(sys.argv[2]); cplp = pathlib.Path(sys.argv[3]); bomp = pathlib.Path(sys.argv[4])

ST, RT = build(d / "Gerber_TopPasteMaskLayer.GTP")
SB, RB = build(d / "Gerber_BottomPasteMaskLayer.GBP")

def covered(x, y, S, R):
    for a, b, c, dd in S:
        if a <= x <= c and b <= y <= dd: return True
    for p in R:
        if in_poly(x, y, p): return True
    return False

pads = []
for ln in n356.read_text(errors="replace").splitlines():
    if ln[:3] not in ("317", "327"): continue
    rest = ln[20:]
    m = re.match(r"\s*([A-Za-z0-9_$.]*)\s*-\s*([A-Za-z0-9]+)", rest)
    if not m: continue
    rd = (m.group(1) or "").strip()
    pa = re.search(r"PA(\d\d)", rest)
    c = re.search(r"X\s*(-?\d+)Y\s*(-?\d+)", rest)
    if not (rd and pa and c) or rd == "VIA": continue
    pads.append((rd, m.group(2), int(c.group(1)) / 1000.0, int(c.group(2)) / 1000.0, pa.group(1)))

per = collections.defaultdict(lambda: {"n": 0, "ok": 0, "miss": [], "sides": set()})
for rd, pin, x, y, pa in pads:
    e = per[rd]; e["n"] += 1; e["sides"].add(pa)
    hit = (covered(x, y, ST, RT) if pa == "01" else covered(x, y, SB, RB) if pa == "02"
           else covered(x, y, ST, RT) or covered(x, y, SB, RB))
    if hit: e["ok"] += 1
    else: e["miss"].append(f"{pin}/PA{pa}")

print("【A】分面锡膏覆盖：仅列出有缺口的位号")
tot = miss = 0
for rd in sorted(per, key=lambda s: (re.sub(r"\d+", "", s), int(re.sub(r"\D", "", s) or 0))):
    e = per[rd]; tot += e["n"]; miss += len(e["miss"])
    if e["miss"]: print(f"  {rd:5s} 焊盘{e['n']:3d} 有锡膏{e['ok']:3d}  缺: {', '.join(e['miss'])}")
print(f"  合计器件焊盘 {tot}，缺锡膏 {miss}")
print(f"  锡膏图形：顶 {len(ST)}闪光+{len(RT)}区域 ；底 {len(SB)}闪光+{len(RB)}区域")

# CPL 对账
cpl = {}
txt = cplp.read_text(encoding="utf-8-sig")
for r in csv.DictReader(io.StringIO(txt)):
    cpl[r["Designator"].strip()] = (r["Layer"].strip(), float(r["Mid X"]), float(r["Mid Y"]), float(r["Rotation"]))

bom_des = []
for r in csv.DictReader(io.StringIO(bomp.read_text(encoding="utf-8-sig"))):
    bom_des += [x.strip() for x in r["Designator"].split(",") if x.strip()]

print("\n【B】位号集合对账")
n356set = set(per); cplset = set(cpl); bomset = set(bom_des)
print(f"  IPC-356A 位号 {len(n356set)} ； CPL {len(cplset)}(行{len(bom_des) and len(cpl)}) ； BOM 展开 {len(bom_des)}(唯一 {len(bomset)})")
print(f"  BOM 有重复位号: {sorted([k for k,v in collections.Counter(bom_des).items() if v>1]) or '无'}")
print(f"  在板上(356A)但不在 BOM: {sorted(n356set - bomset)}")
print(f"  在板上(356A)但不在 CPL: {sorted(n356set - cplset)}")
print(f"  在 BOM 但不在板上: {sorted(bomset - n356set)}")
print(f"  在 CPL 但不在 BOM: {sorted(cplset - bomset)}")
print(f"  BOM 与 CPL 集合相等: {bomset == cplset}")

print("\n【C】CPL 层 ↔ IPC-356A 访问面 一致性")
bad = []
for rd, (layer, mx, my, rot) in sorted(cpl.items()):
    sides = per.get(rd, {}).get("sides", set())
    exp = "01" if layer.upper().startswith("T") else "02"
    smd = {s for s in sides if s in ("01", "02")}
    if smd and exp not in smd: bad.append((rd, layer, sorted(sides)))
print(f"  不一致: {bad or '无'}")

print("\n【D】CPL 坐标 ↔ IPC-356A 焊盘几何中心 偏差 >0.6mm 的位号")
cen = collections.defaultdict(list)
for rd, pin, x, y, pa in pads: cen[rd].append((x, y))
off = []
for rd, (layer, mx, my, rot) in sorted(cpl.items()):
    if rd not in cen: continue
    xs = [p[0] for p in cen[rd]]; ys = [p[1] for p in cen[rd]]
    cx = (min(xs) + max(xs)) / 2; cy = (min(ys) + max(ys)) / 2
    dd = ((cx - mx) ** 2 + (cy - my) ** 2) ** 0.5
    if dd > 0.6: off.append((rd, layer, round(dd, 3), f"CPL({mx},{my})", f"焊盘包围盒心({round(cx,3)},{round(cy,3)})"))
for o in off: print("  ", o)
print(f"  共 {len(off)} 项（封装不对称/有屏蔽框时偏差属正常，需逐个看封装）")

print("\n【E】CPL 旋转值分布")
print("  ", collections.Counter(round(v[3]) for v in cpl.values()))
print("  层分布: ", collections.Counter(v[0] for v in cpl.values()))
