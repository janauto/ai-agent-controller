"""Thumb-Arc MD-R2 外形与三件壳分件（路线 A）。
坐标沿用 R7 主板：X 宽（+X=拇指弧侧/正视右），Y 长（USB 端 Y=0），Z 厚（+Z=正面/拇指面）。mm。
外形 = 分象限超椭圆截面（左右半宽 aL/aR、前后半厚 bF/bB 可不等）沿 Y 放样，
截面中心随高度偏移形成「弯拇指」姿态；头帽以一张前低后高的斜面切出，切线即 L/R 面罩唇边。"""
import sys, math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as App, Part
V = App.Vector

# (y, xc, zc, aL, aR, bF, bB, n)
SECTIONS = [
    (-7.0, 13.0, 0.2, 5.8, 5.0, 4.6, 4.6, 2.2),
    (-6.2, 13.0, 0.2, 10.0, 8.6, 8.2, 8.2, 2.3),
    (-4.6, 13.2, 0.1, 13.4, 11.4, 10.8, 11.0, 2.4),
    (-2.0, 13.4, 0.0, 15.8, 13.4, 12.6, 12.8, 2.5),
    (3.0, 13.8, 0.0, 17.6, 14.4, 13.8, 13.6, 2.5),
    (14.0, 14.4, 0.1, 18.9, 14.1, 14.8, 14.0, 2.5),
    (32.0, 15.2, 0.4, 19.9, 13.3, 15.6, 14.4, 2.5),
    (50.0, 15.4, 0.6, 19.8, 13.1, 15.4, 14.4, 2.5),
    (66.0, 15.4, 0.8, 19.7, 13.5, 13.8, 13.2, 2.5),
    (76.0, 15.2, 1.2, 19.5, 14.8, 12.8, 12.2, 2.5),
    (83.0, 15.0, 2.4, 20.4, 18.4, 15.6, 12.6, 2.6),
    (89.0, 14.8, 3.6, 22.6, 24.0, 19.8, 14.0, 2.6),
    (96.0, 14.6, 3.6, 23.4, 28.4, 21.0, 15.6, 2.6),
    (103.0, 15.2, 2.4, 22.4, 29.4, 19.0, 16.6, 2.6),
    (109.0, 17.2, 0.4, 17.6, 26.6, 14.6, 15.4, 2.5),
    (113.6, 20.2, -1.8, 11.6, 21.8, 9.4, 12.6, 2.4),
    (117.2, 23.6, -3.8, 6.0, 15.0, 4.6, 8.6, 2.3),
    (119.2, 26.0, -5.0, 2.0, 7.0, 1.4, 4.0, 2.2),
    (119.8, 26.8, -5.4, 0.6, 1.8, 0.4, 1.0, 2.2),
]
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
    a = (aR if c >= 0 else aL) - off
    b = (bF if s >= 0 else bB) - off
    a, b = max(a, 0.3), max(b, 0.25)
    return (xc + a * math.copysign(abs(c) ** (2.0 / n), c), zc + b * math.copysign(abs(s) ** (2.0 / n), s))


def section_pts(sec, off=0.0, npts=96):
    y, xc, zc, aL, aR, bF, bB, n = sec
    return [(*_pt(xc, zc, aL, aR, bF, bB, n, 2 * math.pi * i / npts, off),) for i in range(npts)]


def section_wire(sec, off=0.0):
    y = sec[0]
    pts = [V(x, y, z) for (x, z) in section_pts(sec, off)]
    c = Part.BSplineCurve(); c.interpolate(Points=pts, PeriodicFlag=True)
    return Part.Wire(c.toShape())


def body_solid(off=0.0):
    secs = [s for s in SECTIONS if min(s[3], s[4]) - off > 0.7 and min(s[5], s[6]) - off > 0.6]
    sol = Part.makeLoft([section_wire(s, off) for s in secs], True, False)
    if sol.Volume < 0:
        sol.reverse()
    return sol


def interp(y):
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
VARIANT = os.environ.get('MD_VARIANT', 'A')

# ---------------- 拇指弧合模线（按 V18 主视/背视自由定义） ----------------
# 截面参数角 t（度）：0=右侧最外点，90=正面最前点，180=左侧，270=背面。
# 前透镜边界 t_f：头部唇边右端起，腰身段推到正面中线附近（ID 主视灰色约占正面一半），底部回收；
# 背面边界 t_b：背面偏左，留白色包边（ID 背视）。
SEAM_TF = [(-7.0, 72.0), (-4.6, 72.0), (-2.0, 74.0), (3.0, 77.0), (14.0, 84.0), (32.0, 88.0), (50.0, 85.0),
           (66.0, 79.0), (76.0, 73.0), (83.0, 71.0), (126.0, 71.0)]   # ≥71°：白壳单向出模的约束（白壳出模方向 160°，覆盖 70–250°）
