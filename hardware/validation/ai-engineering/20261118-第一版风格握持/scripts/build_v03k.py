"""第一版（PACK V0.3）外形不动、只改键位的 MD：头顶 L/R 不变，V/S 挪到背面；四颗 SKHLAJA010 已焊杜邦线（侧推式键座）。

用户 2026-11-18：「按照第一版的原型来，只改变按键布局，不改变形态」「这个圈起来的按键放在背面，台面上的按键不变」「按这个做」。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python build_v03k.py [--bt 1.6|1.2]
输入：20261029-pack-v03-printable/ 的 source-rings.json（外形截面）、layout-v03.json（板框、孔、天线、负载占位）、key-contours.json（顶键外形），
      docs/engineering/项目档案/20261116-外观优化约束清单/E24-R7两面器件包络.json（E24R7 真实两面器件）。
外壳由同一份截面重新放样（与 build_shell.py 同算法），所以外形和第一版打印件一致；改动只有：
  正面 V/S 开口、摆臂、顶杆不再做（正面自然补平）；后壳开 V/S 键孔并加键座柱；顶键键板换成 SKHLAJA010 侧推式键座；
  主板按 E24R7 真实器件和板厚；线束按杜邦线（两根一组，按 φ2.2 包络）重走，L/R 线从 +X 板边绕到 B 面焊盘 J5/J6。
坐标同 V0.3：Y 长轴向上，+Z 前壳一侧，−Z 后壳（背面）。主板 B 面 Z −7.4 由后壳支架托住，板厚变化只抬 A 面。
"""
from pathlib import Path
import sys, json, math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part, MeshPart   # noqa: E402
import numpy as np                     # noqa: E402

HERE = Path(__file__).resolve().parent; TASK = HERE.parent
P0 = TASK.parent / '20261029-pack-v03-printable'
REPO = HERE.parents[4]
BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else 1.6
TAG = f'BT{BT:.1f}'
OUTD = TASK / 'out' / 'md' / TAG
for d in ('print', 'step'):
    (OUTD / d).mkdir(parents=True, exist_ok=True)
V = A.Vector
D = json.loads((P0 / 'layout-v03.json').read_text()); bs = D['boards']
ENV = json.loads((REPO / 'docs/engineering/项目档案/20261116-外观优化约束清单/E24-R7两面器件包络.json').read_text())
KC = json.loads((P0 / 'key-contours.json').read_text())
B_FACE = -7.4; A_FACE = B_FACE + BT

# ------------------------------------------------------------------ 叠层（与 E1-A MD R1 同一套，s 沿键面外法线，键面 0）
SW = dict(W=6.0, D=3.5, H_body=3.5, H_tot=4.3, stem_w=3.0, stem_d=1.5, pitch=6.5, travel=0.25, lead_len=3.5)
GAP, STOP = 0.05, 0.30
S_IN = -1.8                   # 键孔周围壁局部减到 1.8（第一版壁厚 2.2）
S_FL = S_IN - 0.8             # 翻边背面
S_PL = S_FL - 0.4             # 压柱端
S_STEM = S_PL - GAP           # 按杆顶
S_MF = S_STEM - SW['H_tot']   # 开关安装面 = 键座板正面
PT = 1.2                      # 开关下面键座板厚
S_PB = S_MF - PT
S_POST = S_MF + STOP          # 止挡框端面
TAIL_TRIM, TAIL_RAW = 2.5, 3.6     # 板背以外：剪过脚 0.8+焊点半径+线半径 / 没剪 1.9+…（焊点 φ2.0、线 φ1.4 为假设）
LEAD_R = 1.0                       # 引脚沾了焊锡按 φ2.0 包络（用户：「引脚可能会沾一些焊锡」）
SLOT_W = 2 * LEAD_R + 0.4          # 键座开口槽 2.4（原 1.6），焊锡包络单边留 0.2
SLOT_BACK = LEAD_R + 0.2           # 槽从引脚中心再往里开 1.2（原 0.45），沾锡的脚也能推到位
# 背键止挡：四根 1×1 细柱打印太脆（用户装配时反馈）→ 改成一圈止挡框，和翻边连成一个杯。
# 框外 11.8×8.5、圆角 1.9：整圈落在翻边轮廓（12×10、圆角 2.5）以内——打印不悬空，也碰不到后壳翻边坑的圆角；
#   w 向只到 ±4.25（键座板 ±4.2 以外本来就压不到）——S 键那边离扬声器前腔顶墙才有余量
#   （第一稿圆角 1.0 四角伸出翻边、擦后壳坑角；第二稿 w ±4.6 离前腔顶墙只剩 0.04）；
# 框内 8.9×5.9（让开沾锡引脚包络 ±4.25、键座背墙 −2.45、卡舌 +2.75，各留 ≥0.2）；壁厚 u 1.45、w 1.3、角上约 1.28
FRAME_OUT = (5.9, 4.25, 1.9)       # 半宽 u、半宽 w、圆角
FRAME_IN = (4.45, 2.95, 0.3)
CAP_BACK = dict(hu=5.0, hw=4.0, r=1.5)     # 背键露出面 10×8（u 沿 X、w 沿 Y）
BACK = dict(V=(0.0, 58.0), S=(0.0, 42.5))  # 背键中心（用户确认 V58；S 由 41 上移到 42.5 让开扬声器前腔顶墙 Y37.2）
WIRE_D = 2.2                               # 两根 φ1.4 杜邦线一组的圆包络

