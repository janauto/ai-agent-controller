# -*- coding: utf-8 -*-
"""T3 收腰外壳（CadQuery 2.8.0）。坐标 = 装配坐标。
T4 复跑：python t3_shell.py --wall 1.6 --prefix T4
"""
import argparse, os
import cadquery as cq
# 仅放样用到底层 OCP：cq.Solid.makeLoft 不暴露参数化类型，默认（弦长）参数化会在
# Y≈63 处把内腔收到半宽 11.985 < 主板半宽 12，导致与主板干涉；改用向心参数化。
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.Approx import Approx_ParametrizationType

# ---------------- 命名参数 ----------------
WALL = 2.0
USB_W = 10.0     # X 向
USB_H = 4.0      # Z 向
# (Y, 宽X, 深Z)
SECTIONS = [(0, 46, 40), (30, 50, 44), (74, 30.8, 25.3), (100, 48, 42), (116, 40, 30)]
# 主板（装板检查用）
OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
HOLES = [(5, 14.5), (19, 14.5), (12, 72.5)]
HOLE_D, PCB_T = 2.2, 1.2
PCB_DX, PCB_DY, PCB_BOTTOM_Z = -12.0, 2.5, -0.6   # 按考题 T3 第 5 条
PREFIX = "T3"
LOFT_PARAM = "centripetal"   # 光滑放样的参数化：centripetal / chord(=CadQuery 默认)

ap = argparse.ArgumentParser()
ap.add_argument("--wall", type=float, default=WALL)
ap.add_argument("--prefix", default=PREFIX)
a = ap.parse_args()
wall = a.wall
out_dir = os.path.dirname(os.path.abspath(__file__))

def ellipse(y, w, d):
    # 截面法向 +Y，xDir=+X，因此局部 y 轴沿 Z；半轴 w/2 (X)、d/2 (Z)
    return cq.Wire.makeEllipse(w / 2, d / 2, cq.Vector(0, y, 0), cq.Vector(0, 1, 0), cq.Vector(1, 0, 0))

def smooth_loft(secs):
    """光滑（非直纹）放样，两端平面封口。"""
    if LOFT_PARAM == "chord":
        return cq.Solid.makeLoft([ellipse(*s) for s in secs], ruled=False)
    b = BRepOffsetAPI_ThruSections(True, False, 1e-6)   # isSolid=True, ruled=False
    for s in secs:
        b.AddWire(ellipse(*s).wrapped)
    b.CheckCompatibility(False)
    b.SetParType(Approx_ParametrizationType.Approx_Centripetal)
    b.Build()
    return cq.Solid(b.Shape())

outer = smooth_loft(SECTIONS)
inner_secs = []
for i, (y, w, d) in enumerate(SECTIONS):
    if i == 0:
        y = wall
    elif i == len(SECTIONS) - 1:
        y = SECTIONS[-1][0] - wall
    inner_secs.append((y, w - 2 * wall, d - 2 * wall))
inner = smooth_loft(inner_secs)
shell = cq.Workplane("XY").add(outer).cut(cq.Workplane("XY").add(inner))
usb = cq.Workplane("XY").box(USB_W, wall + 2.0, USB_H).translate((0, (wall + 2.0) / 2 - 1.0, 0))
shell = shell.cut(usb)
print("outer valid:", outer.isValid(), "inner valid:", inner.isValid(),
      "shell solids:", len(shell.solids().vals()))

BIG = 400
front = shell.intersect(cq.Workplane("XY").box(BIG, BIG, BIG / 2, centered=(True, True, False)))
back = shell.intersect(cq.Workplane("XY").box(BIG, BIG, BIG / 2, centered=(True, True, False))
                       .translate((0, 0, -BIG / 2)))

pcb = (cq.Workplane("XY").polyline(OUTLINE).close().extrude(PCB_T)
       .faces(">Z").workplane().pushPoints(HOLES).hole(HOLE_D)
       .translate((PCB_DX, PCB_DY, PCB_BOTTOM_Z))).val()
ok = True
for name, part in (("front", front), ("back", back)):
    sols = part.solids().vals()
    s = sols[0]
    bb = s.BoundingBox()
    iv = s.intersect(pcb).Volume()
    print("%s: solids=%d valid=%s vol=%.2f bbox X %.3f..%.3f Y %.3f..%.3f Z %.3f..%.3f pcb_inter=%.6f"
          % (name, len(sols), s.isValid(), s.Volume(), bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax, iv))
    ok = ok and len(sols) == 1 and s.isValid() and iv < 1e-9
    p = os.path.join(out_dir, "%s_%s.step" % (a.prefix, name))
    cq.exporters.export(cq.Workplane("XY").add(s), p)
    print("exported", p)
# 主板最窄处余量参考：Y=74 处内腔半宽
print("inner half width @Y74 =", (SECTIONS[2][1] - 2 * wall) / 2)
assert ok
