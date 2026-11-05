"""智慧呆脑：原生形体（见 ../设计语言_智慧呆脑.md）。
元素：HEAD 前倾+右歪的超椭球「脑」；BODY 直内芯握持身；NECK 头身光滑并集；HEEL 承托脚跟；FACE 脸（唇边处外凸）。
线条：拇指弧 = 形体 ∩ 斜平面 ARC_PLANE；微笑 = 头 ∩ 脸平面 FACE_PLANE；中缝 = 竖直平面 SPLIT_PLANE。
API 与 md4_form 一致（field / section_radius / plane_radius / section_planes / classify ...），供预览与 CAD 共用。"""
import math
import numpy as np
from scipy.interpolate import CubicSpline

P = {
    'xc': 12.6, 'zc': 0.8,
    # BODY（直内芯）
    'y':  [-6.0, 4.0, 20.0, 34.0, 50.0, 64.0, 78.0, 92.0, 104.0],
    'aL': [15.6, 16.8, 17.4, 17.4, 17.0, 16.9, 17.2, 17.6, 17.6],
    'aR': [15.6, 16.6, 17.0, 16.6, 16.0, 15.8, 16.2, 16.6, 16.6],
    'bF': [13.0, 14.0, 14.4, 14.2, 13.6, 13.2, 13.6, 14.0, 14.0],
    'bB': [13.0, 15.0, 15.8, 15.6, 14.6, 13.6, 13.4, 13.6, 13.6],
    'n':  [2.3, 2.4, 2.5, 2.5, 2.5, 2.5, 2.5, 2.5, 2.5],
    'body_top': 98.0, 'body_top_r': 10.0,
    # HEAD（脑）：中心、半轴、指数、前倾（绕 X，正值=脸朝上前）与右歪（绕 Z，正值=右侧抬高）
    'h_c': [14.4, 96.0, 3.0], 'h_a': 22.5, 'h_b': 17.5, 'h_d': 18.0, 'h_n': 2.3,
    'h_pitch': 14.0, 'h_roll': 8.0, 'neck_k': 12.0,
    # HEEL
    'bot_y0': -4.0, 'bot_c': 0.010, 'bot_r': 6.0,
    # FACE：脸平面（过 face_p，法线 face_n），唇边外凸量
    'face_p': [14.0, 86.0, 15.5], 'face_n': [0.0, 0.50, 0.866], 'face_smile': 0.020, 'face_proud': 1.1, 'face_fade': 10.0,
    # 拇指弧平面：过三点（微笑右端附近 / 腰部右前 / 脚跟右后）
    # 拇指弧：从「拇指视角」arc_view 看去的一个大圆，过三个设计控制点（表面上的极角/高度）投影而成
    'arc_view': [0.62, 0.18, 0.76],
    'arc_ctrl': [[88.0, 34.0], [52.0, 66.0], [4.0, 18.0]],          # (y, 极角°)：微笑右端 / 腰部最前点 / 脚跟右侧
    # 背面包边：竖直平面，过两个极角（左后、右侧），右后一侧为灰
    'rim_angles': [222.0, 322.0], 'rim_y': 50.0,
    # 中缝平面：竖直，过 split_x，绕 Y 转 split_rot 度
    'split_x': 13.2, 'split_rot': 4.0,
    # 背键（XY 投影上的卵石，位于背面）
    'back_keys': {'VOICE': [13.0, 78.0, 7.4, 5.8], 'DRAW': [11.0, 63.0, 7.0, 5.6]},
}

_S = {}
def refresh():
    for k in ('aL', 'aR', 'bF', 'bB', 'n'):
        _S[k] = CubicSpline(P['y'], P[k], bc_type='natural')
refresh()

def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)

def smax(a, b, k):
    return -smin(-a, -b, k)

def _rot():
    p, r = math.radians(P['h_pitch']), math.radians(P['h_roll'])
    Rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    Rz = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    return Rz @ Rx            # 局部→世界

def head_up():
    return _rot() @ np.array([0, 1.0, 0])

def body_field(x, y, z):
    yc = np.clip(y, P['y'][0], P['y'][-1])
    aL, aR, bF, bB, n = (_S[k](yc) for k in ('aL', 'aR', 'bF', 'bB', 'n'))
    dx = x - P['xc']; dz = z - P['zc']
    a = np.where(dx >= 0, aR, aL); b = np.where(dz >= 0, bF, bB)
    rho = (np.abs(dx / a) ** n + np.abs(dz / b) ** n) ** (1 / n)
    f = (rho - 1) * (a + b) / 2
    f = smax(f, y - P['body_top'], P['body_top_r'])                       # 身体在头内收顶
    dxh = x - P['xc']; dzh = z - P['zc']
    f = smax(f, P['bot_y0'] + P['bot_c'] * (dxh * dxh + dzh * dzh) - y, P['bot_r'])   # 脚跟
    return f

