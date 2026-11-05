"""智慧呆毛参考图（V18 构图）三视角联合拟合：共用形体（水平截面族）+ 三个正交相机，拟合三视角外轮廓。
用法: FreeCAD python scripts/fit3.py <任务目录> [rounds]  → id_fit/fit3.json、id_fit/fit3_overlay.png"""
import sys, os, json, math, time
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize
TASK = os.path.abspath(sys.argv[1]); ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 2
T = json.load(open(os.path.join(TASK, 'id_fit', 'traced.json')))['views']
DS = 0.5
IMW, IMH = 1536, 1024
VIEWS = ['hero', 'dark', 'back']

def poly_mask(pts, box):
    x0, y0, x1, y1 = box; w, h = int((x1 - x0) * DS), int((y1 - y0) * DS)
    im = Image.new('L', (w, h), 0)
    ImageDraw.Draw(im).polygon([((x - x0) * DS, (y - y0) * DS) for x, y in pts], fill=1)
    return np.asarray(im, bool)
TM = {v: poly_mask(T[v]['outline'], T[v]['panel']) for v in VIEWS}

# ---------------- 形体：水平截面族 ----------------
SY = np.array([-4.0, 4.0, 20.0, 40.0, 60.0, 72.0, 82.0, 88.0, 94.0, 100.0, 106.0, 111.0, 115.0, 118.0])
Y_BOT, Y_TOP, R_BOT, R_TOP = -4.0, 118.0, 6.0, 9.0
KEYS = ['xc', 'zc', 'aL', 'aR', 'bF', 'bB']
INIT = {   # 取自 R2 光顺版（与参考图最接近的一版），顶部按楔形略作调整
    'xc': [13.6, 13.8, 14.4, 15.0, 15.2, 15.0, 14.8, 15.4, 17.6, 19.6, 21.0],
    'zc': [0.0, 0.0, 0.3, 0.7, 1.0, 1.6, 3.0, 3.0, 1.0, -1.0, -2.6],
    'aL': [19.2, 19.8, 21.2, 21.8, 21.6, 21.2, 23.0, 24.4, 22.4, 18.0, 14.0],
    'aR': [16.6, 16.8, 16.4, 16.0, 16.2, 17.8, 23.2, 28.8, 29.2, 26.0, 21.0],
    'bF': [15.2, 15.6, 16.8, 17.4, 16.6, 15.0, 19.2, 21.6, 18.6, 14.0, 10.0],
    'bB': [15.0, 15.4, 16.0, 16.4, 15.8, 14.4, 15.0, 16.8, 16.8, 14.6, 11.6],
}
N_EXP = 2.5
CAM0 = {'hero': [40.0, 12.0, 0.0, 7.0, 400.0, 503.0], 'dark': [28.0, 10.0, 0.0, 3.9, 1165.0, 268.0], 'back': [150.0, 8.0, 0.0, 3.35, 930.0, 767.0]}

NC = 7
NSH = 2                     # 头部剪切 [kz, kx]：截面内向后(-Z)/向右(+X)每 mm 抬高的 mm
SH_Y0 = 66.0
def g_sh(y):
    t = np.clip((np.asarray(y, float) - SH_Y0) / (Y_TOP - SH_Y0), 0, 1); return t * t * (3 - 2 * t)
def pack(shape, cams, sh=(0.0, 0.0)):
    return np.concatenate([np.ravel([shape[k] for k in KEYS])] + [cams[v] for v in VIEWS] + [np.asarray(sh, float)])
def unpack(x):
    n = len(SY); shape = {k: np.array(x[i * n:(i + 1) * n]) for i, k in enumerate(KEYS)}
    o = len(KEYS) * n; cams = {v: np.array(x[o + NC * j:o + NC * j + NC]) for j, v in enumerate(VIEWS)}
    sh = np.array(x[o + NC * len(VIEWS):o + NC * len(VIEWS) + NSH]) if len(x) > o + NC * len(VIEWS) else np.zeros(NSH)
    return shape, cams, sh

YS = np.r_[np.linspace(Y_BOT, Y_BOT + R_BOT, 7)[1:], np.arange(Y_BOT + R_BOT + 2, Y_TOP - R_TOP, 2.0), np.linspace(Y_TOP - R_TOP, Y_TOP, 9)[:-1]]
NT = 56; TT = np.linspace(0, 2 * np.pi, NT, endpoint=False)

