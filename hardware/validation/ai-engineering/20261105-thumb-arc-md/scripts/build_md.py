"""Thumb-Arc MD-R1 整套结构生成脚本（FreeCAD 自带 Python，无界面）。
用法: FreeCAD.app/Contents/Resources/bin/python scripts/build_md.py <任务目录>
输出: out/ThumbArc_MD_R1.FCStd、out/step/*.step、out/build-report.json、out/mesh-preview.json
全部尺寸 mm。坐标见 md_common.py。脚本是可重建的设计源，参数在 PARAM 中。"""
import sys, os, json, math, time, hashlib
TASK = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(TASK, 'scripts'))
from md_common import *
import Import, Mesh

t_start = time.time()
# MD_PRINT=1：3D 打印手板版，所有配合按打印单边间隙放大（SLA/MJF 取 0.15–0.25/边），输出到 out_print/
PRINT = os.environ.get('MD_PRINT') == '1'
FIT = {  # 设计值 → 打印值（单位 mm）
    'tongue_band': 0.95 if PRINT else 0.85,      # 止口舌外侧到外表面距离；槽为 0.80 → 单边 0.15（设计 0.05）
    'groove_depth': 1.8 if PRINT else 1.6,       # 槽深（舌高 1.5）→ 轴向 0.3（设计 0.1）
    'key_gap': 0.25 if PRINT else 0.15,          # 键帽与壳孔单边间隙
    'hinge_r': 0.55 if PRINT else 0.6, 'hinge_seat_r': 0.78 if PRINT else 0.7,
    'board_slot': (-0.12, 1.32) if PRINT else (-0.05, 1.25),   # 夹板槽 Z 范围（板 0..1.2）
    'pin_r': 0.93 if PRINT else 1.0,             # 穿板 Ø2.2 孔的销
    'ear_hole_r': 0.98 if PRINT else 0.85,       # 装配耳孔（白壳销 r0.8）
    'pocket_add': 0.2 if PRINT else 0.1,         # 开关口袋单边余量
    'pusher_r': 0.88 if PRINT else 0.95,         # 复位顶杆（导向孔 r1.05）
}
OUT = os.path.join(TASK, 'out_print' if PRINT else 'out'); os.makedirs(os.path.join(OUT, 'step'), exist_ok=True)
log = []
def note(*a):
    s = ' '.join(str(x) for x in a); print(s); log.append(s)

def bb(s):
    try:
        return s.optimalBoundingBox()
    except Exception:
        return s.BoundBox

def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))

def cyl(r, h, p, d):
    return Part.makeCylinder(r, h, p, d)

def frame_box(origin, u, v, w, lu, lv, lw):
    """在局部正交基 (u,v,w) 下建 [0,lu]x[-lv/2,lv/2]x[0,lw] 的盒体。"""
    b = Part.makeBox(lu, lv, lw, V(0, -lv / 2, 0))
    m = App.Matrix(u.x, v.x, w.x, origin.x, u.y, v.y, w.y, origin.y, u.z, v.z, w.z, origin.z, 0, 0, 0, 1)
    return b.transformGeometry(m)

def unit(v):
    v = V(v); v.normalize(); return v

# ---------------------------------------------------------------- 参数
PARAM = {
    'revision': 'THUMB-ARC-MD-R1',
    'status': 'MD 设计提案（EVT 前结构方案），非开模放行',
    'wall_mm': WALL, 'mold_axis_tilt_deg': THETA_DEG,
    'd_white': [round(c, 5) for c in D_WHITE], 'd_grey': [round(c, 5) for c in D_GREY],
    'tongue': {'band_from_outer_mm': FIT['tongue_band'], 'height_mm': 1.5, 'groove_band_from_outer_mm': 0.8, 'groove_depth_mm': FIT['groove_depth']},
    'print_mode': PRINT, 'fits': FIT,
    'usb': {'mouth_y': 0.0, 'body': [8.94, 7.35, 3.20], 'center_x': 12.0, 'center_z': -1.6,
            'opening_stadium': [9.6, 3.9], 'plug_recess_stadium': [12.8, 7.0], 'recess_depth_mm': 0.8},
    'battery_placeholder': {'size': [20.0, 39.0, 6.0], 'x': [2.0, 22.0], 'y': [8.2, 47.2], 'z': [-8.6, -2.6],
                            'note': '602035+PCM 可装；602040 带保护板约 43 长，不可装'},
    'speaker': {'model': '1510-8Ω1W', 'body': [15.0, 10.0, 3.5], 'x': [4.5, 19.5], 'y': [3.5, 13.5], 'z': [6.6, 10.1]},
    'motor': {'model': 'LD0832AA-0099F', 'diameter': 8.0, 'thick': 3.2, 'center_xy': [12.0, 86.0]},
    'switch': {'model': 'SKHLAJA010', 'envelope': [6.0, 3.5, 4.3], 'travel': 0.25, 'force_N': 2.55, 'life_cycles': 30000,
               'source': 'ALPS 目录 SKHL 系列；外形占位 STEP 来自 20261105-采购物料3D模型/外设-订单SO26110434557'},
    'keys': {'L': {'x': 8.2, 'y': 89.2}, 'R': {'x': 22.6, 'y': 89.2}, 'VOICE': {'x': 13.0, 'y': 71.0}, 'DRAW': {'x': 13.0, 'y': 57.0}},
    'mic_port': [4.71032, 68.50001], 'reset_sw7': [19.0, 50.5, -1.55],
    'antenna_keepout': {'x': [3.0, 21.0], 'y': [94.5, 106.0], 'z': [-4.0, 9.0]},
}