log = {}


def L(k, v):
    log[k] = v; print(k, v, flush=True)


# ------------------------------------------------------------------ 外壳：与 build_shell.py 同算法重新放样
src = json.loads((P0 / 'source-rings.json').read_text()); rings = src['rings']; ys = src['ys']


def bwire(points):
    c = Part.BSplineCurve(); c.interpolate(Points=[V(*p) for p in points], PeriodicFlag=True); return Part.Wire(c.toShape())


outer = Part.makeLoft([bwire(r) for r in rings], True, True)
inner = []
for y, r in zip(ys, rings):
    if y < 2 or y > 108.1:
        continue
    zmin = min(p[2] for p in r); zmax = max(p[2] for p in r); cz = (zmin + zmax) / 2
    rx = (max(p[0] for p in r) - min(p[0] for p in r)) / 2; rz = (zmax - zmin) / 2
    slope = .2 * min(1, max(0, (y - 92) / (103.7 - 92))); rr = []
    for x, yy, z in r:
        nz = cz + (z - cz) * (rz - 2.2) / rz; ny = yy + slope * (z - nz)
        if y == 108.1:
            ny -= .5
        rr.append([x * (rx - 2.2) / rx, ny, nz])
    inner.append(rr)
cavity = Part.makeLoft([bwire(r) for r in inner], True, True)
shell = outer.cut(cavity)
L('shell', dict(outer_valid=outer.isValid(), shell_valid=shell.isValid(), volume=round(shell.Volume, 1)))

doc = A.newDocument('PACK_V03K')
objs, meta = {}, {}


def box(w, h, t, x, y, z):
    return Part.makeBox(w, h, t, V(x, y, z))


def union(ss):
    s = ss[0]
    for o in ss[1:]:
        s = s.fuse(o)
    return s.removeSplitter()


def xf(s, o):
    T = o['matrix']; c = o['center']
    m = A.Matrix(T[0][0], T[0][1], T[0][2], c[0], T[1][0], T[1][1], T[1][2], c[1], T[2][0], T[2][1], T[2][2], c[2], 0, 0, 0, 1)
    s = s.copy(); s.transformShape(m); return s


def placed(o, expand=0):
    w, h, t = o.get('body_mm', o.get('size'))
    return xf(box(w + 2 * expand, h + 2 * expand, t + 2 * expand, -w / 2 - expand, -h / 2 - expand, -t / 2 - expand), o)


def add(name, shape, label, group, color, printable=False, note='', material='PETG / PLA trial', explode=None):
    o = doc.addObject('Part::Feature', name); o.Label = label; o.Shape = shape
    objs[name] = o
    meta[name] = dict(id=name, label=label, group=group, color=color, printable=printable, material=material, note=note, explode=explode or [0, 0, 0])
    return shape


def cyl_between(a, b, r):
    a, b = V(*a), V(*b); v = b - a; return Part.makeCylinder(r, v.Length, a, v.normalize())


def pathrod(points, r):
    return union([cyl_between(a, b, r) for a, b in zip(points, points[1:])] + [Part.makeSphere(r, V(*p)) for p in points[1:-1]])


def rectpoly(points, z, t):
    return Part.Face(Part.makePolygon([V(x, y, z) for x, y in points] + [V(*points[0], z)])).extrude(V(0, 0, t))


class Frame:
    def __init__(self, o, u, w, n):
        self.o, self.u, self.w, self.n = (np.asarray(a, float) for a in (o, u, w, n))

    def p(self, uu, ww, ss):
        return self.o + uu * self.u + ww * self.w + ss * self.n

    def place(self, s):
        u, w, n, o = self.u, self.w, self.n, self.o
        m = A.Matrix(u[0], w[0], n[0], o[0], u[1], w[1], n[1], o[1], u[2], w[2], n[2], o[2], 0, 0, 0, 1)
        s = s.copy(); s.transformShape(m); return s


def rrect_face(hu, hw, r, s):
    r = min(r, hu - 1e-3, hw - 1e-3)
    pts = []
    for cx, cy, a0 in ((hu - r, hw - r, 0), (-hu + r, hw - r, 90), (-hu + r, -hw + r, 180), (hu - r, -hw + r, 270)):
        for k in range(7):
            a = math.radians(a0 + 15 * k); pts.append(V(cx + r * math.cos(a), cy + r * math.sin(a), s))
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def lprism(fr, cu, cw, hu, hw, r, s0, s1):
    f = rrect_face(hu, hw, r, s0); f.translate(V(cu, cw, 0)); return fr.place(f.extrude(V(0, 0, s1 - s0)))


def lbox(fr, u0, u1, w0, w1, s0, s1):
    return fr.place(Part.makeBox(u1 - u0, w1 - w0, s1 - s0, V(u0, w0, s0)))


def lcyl(fr, cu, cw, r, s0, s1):
    return fr.place(Part.makeCylinder(r, s1 - s0, V(cu, cw, s0), V(0, 0, 1)))


