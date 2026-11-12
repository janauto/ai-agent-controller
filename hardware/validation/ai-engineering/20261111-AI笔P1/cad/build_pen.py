#!/usr/bin/env python3
"""AI 笔 P1 外壳与装配的参数化模型（FreeCAD Part）· 第二版外形。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python build_pen.py
输入：../eda/pcb_layout.py（板框、器件位置）+ 回读的焊盘包络
输出：out/*.stl、out/AI笔P1-装配.step、out/AI笔P1.FCStd、out/parts.json、out/检查.json

设计语言（用户 2026-11-12 指定参考 Apple Pencil 的气质，不照搬其造型）：
  · 一根纯白圆杆，没有长缝、没有笔夹；
  · 22 mm 长的锥形笔尖，正中伸出一小段可以写字的笔芯；
  · 顶面通长一道 6.9 mm 宽的平面：防滚、给拇指方向感，两个胶囊键、状态灯、麦克风孔、出音孔都落在这道平面上。
第一版（弧面 + 笔夹）保留在 build_pen_v1_scallop_clip.py。
坐标：X 沿笔身（笔尖端面 0 → 笔尾），Y 横向，Z 向上（拇指一侧）。单位 mm。
这是 P1 试制的结构起点：名义尺寸，未做打印公差和手感验证。
"""
import json, math, sys
from pathlib import Path

sys.path.append("/Applications/FreeCAD.app/Contents/Resources/lib")
import FreeCAD as A
import Part, MeshPart, Import

V = A.Vector
HERE = Path(__file__).resolve().parent
EDA = HERE.parent / "eda"
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(EDA))
import pcb_layout as LAY

# ── 主要参数 ─────────────────────────────────────────────
R = 7.0                # 外半径（Φ14）
WALL = 1.1
RB = R - WALL          # 内腔半径 5.9
L = 158.4              # 笔尖端面到笔尾
X_NOSE = 22.0          # 锥尖长度，也是笔尖与笔管的分界
X_CAP = 154.0          # 笔管与尾盖的分界
R_TIP = 2.0            # 锥尖端面半径
NOSE_EXP = 0.7         # 锥面母线指数：1 是直锥，越小越鼓
FLAT_Z = 6.1           # 顶部平面高度（平面宽 2*sqrt(R²-FLAT_Z²) ≈ 6.9）
Z_TOP, Z_BOT = LAY.Z_TOP, LAY.Z_BOT
KEYS_TOP = {"L": LAY.P["SW1"][1], "R": LAY.P["SW2"][1]}
KEYS_BOT = {"V": LAY.P["SW3"][1], "S": LAY.P["SW4"][1]}
MIC_X = LAY.P["U6"][1] - 0.78     # 麦克风声孔：器件中心往笔尖 0.78 mm（转了 180°）
LED_X = LAY.P["LED2"][1]
# 笔芯组件
REFILL_TIP_OUT = 3.0   # 笔头露出端面的长度
REFILL_TIP_LEN = 9.0   # 金属笔头长度（Φ2.3）
REFILL_END = 16.5      # 塑料管尾端位置
REFILL_D = 3.0
PLUNGER = (14.0, 20.4) # 滑块
MAGNET = (17.1, 20.1)  # Φ2×3 磁铁，正对板底的霍尔 U8
PARAMS = dict(R=R, WALL=WALL, L=L, X_NOSE=X_NOSE, X_CAP=X_CAP, R_TIP=R_TIP, FLAT_Z=FLAT_Z, KEYS_TOP=KEYS_TOP, KEYS_BOT=KEYS_BOT,
              MIC_X=MIC_X, LED_X=LED_X, refill_len=REFILL_END + REFILL_TIP_OUT, hall_x=LAY.P["U8"][1])

doc = A.newDocument("AIPEN_P1")
XAXIS = V(1, 0, 0)


def cyl_x(r, x0, x1, y=0.0, z=0.0):
    return Part.makeCylinder(r, x1 - x0, V(x0, y, z), XAXIS)


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def revolve_profile(pts):
    w = Part.makePolygon([V(x, 0, z) for x, z in pts] + [V(pts[0][0], 0, pts[0][1])])
    return Part.Face(w).revolve(V(0, 0, 0), XAXIS, 360)


