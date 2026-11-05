"""智慧呆毛：整机即一撮呆毛（见 ../设计语言_智慧呆毛.md）。
形体 = 沿三维脊线扫掠的扁圆截面（旋转最小化标架）；隐式场由最近脊线点的局部坐标给出。
线条：拇指弧 = 局部角度线 φf(s)（与发束弧度平行）；背面包边 = 局部角度线 φb；L/R 键 = 唇边以上正面；中缝 = 竖直平面。"""
import math
import numpy as np
from scipy.interpolate import CubicSpline, make_interp_spline
from scipy.spatial import cKDTree

P = {
    # 脊线控制点（发根→发梢）：主板段竖直，之后弯向右(+X)后(-Z)上
    'spine': [[12.6, -4.0, 0.6], [12.6, 30.0, 0.6], [12.6, 70.0, 0.6], [13.0, 92.0, 0.4],
              [16.0, 104.0, -1.0], [22.0, 113.0, -3.5], [29.0, 118.5, -6.5], [35.0, 120.5, -9.5], [39.0, 119.0, -12.0]],
    # 截面沿弧长比例 s：发根细 → 左侧外鼓/右侧内凹（C 弧）→ 上部最饱满 → 发梢渐细并微卷
    's':  [0.0, 0.04, 0.15, 0.30, 0.45, 0.58, 0.68, 0.78, 0.85, 0.91, 0.95, 0.985, 1.0],
    'aL': [9.5, 15.0, 17.6, 19.0, 18.6, 17.4, 18.2, 20.0, 19.4, 15.0, 9.0, 3.6, 0.6],
    'aR': [9.5, 15.0, 17.0, 16.6, 16.0, 15.8, 17.4, 21.0, 20.6, 16.0, 9.6, 3.9, 0.6],
    'bF': [8.5, 12.8, 14.4, 15.0, 14.4, 13.8, 15.6, 17.2, 16.0, 12.0, 7.2, 2.9, 0.6],
    'bB': [8.5, 13.6, 15.8, 16.2, 15.0, 14.0, 14.4, 15.4, 14.6, 11.0, 6.6, 2.7, 0.6],
    'n':  [2.2, 2.35, 2.45, 2.5, 2.5, 2.5, 2.55, 2.6, 2.55, 2.45, 2.35, 2.2, 2.2],
    'heel_y': -4.6, 'heel_r': 5.0,
    # 线条：局部极角（度；0=e1 右，90=e2 前）
    'phi_f': [[0.0, 20.0], [0.15, 48.0], [0.3, 66.0], [0.45, 70.0], [0.58, 58.0], [0.68, 42.0], [0.75, 28.0], [0.82, 6.0], [0.9, -20.0], [1.0, -40.0]],
    'phi_b': 216.0,
    # 键区：唇边（世界坐标 y = lip_y0 + lip_k (x - xc)^2）以上、正面（局部角 30–160°）、y < key_top
    'lip_y0': 84.0, 'lip_k': 0.018, 'key_phi': [12.0, 172.0], 'key_proud': 1.0, 'key_fade': 9.0,
    'key_ell': [13.0, 94.0, 15.5, 12.5, 2.6],          # 键区外缘：环绕拇指落点的圆润区域（中心 x,y、半宽、半高、指数）
    'split_x': 12.8, 'split_rot': 6.0,
    'back_keys': {'VOICE': [13.2, 78.0, 7.4, 5.8], 'DRAW': [11.0, 63.0, 7.0, 5.6]},
}

N_SP = 1600
_C = {}