# ------------------------------------------------------------------ 主板（E24R7 板框、孔、真实两面器件）
g = lambda bx, by: (bx - 12.0, by + 2.5)
poly = [g(*p) for p in ENV['outline']]
pcb = rectpoly(poly, B_FACE, BT)
for h in D['mounting_holes']:
    pcb = pcb.cut(Part.makeCylinder(h['diameter'] / 2, 5, V(*h['center'], -12)))
mic_port = list(g(*ENV['holes']['mic_0p5'][0]))
pcb = pcb.cut(Part.makeCylinder(.4, 5, V(*mic_port, -12)))
add('MAIN_PCB', pcb, f'E24R7 主板 {BT}', 'pcb', '#16866e', False, 'E24R7 板框；B 面 Z −7.4 由后壳支架托住', 'FR4')
comps = []
for ref, c in ENV['components'].items():
    x0, y0, x1, y1 = c['bbox_xy']; (X0, Y0), (X1, Y1) = g(x0, y0), g(x1, y1); h = c['height_mm']
    z0, z1 = (A_FACE, A_FACE + h) if c['side'] == 'A' else (B_FACE - h, B_FACE)
    if min(abs(X1 - X0), abs(Y1 - Y0), h) < 0.02:
        L('skip_env', ref); continue                 # 包络退化（尺寸为 0）的跳过并记录
    comps.append(box(abs(X1 - X0), abs(Y1 - Y0), z1 - z0, min(X0, X1), min(Y0, Y1), z0))
add('MAIN_PARTS', union(comps) if len(comps) < 2 else Part.makeCompound(comps), 'E24R7 两面器件包络', 'electronics', '#31464b', False, 'STEP 名义模型探测的包络', 'Electronic envelope')
PADS = {'J5': [(18.001, 75.301), (21.001, 75.301)], 'J6': [(21.100, 66.599), (21.100, 69.601)],
        'J7': [(21.199, 59.700), (21.199, 56.700)], 'J8': [(4.501, 41.001), (4.501, 38.001)]}
joints = []
for nm, ps in PADS.items():
    for bx, by in ps:
        X, Y = g(bx, by); joints.append(Part.makeCylinder(1.0, 2.0, V(X, Y, B_FACE - 2.0)))
add('PAD_JOINTS', Part.makeCompound(joints), 'J5–J8 焊盘上的焊点与线根（φ2 × 2 高）', 'wires', '#c88845', False, '用户已焊好；按包络核')
for p in D['unselected_load_envelopes']:
    add(p['ref'], placed(p), p['ref'] + ' 占位', 'loads', p['color'], False, '沿用第一版占位')

# ------------------------------------------------------------------ 后壳支架（同第一版）+ +X 侧导轨开缺口给 J5/J6 的线
railL = box(1.3, 64, 1.5, -12, 14, -9.2).cut(box(4, 8, 5, -13, 67, -12)).cut(box(4, 6, 5, -13.5, 76, -12))
railR = box(1.3, 64, 1.5, 10.7, 14, -9.2).cut(box(4, 16, 5, 9.5, 64, -12))
frame = union([railL, railR] + [box(24, 2.4, 1.5, -12, y - 1.2, -9.2) for y in [17, 47, 75.0]])
for h in D['mounting_holes']:
    x, y = h['center']; post = Part.makeCylinder(2.6, 16, V(x, y, -23)).common(outer)
    frame = frame.fuse(post).cut(Part.makeCylinder(.8, 17, V(x, y, -21.5)))
frame = frame.cut(box(28, 90, 10, -14, 10, -7.7)).removeSplitter()
saddle = union([box(14, 10, 1.6, -7, 1.5, -12.7), box(1.8, 9, 3.5, -6.7, 2, -11.1), box(1.8, 9, 3.5, 4.9, 2, -11.1), box(13.4, 1.2, 3.5, -6.7, 10.2, -11.1), box(13.4, .8, 3.5, -6.7, 1.7, -11.1)])
saddle = saddle.cut(box(8.7, 2, 2.95, -4.35, 1, -10.925))
for x in [-7, 7]:
    saddle = saddle.fuse(box(3, 8, 1.6, x - 1.5, 10, -12.7)).cut(Part.makeCylinder(1.15, 3, V(x, 17, -13)))
guide = box(11.5, 6, 4, -17, 68, -11.8)
guide = guide.cut(Part.makeCylinder(.9, 11, V(-18, 71, -9.8), V(1, 0, 0))).cut(Part.makeCylinder(.6, 4, V(*mic_port, -10.2), V(0, 0, 1))).common(outer)
add('MIC_DUCT_LOWER', guide.common(box(30, 10, 10, -25, 66, -19.8)), '麦克风声道下盖', 'acoustic', '#559bb2', True, '同第一版')
add('MIC_DUCT_UPPER', guide.common(box(30, 10, 2, -25, 66, -9.8)), '麦克风声道上盖', 'acoustic', '#76afbd', True, '同第一版')
tray = union([box(23.4, 43.2, 1.2, -11.7, 7.4, -3.8), box(1.2, 43.2, 6.4, -11.7, 7.4, -2.6), box(1.2, 43.2, 6.4, 10.5, 7.4, -2.6),
              box(23.4, 1.2, 6.4, -11.7, 7.4, -2.6), box(23.4, 1.2, 6.4, -11.7, 49.4, -2.6)])
