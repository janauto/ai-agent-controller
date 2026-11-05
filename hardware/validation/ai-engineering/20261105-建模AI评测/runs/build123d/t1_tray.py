"""T1 主板托架（build123d 0.12.0）。

用法：
  python t1_tray.py                                   # 默认参数 -> T1_tray.step
  python t1_tray.py --clearance 0.5 --wall 2.0 --out T4_tray.step   # T4 改参复跑
坐标系：PCB 的 DXF 坐标，板底 Z=0，+Z 朝元件面。
"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from build123d import (Box, Cylinder, Face, Location, Pos, Solid, Vector, Wire,
                       export_step, extrude)

# ---------------- 命名参数 ----------------
CLEARANCE = 0.3        # 板框到内墙的间隙
WALL = 1.6             # 侧墙厚
FLOOR = 1.6            # 底板厚
GAP = 4.0              # 板底到底板顶面的空间
PCB_T = 1.2            # 板厚
STANDOFF_D = 4.4       # 螺柱外径
STANDOFF_HOLE_D = 1.6  # 螺柱盲孔直径
STANDOFF_HOLE_BOTTOM = -5.0  # 盲孔底 Z
USB_X = (7.0, 17.0)    # USB 开口 X 范围
OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
HOLES = [(5, 14.5), (19, 14.5), (12, 72.5)]
HOLE_D = 2.2

HERE = Path(__file__).resolve().parent


def offset_polygon(pts, d):
    """尖角偏移：每条边沿外法线平移 d，相邻偏移线求交（直线延长，不倒圆）。"""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2
    sign = 1 if area > 0 else -1  # 逆时针时外法线为 (dy,-dx)
    lines = []
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        L = (dx * dx + dy * dy) ** 0.5
        nx, ny = sign * dy / L, -sign * dx / L
        lines.append(((x1 + nx * d, y1 + ny * d), (dx, dy)))
    out = []
    for i in range(n):
        (p, r), (q, s) = lines[i - 1], lines[i]
        cross = r[0] * s[1] - r[1] * s[0]
        t = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / cross
        out.append((p[0] + t * r[0], p[1] + t * r[1]))
    return out  # out[i] 对应原顶点 i


def prism(pts2d, z0, z1):
    """平面多边形沿 +Z 拉伸为实体，Z 从 z0 到 z1。"""
    face = Face(Wire.make_polygon([Vector(x, y, z0) for x, y in pts2d], close=True))
    return extrude(face, amount=z1 - z0, dir=(0, 0, 1))


def pcb_solid():
    """冻结主板实体（含 3 个 Ø2.2 安装孔），DXF 坐标。"""
    board = prism(OUTLINE, 0, PCB_T)
    for x, y in HOLES:
        board -= Pos(x, y, PCB_T / 2) * Cylinder(HOLE_D / 2, PCB_T + 2)
    return board


def build(clearance, wall, floor, gap):
    inner = offset_polygon(OUTLINE, clearance)
    outer = offset_polygon(OUTLINE, clearance + wall)
    zb = -(gap + floor)
    # 侧墙 + 底板：外轮廓实体(zb..1.2) 减去内轮廓腔(-gap..1.2+)
    tray = prism(outer, zb, PCB_T) - prism(inner, -gap, PCB_T + 1.0)
    # 螺柱（-gap..0），与底板融合
    for x, y in HOLES:
        tray += Pos(x, y, -gap / 2) * Cylinder(STANDOFF_D / 2, gap)
    # 盲孔 Z 0 -> -5.0
    hole_len = 0 - STANDOFF_HOLE_BOTTOM
    for x, y in HOLES:
        tray -= Pos(x, y, -hole_len / 2) * Cylinder(STANDOFF_HOLE_D / 2, hole_len)
    # USB 开口：-Y 侧墙，X 7..17，Z -gap..1.2，Y 方向贯穿墙厚（向内多切到 y=0，腔内本为空）
    y_out = min(p[1] for p in outer) - 1.0
    y_in = 0.0
    ux0, ux1 = USB_X
    usb = Pos((ux0 + ux1) / 2, (y_out + y_in) / 2, (-gap + PCB_T) / 2) * Box(ux1 - ux0, y_in - y_out, PCB_T + gap)
    tray -= usb
    return tray, inner, outer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clearance", type=float, default=CLEARANCE)
    ap.add_argument("--wall", type=float, default=WALL)
    ap.add_argument("--floor", type=float, default=FLOOR)
    ap.add_argument("--gap", type=float, default=GAP)
    ap.add_argument("--out", default="T1_tray.step")
    a = ap.parse_args()

    tray, inner, outer = build(a.clearance, a.wall, a.floor, a.gap)
    solids = tray.solids()
    # ---------- 自检 ----------
    inter = (tray & pcb_solid())
    inter_v = inter.volume if inter is not None else 0.0
    bb = solids[0].bounding_box() if solids else None
    report = {
        "params": vars(a),
        "inner_outline": [tuple(round(c, 4) for c in p) for p in inner],
        "outer_outline": [tuple(round(c, 4) for c in p) for p in outer],
        "solid_count": len(solids),
        "is_valid": bool(solids and solids[0].is_valid),
        "volume": round(solids[0].volume, 3) if solids else None,
        "bbox_min": [round(v, 4) for v in (bb.min.X, bb.min.Y, bb.min.Z)] if bb else None,
        "bbox_max": [round(v, 4) for v in (bb.max.X, bb.max.Y, bb.max.Z)] if bb else None,
        "pcb_intersection_volume": round(inter_v, 6),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    assert len(solids) == 1, "托架必须是一个实体"
    assert report["is_valid"], "实体无效"
    assert inter_v < 1e-6, "与主板干涉"
    export_step(solids[0], str(HERE / a.out))
    print("已导出", a.out)


if __name__ == "__main__":
    main()
