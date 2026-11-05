"""Thumb-Arc MD-R3 外形：按 V18 设计理念重建（直内芯、柔方肩面、低位前向键、拇指弧自键下沿起笔）。
见 ../设计理念解读_V18拇指弧.md。分件机制沿用 R2（已验证）。
坐标沿用 R7 主板：X 宽（+X=拇指弧侧/正视右），Y 长（USB 端 Y=0），Z 厚（+Z=正面/拇指面）。mm。
外形 = 分象限超椭圆截面（左右半宽 aL/aR、前后半厚 bF/bB 可不等）沿 Y 放样，
截面中心随高度偏移形成「弯拇指」姿态；头帽以一张前低后高的斜面切出，切线即 L/R 面罩唇边。"""
import sys, math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as App, Part
V = App.Vector

# ---------------- 光顺外形：参数由少量控制点的三次样条给出，截面加密放样 ----------------
import numpy as _np
from scipy.interpolate import CubicSpline as _CS
Y_BOT, Y_TOP = -5.0, 117.0
R_BOT, R_TOP = 6.5, 7.0                  # 脚跟承托圆角；顶部短而后扫（非穹顶）
CTRL_Y = [-5.0, 4.0, 20.0, 38.0, 55.0, 70.0, 82.0, 92.0, 102.0, 111.0, 117.0]
CTRL = {
    # 原则1 直内芯：中心线基本竖直，仅顶部向右后略偏（顶部最高点偏右后）
    'xc': [12.6, 12.6, 12.6, 12.6, 12.6, 12.7, 12.9, 13.2, 13.6, 14.6, 16.0],
    'zc': [0.8, 0.8, 0.8, 0.8, 0.8, 0.8, 1.0, 1.4, 1.2, 0.0, -1.6],
    # 原则2 肩部略宽（~42）、腰身轻收（~33）、脚跟承托（~32）；原则7 右前虎口让位（aR/bF 于 y70 轻收）
    'aL': [15.4, 16.4, 16.9, 17.0, 16.7, 17.0, 18.2, 19.6, 20.0, 18.4, 15.0],
    'aR': [15.4, 16.4, 17.0, 16.8, 16.4, 16.2, 18.4, 21.0, 22.0, 20.6, 17.0],
    'bF': [12.8, 14.0, 14.8, 15.0, 14.4, 13.8, 15.4, 17.4, 17.6, 15.0, 11.0],
    # 原则7 后部掌鼓（y20–38 微鼓），指腹区略平
    'bB': [12.8, 14.6, 15.6, 15.6, 15.0, 14.2, 13.8, 14.0, 14.6, 13.6, 11.0],
    # 原则3 柔方肩面：肩部截面更方；身体 2.5；脚跟 2.3
    'n':  [2.3, 2.35, 2.45, 2.5, 2.5, 2.55, 2.7, 2.9, 2.9, 2.8, 2.6],
}
_SPL = {k: _CS(CTRL_Y, v, bc_type='natural') for k, v in CTRL.items()}


def _round_factor(y):
    f = 1.0
    if y < Y_BOT + R_BOT:
        u = (Y_BOT + R_BOT - y) / R_BOT; f *= math.sqrt(max(1 - u * u, 0.0))
    if y > Y_TOP - R_TOP:
        u = (y - (Y_TOP - R_TOP)) / R_TOP; f *= math.sqrt(max(1 - u * u, 0.0))
    return f


def params(y):
    yy = min(max(y, Y_BOT), Y_TOP)
    g = {k: float(_SPL[k](yy)) for k in CTRL}
    f = _round_factor(yy)
    return (y, g['xc'], g['zc'], g['aL'] * f, g['aR'] * f, g['bF'] * f, g['bB'] * f, g['n'])