for y in [16, 46]:
    for x in [-14.2, 11.7]:
        tray = tray.fuse(box(2.5, 3, 1.2, x, y, -3.8))
add('BAT_TRAY', tray.cut(box(2.6, 2, 3, -1.3, 49, 0)).removeSplitter(), '电池托架', 'structure', '#a5b1aa', True, '同第一版')

# ------------------------------------------------------------------ 头顶 L/R：键帽 + 偏置传力件同第一版；键板换成 SKHLAJA010 侧推式键座
SWREF = {p['ref']: p for p in D['components']}
arms, keyholes, top = [], [], {}
for key, ref, k, x in [('left', 'SW1', 'KEY_L', -6.5), ('right', 'SW2', 'KEY_R', 6.5)]:
    b = bs[k]; T = b['matrix']
    fr = Frame(b['center'], [T[0][0], T[1][0], T[2][0]], [T[0][1], T[1][1], T[2][1]], [T[0][2], T[1][2], T[2][2]])
    kd = KC[key]; n = V(*kd['normal'])
    c = Part.BSplineCurve(); c.interpolate(Points=[V(*v) for v in kd['contour']], PeriodicFlag=True)
    face = Part.Face(Part.Wire(c.toShape())); cap = face.extrude(n * 2); cap.translate(n * (-.9))
    keyholes.append(face.extrude(n * (-7)))
    x0, z0 = kd['center'][0], kd['center'][2]
    corners = [V(x0 - 3, 107.72 - .2 * z0, z0), V(x0 + 3, 107.72 - .2 * z0, z0), V(x + 3, 107.72 - .2 * 14, 14), V(x - 3, 107.72 - .2 * 14, 14)]
    beam = Part.Face(Part.makePolygon(corners + [corners[0]])).extrude(V(0, -4, 0))
    beam = beam.cut(placed(SWREF[ref], .28), 1e-5).cut(placed(b, .3), 1e-5)
    pad = xf(box(3, 3, .8, -1.5, -1.5, 2.0), b)          # 压脚：板坐标 n 2.0–2.8
    stalk = cyl_between([x0, 107.0 - .2 * z0, z0], [x0, kd['center'][1] - .5, z0], 1.5)
    # 开关：按杆顶在 n = 2.0 − 0.05（压脚下 0.05），安装面 n = 1.95 − 4.3
    n_stem = 2.0 - GAP; n_mf = n_stem - SW['H_tot']; n_pb = n_mf - PT
    body = lbox(fr, -3.0, 3.0, -1.75, 1.75, n_mf, n_mf + SW['H_body'])
    beam = beam.cut(lbox(fr, -3.4, 3.4, -2.2, 2.2, n_mf - 0.1, n_stem + 0.05), 1e-5).fuse(pad)
    arm = cap.fuse(beam).fuse(stalk).removeSplitter(); arms.append(arm)
    add('KEY_' + key.upper() + '_LINK', arm, ('L' if key == 'left' else 'R') + ' 键帽与偏置传力件（同第一版）', 'keys', '#d5ac58', True,
        '外形、位置同第一版；压脚下改配 SKHLAJA010', explode=[-8 if key == 'left' else 8, 22, 12])
    top[k] = dict(fr=fr, n_mf=n_mf, n_pb=n_pb, n_stem=n_stem)

# ------------------------------------------------------------------ 键座零件（侧推式定位框）
def seat_plate(fr, s_mf, open_dir, hu=6.5, hw=4.6, ears=None, name=''):
    """在 fr 帧里：板 s_mf−PT…s_mf，两条开口槽（u=±3.25）朝 open_dir（+1/−1 沿 w）开到板边，
    背墙在另一侧、两端挡块、卡舌在开口侧。ears=[(cu,cw)] 螺钉耳（φ1.6 先导孔对 M2，耳厚同板）。"""
    s0 = s_mf - PT
    pl = lbox(fr, -hu, hu, -hw, hw, s0, s_mf)
    if ears:
        for cu, cw in ears:
            pl = pl.fuse(lprism(fr, cu, cw, 2.4, 2.4, 1.2, s0, s_mf))
    for sg in (-1, 1):
        u = sg * SW['pitch'] / 2
        w0, w1 = (-SLOT_BACK, hw + 0.5) if open_dir > 0 else (-hw - 0.5, SLOT_BACK)
        pl = pl.cut(lbox(fr, u - SLOT_W / 2, u + SLOT_W / 2, w0, w1, s0 - 0.5, s_mf + 0.5))
    iw = SW['D'] / 2 + 0.1
    if open_dir < 0:
        back = lbox(fr, -3.3, 3.3, iw, iw + 0.6, s_mf, s_mf + 1.2)
    else:
        back = lbox(fr, -3.3, 3.3, -iw - 0.6, -iw, s_mf, s_mf + 1.2)
    stops = []
    for sg in (-1, 1):
        a, b_ = (LEAD_R + 0.3, iw) if open_dir < 0 else (-iw, -LEAD_R - 0.3)    # 挡块让开沾锡的脚（离包络 0.3）
        stops.append(lbox(fr, sg * 3.1 if sg > 0 else -3.7, 3.7 if sg > 0 else -3.1, a, b_, s_mf, s_mf + 1.0))
    tab_w = (-iw - 0.9, -iw - 0.15) if open_dir < 0 else (iw + 0.15, iw + 0.9)
    tab = lbox(fr, -1.6, 1.6, tab_w[0], tab_w[1], s_mf, s_mf + 0.7)
    pl = pl.fuse(back).fuse(stops[0]).fuse(stops[1]).fuse(tab)
    if ears:
        for cu, cw in ears:
            pl = pl.cut(lcyl(fr, cu, cw, 1.1, s0 - 1, s_mf + 1))      # M2 过孔
    return pl.removeSplitter()


