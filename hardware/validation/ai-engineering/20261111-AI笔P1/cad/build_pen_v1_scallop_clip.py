#!/usr/bin/env python3
"""AI 笔 P1 外壳与装配的参数化模型（FreeCAD Part）。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python build_pen.py
输入：../eda/pcb-plan.json（板框、器件位置）+ ../证据/pcb-导入后回读.json（焊盘包络）
输出：out/*.stl（每个零件）、out/AI笔P1-装配.step、out/AI笔P1.FCStd、out/parts.json、out/检查.json

坐标：X 沿笔身（笔尖 0 → 笔尾），Y 横向，Z 向上（拇指一侧）。单位 mm。
这是 P1 试制用的结构起点：尺寸按名义值建，未做打印公差验证。
"""
import json, math, sys
from pathlib import Path

sys.path.append("/Applications/FreeCAD.app/Contents/Resources/lib")
import FreeCAD as A
import Part, Mesh, MeshPart, Import

V = A.Vector
HERE = Path(__file__).resolve().parent
EDA = HERE.parent / "eda"
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(EDA))
import pcb_layout as LAY

# ── 主要参数 ─────────────────────────────────────────────
R = 7.0            # 外半径（Φ14）
WALL = 1.1
RB = R - WALL      # 内腔半径 5.9
L = 158.4          # 总长
X_NOSE = 22.0      # 笔尖与笔管的分界
X_CAP = 154.0      # 笔管与尾盖的分界
Z_TOP, Z_BOT = LAY.Z_TOP, LAY.Z_BOT
SC_X = 47.0        # 拇指弧/食指弧的中心
SC_R = 150.0       # 两道弧面的半径
SC_TOP, SC_BOT = 1.6, 1.0   # 最深处削去的深度
KEYS_TOP = {"L": 41.0, "R": 53.0}
KEYS_BOT = {"V": 39.0, "S": 55.0}
MIC_X = 31.5
PARAMS = {k: v for k, v in dict(R=R, WALL=WALL, RB=RB, L=L, X_NOSE=X_NOSE, X_CAP=X_CAP, SC_X=SC_X, SC_R=SC_R, SC_TOP=SC_TOP,
                                SC_BOT=SC_BOT, KEYS_TOP=KEYS_TOP, KEYS_BOT=KEYS_BOT, MIC_X=MIC_X).items()}

doc = A.newDocument("AIPEN_P1")
XAXIS = V(1, 0, 0)


def cyl_x(r, x0, x1):
    return Part.makeCylinder(r, x1 - x0, V(x0, 0, 0), XAXIS)


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def revolve_profile(pts):
    """XZ 半平面里的闭合折线绕 X 轴旋转成实体。"""
    w = Part.makePolygon([V(x, 0, z) for x, z in pts] + [V(pts[0][0], 0, pts[0][1])])
    return Part.Face(w).revolve(V(0, 0, 0), XAXIS, 360)


def ellipse_pts(r_base, length, x_base, x_from, n=48):
    """笔尖轮廓：半椭圆，底部在 x_base 处半径 r_base，长轴 length。"""
    pts = []
    for i in range(n + 1):
        x = x_from + (x_base - x_from) * i / n
        t = (x_base - x) / length
        pts.append((x, r_base * math.sqrt(max(0.0, 1 - t * t))))
    return pts


def stadium(cx, cy, lx, ly, z0, z1):
    """长圆孔（胶囊形），长轴沿 X。"""
    r = ly / 2
    s = box(cx - lx / 2 + r, cx + lx / 2 - r, cy - r, cy + r, z0, z1)
    for sx in (-1, 1):
        s = s.fuse(Part.makeCylinder(r, z1 - z0, V(cx + sx * (lx / 2 - r), cy, z0)))
    return s.removeSplitter()


def sc_depth(x, deepest):
    """弧面在 x 处削去的深度（<=0 表示没削到）。"""
    return deepest - (SC_R - math.sqrt(max(0.0, SC_R ** 2 - (x - SC_X) ** 2)))