def nose_r(x):
    return R_TIP + (R - R_TIP) * (max(0.0, x) / X_NOSE) ** NOSE_EXP


def stadium(cx, cy, lx, ly, z0, z1):
    r = ly / 2
    s = box(cx - lx / 2 + r, cx + lx / 2 - r, cy - r, cy + r, z0, z1)
    for sx in (-1, 1):
        s = s.fuse(Part.makeCylinder(r, z1 - z0, V(cx + sx * (lx / 2 - r), cy, z0)))
    return s.removeSplitter()


def fuse_all(shapes):
    s = shapes[0]
    for o in shapes[1:]:
        s = s.fuse(o)
    return s


FLAT_CUT = box(-10, L + 10, -10, 10, FLAT_Z, 20)            # 顶部平面以上全部削掉
CAV_CUT = box(-10, L + 10, -10, 10, FLAT_Z - WALL, 20)      # 内腔相应压低，保持壁厚

# ── 笔尖 ────────────────────────────────────────────────
N = 60
prof = [(X_NOSE * i / N, nose_r(X_NOSE * i / N)) for i in range(N + 1)]
nose_outer = revolve_profile(prof + [(X_NOSE, 0.0), (0.0, 0.0)]).cut(FLAT_CUT)
X_SOLID = 9.0                                               # 这之前是实心的，只留笔芯孔
inner = [(X_SOLID + (X_NOSE - X_SOLID) * i / N, nose_r(X_SOLID + (X_NOSE - X_SOLID) * i / N) - 1.0) for i in range(N + 1)]
nose_inner = revolve_profile(inner + [(X_NOSE, 0.0), (X_SOLID, 0.0)]).cut(CAV_CUT)
nose = nose_outer.cut(nose_inner)
# 笔头孔 Φ2.6，笔芯管孔 Φ3.3；6.0 处的台阶挡住笔芯不往外掉
nose = nose.cut(cyl_x(1.3, -1, 6.0)).cut(cyl_x(REFILL_D / 2 + 0.15, 6.0, X_SOLID + 0.1))


def arc_tongue(x0, x1, half_w):
    ring = cyl_x(RB - 0.05, x0, x1).cut(cyl_x(RB - 0.65, x0 - 0.1, x1 + 0.1))
    return ring.common(box(x0, x1, -half_w, half_w, -8, -0.5))


nose = nose.fuse(arc_tongue(X_NOSE - 0.2, X_NOSE + 3.5, 3.0))
# 顶面那片舌：内腔在这里是平顶，所以用一块平板舌
nose = nose.fuse(box(X_NOSE - 0.2, X_NOSE + 3.5, -2.6, 2.6, FLAT_Z - WALL - 0.7, FLAT_Z - WALL - 0.05)).removeSplitter()

# ── 笔芯组件：笔芯、滑块、磁铁、硅胶垫、挡板 ─────────────────
refill = cyl_x(1.15, -REFILL_TIP_OUT + 0.6, REFILL_TIP_LEN - REFILL_TIP_OUT).fuse(
    Part.makeCone(0.35, 1.15, 0.6, V(-REFILL_TIP_OUT, 0, 0), XAXIS)).fuse(
    cyl_x(REFILL_D / 2, REFILL_TIP_LEN - REFILL_TIP_OUT, REFILL_END)).removeSplitter()
px0, px1 = PLUNGER
plunger = box(px0, px1 - 0.2, -1.5, 1.5, -1.4, 1.6).fuse(box(px1 - 2.6, px1, -1.5, 1.5, 0.2, 3.4))   # 后上方的“肩”去顶硅胶垫
plunger = plunger.cut(cyl_x(REFILL_D / 2 + 0.05, px0 - 0.1, REFILL_END)).cut(cyl_x(1.03, MAGNET[0], MAGNET[1] + 0.2, z=-0.3))
magnet = cyl_x(1.0, MAGNET[0], MAGNET[1], z=-0.3)
pad = cyl_x(1.5, px1, px1 + 1.0, z=1.8)                                                      # 硅胶垫：当弹簧用
stop = box(px1 + 1.0, X_NOSE - 0.25, -3.2, 3.2, 0.2, FLAT_Z - WALL - 0.8).common(cyl_x(nose_r(px1 + 1.0) - 1.05, px1 + 1.0, X_NOSE))