def _ys():
    ys = []
    for u in [0.985, 0.93, 0.82, 0.62, 0.36]:          # 底部圆顶
        ys.append(Y_BOT + R_BOT * (1 - u))
    y = Y_BOT + R_BOT
    while y < Y_TOP - R_TOP - 0.1:
        ys.append(y); y += 5.5
    for u in [0.0, 0.25, 0.5, 0.7, 0.85, 0.94, 0.985]:  # 顶部圆顶
        ys.append(Y_TOP - R_TOP + R_TOP * u)
    return sorted(set(round(v, 4) for v in ys))


SECTIONS = [params(y) for y in _ys()]
WALL = 1.6
THETA_DEG = 70.0                     # 身体两件的开模/装配轴：绕 Y 轴，白色前身朝左前出模
TH = math.radians(THETA_DEG)
D_WHITE = V(-math.sin(TH), 0, math.cos(TH))
D_GREY = V(math.sin(TH), 0, -math.cos(TH))
# 头帽切面：过正面唇边点 (y=LIP_Y, z=LIP_Z) 与背面点 (y=CAP_BACK_Y, z=CAP_BACK_Z)，沿 X 略倾斜
LIP_Y, LIP_Z = 85.4, 18.2
CAP_BACK_Y, CAP_BACK_Z = 108.0, -15.0
CAP_X_SLOPE = 0.06                    # 每 mm X 升高（+X 侧略高，顺接右侧拇指弧起点）


def _pt(xc, zc, aL, aR, bF, bB, n, t, off=0.0):
    c, s = math.cos(t), math.sin(t)
    a = aL + (aR - aL) * (1 + c) / 2 - off      # 半宽沿圆周连续变化（无象限折痕）
    b = bB + (bF - bB) * (1 + s) / 2 - off
    a, b = max(a, 0.3), max(b, 0.25)
    return (xc + a * math.copysign(abs(c) ** (2.0 / n), c), zc + b * math.copysign(abs(s) ** (2.0 / n), s))


def section_pts(sec, off=0.0, npts=64):
    y, xc, zc, aL, aR, bF, bB, n = sec
    return [(*_pt(xc, zc, aL, aR, bF, bB, n, 2 * math.pi * i / npts, off),) for i in range(npts)]


def section_wire(sec, off=0.0):
    y = sec[0]
    pts = [V(x, y, z) for (x, z) in section_pts(sec, off)]
    c = Part.BSplineCurve(); c.interpolate(Points=pts, PeriodicFlag=True)
    return Part.Wire(c.toShape())


def body_solid(off=0.0):
    secs = [s for s in SECTIONS if min(s[3], s[4]) - off > 0.9 and min(s[5], s[6]) - off > 0.8]
    profs = [section_wire(s, off) for s in secs]
    sol = Part.makeLoft(profs, True, False)
    if sol.Volume < 0:
        sol.reverse()
    return sol


def interp(y):
    return params(y)


def _interp_old(y):
    S = SECTIONS
    if y <= S[0][0]:
        return S[0]
    for i in range(len(S) - 1):
        if S[i][0] <= y <= S[i + 1][0]:
            f = (y - S[i][0]) / (S[i + 1][0] - S[i][0])
            return tuple([y] + [S[i][k] + f * (S[i + 1][k] - S[i][k]) for k in range(1, 8)])
    return S[-1]


def silhouette(y, d=None):
    """截面上外法线与开模方向垂直的两点（数值法）：返回 [右前点, 左后点] 的 (x,z)。"""
    d = d or (D_WHITE.x, D_WHITE.z)
    P = section_pts(interp(y), 0.0, 720)
    N = len(P); vals = []
    for i in range(N):
        x0, z0 = P[i - 1]; x1, z1 = P[(i + 1) % N]
        tx, tz = x1 - x0, z1 - z0
        nx, nz = tz, -tx                     # 逆时针参数化 → 右手外法线
        L = math.hypot(nx, nz) or 1
        vals.append((nx * d[0] + nz * d[1]) / L)
    out = []
    for i in range(N):
        a, b = vals[i], vals[(i + 1) % N]
        if a == 0 or a * b < 0:
            f = a / (a - b) if a != b else 0
            x = P[i][0] + f * (P[(i + 1) % N][0] - P[i][0]); z = P[i][1] + f * (P[(i + 1) % N][1] - P[i][1])
            out.append((x, z))
    out.sort(key=lambda p: -p[0])
    return [out[0], out[-1]]