def scallop(top, extra=0.0):
    """一道大半径圆柱面，用来削出拇指弧（顶）或食指弧（底）。extra 用于生成内腔的等厚限制面。"""
    z = (R - SC_TOP + SC_R) if top else -(R - SC_BOT + SC_R)
    return Part.makeCylinder(SC_R + extra, 60, V(SC_X, -30, z), V(0, 1, 0))


# ── 外形 ────────────────────────────────────────────────
nose_outer = revolve_profile(ellipse_pts(R, X_NOSE, X_NOSE, 0.0) + [(X_NOSE, 0.0)])
nose_inner = revolve_profile(ellipse_pts(R - 1.0, X_NOSE - 1.5, X_NOSE, 1.5) + [(X_NOSE, 0.0)])
body_outer = cyl_x(R, X_NOSE, L).cut(scallop(True)).cut(scallop(False))
cavity = cyl_x(RB, X_NOSE - 0.01, L - 0.9).cut(scallop(True, WALL)).cut(scallop(False, WALL))


def arc_tongue(x0, x1, top, half_w):
    ring = cyl_x(RB - 0.05, x0, x1).cut(cyl_x(RB - 0.65, x0 - 0.1, x1 + 0.1))
    keep = box(x0, x1, -half_w, half_w, 0.5, 8) if top else box(x0, x1, -half_w, half_w, -8, -0.5)
    return ring.common(keep)


# 笔尖（透光）：椭球壳 + 两片插进笔管的弧形舌
nose = nose_outer.cut(nose_inner).fuse(arc_tongue(X_NOSE - 0.2, X_NOSE + 3.5, True, 3.6)).fuse(arc_tongue(X_NOSE - 0.2, X_NOSE + 3.5, False, 3.0)).removeSplitter()

# 笔管：一根整管，内壁有托住板边的导轨
tube = body_outer.common(box(X_NOSE, X_CAP, -9, 9, -9, 9)).cut(cavity)
rails = []
for sy in (-1, 1):
    y0, y1 = sorted((sy * 4.6, sy * 6.2))
    rails.append(box(27.5, 150.0, y0, y1, Z_BOT - 0.7, Z_BOT - 0.05))      # 下导轨：托住板底边
    y0, y1 = sorted((sy * 4.65, sy * 6.2))
    rails.append(box(27.5, 59.5, y0, y1, Z_TOP + 0.05, Z_TOP + 0.6))       # 上导轨：只在没有电池的前段
rail_solid = rails[0]
for r_ in rails[1:]:
    rail_solid = rail_solid.fuse(r_)
tube = tube.fuse(rail_solid.common(cyl_x(R - 0.3, X_NOSE, X_CAP)).cut(cyl_x(0.01, 0, 1)))
# 麦克风声孔的导音柱：不伸到板面，留出推板的通道，声孔处贴泡棉密封
mic_boss = Part.makeCylinder(1.7, 6.0, V(MIC_X, 0, 0.2)).common(cyl_x(R - 0.3, 0, L))
tube = tube.fuse(mic_boss)
tube = tube.cut(Part.makeCylinder(0.6, 9, V(MIC_X, 0, 0.0)))
# 顶面两个胶囊键孔、底面两个
for x in KEYS_TOP.values():
    tube = tube.cut(stadium(x, 0, 7.0, 4.4, 2.5, 8))
for x in KEYS_BOT.values():
    tube = tube.cut(stadium(x, 0, 7.0, 4.4, -8, -3.5))
# 扬声器出音孔
for i in range(4):
    for sy in (-1.2, 1.2):
        tube = tube.cut(Part.makeCylinder(0.5, 4, V(138.6 + i * 2.2, sy, 4.5)))
