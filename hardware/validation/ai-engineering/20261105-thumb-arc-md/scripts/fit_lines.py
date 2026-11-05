"""在三视角拟合的形体与相机下，拟合线条：拇指弧 tf(y)、背面分界 tb、唇边微笑线、背键位置。
用法: FreeCAD python scripts/fit_lines.py <任务目录>  → id_fit/lines.json、id_fit/lines_overlay.png"""
import sys, os, json, math
import numpy as np
from PIL import Image, ImageDraw
from scipy.optimize import minimize
TASK = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.join(TASK, 'scripts'))
sys.argv = [sys.argv[0], TASK]
import fit3
FIT = json.load(open(os.path.join(TASK, 'id_fit', 'fit3.json')))
TR = json.load(open(os.path.join(TASK, 'id_fit', 'traced.json')))['views']
SHAPE = {k: np.array(v) for k, v in FIT['shape'].items()}; CAMS = {k: np.array(v) for k, v in FIT['cams'].items()}
from scipy.interpolate import CubicSpline
SH = np.array(FIT.get('shear', [0.0, 0.0]))
def shear_y(y, dx, dz):
    return y + float(fit3.g_sh(y)) * (SH[0] * -dz + SH[1] * dx)
SP = {k: CubicSpline(np.array(FIT['SY']), SHAPE[k], bc_type='natural') for k in SHAPE}

def surf_pt(y, ang_deg):
    s = {k: float(SP[k](y)) for k in SP}; f = float(fit3.rf(np.array([y]))[0]); n = FIT['N_EXP']
    t = math.radians(ang_deg)
    # 极角 → 超椭圆上该方向的点（象限半径）
    c, si = math.cos(t), math.sin(t)
    a = (s['aR'] if c >= 0 else s['aL']) * f; b = (s['bF'] if si >= 0 else s['bB']) * f
    r = 1.0 / ((abs(c) / a) ** n + (abs(si) / b) ** n) ** (1 / n)
    p = np.array([s['xc'] + r * c, shear_y(y, r * c, r * si), s['zc'] + r * si])
    nrm = np.array([np.sign(c) * (abs(r * c) / a) ** (n - 1) / a, 0.0, np.sign(si) * (abs(r * si) / b) ** (n - 1) / b])
    return p, nrm / (np.linalg.norm(nrm) + 1e-12)

def visible(cam, nrm):
    _, _, fwd = fit3.rot(cam)
    return nrm @ fwd < 0

def chamfer(a, b):
    if len(a) == 0:
        return 99.0
    d = np.linalg.norm(a[:, None] - b[None], axis=-1)
    return 0.5 * (d.min(1).mean() + d.min(0).mean())

TF_Y = [-2.0, 10.0, 30.0, 50.0, 66.0, 78.0, 88.0, 96.0, 106.0, 116.0]
def seam_uv(tf, view, ys=np.linspace(-2, 116, 80)):
    tfi = np.interp(ys, TF_Y, tf); pts = []
    for y, a in zip(ys, tfi):
        p, n = surf_pt(y, a)
        if visible(CAMS[view], n):
            pts.append(p)
    if not pts:
        return np.zeros((0, 2))
    uv, _ = fit3.project(CAMS[view], np.array(pts)); return uv

def l_tf(tf):
    return sum(chamfer(seam_uv(tf, v), np.array(TR[v]['arc'], float)) for v in ('hero', 'dark')) + 0.02 * np.sum(np.diff(tf, 2) ** 2)

tf0 = np.array([60, 76, 86, 84, 70, 50, 28, 10, 0, -10], float)
r = minimize(l_tf, tf0, method='Powell', options={'maxfev': 6000}); tf = r.x
print('arc chamfer px (hero+dark)', round(r.fun, 2), np.round(tf, 1))