def switch_env(fr, s_mf, tail):
    body = lbox(fr, -3.0, 3.0, -1.75, 1.75, s_mf, s_mf + SW['H_body'])
    stem = lbox(fr, -SW['stem_w'] / 2, SW['stem_w'] / 2, -SW['stem_d'] / 2, SW['stem_d'] / 2, s_mf + SW['H_body'] - 0.01, s_mf + SW['H_tot'])
    leads = [lbox(fr, sg * 3.25 - LEAD_R, sg * 3.25 + LEAD_R, -LEAD_R, LEAD_R, s_mf - PT - 0.8, s_mf + 1.0) for sg in (-1, 1)]   # 引脚连焊锡 φ2.0
    tails = [lbox(fr, sg * 3.25 - LEAD_R, sg * 3.25 + LEAD_R, -LEAD_R, LEAD_R, s_mf - PT - tail, s_mf - PT) for sg in (-1, 1)]
    return union([body, stem] + leads), Part.makeCompound(tails)


# 顶键键座：并进前壳（与第一版板托同样的做法），开口朝 +w（世界 −Z，前壳敞口一侧），从里面用镊子推进
top_seats = []
for k in ('KEY_L', 'KEY_R'):
    t = top[k]; fr = t['fr']
    seat = seat_plate(fr, t['n_mf'], +1, hu=5.6, hw=4.2)
    c = bs[k]['center']
    bosses = union([box(2.4, 3.5, 24, c[0] + sg * 6.2 - 1.2, c[1] - 1.75 - 2.4, t['fr'].p(0, 0, t['n_pb'])[2] - 0.5).common(outer) for sg in (-1, 1)])
    sw_, tail = switch_env(fr, t['n_mf'], TAIL_RAW)
    top_seats.append((k, seat, bosses))
    add('SW_' + k[-1] + '_SKHLAJA010', sw_, f'SW {k[-1]} SKHLAJA010（已焊线）', 'switch', '#2f333a', False, '按杆顶离压脚 0.05', 'ALPS SKHLAJA010')
    add('TAIL_' + k[-1], tail, f'{k[-1]} 脚尾 + 焊点 + 线根包络（按没剪脚算）', 'wires', '#c88845', False, '焊点 φ2.0、线 φ1.4 为假设')

# 背键 V/S：后壳外表面找点 + 差分法线
def surf_back(x, y, e=1.5):
    def hit(xx, yy):
        ln = Part.makeLine(V(xx, yy, -60), V(xx, yy, 0)); sec = outer.section(ln)
        return np.array(min((v.Point for v in sec.Vertexes), key=lambda p: p.z), float)
    c = hit(x, y); tx = hit(x + e, y) - hit(x - e, y); ty = hit(x, y + e) - hit(x, y - e)
    n = np.cross(tx, ty); n = n if n[2] < 0 else -n; n /= np.linalg.norm(n)
    u = np.array([1.0, 0, 0]); u -= (u @ n) * n; u /= np.linalg.norm(u)
    return Frame(c, u, np.cross(n, u), n)


back = {}
for nm, (x, y) in BACK.items():
    fr = surf_back(x, y)
    if fr.w[1] < 0:
        fr = Frame(fr.o, -fr.u, -fr.w, fr.n)
    back[nm] = fr
