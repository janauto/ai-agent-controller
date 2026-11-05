"""理念约束下的形体拟合：md3 的直内芯截面模型（脊线竖直、截面水平）+ 透视相机，拟合 V18 主视描线。
理念作硬约束（直芯、顶部仅小幅偏移），比例与曲线力度由描线决定；结构包络不参与拟合。
用法: FreeCAD python scripts/fit_md3.py <任务目录>  → id_fit/md3_fit.json、id_fit/md3_fit_overlay.png"""
import sys, os, json, math, time
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize
TASK = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(TASK, 'scripts'))
import md3_shape as M

T = json.load(open(os.path.join(TASK, 'id_fit', 'traced.json')))
DS = 0.5; W, H = int(765 * DS), int(1024 * DS)
im = Image.new('L', (W, H), 0); ImageDraw.Draw(im).polygon([(x * DS, y * DS) for x, y in T['outline']], fill=1)
TM = np.asarray(im, bool)
ARC = np.array(T['arc'], float); LIP = np.array(T['lip'], float)
CY = np.array(M.CTRL_Y)
F_PX = 1024 / (2 * math.tan(math.radians(9.0)))     # 中长焦（约 18° 竖直视场）
YS = np.array(M._ys()); NT = 48
TT = np.linspace(0, 2 * np.pi, NT, endpoint=False)

FIT_KEYS = ['aL', 'aR', 'bF', 'bB']           # 每站都拟合
def pack(ctrl, cam, top):
    return np.concatenate([np.ravel([ctrl[k] for k in FIT_KEYS]), cam, top])
def unpack(v):
    n = len(CY); ctrl = {k: np.array(M.CTRL[k], float) for k in M.CTRL}
    for i, k in enumerate(FIT_KEYS):
        ctrl[k] = v[i * n:(i + 1) * n]
    cam = v[4 * n:4 * n + 6]; top = v[4 * n + 6:4 * n + 9]
    # 直内芯：y≤92 的中心线不动；顶部三站 xc 允许偏移（理念：顶部最高点可略偏右后）
    ctrl['xc'] = np.array(M.CTRL['xc'], float); ctrl['xc'][-3:] = np.array(M.CTRL['xc'][-3:]) + top
    return ctrl, cam

def surface(ctrl):
    sp = {k: CubicSpline(CY, ctrl[k], bc_type='natural') for k in ctrl}
    P = np.zeros((len(YS), NT, 3))
    c, s = np.cos(TT), np.sin(TT)
    for i, y in enumerate(YS):
        g = {k: float(sp[k](y)) for k in ctrl}; f = M._round_factor(y)
        aL, aR, bF, bB, n = g['aL'] * f, g['aR'] * f, g['bF'] * f, g['bB'] * f, g['n']
        A = aL + (aR - aL) * (1 + c) / 2; B = bB + (bF - bB) * (1 + s) / 2
        P[i, :, 0] = g['xc'] + A * np.sign(c) * np.abs(c) ** (2 / n)
        P[i, :, 2] = g['zc'] + B * np.sign(s) * np.abs(s) ** (2 / n)
        P[i, :, 1] = y
    return P

def project(cam, P):
    yaw, pitch, roll, D, dx, dy = cam
    yv, pt, r = map(math.radians, (yaw, pitch, roll))
    tgt = np.array([13.0, 56.0, 0.8])
    eye = tgt + D * np.array([math.sin(yv) * math.cos(pt), math.sin(pt), math.cos(yv) * math.cos(pt)])
    f = tgt - eye; f /= np.linalg.norm(f)
    rg = np.cross(f, [0, 1, 0]); rg /= np.linalg.norm(rg); up = np.cross(rg, f)
    cr, sr = math.cos(r), math.sin(r); rg, up = rg * cr + up * sr, -rg * sr + up * cr
    V = P - eye; zc = V @ f
    return np.stack([382.5 + dx + F_PX * (V @ rg) / zc, 512.0 + dy - F_PX * (V @ up) / zc], -1), zc, eye

def mask(uv):
    img = Image.new('L', (W, H), 0); d = ImageDraw.Draw(img); q = uv * DS
    for i in range(q.shape[0] - 1):
        a, b = q[i], q[i + 1]
        for j in range(NT):
            k = (j + 1) % NT
            d.polygon([tuple(a[j]), tuple(a[k]), tuple(b[k]), tuple(b[j])], fill=1)
    return np.asarray(img, bool)

def iou(m):
    return np.logical_and(m, TM).sum() / max(np.logical_or(m, TM).sum(), 1)

def prior(ctrl):
    pen = 0.0
    for k in FIT_KEYS:
        pen += 0.01 * np.sum(np.diff(ctrl[k], 2) ** 2)
    for i in range(1, len(CY) - 1):
        r = (ctrl['bF'][i] + ctrl['bB'][i]) / (ctrl['aL'][i] + ctrl['aR'][i])
        pen += 3.0 * max(0, 0.72 - r) ** 2 + 3.0 * max(0, r - 0.98) ** 2
    return pen

CAM_RANGE = {'yaw': (25, 55), 'pitch': (5, 22), 'roll': (-4, 4)}
def cam_pen(cam, top):
    pen = 0.0
    for val, (lo, hi) in zip(cam[:3], CAM_RANGE.values()):
        pen += 0.02 * (max(0, lo - val) ** 2 + max(0, val - hi) ** 2)
    pen += 0.01 * np.sum(np.maximum(0, np.abs(top) - 4.0) ** 2)      # 理念：顶部仅小幅偏移
    return pen