# 电源拨动开关的侧窗、下载/复位针孔、充电灯孔
tube = tube.cut(box(126.6, 133.8, -8, -4.9, Z_TOP - 0.1, Z_TOP + 1.9))
for x in (LAY.P["SW6"][1], LAY.P["SW7"][1]):
    tube = tube.cut(Part.makeCylinder(0.65, 4, V(x, 0, -8)))
tube = tube.cut(Part.makeCylinder(0.7, 4, V(LAY.P["LED1"][1], LAY.P["LED1"][2], -8)))
tube = tube.removeSplitter()

# 尾盖 + 笔夹（“呆毛”）
cap = body_outer.common(box(X_CAP, L, -9, 9, -9, 9)).cut(cyl_x(RB, X_CAP - 0.01, L - 0.9))
usb_z = Z_TOP + 3.26 / 2
usb_hole = stadium(0, 0, 9.3, 3.5, 0, 3).copy()
usb_hole.rotate(V(0, 0, 0), V(0, 0, 1), 90)          # 长轴转到 Y
usb_hole.rotate(V(0, 0, 0), V(0, 1, 0), 90)          # 厚度方向转到 X
usb_hole.translate(V(L - 2.0, 0, usb_z))
cap = cap.cut(usb_hole)
cap = cap.fuse(arc_tongue(X_CAP - 3.5, X_CAP + 0.2, True, 3.6)).fuse(arc_tongue(X_CAP - 3.5, X_CAP + 0.2, False, 3.0))


def clip():
    """笔夹：XZ 面内一条从尾盖顶部升起、向前贴回笔身、末端上翘的曲线，沿 Y 拉伸 3.4 mm。"""
    ctrl = [(L - 1.2, 6.6), (L - 2.4, 8.4), (150.0, 9.15), (140.0, 8.95), (128.0, 8.3), (119.5, 7.75), (115.5, 8.0), (112.6, 9.3), (111.2, 10.9)]
    t = 0.62                                         # 半厚
    c = Part.BSplineCurve(); c.interpolate([V(x, 0, z) for x, z in ctrl])
    n = 60
    up, dn = [], []
    for i in range(n + 1):
        u = c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / n
        p, d = c.value(u), c.tangent(u)[0]
        nrm = V(-d.z, 0, d.x)
        if nrm.z < 0:
            nrm = nrm * -1
        k = t * (0.55 + 0.45 * math.sin(math.pi * min(1.0, i / (n * 0.9))))   # 末端收细
        if i > n * 0.9:
            k = t * max(0.35, 1 - (i - n * 0.9) / (n * 0.1) * 0.65) * 0.9
        up.append(p + nrm * k); dn.append(p - nrm * k)
    cu, cd = Part.BSplineCurve(), Part.BSplineCurve()
    cu.interpolate(up); cd.interpolate(dn)
    w = Part.Wire([cu.toShape(), Part.makeLine(up[-1], dn[-1]), cd.toShape().reversed() if False else cd.toShape(), Part.makeLine(dn[0], up[0])])
    f = Part.Face(w)
    f.translate(V(0, -1.7, 0))
    return f.extrude(V(0, 3.4, 0))


try:
    clip_solid = clip()
    cap = cap.fuse(clip_solid)
    CLIP_OK = True
except Exception as e:      # 曲线出问题时不让整套模型失败，但要如实报告
    CLIP_OK = False
    CLIP_ERR = str(e)
cap = cap.removeSplitter()