# ---------------------------------------------------------------- 主板（冻结参考）
def load_board():
    doc = App.newDocument('board_in')
    Import.insert(os.path.join(TASK, 'inputs', 'board.step'), doc.Name)
    sol = []
    for o in doc.Objects:
        if o.TypeId == 'Part::Feature' and not o.Shape.isNull() and o.Shape.Solids:
            s = o.Shape.copy(); s.Placement = o.getGlobalPlacement(); sol.append(s)
    App.closeDocument(doc.Name)
    return Part.makeCompound(sol)

board = load_board()
PDIR = os.path.join(TASK, 'inputs', 'peripherals')
PERIPH = {k: Part.read(os.path.join(PDIR, f)) for k, f in [
    ('switch', 'C262419-SKHLAJA010-外形占位.step'), ('motor', 'C2682305-LD0832AA-外形占位.step'),
    ('speaker', 'C49246984-1510-外形占位.step')]}
for k, s in PERIPH.items():
    note('periph', k, [round(x, 3) for x in (s.BoundBox.XLength, s.BoundBox.YLength, s.BoundBox.ZLength)], [round(s.BoundBox.XMin, 3), round(s.BoundBox.YMin, 3), round(s.BoundBox.ZMin, 3)])
note('board', stats(board))
usb = PARAM['usb']
USB_BODY = box(12 - 4.47, 12 + 4.47, 0.0, 7.35, -3.2, 0.0)   # J1 模型缺失，用敏连达图纸外形占位
board_env = board.fuse(USB_BODY) if False else Part.makeCompound([board, USB_BODY])

# ---------------------------------------------------------------- 外壳
outer = body_solid(0.0)
inner = body_solid(WALL)
shell = outer.cut(inner)
tool, part_face = parting_tool()
tg = PARAM['tongue']
band_tongue = body_solid(tg['band_from_outer_mm']).cut(inner)
band_groove = body_solid(tg['groove_band_from_outer_mm']).cut(inner)
slab_t = tool.cut(tool.translated(D_WHITE * tg['height_mm']))
slab_g = tool.cut(tool.translated(D_WHITE * tg['groove_depth_mm']))
tongue = band_tongue.common(slab_t)
groove = band_groove.common(slab_g)
white = shell.common(tool).cut(groove)
grey = shell.cut(tool).fuse(tongue)
note('white', stats(white), 'grey', stats(grey))

def point_on_outer(p0, d, maxlen=60):
    """沿 d 从 p0 射线求与外表面交点。"""
    line = Part.makeLine(p0, p0 + d * maxlen)
    sec = outer.section(line)
    pts = [v.Point for v in sec.Vertexes]
    pts.sort(key=lambda q: (q - p0).Length)
    return pts[0] if pts else None

def outward_normal_at(p):
    f = min(outer.Faces, key=lambda F: F.distToShape(Part.Vertex(p))[0])
    u, v = f.Surface.parameter(p)
    n = f.normalAt(u, v)
    return unit(n)

# ---- USB 开孔（位于白壳与后盖之间的底面，按孔轴 -Y；见报告中的出模说明）
def stadium(w, h, y0, y1, xc, zc):
    r = h / 2
    s = box(xc - w / 2 + r, xc + w / 2 - r, y0, y1, zc - r, zc + r)
    s = s.fuse(cyl(r, y1 - y0, V(xc - w / 2 + r, y0, zc), V(0, 1, 0)))
    s = s.fuse(cyl(r, y1 - y0, V(xc + w / 2 - r, y0, zc), V(0, 1, 0)))
    return s.removeSplitter()
usb_hole = stadium(*usb['opening_stadium'], -5, 3, 12, -1.6)
usb_recess = stadium(*usb['plug_recess_stadium'], -5, -1.6 + usb['recess_depth_mm'], 12, -1.6)
white = white.cut(usb_hole).cut(usb_recess)
grey = grey.cut(usb_hole).cut(usb_recess)

# ---------------------------------------------------------------- 内支架（板卡 + 电池托 + 销钉）
CAR = []
# 两侧导轨：夹板边，开槽 1.3（板 1.2）
for (x0, x1, xs0, xs1) in [(-2.2, 0.15, -0.05, 0.15), (23.85, 26.2, 23.85, 24.05)]:
    rail = box(x0, x1, 1.0, 93.0, -1.6, 2.6)
    slot = box(min(xs0, xs1) - (0 if x0 < 0 else 0), max(xs0, xs1) + 0.0, 0.5, 93.5, -0.05, 1.25)
    if x0 < 0:
        slot = box(-0.1, 0.2, 0.5, 93.5, *FIT['board_slot'])
    else:
        slot = box(23.8, 24.1, 0.5, 93.5, *FIT['board_slot'])
    CAR.append(rail.cut(slot))
