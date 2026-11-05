"""Thumb-Arc R4：以设计元素组合形体（隐式场 + 光滑布尔），再取截面供 CAD 放样。
设计元素（见 ../设计理念解读_V18拇指弧.md）：
  BODY  直内芯截面场（左右/前后半径随高度变化，腰身轻收、掌鼓、虎口让位）
  TOP   后扫顶面：自左前低处向右后高处斜升的微凸面，与身体以大圆角相交 → 柔方肩、上沿短而后扫，非穹顶
  HEEL  承托脚跟：微凸底面，与身体以圆角相交
  KEYS  肩面键区：唇边（微笑线）以上、头部前半，整体外凸 KEY_PROUD → 唇边台阶
本模块只依赖 numpy/scipy，可单独用于快速出图与校核；CAD 放样在 md4_shape.py。"""
import math
import numpy as np
from scipy.interpolate import CubicSpline

P = {
    # BODY：站位 y 与半径（mm）。直内芯：中心 xc/zc 恒定。
    'y':  [-6.0, 4.0, 22.0, 42.0, 60.0, 74.0, 86.0, 98.0, 110.0, 125.0],
    'aL': [15.4, 16.6, 17.4, 17.4, 17.1, 17.3, 18.6, 20.0, 20.4, 20.4],
    'aR': [15.4, 16.6, 16.8, 16.2, 15.7, 16.4, 20.4, 24.8, 26.4, 26.4],
    'bF': [12.8, 14.2, 15.0, 15.0, 14.2, 13.8, 16.4, 18.8, 18.4, 18.0],
    'bB': [12.8, 14.8, 15.8, 15.6, 15.0, 14.2, 14.0, 14.6, 15.4, 15.6],
    'n':  [2.3, 2.4, 2.5, 2.5, 2.5, 2.6, 2.8, 3.0, 3.1, 3.1],
    'xc': 12.6, 'zc': 0.8,
    # TOP：y_top(x,z) = y0 + kx (x - xc) - kz (z - zc) - c ((x-xc)^2 + (z-zc)^2)
    'top_y0': 109.0, 'top_kx': 0.14, 'top_kz': 0.16, 'top_c': 0.008, 'top_r': 9.0,
    # HEEL：y_bot(x,z) = y0 + c r^2
    'bot_y0': -4.5, 'bot_c': 0.010, 'bot_r': 6.0,
    # KEYS：唇边 y = lip_y0 + lip_k (x - xc)^2 ；键区覆盖 z > key_zb 的头部前半
    'lip_y0': 86.0, 'lip_k': 0.014, 'key_zb': -5.0, 'brow_zb': 3.0, 'key_proud': 1.4,
}

def _spl(key):
    return CubicSpline(P['y'], P[key], bc_type='natural')
_S = {}
def refresh():
    for k in ('aL', 'aR', 'bF', 'bB', 'n'):
        _S[k] = _spl(k)
refresh()

def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)

def smax(a, b, k):
    return -smin(-a, -b, k)

def body_field(x, y, z):
    """近似有符号距离（mm，外正内负）：超椭圆归一化距离 × 局部平均半径。"""
    yc = np.clip(y, P['y'][0], P['y'][-1])
    aL, aR, bF, bB, n = (_S[k](yc) for k in ('aL', 'aR', 'bF', 'bB', 'n'))
    dx = x - P['xc']; dz = z - P['zc']
    a = np.where(dx >= 0, aR, aL); b = np.where(dz >= 0, bF, bB)
    rho = (np.abs(dx / a) ** n + np.abs(dz / b) ** n) ** (1 / n)
    return (rho - 1) * (a + b) / 2 * np.minimum(1.0, 1.0 / np.maximum(rho, 1e-6)) ** 0

def top_field(x, y, z):
    dx = x - P['xc']; dz = z - P['zc']
    yt = P['top_y0'] + P['top_kx'] * dx - P['top_kz'] * dz - P['top_c'] * (dx * dx + dz * dz)
    return (y - yt) / math.sqrt(1 + P['top_kx'] ** 2 + P['top_kz'] ** 2)

def heel_field(x, y, z):
    dx = x - P['xc']; dz = z - P['zc']
    return P['bot_y0'] + P['bot_c'] * (dx * dx + dz * dz) - y

def in_keyzone(x, y, z):
    ylip = P['lip_y0'] + P['lip_k'] * (x - P['xc']) ** 2
    return (y >= ylip) & (z >= P['key_zb'])