# ── 键帽 ────────────────────────────────────────────────
def keycap(x, top):
    """胶囊键帽：露出的键面 + 壳内挡边 + 顶杆。挡边按它覆盖范围内最“矮”的内壁定高，
    因为弧面让内壁高度沿笔身在变（只按键心取值会在靠弧心一端蹭到壳）。"""
    span = [x - 4.3, x, x + 4.3]
    if top:
        zo = R - max(0.0, sc_depth(x, SC_TOP))            # 键心处外表面高度
        zi = min(R - max(0.0, sc_depth(q, SC_TOP)) for q in span) - WALL
        sw_top = Z_TOP + 1.5
        c = stadium(x, 0, 6.7, 4.1, zi - 0.95, zo + 0.35)  # 键面高出表面 0.35
        c = c.fuse(stadium(x, 0, 8.6, 5.8, zi - 0.95, zi - 0.15))
        c = c.fuse(Part.makeCylinder(1.5, (zi - 0.95) - (sw_top + 0.05), V(x, 0, sw_top + 0.05)))
    else:
        zo = -(R - max(0.0, sc_depth(x, SC_BOT)))
        zi = max(-(R - max(0.0, sc_depth(q, SC_BOT))) for q in span) + WALL
        sw_top = Z_BOT - 1.5
        c = stadium(x, 0, 6.7, 4.1, zo - 0.35, zi + 0.8)
        c = c.fuse(stadium(x, 0, 8.6, 5.8, zi + 0.15, zi + 0.8))
        if sw_top - 0.05 > zi + 0.8:
            c = c.fuse(Part.makeCylinder(1.5, (sw_top - 0.05) - (zi + 0.8), V(x, 0, zi + 0.8)))
    return c.removeSplitter()


caps = {f"keycap_{n}": keycap(x, True) for n, x in KEYS_TOP.items()}
caps.update({f"keycap_{n}": keycap(x, False) for n, x in KEYS_BOT.items()})

# ── 电路板组件（占位体，用于干涉检查和展示）──────────────────
fps = LAY.load_footprints()
ol = LAY.OUTLINE
board = Part.Face(Part.makePolygon([V(x, y, Z_BOT) for x, y in ol] + [V(ol[0][0], ol[0][1], Z_BOT)])).extrude(V(0, 0, Z_TOP - Z_BOT))
comp_groups = {"chips": [], "passives": [], "switches": [], "connectors": []}
for ref, (layer, cx, cy, rot) in LAY.P.items():
    x0, x1, y0, y1 = LAY.envelope(ref, fps)
    h = LAY.height_of(ref)
    z0, z1 = (Z_TOP, Z_TOP + h) if layer == LAY.T else (Z_BOT - h, Z_BOT)
    s = box(x0, x1, y0, y1, z0, z1)
    if ref == "J1":                                    # USB 座：固定脚只占板面，金属壳 8.94 宽并伸进尾盖孔
        shell = stadium(0, 0, 8.94, 3.26, 0, 7.55).copy()      # USB-C 金属壳截面本身就是长圆形
        shell.rotate(V(0, 0, 0), V(0, 0, 1), 90)
        shell.rotate(V(0, 0, 0), V(0, 1, 0), 90)
        shell.translate(V(cx - 3.2, 0, Z_TOP + 1.63))
        s = box(x0, x1, y0, y1, Z_BOT - 0.6, Z_TOP + 0.1).fuse(shell)
    g = "chips" if ref[0] == "U" or ref.startswith("ANT") else "switches" if ref.startswith("SW") else "connectors" if ref[0] == "J" else "passives"
    comp_groups[g].append(s)


def fuse_all(shapes):
    s = shapes[0]
    for o in shapes[1:]:
        s = s.fuse(o)
    return s


comps = {k: fuse_all(v) for k, v in comp_groups.items() if v}
bx0, bx1, by0, by1 = LAY.ZONES["BATTERY"]
battery = box(bx0 + 0.6, bx1 - 3.6, -5.0, 5.0, Z_TOP + 0.1, Z_TOP + 4.1)             # 4.0×10×50 电芯
battery = battery.fuse(box(bx1 - 3.4, bx1 - 0.6, -4.5, 4.5, Z_TOP + 0.1, Z_TOP + 2.6))  # 保护板
mx0, mx1 = LAY.ZONES["MOTOR"][:2]
motor = Part.makeCylinder(4.0, 3.25, V((mx0 + mx1) / 2, 0, Z_TOP + 0.05))
sx0, sx1 = LAY.ZONES["SPEAKER"][:2]
speaker = box(sx0, sx1, -5.0, 5.0, Z_TOP + 0.05, Z_TOP + 3.55)

