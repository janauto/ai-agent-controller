# -*- coding: utf-8 -*-
"""T2 语音背键键帽（CadQuery 2.8.0），独立零件坐标，键帽中心在原点。"""
import argparse, os
import cadquery as cq

# ---------------- 命名参数 ----------------
R = 40.0          # 外圆柱半径
T = 0.9           # 壁厚（内圆柱半径 R-T）
L = 22.0          # X 向长
W = 15.0          # Y 向宽
POST_D = 2.0      # 中心顶柱直径
POST_LEN = 3.5    # 顶柱下端 Z=-POST_LEN
FILLET = 0.3      # 顶面外圈倒圆
LEG_X = 9.0       # 卡扣腿截面中心 |X|
LEG_SX, LEG_SY = 1.0, 2.0   # 腿截面
LEG_BOTTOM = -2.5           # 腿底 Z
LEG_TOP = -0.5              # 腿顶插入帽体内部的 Z（在壳体材料内，见 log）
HOOK_X, HOOK_Y, HOOK_Z = 0.4, 2.0, 0.6   # 钩：外凸 × Y × Z
OUT_NAME = "T2_keycap.step"

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=OUT_NAME)
a = ap.parse_args()
out_dir = os.path.dirname(os.path.abspath(__file__))

zc = -(R - T)  # 圆柱轴线 Z
# 圆柱轴线平行于 Y：在 XZ 平面画圆后沿 Y 拉伸（两侧对称）
def ycyl(r, length):
    return (cq.Workplane("XZ", origin=(0, 0, 0)).center(0, zc).circle(r)
            .extrude(length / 2, both=True))
ring = ycyl(R, W + 4).cut(ycyl(R - T, W + 6))
clip = cq.Workplane("XY").box(L, W, 10.0).translate((0, 0, T + 1.0 - 5.0))  # Z -4.1..+5.9 覆盖上半弧
cap = ring.intersect(clip)
# 倒圆：顶面（外圆柱面）的 4 条边界边
cap = cap.faces(">Z").edges().fillet(FILLET)

# 中心顶柱：从壳体内部 Z=T/2 到 -POST_LEN
post = cq.Workplane("XY", origin=(0, 0, -POST_LEN)).circle(POST_D / 2).extrude(POST_LEN + T / 2)
cap = cap.union(post)
for s in (1, -1):
    leg = cq.Workplane("XY").box(LEG_SX, LEG_SY, LEG_TOP - LEG_BOTTOM, centered=(True, True, False)) \
            .translate((s * LEG_X, 0, LEG_BOTTOM))
    hook_cx = s * (LEG_X + LEG_SX / 2 + HOOK_X / 2)
    # 钩与腿重叠 0.01 以保证布尔融合（X 外沿仍为 LEG_X+0.5+0.4）
    hook = cq.Workplane("XY").box(HOOK_X + 0.01, HOOK_Y, HOOK_Z, centered=(True, True, False)) \
             .translate((hook_cx - s * 0.005, 0, LEG_BOTTOM))
    cap = cap.union(leg).union(hook)

solid = cap.val()
bb = solid.BoundingBox()
print("solids:", len(cap.solids().vals()), "valid:", solid.isValid())
print("bbox: X %.3f..%.3f Y %.3f..%.3f Z %.3f..%.3f" % (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))
print("volume: %.4f faces: %d" % (solid.Volume(), len(solid.Faces())))
assert len(cap.solids().vals()) == 1 and solid.isValid()
p = os.path.join(out_dir, a.out)
cq.exporters.export(cap, p)
print("exported", p)