def rf(y):
    f = np.ones_like(y)
    m0 = y < Y_BOT + R_BOT; u = (Y_BOT + R_BOT - y[m0]) / R_BOT; f[m0] = np.sqrt(np.clip(1 - u * u, 0, 1))
    m1 = y > Y_TOP - R_TOP; u = (y[m1] - (Y_TOP - R_TOP)) / R_TOP; f[m1] = np.sqrt(np.clip(1 - u * u, 0, 1))
    return f

def surface(shape, sh=(0.0, 0.0)):
    sp = {k: CubicSpline(SY, shape[k], bc_type='natural')(YS) for k in KEYS}
    f = rf(YS)
    c, s = np.cos(TT), np.sin(TT)
    A = (sp['aL'][:, None] + (sp['aR'] - sp['aL'])[:, None] * (1 + c) / 2) * f[:, None]
    B = (sp['bB'][:, None] + (sp['bF'] - sp['bB'])[:, None] * (1 + s) / 2) * f[:, None]
    P = np.zeros((len(YS), NT, 3))
    P[..., 0] = sp['xc'][:, None] + A * np.sign(c) * np.abs(c) ** (2 / N_EXP)
    P[..., 2] = sp['zc'][:, None] + B * np.sign(s) * np.abs(s) ** (2 / N_EXP)
    P[..., 1] = YS[:, None] + g_sh(YS)[:, None] * (sh[0] * -(P[..., 2] - sp['zc'][:, None]) + sh[1] * (P[..., 0] - sp['xc'][:, None]))
    return P

def rot(cam):
    yaw, pitch, roll = map(math.radians, cam[:3])
    # 相机位于 (sin yaw, ·, cos yaw) 方向；图像右 = 相机 right，上 = up
    f = -np.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    cr, sr = math.cos(roll), math.sin(roll)
    return r * cr + u * sr, -r * sr + u * cr, f

def project(cam, P):
    r, u, f = rot(cam)
    q = P - np.array([14.0, 57.0, 0.0])
    D = cam[6] if len(cam) > 6 else 1e6
    z = D + q @ f                      # 相机在目标后方 D 处，沿 f 看向目标
    sc = cam[3] * D / np.maximum(z, 1.0)
    # k<0 表示该视角图片是左右镜像的（参考图背视为镜像渲染）：只翻转水平方向
    return np.stack([cam[4] + sc * (q @ r), cam[5] - np.abs(sc) * (q @ u)], -1), z

def render(uv, box):
    x0, y0, x1, y1 = box; w, h = int((x1 - x0) * DS), int((y1 - y0) * DS)
    im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im)
    q = (uv - np.array([x0, y0])) * DS
    for i in range(q.shape[0] - 1):
        a, b = q[i], q[i + 1]
        for j in range(NT):
            k = (j + 1) % NT
            d.polygon([tuple(a[j]), tuple(a[k]), tuple(b[k]), tuple(b[j])], fill=1)
    # 端盖
    d.polygon([tuple(p) for p in q[0]], fill=1); d.polygon([tuple(p) for p in q[-1]], fill=1)
    return np.asarray(im, bool)

def iou(a, b):
    return np.logical_and(a, b).sum() / max(np.logical_or(a, b).sum(), 1)

def smooth(shape):
    pen = 0.0
    for k in KEYS:
        pen += 0.004 * np.sum(np.diff(shape[k], 2) ** 2)
    for i in range(1, len(SY) - 1):
        if shape['aL'][i] < 4 or shape['aR'][i] < 4 or shape['bF'][i] < 4 or shape['bB'][i] < 4:
            pen += 1.0
    return pen

CAM_LIM = {'pitch': (5.0, 30.0), 'roll': (-5.0, 5.0)}
YAW_LIM = {'hero': (30.0, 50.0), 'dark': (15.0, 40.0), 'back': (195.0, 245.0)}
W_VIEW = {'hero': 2.0, 'dark': 1.0, 'back': 1.0}
def cam_pen(cams):
    pen = 0.0
    for v in VIEWS:
        p, r = cams[v][1], cams[v][2]
        yw = cams[v][0]; lo, hi = YAW_LIM[v]
        pen += 0.02 * (max(0, lo - yw) ** 2 + max(0, yw - hi) ** 2)
        pen += 0.01 * (max(0, CAM_LIM['pitch'][0] - p) ** 2 + max(0, p - CAM_LIM['pitch'][1]) ** 2)
        pen += 0.01 * (max(0, CAM_LIM['roll'][0] - r) ** 2 + max(0, r - CAM_LIM['roll'][1]) ** 2)
        if len(cams[v]) > 6:              # 透视距离：视场约 14°–45°（以物高 120mm 占画面比例估算）
            D = cams[v][6]; pen += 1e-5 * (max(0, 180 - D) ** 2 + max(0, D - 900) ** 2)
    return pen