SEAM_TF_ID = [(-7.0, 30.0), (-4.6, 46.0), (-2.0, 58.0), (3.0, 70.0), (14.0, 84.0), (32.0, 88.0), (50.0, 82.0),
              (66.0, 64.0), (76.0, 44.0), (83.0, 26.0), (89.0, 14.0), (96.0, 8.0), (126.0, 8.0)]   # 按 ID 主视（需滑块）
if VARIANT == 'B':
    SEAM_TF = SEAM_TF_ID
SEAM_TB = [(-7.0, 236.0), (14.0, 238.0), (50.0, 238.0), (78.0, 238.0), (92.0, 236.0), (126.0, 236.0)]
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


def body_parting_tool(ext=90.0):
    ys = [-12.0] + [s[0] for s in SECTIONS[1:-1]] + [126.0]
    lines = []
    for y in ys:
        yy = min(max(y, SECTIONS[0][0] + 0.05), SECTIONS[-2][0])
        (xr, zr), (xl, zl) = seam_points(yy)
        dx, dz = xr - xl, zr - zl; L = math.hypot(dx, dz); ux, uz = dx / L, dz / L
        lines.append(Part.Wire(Part.makeLine(V(xl - ux * 40, y, zl - uz * 40), V(xr + ux * 40, y, zr + uz * 40))))
    face = Part.makeLoft(lines, False, False).Faces[0]
    return face.extrude(D_WHITE * ext)


# ---------------- L/R 面罩键（头帽前上方）与背面卵石键 ----------------
VISOR = {'top_plane': (0.0, -0.62, 0.0, 99.5),   # 面罩上沿：y = 99.5 - 0.62*(z-?)... 用点法式见 visor_halfspace
         'gap': 0.35}
# S 形中缝（XY 平面内的折线，沿头帽开模方向拉伸成缝）
SPLIT_XY = [(15.0, 72.0), (15.2, 82.0), (16.0, 86.0), (18.2, 90.0), (21.6, 94.0), (25.0, 98.0), (28.0, 102.0), (31.0, 107.0), (34.0, 113.0), (37.0, 120.0)]
BACK_KEYS = {'VOICE': {'c': (11.0, 88.3), 'w': 16.0, 'h': 12.5}, 'DRAW': {'c': (11.0, 64.4), 'w': 15.0, 'h': 12.0}}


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


def build_shells(with_keys=True):
    outer = body_solid(0.0); inner = body_solid(WALL)
    shell = outer.cut(inner)
    lipH, capN = cap_halfspace()                  # 唇边斜面以上（仅用于界定面罩键下沿）
    eqH, eq_tab = cap_halfspace_eq()              # 赤道以上 = 头帽
    vzone = lipH.common(visor_halfspace()).common(Part.makeBox(LIP_X[1] - LIP_X[0], 80, 80, V(LIP_X[0], 60, -20)))
    tool = body_parting_tool()
    body = shell.cut(eqH).cut(vzone)
    if VARIANT == 'B':   # 头部并入白壳：白壳 = 身体白色部分 + 头帽
        body = shell.cut(vzone)
        out = dict(outer=outer, inner=inner, tool=tool, capN=capN, eq=eq_tab,
                   white=body.common(tool), grey=body.cut(tool))
        out['cap'] = Part.Shape()
    else:
        out = dict(outer=outer, inner=inner, tool=tool, capN=capN, eq=eq_tab,
                   cap=shell.common(eqH).cut(vzone), white=body.common(tool), grey=body.cut(tool))
    visor = shell.common(vzone)
    if not with_keys:
        out['visor'] = visor
        return out
    split = slit_from_polyline(SPLIT_XY, 0.175, V(0, 0, 1), length=80.0, z0=0.0)
    keys_lr = sorted(visor.cut(split).Solids, key=lambda q: q.BoundBox.Center.x)
    out['key_L'], out['key_R'] = keys_lr[0], keys_lr[-1]
    out['key_lr_count'] = len(keys_lr)
    for k, kd in BACK_KEYS.items():
        prism = pebble(kd['c'], kd['w'], kd['h'], 5.0, 40.0)
        hole = pebble(kd['c'], kd['w'], kd['h'], 5.0, 40.0, grow=0.15)
        out['key_' + k] = out['grey'].common(prism)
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
