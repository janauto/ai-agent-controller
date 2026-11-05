"""T2 语音背键键帽（build123d 0.12.0）。键帽独立坐标，中心在原点。

用法：python t2_keycap.py [--out T2_keycap.step]
"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from build123d import (Axis, Box, Cylinder, GeomType, Pos, Rot, export_step,
                       fillet)

# ---------------- 命名参数 ----------------
R = 40.0          # 外圆柱半径
T = 0.9           # 壁厚
L = 22.0          # X 向长度
W = 15.0          # Y 向宽度
POST_D = 2.0      # 中心顶柱直径
POST_LEN = 3.5    # 顶柱下端 Z = -POST_LEN
FILLET = 0.3      # 顶面外圈倒圆
LEG_X = 9.0       # 卡扣腿截面中心 |X|
LEG_SX = 1.0      # 腿截面 X
LEG_SY = 2.0      # 腿截面 Y
LEG_BOTTOM = -2.5 # 腿底 Z
HOOK_SX = 0.4     # 钩向外凸出
HOOK_SY = 2.0
HOOK_SZ = 0.6     # 钩高（底面与腿底平齐）

HERE = Path(__file__).resolve().parent


def axis_cyl(radius, length):
    """轴线平行于 Y、过 (0, *, -(R-T)) 的圆柱。"""
    return Pos(0, 0, -(R - T)) * Rot(90, 0, 0) * Cylinder(radius, length)


def build():
    big = W + 10
    # 1. 曲面帽体：外圆柱 - 内圆柱，再用 |X|<=L/2、|Y|<=W/2 裁切
    clip = Pos(0, 0, 0) * Box(L, W, 2 * R)
    shell = (axis_cyl(R, big) - axis_cyl(R - T, big + 2)) & clip
    # 只保留上方那一片（裁切盒在 Z 上覆盖 ±R，下半圆环不会进入 |X|<=11 的盒内以上部分；
    # 稳妥起见取体积最大的实体）
    shell = max(shell.solids(), key=lambda s: s.volume)

    # 4. 倒圆：外圆柱顶面（半径 R 的圆柱面）的 4 条边界边
    top = [f for f in shell.faces() if f.geom_type == GeomType.CYLINDER and abs(f.radius - R) < 1e-6]
    assert len(top) == 1, f"顶面识别失败: {len(top)}"
    shell = fillet(top[0].edges(), FILLET)

    # 用于“从底面向下”的附件：先做长柱，再与半径 R-T/2 的圆柱求交，使上端埋入壳体中面，
    # 保证与帽体体积重叠融合、又不会顶穿顶面。
    embed = axis_cyl(R - T / 2, big)

    # 2. 中心顶柱：Z 轴，下端 Z=-POST_LEN
    post_h = POST_LEN + T
    post = Pos(0, 0, -POST_LEN + post_h / 2) * Cylinder(POST_D / 2, post_h)
    body = shell + (post & embed)

    # 3. 两条卡扣腿 + 外向钩
    for s in (1, -1):
        leg_h = -LEG_BOTTOM + T
        leg = Pos(s * LEG_X, 0, LEG_BOTTOM + leg_h / 2) * Box(LEG_SX, LEG_SY, leg_h)
        body += leg & embed
        hx = s * (LEG_X + LEG_SX / 2 + HOOK_SX / 2 - 0.05)  # 钩向内多 0.05 与腿重叠
        hook = Pos(hx, 0, LEG_BOTTOM + HOOK_SZ / 2) * Box(HOOK_SX + 0.1, HOOK_SY, HOOK_SZ)
        body += hook
    return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="T2_keycap.step")
    a = ap.parse_args()
    body = build()
    solids = body.solids()
    bb = solids[0].bounding_box()
    report = {
        "solid_count": len(solids),
        "is_valid": bool(solids[0].is_valid),
        "volume": round(solids[0].volume, 4),
        "bbox_min": [round(v, 4) for v in (bb.min.X, bb.min.Y, bb.min.Z)],
        "bbox_max": [round(v, 4) for v in (bb.max.X, bb.max.Y, bb.max.Z)],
        "face_count": len(solids[0].faces()),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    assert len(solids) == 1 and report["is_valid"]
    export_step(solids[0], str(HERE / a.out))
    print("已导出", a.out)


if __name__ == "__main__":
    main()