# 板底倒角区：轨道下端避让（板外形 Y<9.5 有斜边）
carrier = CAR[0].fuse(CAR[1])
carrier = carrier.cut(box(-3, 27, 0.0, 9.6, -2, 3))  # 下端由电池托和 USB 区分担，不夹斜边
# 电池托：板背面 Z -1.3..-2.1 托板 + 四周矮墙
tray = box(0.5, 23.5, 7.6, 48.0, -2.1, -1.3)
walls = box(0.5, 23.5, 7.6, 48.0, -6.0, -2.1).cut(box(1.5, 22.5, 7.9, 47.6, -6.5, -2.0))
tray = tray.fuse(walls)
# 托板与两轨道之间的连接筋
tray = tray.fuse(box(-2.2, 0.6, 12, 44, -2.1, -1.3)).fuse(box(23.4, 26.2, 12, 44, -2.1, -1.3))
# J8(4.5,39.5) 导线槽：托板下表面开 1.0 深槽通向电池托上端
tray = tray.cut(box(3.6, 5.4, 38.5, 48.5, -1.4, -1.0))
carrier = carrier.fuse(tray)
# 定位销：穿主板 Ø2.2 孔（销 Ø2.0，带 Ø3.6 台阶托住板背面）
for (px, py) in [(5.0, 14.5), (19.0, 14.5)]:
    carrier = carrier.fuse(cyl(1.8, 0.8, V(px, py, -1.3), V(0, 0, 1)).cut(cyl(1.9, 0.01, V(px, py, -0.5), V(0, 0, 1))))
    carrier = carrier.fuse(cyl(FIT['pin_r'], 2.6, V(px, py, -1.3), V(0, 0, 1)))
# 上端桥：经 (12,72.5) 定位销，桥体 Z -1.0..-2.6，避让背面元件
bridge = box(-2.2, 26.2, 71.3, 73.7, -2.6, -1.0)
bridge = bridge.fuse(cyl(1.8, 1.0, V(12, 72.5, -1.0), V(0, 0, 1))).fuse(cyl(FIT['pin_r'], 2.8, V(12, 72.5, -1.0), V(0, 0, 1)))
carrier = carrier.fuse(bridge)
# 板卡扣：轨道上 4 个钩，钩住板正面边缘 0.35
for (x0, x1) in [(-0.6, 0.35), (23.65, 24.6)]:
    for y in (26.0, 62.0):
        hook = box(x0, x1, y - 2.0, y + 2.0, 1.25, 1.85)
        carrier = carrier.fuse(hook)
# 麦克风套避让：左轨在 Y66..71 断开
carrier = carrier.cut(box(-2.4, 0.2, 65.6, 71.4, -1.8, 2.8))
# 电池线过线口：左轨 Y48..52 背面侧开槽
carrier = carrier.cut(box(-2.4, -0.4, 48.0, 52.0, -1.8, 0.0))
# 装配耳：4 只，平面垂直开模轴，白壳凸台定位、后盖筋压紧
EARS = []
for (ex, ey, side) in [(-2.2, 22.0, -1), (26.2, 22.0, 1), (-2.2, 84.0, -1), (26.2, 84.0, 1)]:
    c = V(ex + side * 2.2, ey, 0.6)
    ear = cyl(2.6, 1.6, c - D_WHITE * 0.8, D_WHITE).fuse(box(min(ex, ex + side * 2.4), max(ex, ex + side * 2.4), ey - 2.0, ey + 2.0, -0.8, 2.0))
    ear = ear.cut(cyl(FIT['ear_hole_r'], 6, c - D_WHITE * 3, D_WHITE))
    carrier = carrier.fuse(ear)
    EARS.append((c, side))
carrier = carrier.removeSplitter()
note('carrier', stats(carrier))

# ---------------------------------------------------------------- 扬声器音腔（独立件，卡在导轨上）
spk = PARAM['speaker']
SPEAKER = PERIPH['speaker'].translated(V(4.5, 3.5, 6.6) - V(PERIPH['speaker'].BoundBox.XMin, PERIPH['speaker'].BoundBox.YMin, PERIPH['speaker'].BoundBox.ZMin))
spk_box = box(-2.2, 26.2, 2.0, 16.0, 2.6, 3.4)               # 托在两轨顶面 (Z2.6)
spk_box = spk_box.fuse(box(2.4, 21.6, 1.6, 15.4, 3.4, 6.6).cut(box(3.4, 20.6, 2.6, 14.4, 3.3, 6.7)))  # 后腔围墙
spk_box = spk_box.fuse(box(2.4, 21.6, 1.6, 15.4, 6.6, 10.4).cut(box(4.35, 19.65, 3.35, 13.65, 6.5, 10.5)))  # 喇叭座
spk_box = spk_box.cut(box(11.2, 12.8, 15.0, 16.5, 6.0, 10.5))   # 出线口（J3 方向）
spk_box = spk_box.removeSplitter()
back_vol = (20.6 - 3.4) * (14.4 - 2.6) * (6.6 - 3.4)
# 前腔密封泡棉圈：喇叭面到白壳内壁
spk_front_inner = None
gasket_h = 3.2
GASKET = box(4.5, 19.5, 3.5, 13.5, 10.1, 10.1 + gasket_h).cut(box(5.7, 18.3, 4.7, 12.3, 10.0, 14.0))
GASKET = GASKET.common(inner)
# 白壳出声微孔阵列 Ø0.6
grille_holes = []
for i in range(-5, 6):
    for j in range(-2, 3):
        x, y = 12 + i * 1.1, 8.5 + j * 1.25 + (0.6 if i % 2 else 0)
        if 6.0 < x < 18.0 and 5.0 < y < 12.0:
            grille_holes.append(cyl(0.3, 12, V(x, y, 8.0), V(0, 0, 1)))
