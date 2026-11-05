"""从 V18 主视描线拟合「弯拇指」形体：三维脊线 + 垂直截面 + 透视相机。
以 ID 图为形体依据（不以结构为依据）；结构包络只在最后核对。
用法: FreeCAD python scripts/fit_gesture.py <任务目录> [stage]  → id_fit/gesture.json、id_fit/fit_overlay.png"""
import sys, os, json, math, time
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline, make_interp_spline
from scipy.optimize import minimize

TASK = os.path.abspath(sys.argv[1]); STAGE = sys.argv[2] if len(sys.argv) > 2 else 'all'
T = json.load(open(os.path.join(TASK, 'id_fit', 'traced.json')))
DS = 0.5                                   # 栅格降采样
W, H = int(765 * DS), int(1024 * DS)
NS, NT = 64, 56
ST = np.linspace(0, 1, 7)                  # 截面半径控制站

def target_mask():
    im = Image.new('L', (W, H), 0)
    ImageDraw.Draw(im).polygon([(x * DS, y * DS) for x, y in T['outline']], fill=1)
    return np.asarray(im, bool)
TM = target_mask()
ARC = np.array(T['arc'], float); LIP = np.array(T['lip'], float)

# ---------------- 参数向量 ----------------
P0 = {
    # 脊线控制点（脚底中心为原点；y 向上，x 向右=拇指弧侧，z 向前）
    'c1': [0.0, 32.0, 0.5], 'c2': [-0.5, 64.0, 1.0], 'c3': [3.0, 90.0, -1.0], 'c4': [12.0, 106.0, -6.0], 'c5': [22.0, 116.0, -12.0],
    'aL': [15.5, 18.0, 18.0, 16.5, 21.0, 22.0, 17.0], 'aR': [15.5, 17.0, 16.5, 16.0, 22.0, 24.0, 18.0],
    'bF': [13.0, 15.5, 15.5, 14.0, 19.0, 19.0, 14.0], 'bB': [13.0, 15.0, 15.0, 14.0, 17.0, 17.0, 13.0],
    'n': 2.4, 'cap0': 0.06, 'cap1': 0.14,          # 底/顶圆顶占脊线长度比例
    'cam': [35.0, 12.0, 0.0, 520.0, 0.0, 0.0],     # yaw, pitch, roll(deg), 距离 mm, 图像平移 dx, dy(px)
}
F_PX = 1024 / (2 * math.tan(math.radians(13.0)))   # 约 26° 竖直视场（产品摄影常用中长焦）

KEYS = ['c1', 'c2', 'c3', 'c4', 'c5', 'aL', 'aR', 'bF', 'bB', 'n', 'cap0', 'cap1', 'cam']
def pack(p):
    return np.concatenate([np.ravel(p[k]) for k in KEYS])
def unpack(v):
    p = {}; i = 0
    for k in KEYS:
        m = np.size(P0[k]); x = v[i:i + m]; i += m
        p[k] = float(x[0]) if np.ndim(P0[k]) == 0 else x.copy()
    return p