import os
VARIANT = os.environ.get('MD_VARIANT', 'B')

# ---------------- 拇指弧合模线（按 V18 主视/背视自由定义） ----------------
# 截面参数角 t（度）：0=右侧最外点，90=正面最前点，180=左侧，270=背面。
# 前透镜边界 t_f：头部唇边右端起，腰身段推到正面中线附近（ID 主视灰色约占正面一半），底部回收；
# 背面边界 t_b：背面偏左，留白色包边（ID 背视）。
SEAM_TF = [(-9.0, 0.0), (-3.0, 4.0), (6.0, 14.0), (20.0, 28.0), (38.0, 40.0), (55.0, 44.0), (70.0, 42.0),
           (80.0, 40.0), (86.0, 22.0), (92.0, -8.0), (100.0, -22.0), (122.0, -26.0)]
SEAM_TF_ID = SEAM_TF
if VARIANT == 'B':
    SEAM_TF = SEAM_TF_ID
SEAM_TB = [(-9.0, 222.0), (20.0, 222.0), (60.0, 222.0), (90.0, 222.0), (122.0, 222.0)]   # 背面偏左，背面整片为灰（原则：背键四周皆灰）
D_GREY_MAIN_DEG = -90.0     # 灰色件主型腔出模方向（XZ 平面内角度，0=+X，90=+Z）
D_GREY_SLIDE_DEG = 42.0     # 灰色件滑块方向（成型右侧面→前透镜）
GREY_SLIDE_SPLIT_T = 0.0    # 主型腔/滑块分界：右侧面中线 t=0（握持时被手掌覆盖）


def _lerp_tab(tab, y):
    if y <= tab[0][0]:
        return tab[0][1]
    for (y0, v0), (y1, v1) in zip(tab[:-1], tab[1:]):
        if y0 <= y <= y1:
            return v0 + (v1 - v0) * (y - y0) / (y1 - y0)
    return tab[-1][1]


def seam_points(y):
    sec = interp(min(max(y, SECTIONS[0][0] + 0.05), SECTIONS[-2][0]))
    _, xc, zc, aL, aR, bF, bB, n = sec
    tf = math.radians(_lerp_tab(SEAM_TF, y)); tb = math.radians(_lerp_tab(SEAM_TB, y))
    return [_pt(xc, zc, aL, aR, bF, bB, n, tf), _pt(xc, zc, aL, aR, bF, bB, n, tb)]


def cap_plane_y(x, z):
    k = (CAP_BACK_Y - LIP_Y) / (CAP_BACK_Z - LIP_Z)
    return LIP_Y + k * (z - LIP_Z) + CAP_X_SLOPE * (x - 12.0)


def cap_halfspace(ext=80.0):
    """切面以上（头帽侧）的半空间实体。"""
    pts = [V(-40, cap_plane_y(-40, -40), -40), V(70, cap_plane_y(70, -40), -40),
           V(70, cap_plane_y(70, 50), 50), V(-40, cap_plane_y(-40, 50), 50)]
    f = Part.Face(Part.makePolygon(pts + [pts[0]]))
    n = f.normalAt(0, 0)
    if n.y < 0:
        n = -n
    return f.extrude(n * ext), n


def _seam_pt_n(y, which):
    """合模点及其截面外法线（which: 0=前透镜点 tf，1=背面点 tb）。"""
    sec = interp(min(max(y, SECTIONS[0][0] + 0.05), SECTIONS[-2][0]))
    _, xc, zc, aL, aR, bF, bB, n = sec
    tdeg = _lerp_tab(SEAM_TF if which == 0 else SEAM_TB, y)
    t = math.radians(tdeg); e = 1e-3
    p0 = _pt(xc, zc, aL, aR, bF, bB, n, t); pa = _pt(xc, zc, aL, aR, bF, bB, n, t - e); pb = _pt(xc, zc, aL, aR, bF, bB, n, t + e)
    tx, tz = pb[0] - pa[0], pb[1] - pa[1]; L = math.hypot(tx, tz) or 1
    return p0, (tz / L, -tx / L)