def head_field(x, y, z):
    R = _rot().T
    c = np.array(P['h_c'])
    X = np.stack([np.asarray(x, float) - c[0], np.asarray(y, float) - c[1], np.asarray(z, float) - c[2]], -1)
    L = X @ R.T
    n = P['h_n']
    rho = (np.abs(L[..., 0] / P['h_a']) ** n + np.abs(L[..., 1] / P['h_b']) ** n + np.abs(L[..., 2] / P['h_d']) ** n) ** (1 / n)
    return (rho - 1) * (P['h_a'] + P['h_b'] + P['h_d']) / 3

def face_d(x, y, z):
    """脸的边界：倾斜平面减去关于 x 的抛物项 → 与头部相交得到中间低、两侧上扬的「微笑」唇边。"""
    n = np.array(P['face_n']); n = n / np.linalg.norm(n); p = np.array(P['face_p'])
    d = (np.asarray(x) - p[0]) * n[0] + (np.asarray(y) - p[1]) * n[1] + (np.asarray(z) - p[2]) * n[2]
    return d - P.get('face_smile', 0.0) * (np.asarray(x) - p[0]) ** 2

def in_face(x, y, z):
    return face_d(x, y, z) >= 0

def field(x, y, z, keys=True):
    f = smin(body_field(x, y, z), head_field(x, y, z), P['neck_k'])
    if keys:
        d = face_d(x, y, z)
        g = np.where(d < 0, 0.0, np.clip(1 - d / P['face_fade'], 0, 1) ** 2)      # 唇边处外凸，向上融平
        g = np.where((d >= 0) & (d < 1.5), 1.0, g)
        f = f - P['face_proud'] * g
    return f

def surf_point(y, ang_deg):
    r = section_radius(y, [math.radians(ang_deg)])[0]
    a = math.radians(ang_deg)
    return np.array([P['xc'] + r * math.cos(a), y, P['zc'] + r * math.sin(a)])

_ARC = {}
def arc_circle():
    """拇指弧圆：在垂直于拇指视线的平面内，过三控制点投影的外接圆。返回 (视线 v, 基 e1, e2, 圆心 c2, 半径 R)。"""
    key = (tuple(P['arc_view']), tuple(map(tuple, P['arc_ctrl'])), P['h_c'][1], P['aR'][4])
    if key in _ARC:
        return _ARC[key]
    v = np.array(P['arc_view'], float); v /= np.linalg.norm(v)
    e1 = np.cross([0, 1.0, 0], v); e1 /= np.linalg.norm(e1); e2 = np.cross(v, e1)
    pts = [surf_point(y, a) for y, a in P['arc_ctrl']]
    q = np.array([[p @ e1, p @ e2] for p in pts])
    (x1, y1), (x2, y2), (x3, y3) = q
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    ux = ((x1 ** 2 + y1 ** 2) * (y2 - y3) + (x2 ** 2 + y2 ** 2) * (y3 - y1) + (x3 ** 2 + y3 ** 2) * (y1 - y2)) / d
    uy = ((x1 ** 2 + y1 ** 2) * (x3 - x2) + (x2 ** 2 + y2 ** 2) * (x1 - x3) + (x3 ** 2 + y3 ** 2) * (x2 - x1)) / d
    c2 = np.array([ux, uy]); R = float(np.linalg.norm(q[0] - c2))
    _ARC[key] = (v, e1, e2, c2, R)
    return _ARC[key]

def in_lens(p):
    v, e1, e2, c2, R = arc_circle()
    q = np.array([p @ e1, p @ e2])
    return np.linalg.norm(q - c2) < R

_RIM = {}
def rim_plane():
    key = (tuple(P['rim_angles']), P['rim_y'])
    if key in _RIM:
        return _RIM[key]
    a0 = surf_point(P['rim_y'], P['rim_angles'][0]); a1 = surf_point(P['rim_y'], P['rim_angles'][1])
    t = a1 - a0; n = np.cross([0, 1.0, 0], t); n /= np.linalg.norm(n)
    ref = np.array([P['xc'] + 8.0, 50.0, P['zc'] - 12.0])
    if (ref - a0) @ n < 0:
        n = -n
    _RIM[key] = (a0, n)
    return a0, n

def in_back(p):
    a0, n = rim_plane()
    return (p - a0) @ n > 0