L('back_frames', {k: dict(o=[round(float(v), 2) for v in f.o], n=[round(float(v), 3) for v in f.n]) for k, f in back.items()})
back_parts = {}
for nm, fr in back.items():
    cap_body = lprism(fr, 0, 0, CAP_BACK['hu'], CAP_BACK['hw'], CAP_BACK['r'], S_IN, 3.0).common(outer)
    flange = lprism(fr, 0, 0, CAP_BACK['hu'] + 1.0, CAP_BACK['hw'] + 1.0, CAP_BACK['r'] + 1.0, S_FL, S_IN)
    if nm == 'S':    # S 翻边朝 −Y（扬声器前腔顶墙那侧）原来只离 0.05：这一侧翻边收 0.3（仍压住孔边 0.55）
        flange = flange.cut(lbox(fr, -10, 10, -10, -(CAP_BACK['hw'] + 0.7), S_FL - 0.1, S_IN + 0.1))
    plunger = lprism(fr, 0, 0, 1.2, 1.2, 0.4, S_PL, S_FL + 0.01)
    stop_frame = lprism(fr, 0, 0, *FRAME_OUT, S_POST, S_FL + 0.01).cut(lprism(fr, 0, 0, *FRAME_IN, S_POST - 1.0, S_FL + 0.02))
    cap = union([cap_body, flange, plunger, stop_frame])
    open_dir = +1 if nm == 'V' else -1          # V 的槽朝 +Y 开（线去 J7），S 朝 −Y 开（线去 J8）
    ears = [(-8.6, 0.0), (8.6, 0.0)]
    seat = seat_plate(fr, S_MF, open_dir, hw=4.2, ears=ears)
    sw_, tail = switch_env(fr, S_MF, TAIL_RAW)
    _, tail_t = switch_env(fr, S_MF, TAIL_TRIM)
    hole = lprism(fr, 0, 0, CAP_BACK['hu'] + 0.15, CAP_BACK['hw'] + 0.15, CAP_BACK['r'] + 0.15, -4.0, 3.0)
    recess = lprism(fr, 0, 0, CAP_BACK['hu'] + 1.3, CAP_BACK['hw'] + 1.3, CAP_BACK['r'] + 1.3, -7.0, S_IN)   # 翻边坐的平面（壁局部 1.8）
    bosses = []
    for cu, cw in ears:
        bosses.append(lcyl(fr, cu, cw, 2.2, S_MF - 0.0, -0.5).common(outer).cut(lcyl(fr, cu, cw, 0.8, S_MF - 1, -1.2)))
    screws = [lcyl(fr, cu, cw, 0.95, S_MF - PT - 0.1 + 0.0, S_MF - PT + 5.0 - 0.1).fuse(lcyl(fr, cu, cw, 1.9, S_MF - PT - 1.4, S_MF - PT)) for cu, cw in ears]
    back_parts[nm] = dict(cap=cap, seat=seat, sw=sw_, tail=tail, tail_t=tail_t, hole=hole, recess=recess, bosses=bosses, screws=screws, fr=fr)
    add('KEY_' + nm + '_BACK', cap, f'{nm} 背键键帽（翻边 + 压柱 + 止挡框）', 'keys', '#c0c5bb', True, '键面随后壳外表面；叠层同 E1-A MD R1', explode=list(fr.n * 10))
    add('SEAT_' + nm, seat, f'{nm} 背键键座板（侧推式，M2×5 ×2）', 'keys', '#d9c9a8', True, '开关下面 1.2 厚；槽朝' + ('+Y' if open_dir > 0 else '−Y') + '开', explode=list(-fr.n * 8))
    add('SW_' + nm + '_SKHLAJA010', sw_, f'SW {nm} SKHLAJA010（已焊线）', 'switch', '#2f333a', False, '', 'ALPS SKHLAJA010')
    if nm == 'V':          # V 背后空间只够剪过脚的开关：装配里按剪过脚建模，没剪脚的另核
        add('TAIL_V', tail_t, 'V 脚尾 + 焊点 + 线根包络（要求剪脚：板背外 0.8）', 'wires', '#c88845', False, '没剪脚的包络另存 TAIL_V_RAW 做核对')
        add('TAIL_V_RAW', tail, 'V 脚尾包络（没剪脚，仅核对用）', 'rf', '#c88845', False, '不进装配')
    else:
        add('TAIL_' + nm, tail, f'{nm} 脚尾 + 焊点 + 线根包络（按没剪脚算）', 'wires', '#c88845', False, '焊点 φ2.0、线 φ1.4 为假设')
    for i, s in enumerate(screws):
        add(f'M2x5_{nm}_{i + 1}', s, 'M2×5 自攻（键座）', 'fasteners', '#7e898e', False, '', 'Steel')

# ------------------------------------------------------------------ 外壳开孔与分壳
case = shell
for h in keyholes:
    case = case.cut(h, 1e-5)
case = case.cut(box(14, 1.3, 8, -7, -.1, -13.45), 1e-5).cut(box(10.0, 5, 3.6, -5, -.1, -11.25), 1e-5)
case = case.cut(Part.makeCylinder(1.1, 12, V(-22, 71, -9.8), V(1, 0, 0)), 1e-5)
for nm, bp in back_parts.items():
    case = case.cut(bp['hole'], 1e-5).cut(bp['recess'], 1e-5)
rear = case.common(box(100, 150, 50, -50, -10, -50)); front = case.common(box(100, 150, 50, -50, -10, 0))
rear = rear.fuse(frame).fuse(saddle).cut(box(11.9, 6.4, 4.4, -17.2, 67.8, -12), 1e-5)
for y in [16, 46]:
    for x in [-14.2, 12.4]:
        rear = rear.fuse(box(1.8, 3, 19, x, y, -23).common(outer))
baffle = box(22.4, 16.4, 11, -11.2, 20.8, -23).cut(box(18, 12, 13, -9, 23, -25)).cut(box(20.6, 14.6, 5, -10.3, 21.7, -15.4)).common(outer)
rear = rear.fuse(baffle, 1e-5)
for x in [-6.4, -3.2, 0, 3.2, 6.4]:
    for y in [25.8, 29, 32.2]:
        rear = rear.cut(Part.makeCylinder(.9, 15, V(x, y, -26)), 1e-5)
add('SPK_GASKET', box(20, 14, .4, -10, 22, -15.4).cut(box(18, 12, 1, -9, 23, -15.6)), '扬声器前腔密封垫', 'acoustic', '#354651', False, '同第一版', 'Closed-cell foam')
for x, y in [(-14, 22), (14, 22), (-13.8, 55), (13.8, 55)]:
    post = Part.makeCylinder(2.3, 15.2, V(x, y, -23)).common(outer)
    rear = rear.fuse(post).cut(Part.makeCylinder(.8, 7.7 if y == 55 else 12, V(x, y, -13.2 if y == 55 else -17.5)))
    foot = Part.makeCylinder(2.3, 8, V(x, y, -5.8)); bridge = box(8, 4.6, 2.5, x - 8 if x < 0 else x, y - 2.3, 0)
    front = front.fuse(foot).fuse(bridge.common(outer)).cut(Part.makeCylinder(1.1, 25, V(x, y, -6))).cut(Part.makeCylinder(2.2, 20, V(x, y, 1.5)))