# ── 笔管 ────────────────────────────────────────────────
body_outer = cyl_x(R, X_NOSE, L).cut(FLAT_CUT)
cavity = cyl_x(RB, X_NOSE - 0.01, L - 0.9).cut(CAV_CUT)
tube = body_outer.common(box(X_NOSE, X_CAP, -9, 9, -9, 9)).cut(cavity)
rails = []
for sy in (-1, 1):
    y0, y1 = sorted((sy * 4.6, sy * 6.2))
    rails.append(box(27.5, 150.0, y0, y1, Z_BOT - 0.7, Z_BOT - 0.05))      # 下导轨：托住板底边
    y0, y1 = sorted((sy * 4.65, sy * 6.2))
    rails.append(box(36.5, 59.5, y0, y1, Z_TOP + 0.05, Z_TOP + 0.6))       # 上导轨：只在没有电池、也没有靠边器件的一段
tube = tube.fuse(fuse_all(rails).common(cyl_x(R - 0.3, X_NOSE, X_CAP)))
# 麦克风导音柱：不伸到板面，声孔处贴泡棉密封
tube = tube.fuse(Part.makeCylinder(1.7, FLAT_Z - 0.3 - 0.2, V(MIC_X, 0, 0.2))).cut(Part.makeCylinder(0.6, 9, V(MIC_X, 0, 0.0)))
for x in KEYS_TOP.values():
    tube = tube.cut(stadium(x, 0, 7.0, 4.4, 2.5, 8))
for x in KEYS_BOT.values():
    tube = tube.cut(stadium(x, 0, 7.0, 4.4, -8, -3.5))
tube = tube.cut(Part.makeCylinder(0.6, 3, V(LED_X, 0, 4.5)))                 # 状态灯小孔（后面塞一小段导光柱）
for i in range(4):
    for sy in (-1.2, 1.2):
        tube = tube.cut(Part.makeCylinder(0.5, 4, V(138.6 + i * 2.2, sy, 4.5)))
tube = tube.cut(box(126.6, 133.8, -8, -4.9, Z_TOP - 0.1, Z_TOP + 1.9))      # 电源拨动开关侧窗
for x in (LAY.P["SW6"][1], LAY.P["SW7"][1]):
    tube = tube.cut(Part.makeCylinder(0.65, 4, V(x, 0, -8)))                 # 下载 / 复位针孔
tube = tube.cut(Part.makeCylinder(0.7, 4, V(LAY.P["LED1"][1], LAY.P["LED1"][2], -8)))   # 充电灯孔
tube = tube.removeSplitter()

# ── 尾盖（不带笔夹）──────────────────────────────────────
cap = body_outer.common(box(X_CAP, L, -9, 9, -9, 9)).cut(cyl_x(RB, X_CAP - 0.01, L - 0.9).cut(CAV_CUT))
usb_z = Z_TOP + 3.26 / 2
usb_hole = stadium(0, 0, 9.3, 3.5, 0, 3).copy()
usb_hole.rotate(V(0, 0, 0), V(0, 0, 1), 90)
usb_hole.rotate(V(0, 0, 0), V(0, 1, 0), 90)
usb_hole.translate(V(L - 2.0, 0, usb_z))
cap = cap.cut(usb_hole).fuse(arc_tongue(X_CAP - 3.5, X_CAP + 0.2, 3.0))
cap = cap.fuse(box(X_CAP - 3.5, X_CAP + 0.2, -2.6, 2.6, FLAT_Z - WALL - 0.7, FLAT_Z - WALL - 0.05)).removeSplitter()


# ── 键帽 ────────────────────────────────────────────────
def keycap(x, top):
    if top:                                             # 落在平面上，比平面高 0.15
        zo, zi, sw_top = FLAT_Z, FLAT_Z - WALL, Z_TOP + 1.5
        c = stadium(x, 0, 6.7, 4.1, zi - 0.95, zo + 0.15)
        c = c.fuse(stadium(x, 0, 8.6, 5.8, zi - 0.95, zi - 0.15))
        c = c.fuse(Part.makeCylinder(1.5, (zi - 0.95) - (sw_top + 0.05), V(x, 0, sw_top + 0.05)))
    else:                                               # 底面是圆柱面，键面跟着圆柱走
        zi, sw_top = -RB, Z_BOT - 1.5
        c = stadium(x, 0, 6.7, 4.1, -R - 1, zi + 0.85).common(cyl_x(R + 0.15, x - 5, x + 5))
        c = c.fuse(stadium(x, 0, 8.6, 5.8, zi + 0.2, zi + 0.85).common(cyl_x(RB - 0.1, x - 6, x + 6)))
        if sw_top - 0.05 > zi + 0.85:
            c = c.fuse(Part.makeCylinder(1.5, (sw_top - 0.05) - (zi + 0.85), V(x, 0, zi + 0.85)))
    return c.removeSplitter()


