"""智慧呆毛（按参考图 V18 构图）：三视角联合拟合得到的水平截面族 → 隐式形体；线条（拇指弧/唇边/中缝/背键）在三维中定义。
数据来自 id_fit/fit3.json（形体与三个相机）与 id_fit/lines.json（线条拟合结果，若存在）。"""
import os, json, math
import numpy as np
from scipy.interpolate import CubicSpline

_D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'id_fit')
FIT = json.load(open(os.path.join(_D, 'fit3.json')))
LINES = json.load(open(os.path.join(_D, 'lines.json'))) if os.path.exists(os.path.join(_D, 'lines.json')) else {}
SY = np.array(FIT['SY']); SH = FIT['shape']; N_EXP = FIT['N_EXP']
Y_BOT, Y_TOP, R_BOT, R_TOP = FIT['Y_BOT'], FIT['Y_TOP'], FIT['R_BOT'], FIT['R_TOP']
SP = {k: CubicSpline(SY, SH[k], bc_type='natural') for k in SH}
SHEAR = FIT.get('shear', [0.0, 0.0]); SH_Y0 = FIT.get('SH_Y0', 66.0)

def g_sh(y):
    t = np.clip((np.asarray(y, float) - SH_Y0) / (Y_TOP - SH_Y0), 0, 1); return t * t * (3 - 2 * t)

def unshear(x, y, z):
    """世界坐标 → 截面坐标 y0（头部截面倾斜：向后/向右抬高），定点迭代。"""
    y0 = np.array(y, float)
    for _ in range(6):
        yc = np.clip(y0, Y_BOT, Y_TOP); xc = SP['xc'](yc); zc = SP['zc'](yc)
        y0 = y - g_sh(y0) * (SHEAR[0] * -(z - zc) + SHEAR[1] * (x - xc))
    return y0

P = {
    # 拇指弧：截面极角 tf(y)（度，0=+X 右，90=+Z 正面），背面分界 tb
    'tf': LINES.get('tf', [[-4, 60], [10, 76], [30, 86], [50, 84], [66, 70], [78, 50], [88, 28], [96, 10], [118, 0]]),
    'tb': LINES.get('tb', 236.0),
    # 唇边：y = lip_y0 + lip_k (x - lip_xc)^2，正面（z > 截面中心）；键区上界在顶部之后
    'lip_y0': LINES.get('lip_y0', 85.0), 'lip_k': LINES.get('lip_k', 0.016), 'lip_xc': LINES.get('lip_xc', 15.0),
    'key_proud': 0.8, 'key_fade': 12.0,
    # 中缝（XY 内折线，沿 Z）：自唇边中点向右上弯起
    'split': LINES.get('split', [[14.0, 80.0], [14.4, 88.0], [16.0, 94.0], [19.0, 100.0], [23.0, 106.0], [28.0, 112.0], [34.0, 120.0]]),
    # 背键：XY 投影上的卵石（中心 x,y、半宽、半高），位于背面
    'back_keys': LINES.get('back_keys', {'VOICE': [12.0, 88.0, 8.0, 6.4], 'DRAW': [11.0, 66.0, 7.4, 6.4]}),
}

def rf(y):
    y = np.asarray(y, float); f = np.ones_like(y)
    m0 = y < Y_BOT + R_BOT; u = (Y_BOT + R_BOT - y[m0]) / R_BOT; f[m0] = np.sqrt(np.clip(1 - u * u, 1e-6, 1))
    m1 = y > Y_TOP - R_TOP; u = (y[m1] - (Y_TOP - R_TOP)) / R_TOP; f[m1] = np.sqrt(np.clip(1 - u * u, 1e-6, 1))
    return f

def sec(y):
    yc = np.clip(y, Y_BOT, Y_TOP)
    return {k: SP[k](yc) for k in SP}, rf(yc)

def lip_y(x):
    return P['lip_y0'] + P['lip_k'] * (np.asarray(x) - P['lip_xc']) ** 2

def field(x, y, z, keys=True):
    x = np.asarray(x, float); z = np.asarray(z, float); y = unshear(x, np.asarray(y, float), z)
    s, f = sec(y)
    dx = x - s['xc']; dz = z - s['zc']
    a = np.where(dx >= 0, s['aR'], s['aL']) * f; b = np.where(dz >= 0, s['bF'], s['bB']) * f
    a = np.maximum(a, 1e-3); b = np.maximum(b, 1e-3)
    rho = (np.abs(dx / a) ** N_EXP + np.abs(dz / b) ** N_EXP) ** (1 / N_EXP)
    fv = (rho - 1) * np.maximum((a + b) / 2, 2.0)
    fv = np.where(y < Y_BOT, np.maximum(fv, Y_BOT - y), fv)
    fv = np.where(y > Y_TOP, np.maximum(fv, y - Y_TOP), fv)
    if keys:
        d = y - lip_y(x)
        g = np.where(d < 0, 0.0, np.where(d < 1.5, 1.0, np.clip(1 - (d - 1.5) / P['key_fade'], 0, 1) ** 2))
        g = g * np.clip((dz - 2.0) / 4.0, 0, 1)          # 只在正面
        fv = fv - P['key_proud'] * g
    return fv

def _interp_tab(tab, y):
    t = np.array(tab, float); return np.interp(y, t[:, 0], t[:, 1])

def split_x(y):
    t = np.array(P['split'], float); return np.interp(y, t[:, 1], t[:, 0])

def classify_many(Pts):
    Pts = np.array(Pts, float)
    Pts[:, 1] = unshear(Pts[:, 0], Pts[:, 1], Pts[:, 2])
    s, _ = sec(Pts[:, 1])
    ang = np.degrees(np.arctan2(Pts[:, 2] - s['zc'], Pts[:, 0] - s['xc']))
    tf = _interp_tab(P['tf'], Pts[:, 1]); tb = P['tb'] - 360.0
    a = np.where(ang <= tf, ang, ang - 360.0)
    grey = (a >= tb) & (a <= tf)
    keyz = (~grey) & (Pts[:, 1] >= lip_y(Pts[:, 0])) & (Pts[:, 2] > s['zc'] - 4.0)
    out = np.where(grey, 1, 0)
    sx = split_x(Pts[:, 1])
    out = np.where(keyz & (Pts[:, 0] < sx), 2, out); out = np.where(keyz & (Pts[:, 0] >= sx), 3, out)
    for k, (kx, ky, hw, hh) in P['back_keys'].items():
        m = grey & (Pts[:, 2] < s['zc']) & (((np.abs(Pts[:, 0] - kx) / hw) ** 2.6 + (np.abs(Pts[:, 1] - ky) / hh) ** 2.6) <= 1)
        out = np.where(m, 4 if k == 'VOICE' else 5, out)
    return out

def classify(p):
    return int(classify_many(np.atleast_2d(p))[0])