for nm, bp in back_parts.items():
    for b_ in bp['bosses']:
        rear = rear.fuse(b_, 1e-5)
    for cu, cw in ((-8.6, 0.0), (8.6, 0.0)):
        rear = rear.cut(lcyl(bp['fr'], cu, cw, 0.8, S_MF - 1, -1.2), 1e-5)
for k, seat, bosses in top_seats:
    front = front.fuse(seat, 1e-5).fuse(bosses, 1e-5)
for k in ('KEY_L', 'KEY_R'):
    front = front.cut(objs['SW_' + k[-1] + '_SKHLAJA010'].Shape, 1e-5)
    # 焊点按 φ2.0 后，脚尾包络外下角碰到头部内壁约 0.16 mm³：前壳让出脚尾包络（局部浅坑），并记下那里剩下的壁厚
    tl = objs['TAIL_' + k[-1]].Shape
    front = front.cut(tl, 1e-5)
    L('tail_wall_' + k[-1], round(tl.distToShape(outer.Shells[0])[0], 2))
for a in arms:
    front = front.cut(a, 1e-5); rear = rear.cut(a, 1e-5)
for h in keyholes:
    front = front.cut(h, 1e-5)
front = front.cut(rear, 1e-5)
for x, z, y in [(-8.5, 8, 106.4), (8.5, -10, 109.9)]:
    gd = Part.makeCylinder(2.5, 1.7, V(x, y, z), V(0, 1, 0)).cut(Part.makeCylinder(1.75, 2, V(x, y - .1, z), V(0, 1, 0)))
    rib = box(14.5, 1.2, 1.6, -23 if x < 0 else 8.5, y + .2, z - .8).common(outer)
    fixed = gd.fuse(rib, 1e-5).cut(Part.makeCylinder(1.75, 3, V(x, y - .2, z), V(0, 1, 0)))
    if z > 0:
        front = front.fuse(fixed, 1e-5)
    else:
        rear = rear.fuse(fixed, 1e-5)
for name in ('KEY_LEFT_LINK', 'KEY_RIGHT_LINK'):
    for ph in (0, .25, .5, .75, 1):
        mv = objs[name].Shape.copy(); mv.translate(V(0, -.35 * ph, 0))
        front = front.cut(mv, 1e-5); rear = rear.cut(mv, 1e-5)
for nm, bp in back_parts.items():
    for ph in (0, .5, 1):
        mv = bp['cap'].copy(); mv.translate(V(*(-bp['fr'].n * STOP * ph)))
        rear = rear.cut(mv.common(box(100, 150, 50, -50, -10, -50)).copy() if False else mv, 1e-5)

# ------------------------------------------------------------------ 线束（杜邦线两根一组 φ2.2 包络）
def top_z(x, y):
    """内腔前壁内表面的高度（线芯贴着它走，嵌进壁里的槽深 = 线束半径，剩余壁厚 ≥0.8）。"""
    sec = cavity.section(Part.makeLine(V(x, y, -2), V(x, y, 40)))
    return max(v.Point.z for v in sec.Vertexes)