caps = {f"keycap_{n}": keycap(x, True) for n, x in KEYS_TOP.items()}
caps.update({f"keycap_{n}": keycap(x, False) for n, x in KEYS_BOT.items()})

# ── 电路板组件（占位体）────────────────────────────────────
fps = LAY.load_footprints()
ol = LAY.OUTLINE
board = Part.Face(Part.makePolygon([V(x, y, Z_BOT) for x, y in ol] + [V(ol[0][0], ol[0][1], Z_BOT)])).extrude(V(0, 0, Z_TOP - Z_BOT))
board = board.cut(Part.makeCylinder(0.45, 2, V(MIC_X, 0, Z_BOT - 0.5)))
groups = {"chips": [], "passives": [], "switches": [], "connectors": []}
for ref, (layer, cx, cy, rot) in LAY.P.items():
    x0, x1, y0, y1 = LAY.envelope(ref, fps)
    h = LAY.height_of(ref)
    z0, z1 = (Z_TOP, Z_TOP + h) if layer == LAY.T else (Z_BOT - h, Z_BOT)
    s = box(x0, x1, y0, y1, z0, z1)
    if ref == "J1":                                    # USB 座：固定脚只占板面，金属壳截面是长圆形并伸进尾盖孔
        shell = stadium(0, 0, 8.94, 3.26, 0, 7.55).copy()
        shell.rotate(V(0, 0, 0), V(0, 0, 1), 90)
        shell.rotate(V(0, 0, 0), V(0, 1, 0), 90)
        shell.translate(V(cx - 3.2, 0, Z_TOP + 1.63))
        s = box(x0, x1, y0, y1, Z_BOT - 0.6, Z_TOP + 0.1).fuse(shell)
    g = "chips" if ref[0] == "U" or ref.startswith("ANT") else "switches" if ref.startswith("SW") else "connectors" if ref[0] == "J" else "passives"
    groups[g].append(s)
comps = {k: fuse_all(v) for k, v in groups.items() if v}
bx0, bx1 = LAY.ZONES["BATTERY"][:2]
battery = box(bx0 + 0.6, bx1 - 3.6, -5.0, 5.0, Z_TOP + 0.1, Z_TOP + 4.1).fuse(box(bx1 - 3.4, bx1 - 0.6, -4.5, 4.5, Z_TOP + 0.1, Z_TOP + 2.6))
mx0, mx1 = LAY.ZONES["MOTOR"][:2]
motor = Part.makeCylinder(4.0, 3.25, V((mx0 + mx1) / 2, 0, Z_TOP + 0.05))
sx0, sx1 = LAY.ZONES["SPEAKER"][:2]
speaker = box(sx0, sx1, -5.0, 5.0, Z_TOP + 0.05, Z_TOP + 3.55)

