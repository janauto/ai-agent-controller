#!/usr/bin/env python3
"""离线推算“挪了器件之后”的焊盘状态，不用每试一种摆法都写进嘉立创再读回来。

做法：拿一份真实回读的状态和它对应的旧放置表，把挪过的器件的焊盘按刚体变换（平移 + 旋转）搬到新位置。
只用于试布局；选定之后仍要写进嘉立创、读回真实状态，并和这里推算的逐个焊盘核对。

用法：restate.py <旧状态.json> <旧放置表.json> <输出.json>      （新位置取 pcb_layout.P 现值）
      restate.py diff <状态A.json> <状态B.json>                  （逐焊盘比较两份状态）
"""
import json, math, sys
import pcb_layout as LAY

MIL = 0.0254


def load(p):
    s = json.load(open(p)); return s.get("result", s)


def key(p):
    return (p["d"], str(p["n"]), round(p["x"] / 4), round(p["y"] / 4))


if sys.argv[1] == "diff":
    a, b = load(sys.argv[2]), load(sys.argv[3])
    pa = sorted(a["pads"], key=lambda p: (p["d"], str(p["n"]), p["x"], p["y"]))
    pb = sorted(b["pads"], key=lambda p: (p["d"], str(p["n"]), p["x"], p["y"]))
    assert len(pa) == len(pb), (len(pa), len(pb))
    worst, bad = 0.0, 0
    for p, q in zip(pa, pb):
        assert (p["d"], str(p["n"]), p["net"], p["layer"]) == (q["d"], str(q["n"]), q["net"], q["layer"]), (p, q)
        d = math.hypot(p["x"] - q["x"], p["y"] - q["y"]) * MIL
        worst = max(worst, d)
        rot_same = (int(round(p["rot"] or 0)) - int(round(q["rot"] or 0))) % 180 == 0
        if d > 0.005 or not rot_same or p["pad"][0] != q["pad"][0]:
            bad += 1; print("  不一致：", p["d"], p["n"], round(d, 4), p["rot"], q["rot"])
    print(f"焊盘 {len(pa)} 个，最大位置差 {worst:.4f} mm，不一致 {bad} 个")
    sys.exit(1 if bad else 0)

state, old = load(sys.argv[1]), json.load(open(sys.argv[2]))
moved = {r for r in LAY.P if tuple(old[r]) != tuple(LAY.P[r])}
for p in state["pads"]:
    r = p["d"]
    if r not in moved:
        continue
    (l0, x0, y0, r0), (l1, x1, y1, r1) = old[r], LAY.P[r]
    assert l0 == l1, f"{r} 换了面，离线推算不支持"
    assert p["pad"][0] != "POLYGON", f"{r} 是多边形焊盘，离线推算不支持"
    a = math.radians(r1 - r0)
    dx, dy = p["x"] * MIL - x0, p["y"] * MIL - y0
    p["x"] = (x1 + dx * math.cos(a) - dy * math.sin(a)) / MIL
    p["y"] = (y1 + dx * math.sin(a) + dy * math.cos(a)) / MIL
    p["rot"] = ((p["rot"] or 0) + (r1 - r0)) % 360
json.dump({"result": state}, open(sys.argv[3], "w"), ensure_ascii=False)
print("挪动的器件：", sorted(moved))
