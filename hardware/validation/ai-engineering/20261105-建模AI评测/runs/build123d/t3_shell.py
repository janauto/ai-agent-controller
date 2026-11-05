"""T3 收腰外壳（build123d 0.12.0）：椭圆截面光滑放样 -> 抽腔 -> USB 口 -> Z=0 分壳 -> 装板检查。

用法：
  python t3_shell.py                                  # 默认 wall=2.0 -> T3_front.step / T3_back.step
  python t3_shell.py --wall 1.6 --prefix T4            # T4 改参复跑 -> T4_front.step / T4_back.step
"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from build123d import (Box, Cylinder, Ellipse, Face, Keep, Plane, Pos, Vector,
                       Wire, export_step, extrude, loft, split)

# ---------------- 命名参数 ----------------
WALL = 2.0
USB_W = 10.0   # USB 口 X 向宽
USB_H = 4.0    # USB 口 Z 向高
# (Y, 宽=X 全长, 深=Z 全长)
SECTIONS = [(0, 46, 40), (30, 50, 44), (74, 30.8, 25.3), (100, 48, 42), (116, 40, 30)]
# 冻结主板与装配变换（按考题 T3 第 5 条：X-12、Y+2.5、板底 Z=-0.6）
OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
HOLES = [(5, 14.5), (19, 14.5), (12, 72.5)]
HOLE_D = 2.2
PCB_T = 1.2
PCB_DX, PCB_DY, PCB_BOTTOM_Z = -12.0, 2.5, -0.6

HERE = Path(__file__).resolve().parent


def section_face(y, width, depth):
    """XZ 平面上的椭圆截面，法向 +Y，中心 (0, y, 0)；局部 x=世界 X，局部 y=世界 -Z（椭圆对称不影响）。"""
    pl = Plane(origin=(0, y, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    return pl * Ellipse(width / 2, depth / 2)


def lofted(sections):
    return loft([section_face(*s) for s in sections], ruled=False)


def pcb_solid():
    pts = [Vector(x + PCB_DX, y + PCB_DY, PCB_BOTTOM_Z) for x, y in OUTLINE]
    board = extrude(Face(Wire.make_polygon(pts, close=True)), amount=PCB_T, dir=(0, 0, 1))
    for x, y in HOLES:
        board -= Pos(x + PCB_DX, y + PCB_DY, PCB_BOTTOM_Z + PCB_T / 2) * Cylinder(HOLE_D / 2, PCB_T + 2)
    return board


def build(wall, usb_w, usb_h):
    outer = lofted(SECTIONS)
    y0, y1 = SECTIONS[0][0], SECTIONS[-1][0]
    inner_secs = []
    for y, w, d in SECTIONS:
        yy = y0 + wall if y == y0 else (y1 - wall if y == y1 else y)
        inner_secs.append((yy, w - 2 * wall, d - 2 * wall))
    inner = lofted(inner_secs)
    shell = outer - inner
    # USB 口：中心 (X0, Z0)，沿 Y 贯穿底壁（向外、向腔内各多切 1mm）
    usb_len = wall + 2.0
    shell -= Pos(0, y0 + wall / 2, 0) * Box(usb_w, usb_len, usb_h)
    front = split(shell, bisect_by=Plane.XY, keep=Keep.TOP)      # Z >= 0
    back = split(shell, bisect_by=Plane.XY, keep=Keep.BOTTOM)    # Z <= 0
    return outer, inner, shell, front, back


def info(name, part, board):
    solids = part.solids()
    bb = part.bounding_box()
    inter = part & board
    iv = inter.volume if inter is not None else 0.0
    return {
        "name": name,
        "solid_count": len(solids),
        "is_valid": all(s.is_valid for s in solids),
        "volume": round(sum(s.volume for s in solids), 3),
        "bbox_min": [round(v, 4) for v in (bb.min.X, bb.min.Y, bb.min.Z)],
        "bbox_max": [round(v, 4) for v in (bb.max.X, bb.max.Y, bb.max.Z)],
        "pcb_intersection_volume": round(iv, 6),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wall", type=float, default=WALL)
    ap.add_argument("--usb-w", type=float, default=USB_W)
    ap.add_argument("--usb-h", type=float, default=USB_H)
    ap.add_argument("--prefix", default="T3")
    a = ap.parse_args()

    outer, inner, shell, front, back = build(a.wall, a.usb_w, a.usb_h)
    board = pcb_solid()
    rep = {
        "params": vars(a),
        "outer_volume": round(outer.volume, 3),
        "inner_volume": round(inner.volume, 3),
        "outer_faces": len(outer.faces()),
        "board_inside_inner_cavity_volume": round((board & inner).volume, 3),
        "board_volume": round(board.volume, 3),
        # 内腔在 Z=0 处沿 Y 的最小 X 半宽（主板半宽 12），用于定位收腰欠冲
        "inner_min_half_width_z0": min(
            (round((inner & (Pos(0, y, 0) * Box(200, 0.01, 0.01))).bounding_box().max.X, 3), y)
            for y in range(50, 80)),
        "parts": [info("shell", shell, board), info("front", front, board), info("back", back, board)],
    }
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    for p, nm in ((front, "front"), (back, "back")):
        s = p.solids()
        assert len(s) == 1, f"{nm} 实体数={len(s)}"
        assert s[0].is_valid, f"{nm} 无效"
        iv = (p & board).volume if (p & board) is not None else 0.0
        if iv > 1e-6:
            # 不改几何去“凑”结果：按考题定义的光滑放样在收腰处(Y≈62~65)会欠冲到主板宽度以内，
            # 如实报告干涉体积，仍导出按定义建出的零件。
            print(f"警告：{nm} 与主板相交体积 {iv:.6f} mm^3（不为 0）")
    export_step(front.solids()[0], str(HERE / f"{a.prefix}_front.step"))
    export_step(back.solids()[0], str(HERE / f"{a.prefix}_back.step"))
    print("已导出", f"{a.prefix}_front.step", f"{a.prefix}_back.step")


if __name__ == "__main__":
    main()