GRILLE = Part.makeCompound(grille_holes)
white = white.cut(GRILLE)
grille_area = len(grille_holes) * math.pi * 0.3 ** 2
note('grille holes', len(grille_holes), 'open area mm2', round(grille_area, 2))

# ---------------------------------------------------------------- 电池占位、马达
bp = PARAM['battery_placeholder']
BATTERY = box(bp['x'][0], bp['x'][1], bp['y'][0], bp['y'][1], bp['z'][0], bp['z'][1])
BAT_FOAM = box(2.0, 22.0, 9.0, 46.4, -2.6, -2.2)  # 0.4 泡棉
mot = PARAM['motor']
mz_wall = None
p_m = point_on_outer(V(12, 86, -2), V(0, 0, -1))
MOTOR_BOTTOM = p_m.z + WALL + 0.3   # 贴后盖内壁 0.3 背胶
_mb = PERIPH['motor'].BoundBox
MOTOR = PERIPH['motor'].translated(V(12, 86, MOTOR_BOTTOM) - V((_mb.XMin + _mb.XMax) / 2, (_mb.YMin + _mb.YMax) / 2, _mb.ZMin))
mot_pocket = cyl(5.2, 4.2, V(12, 86, MOTOR_BOTTOM - 1.5), V(0, 0, 1)).cut(cyl(4.15, 5, V(12, 86, MOTOR_BOTTOM - 2), V(0, 0, 1)))
mot_pocket = mot_pocket.cut(box(11, 13, 89, 92, MOTOR_BOTTOM - 1, MOTOR_BOTTOM + 3))  # 出线口
mot_pocket = mot_pocket.common(inner.fuse(shell))
grey = grey.fuse(mot_pocket.cut(outer.cut(inner).common(tool)))

# ---------------------------------------------------------------- 按键：开关、键帽、导向与止挡
sw = PARAM['switch']
def switch_solid(base, axis, yaxis):
    """开关：直接放置用户提供的 SKHLAJA010 外形占位 STEP（6x3.5x4.3，原点在角点）。
    base=安装底面中心，axis=按压轴（指向键帽），yaxis=6mm 长边方向。"""
    w = unit(axis); v = unit(yaxis); u = v.cross(w)
    o = base - v * 3.0 - u * 1.75
    m = App.Matrix(v.x, u.x, w.x, o.x, v.y, u.y, w.y, o.y, v.z, u.z, w.z, o.z, 0, 0, 0, 1)
    return PERIPH['switch'].transformGeometry(m)

KEYS = {}
# ---- 背键 VOICE / DRAW：沿后盖出模方向 D_GREY 直压
for name in ('VOICE', 'DRAW'):
    k = PARAM['keys'][name]
    p_c = point_on_outer(V(k['x'], k['y'], 0) - D_GREY * 0.0, D_GREY)   # 键面中心
    axis = D_GREY                                  # 指向外（键帽方向）
    cap_t = 1.2
    # 键帽轮廓：垂直于 axis 的胶囊 11x7.5，沿 axis 拉伸穿过壁
    yv = V(0, 1, 0); uv = yv.cross(axis)
    def capsule(Lw, Lh, depth, start):
        """胶囊：宽 Lw（沿 uv）、长 Lh（沿 Y，长边），沿 axis 拉伸 depth。"""
        r = Lw / 2
        straight = max(Lh - 2 * r, 0.05)
        b0 = frame_box(start - yv * (straight / 2), yv, uv, axis, straight, Lw, depth)
        c1 = cyl(r, depth, start - yv * (straight / 2), axis)
        c2 = cyl(r, depth, start + yv * (straight / 2), axis)
        return b0.fuse(c1).fuse(c2).removeSplitter()
    start = p_c - axis * 6
    prism = capsule(7.5, 11.0, 12, start)          # 长边沿 Y（11）
    hole = capsule(7.5 + 2 * FIT['key_gap'], 11.0 + 2 * FIT['key_gap'], 12, start)
    cap_outer = outer.common(prism)
    cap = cap_outer.cut(body_solid(cap_t))         # 1.2 厚随形键帽
    # 键帽翻边（防脱）：内侧 0.6 宽裙边
    skirt = capsule(9.1, 12.6, 0.7, p_c - axis * (cap_t + 0.75 + 0.05)).cut(capsule(7.0, 10.5, 2, p_c - axis * 3))
    skirt = skirt.common(inner)
    # 中心顶柱
    sw_top = p_c - axis * (cap_t + 0.05 + 2.2)     # 开关顶面（含 0.05 预留间隙）
    pusher = cyl(0.9, 2.2 - 0.05 + 0.6, sw_top + axis * 0.05, axis)
    cap = cap.fuse(skirt).fuse(pusher).removeSplitter()
    sw_base = sw_top - axis * 4.3
    S = switch_solid(sw_base, axis, V(1, 0, 0))
    # 开关座：后盖内壁伸出的口袋 + 背撑，止挡面在键帽裙边下 0.55
    w = axis; vv = V(1, 0, 0); uu = vv.cross(w)
    cradle = frame_box(sw_base - w * 1.2 - uu * 3.0, uu, vv, w, 6.0, 8.6, 1.2 + 4.3 - 0.3)
    cradle = cradle.cut(frame_box(sw_base - uu * (1.75 + FIT['pocket_add']), uu, vv, w, 3.5 + 2 * FIT['pocket_add'], 6.0 + 2 * FIT['pocket_add'], 5.0))
    cradle = cradle.cut(frame_box(sw_base - w * 1.5 - uu * 0.6, uu, vv, w, 1.2, 4.2, 2.0))   # 引脚/线槽
    # 支柱：从座子沿 axis 连到后盖内壁（四角柱 Ø1.6）
    for su in (-1, 1):
        for sv in (-1, 1):
            p0 = sw_base - w * 1.2 + uu * (su * 2.3) + vv * (sv * 3.6)
            cradle = cradle.fuse(cyl(0.8, 12, p0, w))
    cradle = cradle.common(inner).cut(hole)
    # 止挡：键帽裙边下方的环形台（行程 0.25 + 过行程 0.30）
    stop = capsule(9.6, 13.1, 0.8, p_c - axis * (cap_t + 0.75 + 0.05 + 0.55 + 0.8)).cut(capsule(7.4, 10.9, 3, p_c - axis * 4))
    stop = stop.common(inner)
    grey = grey.cut(hole).fuse(cradle).fuse(stop)
    KEYS[name] = {'cap': cap, 'switch': S, 'hole': hole, 'center': p_c, 'axis': axis}