# ---------------- 几何 ----------------
def spine(p):
    C = np.array([[0, 0, 0], p['c1'], p['c2'], p['c3'], p['c4'], p['c5']], float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; u = d / d[-1]
    sp = CubicSpline(u, C, bc_type='natural')
    s = np.linspace(0, 1, NS)
    X = sp(s); Tg = sp(s, 1); Tg /= np.linalg.norm(Tg, axis=1, keepdims=True)
    # 旋转最小化标架（双反射法），初始 e1 取 +X
    e1 = np.zeros_like(X); e1[0] = np.array([1.0, 0, 0]) - Tg[0] * Tg[0, 0]; e1[0] /= np.linalg.norm(e1[0])
    for i in range(NS - 1):
        v1 = X[i + 1] - X[i]; c1 = v1 @ v1
        rL = e1[i] - (2 / c1) * (v1 @ e1[i]) * v1; tL = Tg[i] - (2 / c1) * (v1 @ Tg[i]) * v1
        v2 = Tg[i + 1] - tL; c2 = v2 @ v2
        e1[i + 1] = rL - (2 / c2) * (v2 @ rL) * v2 if c2 > 1e-12 else rL
    e2 = np.cross(Tg, e1)       # 指向前（+z）
    if e2[NS // 2, 2] < 0:
        e2 = -e2
    return s, X, Tg, e1, e2

def radii(p, s):
    def prof(k):
        return make_interp_spline(ST, np.array(p[k]), k=3)(s)
    f = np.ones_like(s)
    c0, c1 = max(p['cap0'], 0.02), max(p['cap1'], 0.04)
    m0 = s < c0; f[m0] = np.sqrt(np.clip(1 - ((c0 - s[m0]) / c0) ** 2, 0, 1))
    m1 = s > 1 - c1; f[m1] = np.sqrt(np.clip(1 - ((s[m1] - (1 - c1)) / c1) ** 2, 0, 1))
    f[0] = 0.0; f[-1] = 0.0
    return [np.clip(prof(k), 0.5, None) * f for k in ('aL', 'aR', 'bF', 'bB')]

def surface(p):
    s, X, Tg, e1, e2 = spine(p)
    aL, aR, bF, bB = radii(p, s)
    t = np.linspace(0, 2 * np.pi, NT, endpoint=False)
    c, si = np.cos(t), np.sin(t); n = p['n']
    cx = np.sign(c) * np.abs(c) ** (2 / n); sz = np.sign(si) * np.abs(si) ** (2 / n)
    A = aL[:, None] + (aR - aL)[:, None] * (1 + c[None]) / 2
    B = bB[:, None] + (bF - bB)[:, None] * (1 + si[None]) / 2
    P = X[:, None, :] + e1[:, None, :] * (A * cx[None])[..., None] + e2[:, None, :] * (B * sz[None])[..., None]
    return P, s, t

def camera(p):
    yaw, pitch, roll, D, dx, dy = p['cam']
    y, pt, r = map(math.radians, (yaw, pitch, roll))
    tgt = np.array([4.0, 58.0, 0.0])
    eye = tgt + D * np.array([math.sin(y) * math.cos(pt), math.sin(pt), math.cos(y) * math.cos(pt)])
    f = tgt - eye; f /= np.linalg.norm(f)
    rgt = np.cross(f, [0, 1, 0]); rgt /= np.linalg.norm(rgt); up = np.cross(rgt, f)
    cr, sr = math.cos(r), math.sin(r)
    rgt, up = rgt * cr + up * sr, -rgt * sr + up * cr
    return eye, f, rgt, up, dx, dy

def project(p, P):
    eye, f, rgt, up, dx, dy = camera(p)
    V = P - eye
    zc = V @ f; xc = V @ rgt; yc = V @ up
    u = 382.5 + dx + F_PX * xc / zc
    v = 512.0 + dy - F_PX * yc / zc
    return np.stack([u, v], -1), zc

def render_mask(uv):
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    q = uv * DS
    ns, nt = q.shape[:2]
    for i in range(ns - 1):
        a = q[i]; b = q[i + 1]
        for j in range(nt):
            k = (j + 1) % nt
            d.polygon([tuple(a[j]), tuple(a[k]), tuple(b[k]), tuple(b[j])], fill=1)
    return np.asarray(im, bool)

def iou(m):
    inter = np.logical_and(m, TM).sum(); uni = np.logical_or(m, TM).sum()
    return inter / max(uni, 1)

def smooth_pen(p):
    pen = 0.0
    for k in ('aL', 'aR', 'bF', 'bB'):
        a = np.array(p[k]); pen += np.sum(np.diff(a, 2) ** 2) * 0.02
    # 深宽比先验：身体前后厚度约为宽度的 0.75–1.0
    for i in range(1, 6):
        w = p['aL'][i] + p['aR'][i]; dpt = p['bF'][i] + p['bB'][i]
        r = dpt / w
        pen += 4.0 * max(0, 0.72 - r) ** 2 + 4.0 * max(0, r - 1.0) ** 2
    return pen

def loss_sil(v):
    p = unpack(v)
    try:
        P, s, t = surface(p); uv, zc = project(p, P)
        if np.any(zc < 50):
            return 10.0
        m = render_mask(uv)
    except Exception:
        return 10.0
    return (1 - iou(m)) + smooth_pen(p)

# ---------------- 拇指弧 / 唇边：曲面参数空间中的曲线 ----------------
def seam_curve(p, P, s, t, tf_ctrl):
    """合模线：t_f(s) 由控制值插值；返回曲面上的 3D 点。"""
    ss = np.linspace(0.04, 0.985, 40)
    tf = make_interp_spline(np.linspace(0.04, 0.985, len(tf_ctrl)), tf_ctrl, k=3)(ss)
    pts = []
    for si, ti in zip(ss, tf):
        i = si * (NS - 1); i0 = int(min(i, NS - 2)); fi = i - i0
        j = (ti % (2 * np.pi)) / (2 * np.pi) * NT; j0 = int(j) % NT; fj = j - int(j); j1 = (j0 + 1) % NT
        q = (1 - fi) * ((1 - fj) * P[i0, j0] + fj * P[i0, j1]) + fi * ((1 - fj) * P[i0 + 1, j0] + fj * P[i0 + 1, j1])
        pts.append(q)
    return np.array(pts)

def chamfer(a, b):
    d = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=-1)
    return 0.5 * (d.min(1).mean() + d.min(0).mean())

def overlay(p, extra, path, title):
    P, s, t = surface(p); uv, _ = project(p, P)
    m = render_mask(uv)
    base = Image.open(os.path.join(TASK, '..', '20261104-id18-thumb-arc', 'thumb-arc.png')).convert('RGB').crop((0, 0, 765, 1024))
    # 模型轮廓
    mm = Image.fromarray((m * 255).astype(np.uint8)).resize((765, 1024))
    edge = np.asarray(mm).astype(int); ed = (np.abs(np.diff(edge, axis=0, prepend=0)) + np.abs(np.diff(edge, axis=1, prepend=0))) > 100
    A = np.asarray(base).copy(); A[ed] = [220, 30, 30]
    img = Image.fromarray(A); d = ImageDraw.Draw(img)
    d.line([tuple(x) for x in T['outline']] + [tuple(T['outline'][0])], fill=(30, 120, 255), width=1)
    for name, pts, col in extra:
        d.line([tuple(x) for x in pts], fill=col, width=3)
    d.text((10, 990), title, fill=(20, 20, 20))
    img.save(path)
    return iou(m)

if __name__ == '__main__':
    out = os.path.join(TASK, 'id_fit'); t0 = time.time()
    gp = os.path.join(out, 'gesture.json')
    p = unpack(pack(P0)) if not os.path.exists(gp) or STAGE == 'reset' else json.load(open(gp))
    for k in KEYS:
        if k not in p:
            p[k] = P0[k]
    v0 = pack({k: np.array(p[k]) if np.ndim(P0[k]) else p[k] for k in KEYS})
    print('init loss', round(loss_sil(v0), 4))
    # 阶段 1：相机粗配（只动相机）
    cam_idx = slice(len(v0) - 6, len(v0))
    def lc(x):
        v = v0.copy(); v[cam_idx] = x; return loss_sil(v)
    r = minimize(lc, v0[cam_idx], method='Powell', options={'maxfev': 600, 'xtol': 0.05, 'ftol': 1e-4})
    v0[cam_idx] = r.x; print('cam stage', round(r.fun, 4), np.round(r.x, 2), round(time.time() - t0, 1), 's')
    # 阶段 2：形体 + 相机
    r = minimize(loss_sil, v0, method='Powell', options={'maxfev': 6000, 'xtol': 0.02, 'ftol': 1e-5})
    v0 = r.x; p = unpack(v0); print('shape stage', round(r.fun, 4), 'IoU', round(1 - (r.fun - smooth_pen(p)), 4), round(time.time() - t0, 1), 's')
    # 阶段 3：拇指弧 t_f(s) 拟合（只在可见侧比较）
    P, s, t = surface(p)
    eye = camera(p)[0]
    def larc(tf):
        q = seam_curve(p, P, s, t, tf); uv, _ = project(p, q)
        return chamfer(uv, ARC) + 0.5 * np.sum(np.diff(tf, 2) ** 2)
    tf0 = np.radians([60, 75, 88, 90, 85, 70, 45, 20, 5, 0])
    rr = minimize(larc, tf0, method='Powell', options={'maxfev': 4000})
    p['tf'] = list(rr.x); print('arc chamfer px', round(rr.fun, 2))
    json.dump({k: (list(map(float, p[k])) if np.ndim(p[k]) else float(p[k])) for k in p}, open(gp, 'w'), indent=1)
    q = seam_curve(p, P, s, t, np.array(p['tf'])); uvq, _ = project(p, q)
    io = overlay(p, [('arc', uvq, (20, 170, 40))], os.path.join(out, 'fit_overlay.png'), f'IoU={iou(render_mask(project(p, P)[0])):.3f}')
    print('IoU', round(io, 4), 'total', round(time.time() - t0, 1), 's')
