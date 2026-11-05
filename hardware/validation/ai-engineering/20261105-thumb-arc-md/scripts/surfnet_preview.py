"""隐式形体 → Surface Nets 等值面网格（评审用高质量渲染网格），按设计线条分件着色。
用法: python scripts/surfnet_preview.py <任务目录> <tag> [form_module] [h]"""
import sys, os, json, gzip, base64, time, importlib
import numpy as np
TASK = os.path.abspath(sys.argv[1]); TAG = sys.argv[2]
sys.path.insert(0, os.path.join(TASK, 'scripts'))
F = importlib.import_module(sys.argv[3] if len(sys.argv) > 3 else 'md5_form')
H = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5

def fld(X, Y, Z):
    return F.field(X, Y, Z)

def surface_nets():
    xs = np.arange(-20, 52 + H, H); ys = np.arange(-12, 128 + H, H); zs = np.arange(-26, 34 + H, H)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    S = fld(X, Y, Z)
    nx, ny, nz = S.shape
    inside = S < 0
    # 每个格子（i,j,k）→ 8 角符号
    c = [inside[i:nx - 1 + i, j:ny - 1 + j, k:nz - 1 + k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    anyin = np.zeros_like(c[0]); allin = np.ones_like(c[0])
    for q in c:
        anyin |= q; allin &= q
    active = anyin & ~allin
    idx = -np.ones(active.shape, np.int64); ai = np.argwhere(active); idx[tuple(ai.T)] = np.arange(len(ai))
    # 顶点：格子 12 条边上的过零点平均
    def vals(o):
        return S[o[0]:nx - 1 + o[0], o[1]:ny - 1 + o[1], o[2]:nz - 1 + o[2]]
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if sum(abs(np.subtract(corners[a], corners[b]))) == 1]
    acc = np.zeros((len(ai), 3)); cnt = np.zeros(len(ai))
    sel = tuple(ai.T)
    for a, b in edges:
        va = vals(corners[a])[sel]; vb = vals(corners[b])[sel]
        cross = (va < 0) != (vb < 0)
        t = np.where(cross, va / np.where(va - vb == 0, 1e-9, va - vb), 0)
        p = np.array(corners[a]) + t[:, None] * (np.array(corners[b]) - np.array(corners[a]))
        acc[cross] += p[cross]; cnt[cross] += 1
    loc = acc / np.maximum(cnt, 1)[:, None]
    Vt = np.stack([xs[0] + (ai[:, 0] + loc[:, 0]) * H, ys[0] + (ai[:, 1] + loc[:, 1]) * H, zs[0] + (ai[:, 2] + loc[:, 2]) * H], -1)
    # 面：每条跨零的格点边 → 由周围 4 个格子顶点组成四边形
    quads = []
    for axis in range(3):
        sl0 = [slice(None)] * 3; sl1 = [slice(None)] * 3
        sl0[axis] = slice(0, -1); sl1[axis] = slice(1, None)
        a = inside[tuple(sl0)]; b = inside[tuple(sl1)]
        e = np.argwhere(a != b)
        flip = a[tuple(e.T)]
        o1, o2 = [ax for ax in range(3) if ax != axis]
        cellsets = []
        for d1, d2 in ((0, 0), (1, 0), (1, 1), (0, 1)):
            cc = e.copy(); cc[:, o1] -= d1; cc[:, o2] -= d2
            cellsets.append(cc)
        ok = np.ones(len(e), bool)
        for cc in cellsets:
            ok &= (cc >= 0).all(1) & (cc[:, 0] < nx - 1) & (cc[:, 1] < ny - 1) & (cc[:, 2] < nz - 1)
        ids = []
        for cc in cellsets:
            v = -np.ones(len(e), np.int64); v[ok] = idx[tuple(cc[ok].T)]; ids.append(v)
        ids = np.stack(ids, 1)[ok]; fl = flip[ok]
        good = (ids >= 0).all(1); ids = ids[good]; fl = fl[good]
        if axis == 1:
            fl = ~fl
        ids[fl] = ids[fl][:, ::-1]
        quads.append(ids)
    Q = np.concatenate(quads)
    T = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    # 顶点投影回曲面（沿梯度两次牛顿步），法线取梯度
    def grad(P, e=0.05):
        g = np.stack([(fld(P[:, 0] + e, P[:, 1], P[:, 2]) - fld(P[:, 0] - e, P[:, 1], P[:, 2])),
                      (fld(P[:, 0], P[:, 1] + e, P[:, 2]) - fld(P[:, 0], P[:, 1] - e, P[:, 2])),
                      (fld(P[:, 0], P[:, 1], P[:, 2] + e) - fld(P[:, 0], P[:, 1], P[:, 2] - e))], -1) / (2 * e)
        return g
    for _ in range(2):
        g = grad(Vt); f = fld(Vt[:, 0], Vt[:, 1], Vt[:, 2])
        Vt = Vt - (f / np.maximum((g * g).sum(1), 1e-9))[:, None] * g
    # 统一绕向朝外：与梯度方向一致
    g = grad(Vt)
    tri_n = np.cross(Vt[T[:, 1]] - Vt[T[:, 0]], Vt[T[:, 2]] - Vt[T[:, 0]])
    gm = g[T].mean(1)
    bad = (tri_n * gm).sum(1) < 0
    T[bad] = T[bad][:, [0, 2, 1]]
    return Vt, T

if __name__ == '__main__':
    t0 = time.time()
    Vt, T = surface_nets()
    cen = Vt[T].mean(1)
    cls = F.classify_many(cen) if hasattr(F, 'classify_many') else np.array([F.classify(c) for c in cen])
    names = {0: ('white', '白色主壳', '#ece8e1'), 1: ('grey', '灰色后壳', '#9a9894'), 2: ('key_L', 'L 键（脸·左）', '#efebe4'),
             3: ('key_R', 'R 键（脸·右）', '#efebe4'), 4: ('key_VOICE', 'VOICE 背键', '#8e8c88'), 5: ('key_DRAW', 'DRAW 背键', '#8e8c88')}
    parts = []
    for c, (nm, lb, col) in names.items():
        m = cls == c
        if not m.any():
            continue
        tt = T[m]; used = np.unique(tt); remap = -np.ones(len(Vt), np.int64); remap[used] = np.arange(len(used))
        pos = Vt[used].astype(np.float32); ii = remap[tt].astype(np.uint32)
        parts.append({'name': nm, 'label': lb, 'color': col, 'pos': base64.b64encode(pos.tobytes()).decode(),
                      'idx': base64.b64encode(ii.tobytes()).decode(), 'nv': int(len(pos)), 'nt': int(len(ii))})
    # 缝线：相邻三角形（共享边）类别不同
    from collections import defaultdict
    edge_owner = defaultdict(list)
    for ti, (a, b, c3) in enumerate(T):
        for u, v in ((a, b), (b, c3), (c3, a)):
            edge_owner[(min(u, v), max(u, v))].append(ti)
    seams = []
    for (u, v), ts in edge_owner.items():
        if len(ts) == 2 and cls[ts[0]] != cls[ts[1]]:
            seams.append([Vt[u].round(3).tolist(), Vt[v].round(3).tolist()])
    size = [round(float(Vt[:, k].max() - Vt[:, k].min()), 1) for k in range(3)]
    out = {'variant': TAG, 'size': size, 'parts': parts, 'seams': seams}
    p = os.path.join(TASK, 'out_r2', f'mesh_{TAG}.json.gz')
    with gzip.open(p, 'wt', encoding='utf-8') as fh:
        json.dump(out, fh)
    print('saved', p, size, len(Vt), 'verts', len(T), 'tris', [(q['name'], q['nt']) for q in parts], round(time.time() - t0, 1), 's')