# ---- 正面 L / R：杠杆键（鼠标式），转轴在键帽上沿，顶柱在下部
LR_ZONE = {'y0': 84.5, 'y1': 103.0, 'x0': 0.8, 'x1': 30.0, 'split_x': 15.4, 'gap': 0.35}
for name in ('L', 'R'):
    k = PARAM['keys'][name]
    x0 = LR_ZONE['x0'] if name == 'L' else LR_ZONE['split_x'] + LR_ZONE['gap'] / 2
    x1 = LR_ZONE['split_x'] - LR_ZONE['gap'] / 2 if name == 'L' else LR_ZONE['x1']
    # 轮廓在垂直于 D_WHITE 的平面内定义：用沿 D_WHITE 的长棱柱
    yv = V(0, 1, 0); uv = yv.cross(D_WHITE)
    def lr_prism(g):
        # 在 XY 内给出四边形，沿 D_WHITE 投影拉伸（前后各 25）
        pts = [V(x0 - g, LR_ZONE['y0'] - g, 0), V(x1 + g, LR_ZONE['y0'] - g, 0), V(x1 + g, LR_ZONE['y1'] + g, 0), V(x0 - g, LR_ZONE['y1'] + g, 0)]
        w = Part.makePolygon(pts + [pts[0]])
        f = Part.Face(w)
        return f.extrude(D_WHITE * 60).translated(-D_WHITE * 30 + V(0, 0, 4))
    prism = lr_prism(0)
    hole = lr_prism(FIT['key_gap'])
    cap = outer.common(prism).common(tool).cut(body_solid(1.2))
    # 顶柱：开关位于 (x, y) 正前方，沿局部外法线
    p_sw = point_on_outer(V(k['x'], k['y'], 2.0), V(0, 0, 1))
    n = outward_normal_at(p_sw)
    sw_top = p_sw - n * (1.2 + 0.05 + 2.4)
    pusher = cyl(0.9, 2.4 + 0.6, sw_top + n * 0.05, n)
    # 转轴：键帽上沿两只 Ø1.2 轴耳（沿 X）
    p_hinge = point_on_outer(V((x0 + x1) / 2, LR_ZONE['y1'] - 1.2, 2.0), V(0, 0, 1)) - V(0, 0, 2.0)
    hinge = cyl(FIT['hinge_r'], x1 - x0 - 2.0, p_hinge + V(-(x1 - x0) / 2 + 1.0, 0, 0), V(1, 0, 0))
    hinge_web = box(x0 + 1.0, x1 - 1.0, p_hinge.y - 0.6, p_hinge.y + 0.6, p_hinge.z, p_hinge.z + 2.4).common(inner)
    cap = cap.fuse(pusher).fuse(hinge).fuse(hinge_web).removeSplitter()
    S = switch_solid(sw_top - n * 4.3, n, V(1, 0, 0))
    # 白壳开关座 + 轴座
    w = n; vv = V(1, 0, 0); uu = vv.cross(w)
    sw_base = sw_top - n * 4.3
    cradle = frame_box(sw_base - w * 1.2 - uu * 3.0, uu, vv, w, 6.0, 8.6, 5.2)
    cradle = cradle.cut(frame_box(sw_base - uu * (1.75 + FIT['pocket_add']), uu, vv, w, 3.5 + 2 * FIT['pocket_add'], 6.0 + 2 * FIT['pocket_add'], 6.0))
    cradle = cradle.cut(frame_box(sw_base - w * 1.5 - uu * 0.6, uu, vv, w, 1.2, 4.2, 2.0))
    for su in (-1, 1):
        for sv in (-1, 1):
            p0 = sw_base - w * 1.2 + uu * (su * 2.3) + vv * (sv * 3.6)
            cradle = cradle.fuse(cyl(0.8, 14, p0, w))
    hinge_seat = box(x0 + 0.2, x1 - 0.2, p_hinge.y - 1.4, p_hinge.y + 1.4, p_hinge.z - 1.6, p_hinge.z + 6).cut(cyl(FIT['hinge_seat_r'], 40, p_hinge + V(-20, 0, 0), V(1, 0, 0))).cut(box(x0 + 0.8, x1 - 0.8, p_hinge.y - 0.75, p_hinge.y + 0.75, p_hinge.z - 0.1, p_hinge.z + 8))
    hinge_seat = hinge_seat.common(inner).cut(hole)
    cradle = cradle.common(inner).cut(hole)
    white = white.cut(hole).fuse(cradle).fuse(hinge_seat)
    KEYS[name] = {'cap': cap, 'switch': S, 'hole': hole, 'center': p_sw, 'axis': n}

