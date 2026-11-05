"""R4 快速预览：由隐式形体直接取截面成网格，按拇指弧/键区/背键着色分件，输出评审页网格与 ID 轮廓叠图。
用法: python3 scripts/md4_preview.py <任务目录> [tag]"""
import sys, os, json, math, gzip, base64, time
import numpy as np
TASK = os.path.abspath(sys.argv[1]); TAG = sys.argv[2] if len(sys.argv) > 2 else 'R4'
sys.path.insert(0, os.path.join(TASK, 'scripts'))
import importlib
F = importlib.import_module(os.environ.get('MD_FORM', 'md4_form'))

NA = 200
# 拇指弧（极角，度；0=+X 右侧，90=正面）：自键下沿右端起笔，沿右侧浅弧前探，腰部最前，回收到脚跟右后
SEAM_TF = [(-12, 4), (0, 26), (12, 48), (28, 64), (45, 70), (60, 66), (72, 56), (82, 44), (88, 30), (96, 4), (106, -14), (140, -24)]
SEAM_TB = [(-12, 218), (140, 218)]
BACK_KEYS = {'VOICE': (14.0, 80.0, 7.6, 6.0), 'DRAW': (11.2, 64.5, 7.2, 5.8)}   # cx, cy, 半宽, 半高（XY 投影）

def lerp(tab, y):
    return float(np.interp(y, [a for a, _ in tab], [b for _, b in tab]))

def centroid(y):
    xs = np.linspace(-25, 55, 81); zs = np.linspace(-30, 35, 66)
    X, Z = np.meshgrid(xs, zs)
    inside = F.field(X, np.full_like(X, y), Z) < 0
    if inside.sum() < 3:
        return None
    return X[inside].mean(), Z[inside].mean()