def follow(xy, margin=0.3, step=1.0):
    out = []
    for (x0, y0), (x1, y1) in zip(xy, xy[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        for i in range(n):
            t = i / n; x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            out.append([round(x, 3), round(y, 3), round(top_z(x, y) - margin, 3)])
    x, y = xy[-1]; out.append([x, y, round(top_z(x, y) - margin, 3)])
    return out


WP = {
    # L 走 −X 侧：顺前壁内侧下到颈部，Y79.5 绕过 −X 板边，再从板背 Z −10.2（低于所有 B 面器件）横穿到 J5
    'WIRE_L': [[-6.5, 95.0, 12.2]] + follow([(-4.5, 93.5), (-4.0, 89.0), (-4.2, 86.0), (-6.0, 83.2), (-9.2, 79.8)], margin=0.7)
              + [[-11.6, 79.6, -0.6], [-13.1, 79.5, -3.5], [-13.1, 79.5, -7.0], [-12.2, 79.4, -8.8], [-11.0, 79.3, -10.2], [6.0, 79.1, -10.2], [7.5, 78.4, -9.0]],
    # R 走 +X 侧：Y77.2 绕过 +X 板边，从 Y75 支承带下面钻过去到 J6
    'WIRE_R': [[6.5, 95.6, 12.2]] + follow([(4.5, 93.5), (4.0, 89.0), (4.2, 86.0), (6.0, 83.2), (9.2, 79.6)], margin=0.7)
              + [[11.4, 77.9, -0.6], [13.1, 77.2, -3.5], [13.1, 77.2, -7.0], [12.2, 77.0, -8.6], [11.4, 76.6, -10.4], [11.0, 73.2, -10.6],
                 [9.6, 71.0, -9.0], [9.1, 70.6, -8.8]],
    'WIRE_V': [[-3.25, 56.8, -10.3], [3.25, 57.4, -10.2], [9.2, 60.7, -9.6]],
    'WIRE_S': [[3.25, 41.4, -10.4], [-3.25, 41.2, -10.2], [-7.5, 41.0, -9.6]],
    'WIRE_BAT': [[0, 49.6, 1], [0, 51.8, 1], [-7.5, 53, 1], [-7.5, 57, -1.8]],
    'WIRE_SPK': [[10.6, 29, -13], [10.6, 38, -11], [8, 40, -10.5], [8, 51.7, -10.5], [12.8, 51.7, -10.5], [12.8, 51.7, -1.5], [0, 51.7, -1.5], [0, 56, -1.5]],
    'WIRE_MOTOR': [[5.6, 23, 8], [12.5, 26, 6], [12.5, 51.8, 5], [7.5, 56, -1.5]],
}
for nm, pts in WP.items():
    r = WIRE_D / 2 if nm in ('WIRE_L', 'WIRE_R', 'WIRE_V', 'WIRE_S') else 0.6
    add(nm, pathrod(pts, r), nm + f' 线束包络 φ{2 * r:.1f}', 'wires', '#c88845', False, '杜邦线两根一组按 φ2.2；电池/扬声器/马达同第一版')
for nm, pts in WP.items():
    r = (WIRE_D / 2 + 0.3) if nm in ('WIRE_L', 'WIRE_R', 'WIRE_V', 'WIRE_S') else 0.9
    ch = pathrod(pts, r); front = front.cut(ch, 1e-5); rear = rear.cut(ch, 1e-5)

add('FRONT_SHELL', front, '前壳（外形同第一版；正面不开 V/S 口；顶键键座一体）', 'housing', '#c8c8b9', True, '顶键键座侧推口朝壳内敞口一侧', explode=[0, 0, 55])
add('REAR_SHELL', rear, '后壳（外形同第一版；背面 V/S 键孔与键座柱）', 'housing', '#909e92', True, '键孔周围壁局部 1.8', explode=[0, 0, -38])
for i, h in enumerate(D['mounting_holes']):
    x, y = h['center']
    add('PCB_SCREW_' + str(i + 1), Part.makeCylinder(.95, 6, V(x, y, A_FACE - 6)).fuse(Part.makeCylinder(1.9, 1.4, V(x, y, A_FACE))), 'M2×6 主板螺钉', 'fasteners', '#7e898e', False, '', 'Steel')
for i, (x, y) in enumerate([(-14, 22), (14, 22), (-13.8, 55), (13.8, 55)]):
    add('CASE_SCREW_' + str(i + 1), Part.makeCylinder(.95, 14 if y == 55 else 16, V(x, y, -12.5 if y == 55 else -14.5)).fuse(Part.makeCylinder(1.9, 1.4, V(x, y, 1.5))),
        ('M2×14' if y == 55 else 'M2×16') + ' 壳体螺钉', 'fasteners', '#7e898e', False, '', 'Steel')
add('RF_ANTENNA', placed(D['antenna']), '天线保守体（外部导体要 ≥15）', 'rf', '#da7646', False, '')

doc.recompute()
fc = OUTD / f'PACK_V03K_{TAG}.FCStd'; doc.saveAs(str(fc))
rep = dict(tag=TAG, board_thickness=BT, stack=dict(S_IN=S_IN, S_FL=S_FL, S_PL=S_PL, S_STEM=S_STEM, S_MF=S_MF, S_PB=S_PB, S_POST=S_POST, PT=PT),
           back_keys={k: dict(o=[round(float(v), 3) for v in f.o], u=[round(float(v), 4) for v in f.u], w=[round(float(v), 4) for v in f.w], n=[round(float(v), 4) for v in f.n]) for k, f in back.items()},
           top_keys={k: dict(n_mf=round(t['n_mf'], 3), n_stem=round(t['n_stem'], 3),
                             o=[round(float(v), 4) for v in t['fr'].o], u=[round(float(v), 4) for v in t['fr'].u],
                             w=[round(float(v), 4) for v in t['fr'].w], n=[round(float(v), 4) for v in t['fr'].n]) for k, t in top.items()},
           wire_paths={k: [[round(float(c), 3) for c in pt] for pt in v] for k, v in WP.items()},
           parts={}, log=log)
for nm, o in objs.items():
    s = o.Shape; bb = s.BoundBox
    rep['parts'][nm] = dict(valid=s.isValid(), solids=len(s.Solids), volume=round(s.Volume, 2), bbox=[round(v, 2) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)],
                            printable=meta[nm]['printable'], label=meta[nm]['label'], group=meta[nm]['group'])
    if meta[nm]['printable']:
        m = MeshPart.meshFromShape(Shape=s, LinearDeflection=.05, AngularDeflection=.25, Relative=False); m.write(str(OUTD / 'print' / (nm + '.stl')))
        Part.export([o], str(OUTD / 'step' / (nm + '.step')))
Part.export([o for nm, o in objs.items() if meta[nm]['group'] not in ('rf',)], str(OUTD / f'PACK_V03K_{TAG}_assembly.step'))
(OUTD / 'build_report.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
(OUTD / 'part_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
print('done', fc, flush=True)