# ---------------------------------------------------------------- 针孔复位（SW7 = MCU_EN）
rs = PARAM['reset_sw7']
p_sw7 = V(rs[0], rs[1], rs[2])
p_pin = point_on_outer(p_sw7, D_GREY)
pin_len = (p_pin - p_sw7).Length
PIN_HOLE = cyl(0.55, pin_len + 4, p_sw7 + D_GREY * 0.2, D_GREY)
grey = grey.cut(PIN_HOLE)
# 导向管（后盖）：内径 2.1，外径 3.5，从内壁向里 pin_len-WALL-3.2
guide_len = pin_len - WALL - 3.0
guide_start = p_pin - D_GREY * (WALL + guide_len)
guide = cyl(1.75, guide_len + 0.5, guide_start, D_GREY).cut(cyl(1.05, guide_len + 2, guide_start - D_GREY, D_GREY))
grey = grey.fuse(guide.common(inner))
# 顶杆（绝缘 POM）：Ø2.0 杆 + Ø3.0 止挡肩，端头 R0.8 球面
PUSHER_RST = cyl(FIT['pusher_r'], guide_len + 2.2, p_sw7 + D_GREY * 0.15, D_GREY).fuse(cyl(1.5, 0.6, p_sw7 + D_GREY * 0.15, D_GREY))
note('reset pin path mm', round(pin_len, 2))

# ---------------------------------------------------------------- 麦克风密封套（硅胶）+ 侧面进声孔
mp = PARAM['mic_port']
MIC_BOOT = box(1.6, 7.4, 66.2, 70.8, -1.2, 0.0)      # 板背面贴合区（压缩 0.15）
p_mic_out = point_on_outer(V(0.0, mp[1], -0.6), V(-1, 0, 0))
MIC_BOOT = MIC_BOOT.fuse(box(p_mic_out.x + WALL - 0.15, 1.7, 66.2, 70.8, -1.8, 0.0))
mic_chan = cyl(0.45, 1.25, V(mp[0], mp[1], -1.2), V(0, 0, 1)).fuse(box(p_mic_out.x, mp[0] + 0.45, mp[1] - 0.45, mp[1] + 0.45, -1.05, -0.15))
MIC_BOOT = MIC_BOOT.cut(mic_chan).common(inner)
MIC_HOLE = cyl(0.4, 6, V(p_mic_out.x - 2, mp[1], -0.6), V(1, 0, 0))
white = white.cut(MIC_HOLE)
mic_chan_len = (mp[0] - p_mic_out.x - WALL) + 1.2 + WALL
note('mic channel length mm', round(mic_chan_len, 2))

# ---------------------------------------------------------------- 定位凸台（白壳）与压筋（后盖）
for (c, side) in EARS:
    pin = cyl(0.8, 3.0, c - D_WHITE * 0.8 - D_WHITE * 0.0, D_WHITE)   # 穿过耳孔
    boss = cyl(2.2, 30, c + D_WHITE * 0.85, D_WHITE)                    # 抵住耳上表面 0.05 间隙
    white = white.fuse(boss.fuse(cyl(0.8, 1.6, c - D_WHITE * 0.7, D_WHITE)).common(inner).fuse(cyl(0.8, 1.7, c - D_WHITE * 0.75, D_WHITE)))
    rib = cyl(1.6, 30, c - D_WHITE * 0.85, -D_WHITE).cut(cyl(0.95, 3.0, c - D_WHITE * 0.85, -D_WHITE))
    grey = grey.fuse(rib.common(inner))

# ---------------------------------------------------------------- 合模卡扣（后盖钩 → 白壳卡槽），沿合模线 8 处
SNAPS = []
SNAP_L, SNAP_T, SNAP_Y = 6.4, 0.8, 0.45     # ε=1.5·t·y/L² = 1.32%（PC/ABS 一次装配许用约 2.5%）
PARAM['snap'] = {'arm_len_mm': SNAP_L, 'arm_thk_mm': SNAP_T, 'barb_mm': SNAP_Y, 'width_mm': 5.0,
                 'strain_pct': round(150 * SNAP_T * SNAP_Y / SNAP_L ** 2, 2), 'count': 8}