def loss(x, views=VIEWS, detail=False):
    shape, cams, sh = unpack(x)
    P = surface(shape, sh)
    ious = {}
    for v in views:
        uv, _ = project(cams[v], P)
        ious[v] = iou(render(uv, T[v]['panel']), TM[v])
    L = sum(W_VIEW[v] * (1 - ious[v]) for v in views) + smooth(shape) + cam_pen(cams) + 0.5 * np.sum(np.maximum(np.abs(sh) - 0.8, 0) ** 2)
    return (L, ious) if detail else L

def overlay(x, path):
    shape, cams, sh = unpack(x); P = surface(shape, sh)
    im = Image.open(os.path.join(TASK, '..', '20261104-id18-thumb-arc', 'thumb-arc.png')).convert('RGB'); A = np.asarray(im).copy()
    for v in VIEWS:
        uv, _ = project(cams[v], P); m = render(uv, T[v]['panel'])
        x0, y0, x1, y1 = T[v]['panel']
        mm = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((x1 - x0, y1 - y0))).astype(int)
        ed = (np.abs(np.diff(mm, axis=0, prepend=0)) + np.abs(np.diff(mm, axis=1, prepend=0))) > 100
        sub = A[y0:y1, x0:x1]; sub[ed] = [230, 20, 20]
    Image.fromarray(A).save(path)

if __name__ == '__main__':
    t0 = time.time()
    prev = os.path.join(TASK, 'id_fit', os.environ.get('FIT_INIT', 'fit3_run1.json'))
    if os.path.exists(prev):
        J = json.load(open(prev)); sy0 = np.array(J['SY'])
        init = {k: CubicSpline(sy0, J['shape'][k], bc_type='natural')(SY) for k in KEYS}
        cams0 = {v: np.r_[np.array(J['cams'][v])[:6], J['cams'][v][6] if len(J['cams'][v]) > 6 else 350.0] for v in VIEWS}
        for v in VIEWS:
            cams0[v][1] = 14.0; cams0[v][2] = float(np.clip(cams0[v][2], -4, 4))
            cams0[v][0] = float(np.clip(cams0[v][0], *YAW_LIM[v]))
        x = pack(init, cams0, J.get('shear', [0.25, 0.0]))
    else:
        x = pack(INIT, CAM0)
    L, io = loss(x, detail=True); print('init', round(L, 4), {k: round(v, 3) for k, v in io.items()}, flush=True)
    n_shape = len(KEYS) * len(SY)
    # 1) 各视角相机单独粗配
    for j, v in enumerate(VIEWS):
        sl = slice(n_shape + NC * j, n_shape + NC * j + NC)
        def lc(c):
            y = x.copy(); y[sl] = c; sh_, cm_ = unpack(y)[2], unpack(y)[1]
            return W_VIEW[v] * (1 - loss(y, [v], True)[1][v]) + cam_pen({vv: cm_[vv] for vv in VIEWS})
        r = minimize(lc, x[sl], method='Powell', options={'maxfev': 1500, 'xtol': 0.01, 'ftol': 1e-5}); x[sl] = r.x
        print('cam', v, round(loss(x, [v], True)[1][v], 4), np.round(r.x, 2), round(time.time() - t0), 's', flush=True)
    # 2) 形体 + 相机联合
    for rd in range(ROUNDS):
        r = minimize(loss, x, method='Powell', options={'maxfev': 12000, 'xtol': 0.01, 'ftol': 1e-6}); x = r.x
        L, io = loss(x, detail=True); print('round', rd, round(L, 4), {k: round(v, 4) for k, v in io.items()}, round(time.time() - t0), 's', flush=True)
        shape, cams, sh = unpack(x)
        print('shear', np.round(sh, 3), 'cams', {v: np.round(cams[v], 1).tolist() for v in VIEWS}, flush=True)
        json.dump({'SY': SY.tolist(), 'shape': {k: shape[k].tolist() for k in KEYS}, 'cams': {v: cams[v].tolist() for v in VIEWS}, 'shear': sh.tolist(), 'SH_Y0': SH_Y0,
                   'iou': io, 'N_EXP': N_EXP, 'Y_BOT': Y_BOT, 'Y_TOP': Y_TOP, 'R_BOT': R_BOT, 'R_TOP': R_TOP},
                  open(os.path.join(TASK, 'id_fit', 'fit3.json'), 'w'), indent=1)
        overlay(x, os.path.join(TASK, 'id_fit', 'fit3_overlay.png'))
    print('done', round(time.time() - t0), 's')