def body_parting_tool(ext=90.0, over=6.0):
    """合模面：两合模点连线，两端各延长 over（只需穿透壁厚；不长伸，避免穿回内凹颈部切出碎片）。"""
    ys = [SECTIONS[0][0] - 4.0] + [s[0] for s in SECTIONS[1:-1]] + [SECTIONS[-1][0] + 4.0]
    def chord(y):
        (pf, _), (pb, _) = _seam_pt_n(y, 0), _seam_pt_n(y, 1)
        return pf, pb
    pf_lo, pb_lo = chord(6.0); pf_hi, pb_hi = chord(108.0)
    lines = []
    for y in ys:
        pf, pb = chord(y)
        if y < 6.0 or y > 108.0:              # 圆顶：方向沿用相邻正常截面，位置取本截面中点
            rf, rb = (pf_lo, pb_lo) if y < 6.0 else (pf_hi, pb_hi)
            dx, dz = rf[0] - rb[0], rf[1] - rb[1]
            mx, mz = (pf[0] + pb[0]) / 2, (pf[1] + pb[1]) / 2
            L = math.hypot(dx, dz); ux, uz = dx / L, dz / L; half = 30.0
            lines.append(Part.Wire(Part.makeLine(V(mx - ux * half, y, mz - uz * half), V(mx + ux * half, y, mz + uz * half))))
            continue
        dx, dz = pf[0] - pb[0], pf[1] - pb[1]; L = math.hypot(dx, dz); ux, uz = dx / L, dz / L
        lines.append(Part.Wire(Part.makeLine(V(pb[0] - ux * over, y, pb[1] - uz * over), V(pf[0] + ux * over, y, pf[1] + uz * over))))
    face = Part.makeLoft(lines, False, False).Faces[0]
    return face.extrude(D_WHITE * ext)


def grey_region(R=70.0, narc=24):
    """灰色区实体：每个截面上 = 合模弦 + 灰色一侧（从 t_f 顺时针到 t_b）的外圈大弧，沿高度放样。
    不依赖扫掠方向，合模线可任意走位。"""
    ys = [SECTIONS[0][0] - 4.0] + [s[0] for s in SECTIONS[1:-1]] + [SECTIONS[-1][0] + 4.0]
    wires = []
    for y in ys:
        yy = min(max(y, SECTIONS[0][0] + 0.05), SECTIONS[-2][0])
        _, xc, zc, *_r = interp(yy)
        (pf, _), (pb, _) = _seam_pt_n(yy, 0), _seam_pt_n(yy, 1)
        tf = _lerp_tab(SEAM_TF, yy); tb = _lerp_tab(SEAM_TB, yy) - 360.0
        dx, dz = pf[0] - pb[0], pf[1] - pb[1]; L = math.hypot(dx, dz) or 1; ux, uz = dx / L, dz / L
        pf = (pf[0] + ux * 3.0, pf[1] + uz * 3.0); pb = (pb[0] - ux * 3.0, pb[1] - uz * 3.0)   # 弦两端伸出壳外，使分模面横穿壁厚
        pts = [V(pf[0], y, pf[1])]
        for i in range(narc):
            a = math.radians(tf + (tb - tf) * i / (narc - 1))
            pts.append(V(xc + R * math.cos(a), y, zc + R * math.sin(a)))
        pts.append(V(pb[0], y, pb[1]))
        wires.append(Part.makePolygon(pts + [pts[0]]))
    sol = Part.makeLoft(wires, True, False)
    if sol.Volume < 0:
        sol.reverse()
    return sol