snap_y = [16.0, 44.0, 74.0, 100.0]
for y in snap_y:
    for idx, (x, z, t) in enumerate(silhouette_points(y)):
        xc, zc, a, b = interp_section(y)
        nx, nz = se_normal(a, b, t)
        n_out = V(nx, 0, nz)
        p = V(x, y, z)
        # 坐标基：u=D_WHITE（钩臂方向），w=-n_out（向内），v=Y
        u = D_WHITE; v = V(0, 1, 0); w_in = unit(-n_out - u * (u.dot(-n_out)))
        # 悬臂：根部在合模面内侧 1.5，臂长 SNAP_L、厚 SNAP_T，钩高 SNAP_Y（向外卡入白壳内壁凹槽）
        base = p + w_in * (WALL + 0.05) - u * 1.5
        arm = frame_box(base, u, v, w_in, SNAP_L + 1.0, 5.0, SNAP_T)
        barb = frame_box(base + u * (SNAP_L - 0.2) - w_in * SNAP_Y, u, v, w_in, 1.2, 5.0, SNAP_Y)
        hook = arm.fuse(barb)
        catch = frame_box(base + u * (SNAP_L - 0.3) - w_in * (SNAP_Y + 0.08), u, v, w_in, 1.5, 5.6, SNAP_Y + 0.13)
        SNAPS.append({'y': y, 'side': 'R' if idx == 0 else 'L', 'p': [round(c, 2) for c in p]})
        grey = grey.fuse(hook.common(outer))
        white = white.cut(catch)

# ---------------------------------------------------------------- 线束（示意管，用于走线与干涉检查）
def tube(points, r):
    pts = [V(*p) for p in points]
    segs = []
    for a_, b_ in zip(pts[:-1], pts[1:]):
        d = b_ - a_
        if d.Length < 1e-6:
            continue
        segs.append(cyl(r, d.Length, a_, d))
        segs.append(Part.makeSphere(r, b_))
    s = segs[0]
    for q in segs[1:]:
        s = s.fuse(q)
    return s.removeSplitter()

HARNESS = {
    'J2_电池线(3芯)': [(4.5, 47.6, -4.0), (-2.9, 48.6, -4.0), (-2.9, 50.0, -0.9), (-2.9, 52.0, 2.0), (4.5, 54.0, 2.3)],
    'J3_喇叭线': [(12.0, 15.6, 7.5), (12.0, 18.0, 3.0), (5.5, 22.0, 3.0), (5.5, 50.0, 3.0), (12.0, 52.8, 2.4)],
    'J4_马达线': [(12.0, 90.2, MOTOR_BOTTOM + 1.0), (25.0, 90.0, -3.0), (27.4, 70.0, -1.0), (27.4, 56.0, 2.6), (19.5, 54.5, 2.3)],
    'J5_LEFT线': [(19.5, 75.3, -0.7), (27.6, 76.0, -0.7), (27.6, 82.0, 6.0), (16.0, 84.0, 11.5), (KEYS['L']['center'].x, 85.5, 13.0)],
    'J6_RIGHT线': [(21.1, 68.1, -0.7), (28.0, 70.0, -0.7), (28.2, 80.0, 6.0), (KEYS['R']['center'].x, 85.2, 13.0)],
    'J7_VOICE线': [(21.2, 58.2, -0.7), (22.0, 64.0, -3.4), (KEYS['VOICE']['center'].x + 3.0, 68.0, -5.0)],
    'J8_DRAW线': [(4.5, 39.5, -0.7), (4.5, 47.8, -1.15), (7.0, 52.0, -3.0), (KEYS['DRAW']['center'].x - 3.0, 54.5, -5.0)],
}
WIRES = {k: tube(v, 0.5 if '电池' not in k else 0.75) for k, v in HARNESS.items()}

# ---------------------------------------------------------------- 汇总
PARTS = [
    ('A_FRONT_SHELL', '白色主壳（前/左，含L/R开关座、喇叭微孔、麦克风孔）', white, (0.93, 0.91, 0.87), 'PC/ABS 本色细喷砂'),
    ('B_REAR_COVER', '灰色后盖（后/右，含背键座、复位导向、马达座、卡钩）', grey, (0.60, 0.60, 0.58), 'PC/ABS 暖灰细纹'),
    ('C_CARRIER', '内支架（夹板导轨、电池托、定位销、装配耳）', carrier, (0.35, 0.55, 0.75), 'PC+10%GF 或 PC/ABS'),
    ('D_SPK_BOX', '扬声器音腔（后腔 + 喇叭座）', spk_box, (0.35, 0.65, 0.55), 'PC/ABS，四周点胶密封'),
    ('E_KEY_L', 'L 键帽（杠杆）', KEYS['L']['cap'], (0.97, 0.96, 0.93), 'PC/ABS 同色'),
    ('E_KEY_R', 'R 键帽（杠杆）', KEYS['R']['cap'], (0.97, 0.96, 0.93), 'PC/ABS 同色'),
    ('E_KEY_VOICE', 'VOICE 背键帽', KEYS['VOICE']['cap'], (0.66, 0.66, 0.64), 'PC/ABS 同色'),
    ('E_KEY_DRAW', 'DRAW 背键帽', KEYS['DRAW']['cap'], (0.66, 0.66, 0.64), 'PC/ABS 同色'),
    ('F_RESET_PUSHER', '复位顶杆（SW7/EN）', PUSHER_RST, (0.95, 0.95, 0.95), 'POM'),
    ('G_MIC_BOOT', '麦克风硅胶套（带导声道）', MIC_BOOT, (0.20, 0.20, 0.22), '硅胶 50A'),
    ('H_SPK_GASKET', '喇叭前腔泡棉圈', GASKET, (0.15, 0.15, 0.15), 'PORON 3.2→2.9'),
    ('H_BAT_FOAM', '电池缓冲泡棉', BAT_FOAM, (0.85, 0.85, 0.30), 'PORON 0.4'),
]
REF = [
    ('R_PCB_R7', 'R7 主板装配（冻结参考，来自 3D_01-E24-R7）', board, (0.10, 0.45, 0.25)),
    ('R_USB_C', 'USB-C 母座占位（MLD 16P L7.35 图纸外形）', USB_BODY, (0.75, 0.75, 0.78)),
    ('R_BATTERY', '电池占位 20x39x6（602035+PCM）', BATTERY, (0.85, 0.70, 0.25)),
    ('R_SPEAKER', '扬声器 1510 占位 15x10x3.5', SPEAKER, (0.25, 0.25, 0.28)),
    ('R_MOTOR', '线性马达 0832 占位 Ø8x3.25', MOTOR, (0.70, 0.70, 0.72)),
] + [('R_SW_' + k, '开关 SKHLAJA010 占位（' + k + '）', KEYS[k]['switch'], (0.55, 0.55, 0.58)) for k in ('L', 'R', 'VOICE', 'DRAW')] \
  + [('W_' + str(i), k, s, (0.85, 0.25, 0.15)) for i, (k, s) in enumerate(WIRES.items())]