# 背面分界：背视中灰区左边界 x≈grey_left_x、上沿 grey_top
def l_tb(tb):
    ys = np.linspace(20, 100, 30); pts = [surf_pt(y, tb[0])[0] for y in ys]
    uv, _ = fit3.project(CAMS['back'], np.array(pts))
    return np.mean(np.abs(uv[:, 0] - TR['back']['grey_left_x']))
rb = minimize(l_tb, [236.0], method='Powell'); tb = float(rb.x[0]) % 360
print('back seam angle', round(tb, 1), 'err px', round(rb.fun, 2))

# 唇边：抛物线 y = y0 + k (x-xc)^2 落在正面曲面上（取 z 为该 (x,y) 截面正面点）
def lip_pts(prm, view):
    y0, k, xc = prm; pts = []
    for x in np.linspace(-6, 36, 40):
        y = y0 + k * (x - xc) ** 2
        s = {kk: float(SP[kk](y)) for kk in SP}; f = float(fit3.rf(np.array([y]))[0]); n = FIT['N_EXP']
        a = (s['aR'] if x >= s['xc'] else s['aL']) * f; u = (x - s['xc']) / a
        if abs(u) >= 0.98:
            continue
        z = s['zc'] + s['bF'] * f * (1 - abs(u) ** n) ** (1 / n)
        pts.append([x, shear_y(y, x - s['xc'], z - s['zc']), z])
    if not pts:
        return np.zeros((0, 2))
    uv, _ = fit3.project(CAMS[view], np.array(pts)); return uv
def l_lip(prm):
    return sum(chamfer(lip_pts(prm, v), np.array(TR[v]['lip'], float)) for v in ('hero', 'dark'))
rl = minimize(l_lip, [85.0, 0.016, 15.0], method='Powell', options={'maxfev': 3000}); lip = rl.x
print('lip chamfer px', round(rl.fun, 2), np.round(lip, 3))

# 背键：背视中键心像素 → 背面曲面点（以背面法线朝向相机的点按投影最近搜索）
keys = {}
cand = []; cand_y = []
for y in np.linspace(40, 112, 145):
    for a in np.linspace(200, 340, 141):
        p, n = surf_pt(y, a); cand.append(p); cand_y.append(y)
cand = np.array(cand); cand_y = np.array(cand_y); uvc, _ = fit3.project(CAMS['back'], cand)
for name, (cx, cy, w, h) in (('VOICE', TR['back']['keys']['upper']), ('DRAW', TR['back']['keys']['lower'])):
    i = np.argmin(np.linalg.norm(uvc - np.array([cx, cy]), axis=1)); p = cand[i]
    sc = abs(CAMS["back"][3])
    keys[name] = [round(float(p[0]), 2), round(float(cand_y[i]), 2), round(w / 2 / sc, 2), round(h / 2 / sc, 2)]
print('back keys', keys)

out = {'tf': [[y, round(float(a), 2)] for y, a in zip(TF_Y, tf)], 'tb': round(tb, 2),
       'lip_y0': round(float(lip[0]), 3), 'lip_k': round(float(lip[1]), 5), 'lip_xc': round(float(lip[2]), 3), 'back_keys': keys,
       'fit': {'arc_px': round(float(r.fun), 2), 'tb_px': round(float(rb.fun), 2), 'lip_px': round(float(rl.fun), 2)}}
json.dump(out, open(os.path.join(TASK, 'id_fit', 'lines.json'), 'w'), indent=1)
# 叠图
im = Image.open(os.path.join(TASK, 'id_fit', 'fit3_overlay.png')).convert('RGB'); d = ImageDraw.Draw(im)
for v in ('hero', 'dark'):
    uv = seam_uv(tf, v); d.line([tuple(p) for p in uv], fill=(20, 170, 40), width=3)
    uv = lip_pts(lip, v); d.line([tuple(p) for p in uv], fill=(255, 140, 0), width=3)
im.save(os.path.join(TASK, 'id_fit', 'lines_overlay.png')); print('saved')