def split_by_region(body, region):
    """用区域实体切开 body，再按各块表面采样点是否落在区域内投票归类，返回 (区域外, 区域内)。
    规避 OCC 对大放样实体 common/cut 分类失误的问题。"""
    pieces = list(body.cut(region).Solids) + list(body.common(region).Solids)
    inside, outside = [], []
    for q in pieces:
        win = 0.0; tot = 0.0
        for F in q.Faces:
            u0, u1, v0, v1 = F.ParameterRange; area = F.Area
            for (fu, fv) in ((0.5, 0.5), (0.3, 0.6), (0.7, 0.4), (0.25, 0.25), (0.75, 0.75)):
                u = u0 + (u1 - u0) * fu; v = v0 + (v1 - v0) * fv
                pt = F.valueAt(u, v)
                if not F.isInside(pt, 1e-4, True):
                    continue
                pin = pt - F.normalAt(u, v) * 0.3            # 往零件内部挪 0.3，避开区域边界面
                if not q.isInside(pin, 1e-4, False):
                    continue
                tot += area; win += area if region.isInside(pin, 1e-4, False) else 0.0
        (inside if tot and win > tot / 2 else outside).append(q)
    def comp(lst):
        lst = sorted(lst, key=lambda q: -q.Volume)
        return lst[0] if len(lst) == 1 else (Part.makeCompound(lst) if lst else Part.Shape())
    return comp(outside), comp(inside)


# ---------------- L/R 面罩键（头帽前上方）与背面卵石键 ----------------
VISOR = {'top_plane': (0.0, -0.62, 0.0, 99.5),   # 面罩上沿：y = 99.5 - 0.62*(z-?)... 用点法式见 visor_halfspace
         'gap': 0.35}
# S 形中缝（XY 平面内的折线，沿头帽开模方向拉伸成缝）
SPLIT_XY = [(12.6, 70.0), (12.7, 82.0), (13.2, 88.0), (14.2, 94.0), (15.8, 100.0), (18.0, 106.0), (21.0, 113.0), (24.0, 122.0)]
BACK_KEYS = {'VOICE': {'c': (14.0, 80.0), 'w': 15.0, 'h': 12.0}, 'DRAW': {'c': (11.6, 64.0), 'w': 14.5, 'h': 11.5}}   # 指腹区，上下错落
BACK_KEY_PROUD = 0.35
# 面罩轮廓：在垂直于面罩朝向 VISOR_DIR 的平面内的圆角超椭圆，沿该方向投影到头部前上方
VISOR_DIR = (0.0, 0.18, 0.984)   # 键面主要朝前（原则4）
VISOR_C = (13.0, 93.0, 20.0)      # 轮廓中心：正面肩面，拇指自然落点
VISOR_HW, VISOR_HH, VISOR_N = 15.5, 9.2, 3.2


def visor_prism(grow=0.0, length=70.0):
    d = V(*VISOR_DIR); d.normalize()
    ex = V(1, 0, 0); ey = d.cross(ex); ey.normalize()           # 轮廓平面内：横向 ex，纵向 ey（朝上）
    if ey.y < 0:
        ey = -ey
    c = V(*VISOR_C)
    pts = []
    for i in range(72):
        t = 2 * math.pi * i / 72; ct, st = math.cos(t), math.sin(t)
        x = (VISOR_HW + grow) * math.copysign(abs(ct) ** (2 / VISOR_N), ct)
        yv = (VISOR_HH + grow) * math.copysign(abs(st) ** (2 / VISOR_N), st)
        pts.append(c + ex * x + ey * yv)
    cur = Part.BSplineCurve(); cur.interpolate(Points=pts, PeriodicFlag=True)
    f = Part.Face(Part.Wire(cur.toShape()))
    pr = f.translated(-d * length / 2).extrude(d * length)
    return pr.common(Part.makeBox(120, 160, 60, V(-40, -20, 1.0)))    # 只取头部前半（z>1），避免穿到背面



