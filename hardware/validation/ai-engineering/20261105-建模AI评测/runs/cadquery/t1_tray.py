# -*- coding: utf-8 -*-
"""T1 主板托架（CadQuery 2.8.0）。坐标 = PCB DXF 坐标，主板底面 Z=0。
T4 复跑：python t1_tray.py --clearance 0.5 --wall 2.0 --out T4_tray.step
"""
import argparse, os, sys
import cadquery as cq

# ---------------- 命名参数 ----------------
CLEARANCE = 0.3      # 板框到侧墙内壁间隙
WALL = 1.6           # 侧墙厚
FLOOR = 1.6          # 底板厚
GAP = 4.0            # 板底到底板上表面距离
PCB_T = 1.2          # 板厚
OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
HOLES = [(5, 14.5), (19, 14.5), (12, 72.5)]
HOLE_D = 2.2         # 安装孔径
BOSS_D = 4.4         # 螺柱外径
BOSS_HOLE_D = 1.6    # 螺柱盲孔径
BOSS_HOLE_BOTTOM = -5.0  # 盲孔底 Z
USB_X = (7.0, 17.0)  # USB 开口 X 范围
OUT_NAME = "T1_tray.step"

ap = argparse.ArgumentParser()
ap.add_argument("--clearance", type=float, default=CLEARANCE)
ap.add_argument("--wall", type=float, default=WALL)
ap.add_argument("--out", default=OUT_NAME)
a = ap.parse_args()
clearance, wall = a.clearance, a.wall
out_dir = os.path.dirname(os.path.abspath(__file__))

z_bot = -(GAP + FLOOR)
base = cq.Workplane("XY").polyline(OUTLINE).close()
# 尖角偏移：kind="intersection" 为直线延长（不倒圆）
inner = base.offset2D(clearance, kind="intersection")
outer = base.offset2D(clearance + wall, kind="intersection")

# 外轮廓实体 Z z_bot..PCB_T
body = (cq.Workplane("XY", origin=(0, 0, z_bot)).polyline(OUTLINE).close()
        .offset2D(clearance + wall, kind="intersection").extrude(PCB_T - z_bot))
# 内腔 Z -GAP..PCB_T(+余量) -> 留下侧墙和底板
cavity = (cq.Workplane("XY", origin=(0, 0, -GAP)).polyline(OUTLINE).close()
          .offset2D(clearance, kind="intersection").extrude(PCB_T + GAP + 1.0))
body = body.cut(cavity)

# 螺柱 Z -GAP..0，略插入底板保证融合
bosses = (cq.Workplane("XY", origin=(0, 0, -GAP - 0.5)).pushPoints(HOLES)
          .circle(BOSS_D / 2).extrude(GAP + 0.5))
body = body.union(bosses)
# 盲孔 Z BOSS_HOLE_BOTTOM..0（向上多切出 0.5 只在空气里）
holes = (cq.Workplane("XY", origin=(0, 0, BOSS_HOLE_BOTTOM)).pushPoints(HOLES)
         .circle(BOSS_HOLE_D / 2).extrude(-BOSS_HOLE_BOTTOM + 0.5))
body = body.cut(holes)

# USB 开口：-Y 侧墙，X 7..17，Z -GAP..PCB_T，Y 方向贯穿墙厚（墙内侧是空腔）
y0 = -(clearance + wall) - 1.0
usb = cq.Workplane("XY").box(USB_X[1] - USB_X[0], 1.0 - y0, PCB_T + GAP, centered=False) \
        .translate((USB_X[0], y0, -GAP))
body = body.cut(usb)

solid = body.val()
# ---------------- 自检 ----------------
pcb = (cq.Workplane("XY").polyline(OUTLINE).close().extrude(PCB_T)
       .faces(">Z").workplane().pushPoints(HOLES).hole(HOLE_D))
inter = solid.intersect(pcb.val())
bb = solid.BoundingBox()
print("solids:", len(body.solids().vals()), "valid:", solid.isValid())
print("bbox: X %.3f..%.3f Y %.3f..%.3f Z %.3f..%.3f" % (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))
print("volume: %.3f  pcb_intersection_volume: %.6f" % (solid.Volume(), inter.Volume()))
assert len(body.solids().vals()) == 1 and solid.isValid()
p = os.path.join(out_dir, a.out)
cq.exporters.export(body, p)
print("exported", p)