WHITE, KEY = "#f1f0ec", "#dcdad4"
PARTS = [
    # 名称, 形体, 颜色, 是否打印件, 爆炸方向, 说明
    ("nose", nose, "#f6f4ee", True, (-30, 0, 0), "锥形笔尖（半透明白），笔芯从正中穿出"),
    ("tube", tube, WHITE, True, (0, 0, 0), "笔管 · 整根圆管，顶面一道平面"),
    ("tailcap", cap, WHITE, True, (26, 0, 0), "尾盖 · USB-C 居中"),
    ("keycap_L", caps["keycap_L"], KEY, True, (0, 0, 15), "键帽 L"),
    ("keycap_R", caps["keycap_R"], KEY, True, (0, 0, 15), "键帽 R"),
    ("keycap_V", caps["keycap_V"], KEY, True, (0, -15, -9), "键帽 V"),
    ("keycap_S", caps["keycap_S"], KEY, True, (0, -15, -9), "键帽 S"),
    ("plunger", plunger, "#8a8d93", True, (-12, 0, 14), "滑块：夹住笔芯尾端，里面嵌磁铁"),
    ("stop", stop, "#8a8d93", True, (-6, 0, 20), "挡板：顶住硅胶垫，把写字的力传给笔尖壳"),
    ("refill", refill, "#3b3d42", False, (-48, 0, 0), "笔芯：塑料管圆珠笔芯剪到 19.5 mm"),
    ("magnet", magnet, "#b9bcc2", False, (-12, 0, 8), "磁铁 Φ2×3"),
    ("pad", pad, "#d98e5a", False, (-9, 0, 24), "硅胶垫 Φ3×1：当弹簧用"),
    ("pcb", board, "#1f6f4a", False, (0, 0, -34), "主板 145.4×10×1.0"),
    ("chips", comps["chips"], "#1b1b1d", False, (0, 0, -34), "芯片"),
    ("passives", comps["passives"], "#8a7a5c", False, (0, 0, -34), "阻容"),
    ("switches", comps["switches"], "#c9c9c9", False, (0, 0, -34), "按键/开关"),
    ("connectors", comps["connectors"], "#b8b8b8", False, (0, 0, -34), "USB-C / 焊盘"),
    ("battery", battery, "#9aa3ad", False, (0, 0, -34), "电池 401050"),
    ("motor", motor, "#c0a060", False, (0, 0, -34), "振动马达 Φ8"),
    ("speaker", speaker, "#3a3a3d", False, (0, 0, -34), "扬声器 1510"),
]

# ── 检查 ────────────────────────────────────────────────
report = {"params": PARAMS, "valid": {}, "volume_mm3": {}, "interference_mm3": {}}
shape_of = {p[0]: p[1] for p in PARTS}
for name, shape, *_ in PARTS:
    report["valid"][name] = bool(shape.isValid())
    report["volume_mm3"][name] = round(shape.Volume, 2)
names = list(shape_of)
BOARD_ASSY = {"pcb", "chips", "passives", "switches", "connectors", "battery", "motor", "speaker"}
for i, a in enumerate(names):
    for b in names[i + 1:]:
        if a in BOARD_ASSY and b in BOARD_ASSY:
            continue                                   # 板上器件彼此的间距由 pcb_layout.py 检查
        try:
            c = shape_of[a].common(shape_of[b])
            v = c.Volume
        except Exception:
            v, c = -1, None
        if v > 0.01 or v < 0:
            bb = c.BoundBox if c else None
            report["interference_mm3"][f"{a} × {b}"] = {"mm3": round(v, 3), "bbox": [round(q, 2) for q in (bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax)] if bb else None}
bb = tube.fuse(nose).fuse(cap).BoundBox
report["overall_mm"] = [round(bb.XLength + REFILL_TIP_OUT, 2), round(bb.YLength, 2), round(bb.ZLength, 2)]
printed = [p[0] for p in PARTS if p[3]]
report["printed_parts"] = printed
report["printed_volume_cm3"] = round(sum(report["volume_mm3"][n] for n in printed) / 1000, 2)
report["flat_width_mm"] = round(2 * math.sqrt(R * R - FLAT_Z * FLAT_Z), 2)
json.dump(report, open(OUT / "检查.json", "w"), ensure_ascii=False, indent=1)

# ── 导出 ────────────────────────────────────────────────
meta, objs = [], []
for name, shape, color, printable, explode, note in PARTS:
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    objs.append(o)
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.03, AngularDeflection=0.2, Relative=False)
    mesh.write(str(OUT / f"{name}.stl"))
    meta.append({"name": name, "file": f"{name}.stl", "color": color, "printable": printable, "explode": explode, "note": note, "triangles": mesh.CountFacets})
doc.recompute()
json.dump({"length": L, "radius": R, "tip_out": REFILL_TIP_OUT, "led_x": LED_X, "flat_z": FLAT_Z, "parts": meta}, open(OUT / "parts.json", "w"), ensure_ascii=False, indent=1)
Import.export(objs, str(OUT / "AI笔P1-装配.step"))
doc.saveAs(str(OUT / "AI笔P1.FCStd"))
print(json.dumps({k: report[k] for k in ("valid", "interference_mm3", "overall_mm", "printed_volume_cm3", "flat_width_mm")}, ensure_ascii=False, indent=1))
