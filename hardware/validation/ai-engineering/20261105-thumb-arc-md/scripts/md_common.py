"""Thumb-Arc MD 公共几何：外形截面、开模方向、合模线（轮廓线）计算。
坐标沿用 R7 主板坐标：X 宽（0..24 为板宽，+X 为正视右侧/拇指弧侧），
Y 长（USB 端 Y=0，向上），Z 厚（板背面 Z=0，板正面 Z=1.2，+Z 为正面/拇指面）。单位 mm。
用 FreeCAD 自带 Python 运行。"""
import sys, math, json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as App, Part

V = App.Vector

# ---------------- 外形截面（ID 意图：Thumb Arc V18 渲染图；数值为本轮 MD 提案） ----------------
# (y, xc, zc, a 半宽X, b 半厚Z)
SECTIONS = [
    (-1.6, 12.0, -1.6, 16.6, 12.6),
    (-0.6, 12.0, -1.5, 17.9, 13.6),
    (2.0, 12.0, -1.3, 18.8, 14.3),
    (10.0, 12.1, -0.7, 19.2, 14.7),
    (30.0, 12.5, 0.4, 18.6, 14.4),
    (50.0, 13.0, 1.3, 18.4, 14.4),
    (68.0, 13.7, 2.2, 19.4, 15.0),
    (84.0, 14.6, 3.1, 21.4, 15.9),
    (97.0, 15.3, 3.8, 23.2, 16.6),
    (105.0, 15.6, 4.0, 22.8, 16.2),
    (110.5, 15.6, 3.9, 20.0, 14.2),
    (114.2, 15.5, 3.6, 14.6, 10.4),
    (116.4, 15.3, 3.3, 7.8, 5.6),
    (117.4, 15.2, 3.1, 2.2, 1.6),
]
SE_N = 2.6          # 超椭圆指数
WALL = 1.6          # 名义壁厚
THETA_DEG = 35.0    # 开模/装配轴绕 Y 轴倾角
TH = math.radians(THETA_DEG)
D_WHITE = V(-math.sin(TH), 0, math.cos(TH))   # 白色主壳出模方向（前左）
D_GREY = V(math.sin(TH), 0, -math.cos(TH))    # 灰色后盖出模方向（后右）


def se_point(xc, zc, a, b, t, n=SE_N):
    c, s = math.cos(t), math.sin(t)
    x = xc + a * math.copysign(abs(c) ** (2.0 / n), c)
    z = zc + b * math.copysign(abs(s) ** (2.0 / n), s)
    return x, z


def se_normal(a, b, t, n=SE_N):
    """t 处外法线（未归一），由隐式方程梯度求。"""
    c, s = math.cos(t), math.sin(t)
    xp = math.copysign(abs(c) ** (2.0 / n), c)
    zp = math.copysign(abs(s) ** (2.0 / n), s)
    gx = (n / a) * math.copysign(abs(xp) ** (n - 1), xp)
    gz = (n / b) * math.copysign(abs(zp) ** (n - 1), zp)
    L = math.hypot(gx, gz) or 1.0
    return gx / L, gz / L


def section_wire(y, xc, zc, a, b, off=0.0, npts=64):
    a2, b2 = max(a - off, 0.3), max(b - off, 0.25)
    pts = []
    for i in range(npts):
        t = 2 * math.pi * i / npts
        x, z = se_point(xc, zc, a2, b2, t)
        pts.append(V(x, y, z))
    c = Part.BSplineCurve()
    c.interpolate(Points=pts, PeriodicFlag=True)
    return Part.Wire(c.toShape())


def body_solid(off=0.0, ymin=None, ymax=None):
    secs = []
    for (y, xc, zc, a, b) in SECTIONS:
        if a - off < 0.8 or b - off < 0.6:
            continue
        secs.append((y, xc, zc, a, b))
    wires = [section_wire(y, xc, zc, a, b, off) for (y, xc, zc, a, b) in secs]
    s = Part.makeLoft(wires, True, False)
    if s.Volume < 0:
        s.reverse()
    return s


def interp_section(y):
    S = SECTIONS
    if y <= S[0][0]:
        return S[0][1:]
    for i in range(len(S) - 1):
        y0, y1 = S[i][0], S[i + 1][0]
        if y0 <= y <= y1:
            f = (y - y0) / (y1 - y0)
            return tuple(S[i][k] + f * (S[i + 1][k] - S[i][k]) for k in range(1, 5))
    return S[-1][1:]


def silhouette_ts(a, b, d=(-math.sin(TH), math.cos(TH))):
    """返回截面上法线与出模方向垂直的两个参数 t（右前、左后）。"""
    def g(t):
        nx, nz = se_normal(a, b, t)
        return nx * d[0] + nz * d[1]
    roots = []
    N = 720
    prev = g(0.0)
    for i in range(1, N + 1):
        t = 2 * math.pi * i / N
        cur = g(t)
        if prev == 0 or prev * cur < 0:
            lo, hi = 2 * math.pi * (i - 1) / N, t
            for _ in range(60):
                mid = (lo + hi) / 2
                if g(lo) * g(mid) <= 0:
                    hi = mid
                else:
                    lo = mid
            roots.append((lo + hi) / 2)
        prev = cur
    return roots


def silhouette_points(y):
    xc, zc, a, b = interp_section(y)
    out = []
    for t in silhouette_ts(a, b):
        x, z = se_point(xc, zc, a, b, t)
        out.append((x, z, t))
    out.sort(key=lambda p: -p[0])   # 右(+X)在前
    return out  # [右前点, 左后点]


def parting_tool(ext=60.0):
    """以每个截面两轮廓点连线（向外延长）放样成分模面，再沿白壳出模方向拉伸成“白色侧”实体。"""
    ys = [-8.0] + [s[0] for s in SECTIONS[1:-1]] + [124.0]
    lines = []
    for y in ys:
        yy = min(max(y, SECTIONS[0][0] + 0.01), SECTIONS[-2][0])
        (xr, zr, _), (xl, zl, _) = silhouette_points(yy)
        dx, dz = xr - xl, zr - zl
        L = math.hypot(dx, dz)
        ux, uz = dx / L, dz / L
        p0 = V(xl - ux * 30, y, zl - uz * 30)
        p1 = V(xr + ux * 30, y, zr + uz * 30)
        lines.append(Part.Wire(Part.makeLine(p0, p1)))
    surf = Part.makeLoft(lines, False, False)
    face = surf.Faces[0]
    tool = face.extrude(D_WHITE * ext)
    return tool, face


def stats(s):
    b = s.BoundBox
    return {'valid': s.isValid(), 'solids': len(s.Solids), 'volume_mm3': round(s.Volume, 3),
            'bbox_mm': [round(v, 3) for v in (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)]}