def visor_halfspace(ext=80.0):
    """面罩区：z > -49 + 0.6*y 一侧（头部前上方；头顶后部不属于面罩）。"""
    pts = [V(-40, 60, -49 + 0.6 * 60), V(70, 60, -49 + 0.6 * 60), V(70, 130, -49 + 0.6 * 130), V(-40, 130, -49 + 0.6 * 130)]
    f = Part.Face(Part.makePolygon(pts + [pts[0]]))
    n = f.normalAt(0, 0)
    if n.z < 0:
        n = -n
    return f.extrude(n * ext)


def slit_from_polyline(xy, half, direction, length=60.0, z0=20.0):
    """沿折线做宽 2*half 的缝刀具，方向 direction 拉伸（两端各延伸）。"""
    left, right = [], []
    for i, (x, y) in enumerate(xy):
        x0, y0 = xy[max(i - 1, 0)]; x1, y1 = xy[min(i + 1, len(xy) - 1)]
        tx, ty = x1 - x0, y1 - y0; L = math.hypot(tx, ty); nx, ny = -ty / L, tx / L
        left.append(V(x + nx * half, y + ny * half, z0)); right.append(V(x - nx * half, y - ny * half, z0))
    poly = left + right[::-1]
    f = Part.Face(Part.makePolygon(poly + [poly[0]]))
    d = V(direction); d.normalize()
    return f.translated(-d * length / 2).extrude(d * length)


def pebble(c, w, h, axis_start_z, depth, grow=0.0):
    """背键卵石形（圆角梯形，上宽下窄），在 XY 内定义，沿 -Z 方向（后盖主出模方向）拉伸。"""
    cx, cy = c
    w2, h2 = w / 2 + grow, h / 2 + grow
    pts = []
    for i in range(48):
        t = 2 * math.pi * i / 48
        ct, st = math.cos(t), math.sin(t)
        ex = 3.0
        x = w2 * math.copysign(abs(ct) ** (2 / ex), ct) * (1.0 + 0.08 * math.copysign(abs(st), st))
        y = h2 * math.copysign(abs(st) ** (2 / ex), st)
        pts.append(V(cx + x, cy + y, axis_start_z))
    curve = Part.BSplineCurve(); curve.interpolate(Points=pts, PeriodicFlag=True)
    f = Part.Face(Part.Wire(curve.toShape()))
    return f.extrude(V(0, 0, -depth))


# ---------------- R3 键区：肩面本身即 L/R（原则3、4），无框、无牌 ----------------
LIP_Y0, LIP_K, LIP_XC = 84.0, 0.016, 13.0       # 唇边微笑线 y = y0 + k (x - xc)^2（中间低、两侧上扬）
KEY_Z_BACK = 2.0                                  # 键区覆盖头部前半（z > 此值），向上延伸到顶面前半，无上沿缝


def key_zone():
    xs = [(-20 + i * 2.0) for i in range(36)]
    pts = [V(x, LIP_Y0 + LIP_K * (x - LIP_XC) ** 2, KEY_Z_BACK) for x in xs]
    pts += [V(xs[-1], 160, KEY_Z_BACK), V(xs[0], 160, KEY_Z_BACK)]
    f = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return f.extrude(V(0, 0, 60))