def split_plane():
    r = math.radians(P['split_rot'])
    return np.array([P['split_x'], 0, 0]), np.array([math.cos(r), 0, -math.sin(r)])

def classify(p):
    """0 白 1 灰 2 L 3 R 4 VOICE 5 DRAW"""
    grey = in_back(p) or in_lens(p)
    if not grey and in_face(*p):
        s0, sn = split_plane()
        return 2 if (p - s0) @ sn < 0 else 3
    if grey and p[2] < P['zc']:
        for k, (kx, ky, hw, hh) in P['back_keys'].items():
            if ((abs(p[0] - kx) / hw) ** 3 + (abs(p[1] - ky) / hh) ** 3) <= 1:
                return 4 if k == 'VOICE' else 5
    return 1 if grey else 0

# ---------------- 截面平面族（身体水平；进入头部后法线转向头部向上轴）----------------
def top_normal():
    return head_up()

def plane_radius(O, U, Wv, thetas, off=0.0, keys=True, rmax=50.0):
    th = np.asarray(thetas, float)
    lo = np.zeros_like(th); hi = np.full_like(th, rmax)
    for _ in range(40):
        mid = (lo + hi) / 2
        pts = O[None, :] + mid[:, None] * (np.cos(th)[:, None] * U[None, :] + np.sin(th)[:, None] * Wv[None, :])
        f = field(pts[:, 0], pts[:, 1], pts[:, 2], keys) + off
        inside = f < 0
        lo = np.where(inside, mid, lo); hi = np.where(inside, hi, mid)
    return (lo + hi) / 2

def section_radius(y, thetas, off=0.0, keys=True):
    O = np.array([P['xc'], y, P['zc']])
    return plane_radius(O, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), thetas, off, keys)

def _frame(N):
    N = N / np.linalg.norm(N)
    U = np.array([1.0, 0, 0]) - N * N[0]; U /= np.linalg.norm(U)
    Wv = np.cross(U, N)
    if Wv[2] < 0:
        Wv = -Wv
    return N, U, Wv

def _inside(p, off=0.0):
    return field(p[0], p[1], p[2]) + off < 0

def section_planes(off=0.0, ds=4.0, y_turn=80.0, k=0.4, rend=1.0, nth=64, dy=None):
    th = np.linspace(0, 2 * np.pi, nth, endpoint=False)
    nt = top_normal(); yb = -12.0
    while not _inside(np.array([P['xc'], yb, P['zc']]), off):
        yb += 0.05
    pl = []; y = yb + 0.25
    # 承托脚跟：从截面半径达到 heel_flat_r 处起放样，底部为平面接地印面（避免近平铺处插值下陷）
    fr0 = _frame(np.array([0, 1.0, 0]))
    while plane_radius(np.array([P['xc'], y, P['zc']]), fr0[1], fr0[2], th, off).max() < P.get('heel_flat_r', 9.0) - off:
        y += 0.05
    while y < y_turn:
        O = np.array([P['xc'], y, P['zc']]); fr = _frame(np.array([0, 1.0, 0]))
        r = plane_radius(O, fr[1], fr[2], th, off)
        pl.append((O, *fr)); y += min(ds, max(0.6, k * r.max()))
    hc = np.array(P['h_c']); y_top = hc[1] + P['h_b']
    O = np.array([P['xc'], y_turn, P['zc']]); step = ds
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

in_keyzone = in_face      # 预览脚本兼容名



def classify_many(Pts):
    """向量化分类：0 白 1 灰 2 L 3 R 4 VOICE 5 DRAW"""
    Pts = np.asarray(Pts, float)
    a0, n = rim_plane(); back = (Pts - a0) @ n > 0
    v, e1, e2, c2, R = arc_circle(); q = np.stack([Pts @ e1, Pts @ e2], -1)
    lens = np.linalg.norm(q - c2, axis=1) < R
    grey = back | lens
    fd = face_d(Pts[:, 0], Pts[:, 1], Pts[:, 2]) >= 0
    s0, sn = split_plane(); side = (Pts - s0) @ sn
    out = np.where(grey, 1, 0)
    face = (~grey) & fd
    out = np.where(face & (side < 0), 2, out); out = np.where(face & (side >= 0), 3, out)
    for k, (kx, ky, hw, hh) in P['back_keys'].items():
        m = grey & (Pts[:, 2] < P['zc']) & (((np.abs(Pts[:, 0] - kx) / hw) ** 3 + (np.abs(Pts[:, 1] - ky) / hh) ** 3) <= 1)
        out = np.where(m, 4 if k == 'VOICE' else 5, out)
    return out