def _build():
    C = np.array(P['spine'], float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    sp = CubicSpline(d / d[-1], C, bc_type='natural')
    u = np.linspace(0, 1, N_SP)
    X = sp(u); Tg = sp(u, 1); Tg /= np.linalg.norm(Tg, axis=1, keepdims=True)
    # 按真实弧长重参数化
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]; s = L / L[-1]
    e1 = np.zeros_like(X); e1[0] = np.array([1.0, 0, 0]) - Tg[0] * Tg[0, 0]; e1[0] /= np.linalg.norm(e1[0])
    for i in range(N_SP - 1):
        v1 = X[i + 1] - X[i]; c1 = v1 @ v1
        rL = e1[i] - (2 / c1) * (v1 @ e1[i]) * v1; tL = Tg[i] - (2 / c1) * (v1 @ Tg[i]) * v1
        v2 = Tg[i + 1] - tL; c2 = v2 @ v2
        e1[i + 1] = rL - (2 / c2) * (v2 @ rL) * v2 if c2 > 1e-14 else rL
    e2 = np.cross(Tg, e1)
    if e2[N_SP // 3, 2] < 0:
        e2 = -e2
    prof = {k: make_interp_spline(P['s'], P[k], k=3)(s) for k in ('aL', 'aR', 'bF', 'bB', 'n')}
    pf = np.array(P['phi_f']); phif = make_interp_spline(pf[:, 0], pf[:, 1], k=3)(s)
    _C.update(X=X, T=Tg, e1=e1, e2=e2, s=s, prof=prof, phif=phif, tree=cKDTree(X), L=L[-1])

def refresh():
    _C.clear(); _build()
refresh()

def local(p):
    """返回 (最近脊线索引, 沿切向偏移, 局部 u(e1), w(e2))。"""
    p = np.atleast_2d(p)
    _, i = _C['tree'].query(p)
    d = p - _C['X'][i]
    return i, (d * _C['T'][i]).sum(1), (d * _C['e1'][i]).sum(1), (d * _C['e2'][i]).sum(1)

def field(x, y, z, keys=True):
    shp = np.shape(x)
    p = np.stack([np.ravel(x), np.ravel(y), np.ravel(z)], -1).astype(float)
    i, t, u, w = local(p)
    pr = _C['prof']
    aL, aR, bF, bB, n = pr['aL'][i], pr['aR'][i], pr['bF'][i], pr['bB'][i], pr['n'][i]
    a = np.where(u >= 0, aR, aL); b = np.where(w >= 0, bF, bB)
    rho = (np.abs(u / a) ** n + np.abs(w / b) ** n) ** (1 / n)
    f = (rho - 1) * (a + b) / 2
    # 两端：发根平面承托，发梢末端以切向距离收口
    end = i >= N_SP - 2
    f = np.where(end, np.maximum(f, np.sqrt(np.maximum(t, 0) ** 2 + np.maximum(f + (a + b) / 2, 0) ** 2) - (a + b) / 2), f)
    f = np.maximum(f, P['heel_y'] - p[:, 1])
    if keys:
        dk = key_depth(p, i, u, w)
        g = np.where(dk < 0, 0.0, np.where(dk < 1.5, 1.0, np.clip(1 - (dk - 1.5) / P['key_fade'], 0, 1) ** 2))
        f = f - P['key_proud'] * g
    return f.reshape(shp)

def key_depth(p, i=None, u=None, w=None):
    """键区内为正（距唇边的高度），外为负。"""
    if i is None:
        i, _, u, w = local(p)
    ylip = P['lip_y0'] + P['lip_k'] * (p[:, 0] - P['spine'][2][0]) ** 2
    phi = np.degrees(np.arctan2(w, u))
    front = (phi > P['key_phi'][0]) & (phi < P['key_phi'][1])
    kx, ky, hw, hh, en = P['key_ell']
    ell = 1 - ((np.abs(p[:, 0] - kx) / hw) ** en + (np.abs(p[:, 1] - ky) / hh) ** en)
    return np.where(front & (ell > 0), p[:, 1] - ylip, -1.0)

def classify_many(Pts):
    Pts = np.asarray(Pts, float)
    i, t, u, w = local(Pts)
    phi = np.degrees(np.arctan2(w, u))                     # -180..180
    pf = _C['phif'][i]; pb = P['phi_b'] - 360.0             # 灰：从 pf 顺时针到 pb
    a = np.where(phi <= pf, phi, phi - 360.0)
    grey = (a >= pb) & (a <= pf)
    keyz = (~grey) & (key_depth(Pts, i, u, w) >= 0)
    r = math.radians(P['split_rot']); sn = np.array([math.cos(r), 0, -math.sin(r)]); s0 = np.array([P['split_x'], 0, 0])
    side = (Pts - s0) @ sn
    out = np.where(grey, 1, 0)
    out = np.where(keyz & (side < 0), 2, out); out = np.where(keyz & (side >= 0), 3, out)
    for k, (kx, ky, hw, hh) in P['back_keys'].items():
        m = grey & (w < 0) & (((np.abs(Pts[:, 0] - kx) / hw) ** 3 + (np.abs(Pts[:, 1] - ky) / hh) ** 3) <= 1)
        out = np.where(m, 4 if k == 'VOICE' else 5, out)
    return out

def classify(p):
    return int(classify_many(np.atleast_2d(p))[0])