def build_shells(with_keys=True):
    outer = body_solid(0.0); inner = body_solid(WALL)
    shell = outer.cut(inner)
    lipH, capN = cap_halfspace()                  # 唇边斜面以上（仅用于界定面罩键下沿）
    eqH, eq_tab = cap_halfspace_eq()              # 赤道以上 = 头帽
    vzone = key_zone()
    tool = grey_region()          # 灰色区实体（取代扫掠刀具）
    body = shell.cut(eqH).cut(vzone)
    if VARIANT == 'B':   # 头部并入白壳：白壳 = 身体白色部分 + 头帽
        body = shell.cut(vzone)
        w, g = split_by_region(body, tool)
        out = dict(outer=outer, inner=inner, tool=tool, capN=capN, eq=eq_tab, white=w, grey=g)
        out['cap'] = Part.Shape()
    else:
        w, g = split_by_region(body, tool)
        out = dict(outer=outer, inner=inner, tool=tool, capN=capN, eq=eq_tab,
                   cap=shell.common(eqH).cut(vzone), white=w, grey=g)
    out['_frag'] = {a: [round(q.Volume, 2) for q in out[a].Solids] for a in ('white', 'grey')}
    visor = shell.common(vzone)
    if not with_keys:
        out['visor'] = visor
        return out
    split = slit_from_polyline(SPLIT_XY, 0.175, V(0, 0, 1), length=80.0, z0=0.0)
    poly = [V(x, y, -40) for (x, y) in SPLIT_XY] + [V(-80, SPLIT_XY[-1][1], -40), V(-80, SPLIT_XY[0][1], -40)]
    left = Part.Face(Part.makePolygon(poly + [poly[0]])).extrude(V(0, 0, 120))
    kL = visor.common(left).cut(split); kR = visor.cut(left).cut(split)
    keys_lr = [max(kL.Solids, key=lambda q: q.Volume), max(kR.Solids, key=lambda q: q.Volume)]
    out['visor_pieces'] = [[round(q.Volume, 1) for q in kL.Solids], [round(q.Volume, 1) for q in kR.Solids]]
    out['key_L'], out['key_R'] = keys_lr
    out['key_lr_count'] = len(keys_lr)
    for k, kd in BACK_KEYS.items():
        prism = pebble(kd['c'], kd['w'], kd['h'], 5.0, 40.0)
        hole = pebble(kd['c'], kd['w'], kd['h'], 5.0, 40.0, grow=0.15)
        out['key_' + k] = out['grey'].common(prism).translated(V(0, 0, -BACK_KEY_PROUD))   # 键帽凸出背面
        out['grey'] = out['grey'].cut(hole)
    return out

CAP_PULL = V(0, 1, 0)   # 头帽竖直出模（前方悬出段为独立 L/R 面罩键）


# ---------------- 头帽/身体分界：沿头部「赤道」（各方位水平外伸最大处）的空间曲面 ----------------
HEAD_C = (15.0, 2.0)
def equator_y(ang_deg, y_lo=88.0, y_hi=118.0):
    t = math.radians(ang_deg); best = None
    y = y_lo
    while y <= y_hi:
        _, xc, zc, aL, aR, bF, bB, n = interp(y)
        x, z = _pt(xc, zc, aL, aR, bF, bB, n, t)
        r = (x - HEAD_C[0]) * math.cos(t) + (z - HEAD_C[1]) * math.sin(t)
        if best is None or r > best[1]:
            best = (y, r)
        y += 0.25
    return best[0]

EQ_OFFSET = 0.0
def cap_halfspace_eq(ext=60.0):
    angs = list(range(-180, 181, 10))
    ey = [equator_y(a) for a in angs]
    # 平滑（3 点滑动平均，首尾相接）
    sm = [(ey[i - 1] + ey[i] + ey[(i + 1) % len(ey)]) / 3 for i in range(len(ey))]
    def f(x, z):
        a = math.degrees(math.atan2(z - HEAD_C[1], x - HEAD_C[0]))
        k = (a + 180) / 10.0; i0 = int(math.floor(k)); fr = k - i0
        return sm[i0 % len(sm)] * (1 - fr) + sm[(i0 + 1) % len(sm)] * fr + EQ_OFFSET
    xs = [-40 + 5 * i for i in range(23)]; zs = [-40 + 5 * j for j in range(19)]
    grid = [[V(x, f(x, z) if math.hypot(x - HEAD_C[0], z - HEAD_C[1]) > 6 else f(HEAD_C[0] + 6, HEAD_C[1]), z) for z in zs] for x in xs]
    bs = Part.BSplineSurface(); bs.interpolate(grid)
    face = bs.toShape()
    return face.extrude(V(0, ext, 0)), dict(zip(angs, [round(v, 1) for v in sm]))

LIP_X = (-4.0, 38.0)   # 面罩键左右范围（只占头部正面，不包两侧）