for name, label, s, *_ in PARTS:
    assert s.isValid() and len(s.Solids) > 0, (name, 'invalid')
note('parts built', round(time.time() - t_start, 1), 's')

# ---------------------------------------------------------------- 保存原生 + STEP
doc = App.newDocument('ThumbArc_MD_R1P' if PRINT else 'ThumbArc_MD_R1')
for name, label, s, color, mat in PARTS:
    o = doc.addObject('Part::Feature', name); o.Label = label; o.Shape = s
    o.addProperty('App::PropertyString', 'Material'); o.Material = mat
    o.addProperty('App::PropertyString', 'Status'); o.Status = PARAM['status']
for name, label, s, color in REF:
    o = doc.addObject('Part::Feature', name); o.Label = label; o.Shape = s
    o.addProperty('App::PropertyString', 'Status'); o.Status = '参考/占位，非本设计零件'
fc = os.path.join(OUT, 'ThumbArc_MD_R1P_打印版.FCStd' if PRINT else 'ThumbArc_MD_R1.FCStd')
doc.saveAs(fc)
for name, label, s, *_ in PARTS:
    s.exportStep(os.path.join(OUT, 'step', name + '.step'))
if PRINT:
    PRINT_NAMES = {
        'A_FRONT_SHELL': '01_白色主壳', 'B_REAR_COVER': '02_灰色后盖', 'C_CARRIER': '03_内支架',
        'D_SPK_BOX': '04_扬声器音腔', 'E_KEY_L': '05_L键帽', 'E_KEY_R': '06_R键帽',
        'E_KEY_VOICE': '07_VOICE键帽', 'E_KEY_DRAW': '08_DRAW键帽', 'F_RESET_PUSHER': '09_复位顶杆',
        'G_MIC_BOOT': '10_麦克风套_TPU', 'H_SPK_GASKET': '11_喇叭密封圈_参考件', 'H_BAT_FOAM': '12_电池泡棉_参考件'}
    os.makedirs(os.path.join(OUT, 'STP'), exist_ok=True)
    for name, label, s, *_ in PARTS:
        s.exportStep(os.path.join(OUT, 'STP', PRINT_NAMES[name] + '.stp'))
asm = Part.makeCompound([p[2] for p in PARTS] + [r[2] for r in REF[1:6]] + [KEYS[k]['switch'] for k in KEYS])
asm.exportStep(os.path.join(OUT, 'step', 'ASSEMBLY_ThumbArc_MD_R1_含占位件.step'))

# ---------------------------------------------------------------- 预览网格
mesh = []
for name, label, s, color, *_ in PARTS + REF:
    if name == 'R_PCB_R7':
        sol = [q for q in s.Solids if bb(q).ZLength < 6]
        s = Part.makeCompound(sol)
    v, f = s.tessellate(0.12)
    mesh.append({'name': name, 'label': label, 'color': list(color), 'vertices': [[round(c, 3) for c in p] for p in v], 'triangles': f})
json.dump(mesh, open(os.path.join(OUT, 'mesh-preview.json'), 'w'))

# ---------------------------------------------------------------- 导出供检查脚本使用的元数据
meta = {'param': PARAM, 'snaps': SNAPS, 'harness': {k: v for k, v in HARNESS.items()},
        'keys': {k: {'center': [round(c, 3) for c in KEYS[k]['center']], 'axis': [round(c, 4) for c in KEYS[k]['axis']]} for k in KEYS},
        'reset_pin': {'outer_point': [round(c, 3) for c in p_pin], 'path_len_mm': round(pin_len, 2), 'guide_len_mm': round(guide_len, 2)},
        'mic': {'outer_hole': [round(c, 3) for c in p_mic_out], 'channel_len_mm': round(mic_chan_len, 2), 'channel_section_mm': [0.9, 0.9], 'hole_d_mm': 0.8},
        'speaker': {'back_volume_mm3': round(back_vol, 1), 'grille_holes': len(grille_holes), 'grille_open_area_mm2': round(grille_area, 2), 'diaphragm_area_est_mm2': round(13 * 8 * 0.8, 1)},
        'motor_bottom_z': round(MOTOR_BOTTOM, 3), 'build_seconds': round(time.time() - t_start, 1), 'log': log}
json.dump(meta, open(os.path.join(OUT, 'build-meta.json'), 'w'), ensure_ascii=False, indent=1)
print('DONE', round(time.time() - t_start, 1))