PARTS = [
    # 名称, 形体, 颜色, 是否打印件, 爆炸方向(x,y,z), 说明
    ("nose", nose, "#f2efe9", True, (-26, 0, 0), "笔尖 · 透光，状态灯从里面透出来"),
    ("tube", tube, "#e9e7e2", True, (0, 0, 0), "笔管 · 整根圆管，内壁有托板导轨"),
    ("tailcap", cap, "#2b2d31", True, (30, 0, 0), "尾盖 + 笔夹（呆毛）"),
    ("keycap_L", caps["keycap_L"], "#2b2d31", True, (0, 0, 16), "键帽 L"),
    ("keycap_R", caps["keycap_R"], "#2b2d31", True, (0, 0, 16), "键帽 R"),
    ("keycap_V", caps["keycap_V"], "#2b2d31", True, (0, -15, -9), "键帽 V"),
    ("keycap_S", caps["keycap_S"], "#2b2d31", True, (0, -15, -9), "键帽 S"),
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
report = {"params": PARAMS, "clip_ok": CLIP_OK, "valid": {}, "volume_mm3": {}, "interference_mm3": {}}
if not CLIP_OK:
    report["clip_error"] = CLIP_ERR
for name, shape, *_ in PARTS:
    report["valid"][name] = bool(shape.isValid())
    report["volume_mm3"][name] = round(shape.Volume, 2)
shell_names = ["nose", "tube", "tailcap", "keycap_L", "keycap_R", "keycap_V", "keycap_S"]
inner_names = ["pcb", "chips", "passives", "switches", "connectors", "battery", "motor", "speaker"]
shape_of = {p[0]: p[1] for p in PARTS}
for a in shell_names:
    for b in inner_names:
        try:
            v = shape_of[a].common(shape_of[b]).Volume
        except Exception as e:
            v = -1
        if v > 0.01 or v < 0:
            report["interference_mm3"][f"{a} × {b}"] = round(v, 3)
for i, a in enumerate(shell_names):
    for b in shell_names[i + 1:]:
        v = shape_of[a].common(shape_of[b]).Volume
        if v > 0.01:
            report["interference_mm3"][f"{a} × {b}"] = round(v, 3)
bb = tube.fuse(nose).fuse(cap).BoundBox
report["overall_mm"] = [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)]
printed = sum(report["volume_mm3"][n] for n in shell_names)
report["printed_volume_cm3"] = round(printed / 1000, 2)
for key in list(report["interference_mm3"]):
    a_, b_ = key.split(" × ")
    cb = shape_of[a_].common(shape_of[b_]).BoundBox
    report["interference_mm3"][key] = {"mm3": report["interference_mm3"][key], "bbox": [round(v, 2) for v in (cb.XMin, cb.XMax, cb.YMin, cb.YMax, cb.ZMin, cb.ZMax)]}
json.dump(report, open(OUT / "检查.json", "w"), ensure_ascii=False, indent=1)

# ── 导出 ────────────────────────────────────────────────
meta = []
objs = []
for name, shape, color, printable, explode, note in PARTS:
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    objs.append(o)
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.04, AngularDeflection=0.25, Relative=False)
    mesh.write(str(OUT / f"{name}.stl"))
    meta.append({"name": name, "file": f"{name}.stl", "color": color, "printable": printable, "explode": explode, "note": note, "triangles": mesh.CountFacets})
doc.recompute()
json.dump({"length": L, "radius": R, "parts": meta}, open(OUT / "parts.json", "w"), ensure_ascii=False, indent=1)
Import.export(objs, str(OUT / "AI笔P1-装配.step"))
doc.saveAs(str(OUT / "AI笔P1.FCStd"))
print(json.dumps(report, ensure_ascii=False, indent=1))