def build():
    th = np.linspace(0, 2 * np.pi, NA, endpoint=False)
    rows = []; cents = []
    for (O, N, U, Wv) in F.section_planes(**({'ds': 1.0, 'k': 0.15} if os.environ.get('MD_FORM') == 'md5_form' else {})):
        r = F.plane_radius(O, U, Wv, th)
        pts = O[None, :] + r[:, None] * (np.cos(th)[:, None] * U[None, :] + np.sin(th)[:, None] * Wv[None, :])
        rows.append(pts); cents.append((O[1], (O[0], O[2])))
    # 顶点收口
    rows.append(np.repeat(rows[-1].mean(0, keepdims=True), NA, 0)); cents.append(cents[-1])
    V = np.array(rows)                                   # (ny, na, 3)
    ny = V.shape[0]
    # 每个顶点分类
    cls = np.zeros((ny, NA), int)                        # 0 白 1 灰 2 L 3 R 4 VOICE 5 DRAW
    for i, (y, c) in enumerate(cents):
        tf = lerp(SEAM_TF, y); tb = lerp(SEAM_TB, y) - 360
        for j in range(NA):
            p = V[i, j]; ang = math.degrees(math.atan2(p[2] - F.P['zc'], p[0] - F.P['xc']))   # 统一绕竖直内芯
            a = ang if ang <= tf else ang - 360
            if tb <= a <= tf:
                cls[i, j] = 1
            if F.in_keyzone(p[0], p[1], p[2]):
                split = 12.6 + 0.0 + 0.32 * max(0.0, p[1] - 88.0)          # 中缝：自唇边中点向右上弯起
                cls[i, j] = 2 if p[0] < split else 3
            for k, (kx, ky, hw, hh) in BACK_KEYS.items():
                if p[2] < 0 and ((abs(p[0] - kx) / hw) ** 3 + (abs(p[1] - ky) / hh) ** 3) <= 1 and cls[i, j] == 1:
                    cls[i, j] = 4 if k == 'VOICE' else 5
    # 网格与分件：按三角形中心精确分类
    def classify(p):
        if hasattr(F, 'classify'):
            return F.classify(np.asarray(p, float))
        y = p[1]; tf = lerp(SEAM_TF, y); tb = lerp(SEAM_TB, y) - 360
        ang = math.degrees(math.atan2(p[2] - F.P['zc'], p[0] - F.P['xc']))
        a = ang if ang <= tf else ang - 360
        c = 1 if tb <= a <= tf else 0
        if c == 0 and F.in_keyzone(p[0], p[1], p[2]):          # 灰色区优先：键不包到右侧灰壳
            split = 12.6 + 0.32 * max(0.0, p[1] - 88.0)
            return 2 if p[0] < split else 3
        if c == 1:
            for k, (kx, ky, hw, hh) in BACK_KEYS.items():
                if p[2] < 0 and ((abs(p[0] - kx) / hw) ** 3 + (abs(p[1] - ky) / hh) ** 3) <= 1:
                    return 4 if k == 'VOICE' else 5
        return c
    tris = {k: [] for k in range(6)}; tcls = {}
    for i in range(ny - 1):
        for j in range(NA):
            k = (j + 1) % NA
            for tri in (((i, j), (i, k), (i + 1, k)), ((i, j), (i + 1, k), (i + 1, j))):
                cen = sum(V[a, b] for a, b in tri) / 3
                c = classify(cen); tris[c].append(tri); tcls[tri] = c
    seams = []
    # 缝线：相邻三角形类别不同的公共边
    for i in range(ny - 1):
        for j in range(NA):
            k = (j + 1) % NA; kk = (j - 1) % NA
            a = tcls[((i, j), (i, k), (i + 1, k))]; b = tcls[((i, j), (i + 1, k), (i + 1, j))]
            if a != b:
                seams.append([V[i, j].tolist(), V[i + 1, k].tolist()])
            left = tcls[((i, kk), (i + 1, j), (i + 1, kk))] if False else tcls[((i, kk), (i, j), (i + 1, j))]
            if b != left:
                seams.append([V[i, j].tolist(), V[i + 1, j].tolist()])
            if i + 1 < ny - 1:
                up = tcls[((i + 1, j), (i + 1, k), (i + 2, k))]
                if b != up:
                    seams.append([V[i + 1, j].tolist(), V[i + 1, k].tolist()])
    names = {0: ('white', '白色主壳', '#ece8e1'), 1: ('grey', '灰色后壳', '#a3a29f'), 2: ('key_L', 'L 键', '#efebe4'),
             3: ('key_R', 'R 键', '#efebe4'), 4: ('key_VOICE', 'VOICE 背键', '#9d9c99'), 5: ('key_DRAW', 'DRAW 背键', '#9d9c99')}
    parts = []
    flat = V.reshape(-1, 3)
    for c, tl in tris.items():
        if not tl:
            continue
        idx = np.array([[a[0] * NA + a[1] for a in t] for t in tl], np.uint32)
        used = np.unique(idx); remap = -np.ones(len(flat), np.int64); remap[used] = np.arange(len(used))
        pos = flat[used].astype(np.float32); ii = remap[idx].astype(np.uint32)
        # 绕向：外法线朝外（与截面中心的径向一致）
        a, b, cc_ = pos[ii[:, 0]], pos[ii[:, 1]], pos[ii[:, 2]]
        nrm = np.cross(b - a, cc_ - a); cen = (a + b + cc_) / 3
        radial = cen.copy(); radial[:, 1] = 0
        ref = np.array([[F.P['xc'], 0, F.P['zc']]])
        flip = np.einsum('ij,ij->i', nrm, radial - ref) < 0
        # 以整体包络中心判断朝外（截面平面族近似星形）
        allc = flat.mean(0)
        flip = np.einsum('ij,ij->i', nrm, cen - np.array([[F.P['xc'], 0, F.P['zc']]]) * np.array([[1, 0, 1]]) - np.array([[0, 0, 0]])) < 0
        tz = cen[:, 1] > 88; bz = cen[:, 1] < -2
        ctr_top = np.array([F.P['xc'] + 2, 96.0, F.P['zc']]); ctr_bot = np.array([F.P['xc'], 6.0, F.P['zc']])
        flip = np.where(tz, np.einsum('ij,ij->i', nrm, cen - ctr_top) < 0, np.where(bz, np.einsum('ij,ij->i', nrm, cen - ctr_bot) < 0, flip))
        ii[flip] = ii[flip][:, [0, 2, 1]]
        nm, lb, col = names[c]
        parts.append({'name': nm, 'label': lb, 'color': col, 'pos': base64.b64encode(pos.tobytes()).decode(),
                      'idx': base64.b64encode(ii.tobytes()).decode(), 'nv': int(len(pos)), 'nt': int(len(ii))})
    size = [round(float(flat[:, k].max() - flat[:, k].min()), 1) for k in range(3)]
    return {'variant': TAG, 'size': size, 'parts': parts, 'seams': seams}, V, cls

if __name__ == '__main__':
    t0 = time.time()
    out, V, cls = build()
    p = os.path.join(TASK, 'out_r2', f'mesh_{TAG}.json.gz')
    with gzip.open(p, 'wt', encoding='utf-8') as fh:
        json.dump(out, fh)
    print('saved', p, out['size'], [(q['name'], q['nt']) for q in out['parts']], round(time.time() - t0, 1), 's')