def field(x, y, z, keys=True):
    f = body_field(x, y, z)
    f = smax(f, top_field(x, y, z), P['top_r'])
    f = smax(f, heel_field(x, y, z), P['bot_r'])
    if keys:
        # 唇边「眉骨」：键区下沿处外凸 key_proud，向上 2–10 mm 内光顺回零（只在唇边形成台阶）
        d = y - (P['lip_y0'] + P['lip_k'] * (x - P['xc']) ** 2)
        g = np.where(d < 0, 0.0, np.where(d < 2.0, 1.0, np.clip(1 - (d - 2.0) / 8.0, 0, 1) ** 2 * (3 - 2 * np.clip(1 - (d - 2.0) / 8.0, 0, 1))))
        front = np.clip((z - P['brow_zb']) / 4.0, 0, 1)
        f = f - P['key_proud'] * g * front
    return f

def section_radius(y, thetas, off=0.0, keys=True, rmax=45.0):
    """在高度 y、极角 theta（绕 xc,zc；0=+X，90°=+Z 正面）上求 field = -off 的半径（二分）。"""
    th = np.asarray(thetas, float)
    lo = np.zeros_like(th); hi = np.full_like(th, rmax)
    cx, cz = P['xc'], P['zc']
    for _ in range(40):
        mid = (lo + hi) / 2
        f = field(cx + mid * np.cos(th), np.full_like(th, y), cz + mid * np.sin(th), keys) + off
        inside = f < 0
        lo = np.where(inside, mid, lo); hi = np.where(inside, hi, mid)
    return (lo + hi) / 2

def y_extent(off=0.0):
    """形体最低/最高点（中心轴附近搜索）。"""
    ys = np.linspace(-12, 140, 1521)
    th = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    ok = []
    for y in ys:
        r = section_radius(y, th, off)
        if r.max() > 0.3:
            ok.append(y)
    return min(ok), max(ok)


# ---------------- 截面平面族：身体水平，进入头部后逐渐转向，顶部与后扫顶面平行 ----------------
def top_normal():
    n = np.array([-P['top_kx'], 1.0, P['top_kz']]); return n / np.linalg.norm(n)

def plane_radius(O, U, Wv, thetas, off=0.0, keys=True, rmax=45.0):
    th = np.asarray(thetas, float)
    lo = np.zeros_like(th); hi = np.full_like(th, rmax)
    for _ in range(40):
        mid = (lo + hi) / 2
        pts = O[None, :] + mid[:, None] * (np.cos(th)[:, None] * U[None, :] + np.sin(th)[:, None] * Wv[None, :])
        f = field(pts[:, 0], pts[:, 1], pts[:, 2], keys) + off
        inside = f < 0
        lo = np.where(inside, mid, lo); hi = np.where(inside, hi, mid)
    return (lo + hi) / 2

def _frame(N):
    N = N / np.linalg.norm(N)
    U = np.array([1.0, 0, 0]) - N * N[0]; U /= np.linalg.norm(U)
    Wv = np.cross(U, N)
    if Wv[2] < 0:
        Wv = -Wv
    return N, U, Wv

def _inside(p, off=0.0):
    return field(p[0], p[1], p[2]) + off < 0

def section_planes(off=0.0, ds=4.0, y_turn=82.0, k=0.4, rend=1.0, nth=64, dy=None):
    """CAD 放样用截面平面族：身体水平；y>y_turn 后法线按高度进度转向顶面法线。
    间距 = min(ds, k·截面半径)：随截面半径平滑递减（间距突变会导致放样振荡）；越界时步长减半重试，直到半径 < rend。"""
    th = np.linspace(0, 2 * np.pi, nth, endpoint=False)
    nt = top_normal(); yb = -12.0
    while not _inside(np.array([P['xc'], yb, P['zc']]), off):
        yb += 0.05
    pl = []; y = yb + 0.25
    while y < y_turn:
        O = np.array([P['xc'], y, P['zc']]); fr = _frame(np.array([0, 1.0, 0]))
        r = plane_radius(O, fr[1], fr[2], th, off)
        pl.append((O, *fr)); y += min(ds, max(0.6, k * r.max()))
    y_top = P['top_y0'] + 8.0; O = np.array([P['xc'], y_turn, P['zc']]); step = ds
    for _ in range(400):
        u = float(np.clip((O[1] - y_turn) / (y_top - y_turn), 0, 1)); w = u * u * (3 - 2 * u)
        N, U, Wv = _frame((1 - w) * np.array([0, 1.0, 0]) + w * nt)
        On = O + N * step; r = plane_radius(On, U, Wv, th, off)
        if r.max() < rend:
            if step > 0.15:
                step *= 0.5; continue
            break
        cen = On + (np.mean(r * np.cos(th)) * U + np.mean(r * np.sin(th)) * Wv); O = On + 0.5 * (cen - On)
        pl.append((O.copy(), N, U, Wv)); step = min(ds, max(0.3, k * r.max()))
    return pl