TF_STATIONS = [a for a, _ in M.SEAM_TF]
def loss(v, with_arc=True):
    ctrl, cam = unpack(v)
    top = v[4 * len(CY) + 6:4 * len(CY) + 9]
    if np.any(np.array([ctrl[k] for k in FIT_KEYS]) < 3):
        return 9.0
    uv, zc, _ = project(cam, surface(ctrl))
    if np.any(zc < 80):
        return 9.0
    base = (1 - iou(mask(uv))) + prior(ctrl) + cam_pen(cam, top)
    return base

def seam_pts(ctrl, tf_tab):
    sp = {k: CubicSpline(CY, ctrl[k], bc_type='natural') for k in ctrl}
    out = []
    for y in np.linspace(-2, 112, 60):
        g = {k: float(sp[k](y)) for k in ctrl}; f = M._round_factor(y)
        t = math.radians(np.interp(y, [a for a, _ in tf_tab], [b for _, b in tf_tab]))
        aL, aR, bF, bB, n = g['aL'] * f, g['aR'] * f, g['bF'] * f, g['bB'] * f, g['n']
        c, s = math.cos(t), math.sin(t)
        A = aL + (aR - aL) * (1 + c) / 2; B = bB + (bF - bB) * (1 + s) / 2
        out.append([g['xc'] + A * math.copysign(abs(c) ** (2 / n), c), y, g['zc'] + B * math.copysign(abs(s) ** (2 / n), s)])
    return np.array(out)

def chamfer(a, b):
    d = np.linalg.norm(a[:, None] - b[None], axis=-1)
    return 0.5 * (d.min(1).mean() + d.min(0).mean())

if __name__ == '__main__':
    t0 = time.time()
    cam0 = np.array([38.0, 12.0, 0.0, 470.0, 0.0, 0.0]); top0 = np.zeros(3)
    v = pack(M.CTRL, cam0, top0)
    print('init', round(loss(v), 4))
    n = len(CY); ci = slice(4 * n, 4 * n + 6)
    def lc(x):
        w = v.copy(); w[ci] = x; return loss(w)
    r = minimize(lc, v[ci], method='Powell', options={'maxfev': 800, 'xtol': 0.05, 'ftol': 1e-4}); v[ci] = r.x
    print('camera', round(r.fun, 4), np.round(r.x, 2), round(time.time() - t0), 's')
    for rnd in range(2):
        r = minimize(loss, v, method='Powell', options={'maxfev': 9000, 'xtol': 0.02, 'ftol': 1e-5}); v = r.x
        ctrl, cam = unpack(v); print('shape round', rnd, 'loss', round(r.fun, 4), 'IoU', round(1 - (r.fun - prior(ctrl)), 4), round(time.time() - t0), 's')
    ctrl, cam = unpack(v)
    # 拇指弧：拟合 SEAM_TF 各站角度（可见侧投影对描线做倒角距离）
    ys_tf = [a for a, _ in M.SEAM_TF]
    def la(x):
        tab = list(zip(ys_tf, x)); uv, _, _ = project(cam, seam_pts(ctrl, tab))
        return chamfer(uv, ARC) + 0.002 * np.sum(np.diff(x, 2) ** 2)
    ra = minimize(la, np.array([b for _, b in M.SEAM_TF], float), method='Powell', options={'maxfev': 5000})
    tf = list(zip(ys_tf, map(float, ra.x)))
    print('arc chamfer px', round(ra.fun, 2))
    res = {'ctrl': {k: list(map(float, ctrl[k])) for k in ctrl}, 'cam': list(map(float, cam)), 'seam_tf': tf,
           'iou': float(iou(mask(project(cam, surface(ctrl))[0]))), 'arc_chamfer_px': float(ra.fun)}
    json.dump(res, open(os.path.join(TASK, 'id_fit', 'md3_fit.json'), 'w'), indent=1)
    # 叠图：模型轮廓（红）、拟合拇指弧（绿）叠在 ID 上，描线（蓝细线）
    uv, _, _ = project(cam, surface(ctrl)); m = mask(uv)
    base = Image.open(os.path.join(TASK, '..', '20261104-id18-thumb-arc', 'thumb-arc.png')).convert('RGB').crop((0, 0, 765, 1024))
    mm = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((765, 1024))).astype(int)
    ed = (np.abs(np.diff(mm, axis=0, prepend=0)) + np.abs(np.diff(mm, axis=1, prepend=0))) > 100
    A = np.asarray(base).copy(); A[ed] = [225, 30, 30]
    img = Image.fromarray(A); d = ImageDraw.Draw(img)
    uva, _, _ = project(cam, seam_pts(ctrl, tf)); d.line([tuple(p) for p in uva], fill=(20, 170, 40), width=3)
    d.line([tuple(p) for p in T['arc']], fill=(40, 90, 255), width=1)
    d.text((12, 1000), f"IoU {res['iou']:.3f}   arc {res['arc_chamfer_px']:.1f}px", fill=(0, 0, 0))
    img.save(os.path.join(TASK, 'id_fit', 'md3_fit_overlay.png'))
    print('done', round(time.time() - t0), 's', 'IoU', round(res['iou'], 4))
