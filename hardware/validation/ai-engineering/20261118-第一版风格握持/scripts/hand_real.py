"""握持误差场景（真实手模版）：带骨骼的真实右手网格，按关节摆姿势握原版 / 胖握把 v1 / v2，不穿模；算指尖离背面 V/S 键差多少，导出给 Rhino。

用户 2026-11-19：「再来一个把一只手画上去的误差场景」；看完胶囊手后：「你需要的是真实的手，放在这个手柄上面，不能穿模，
而且拇指头不能有三个关节。总之你需要将手部保留真实感。如果你能够找到真实的手的模型，你可以把它放进去。」
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python hand_real.py <V03K build_report.json> <right.glb> [--out 目录] [--only orig,v1,v2]
手模：W3C immersive-web webxr-input-profiles 的 generic-hand/right.glb（W3C Software and Document License），25 个关节、蒙皮权重齐全；
     原始尺寸手长（腕关节到中指尖）约 185 mm，按原尺寸用。拇指是掌骨（藏在大鱼际里）+ 近节 + 远节，露在外面只有两个弯。
做法：
  1. 机身距离场：每 0.5 mm 一层切三版外壳 + 键帽，按极坐标填实（键孔、内腔都算实心），三维距离变换得到带符号距离（外正内负）。
  2. 摆手：掌面贴机身右前侧（θ=20°，三版相同），四指朝背面、拇指朝上；食指根先放 Y_INDEX，手掌 / 虎口顶到头部外扩就整只手往下让，
     还压进去超过 SKIN 再沿掌面法向退。
  3. 四指合拢：掌指 / 近端指间 / 远端指间三关节按 1 : 1.1 : 0.8 一起弯，哪一节先碰到机身就停这一节和它近端的关节，远端继续弯，直到指尖碰到或到关节上限。
  4. 拇指：掌腕关节 3 个转角 + 掌指、指间两个屈曲角，先求够到、再逐步加穿模惩罚，指腹朝下压在头顶 L 或 R 键上（取够得着、更自然的那个）。
  5. 收尾：（摆姿势前已把拇指根部陡变的蒙皮权重沿网格扩散，免得虎口挤出折痕）拇指 / 虎口过渡带再做保体积平滑；腕部开口拉出一段前臂；仍有压进机身的皮肤点沿距离场梯度推回表面
     （相当于软组织被压平）；Loop 细分两次让皮肤光顺，再推一次。最终零穿模（按距离场）。
误差：中指按 V、无名指按 S；指腹落点（远节离机身最近处）→ 键帽中心：高度差、沿外形弧长、直线距离；另算 0.92 / 1.08 两档手型。
"""
from pathlib import Path
import sys, json, math, os
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np                       # noqa: E402
from scipy import ndimage, optimize      # noqa: E402
import FreeCAD as A, Part                # noqa: E402
import glb_hand                          # noqa: E402

BR = json.loads(Path(sys.argv[1]).read_text())
GLB = Path(sys.argv[2])
OUTD = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else Path(os.path.expanduser('~/rhino_bridge/hand_real'))
ONLY = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else ['orig', 'v1', 'v2']
(OUTD / 'parts').mkdir(parents=True, exist_ok=True)
B = Path(os.path.expanduser('~/rhino_bridge'))
V = A.Vector

PHI = 20.0         # 掌面贴机身的角度（θ 从 +X 量起，正面 90°，背面中线 −90°）
Y_INDEX = 88.0     # 食指掌指关节高度（食指刚好在头部外扩下面）
CREASE = 18.0      # 握把压在远侧掌横纹：掌指关节往腕部退这么多
SKIN = 0.8         # 摆位时允许皮肤先压进机身的深度（最后推回表面）
LIMITS = [90.0, 110.0, 85.0]
SPEED = np.array([1.0, 1.1, 0.8])
RES = 0.5
GX, GY, GZ = (-50.0, 50.0), (-6.0, 122.0), (-55.0, 45.0)
FINGERS = ['index-finger', 'middle-finger', 'ring-finger', 'pinky-finger']
CN = {'index-finger': '食指', 'middle-finger': '中指', 'ring-finger': '无名指', 'pinky-finger': '小指', 'thumb': '拇指'}
TARGET = {'middle-finger': 'V', 'ring-finger': 'S'}
LKEY_C = np.array([-8.5, 109.7, 8.0]); LKEY_N = np.array([0.0, 0.9805806756909201, 0.19611613513818404])

SHELL, KEY, RING, REAR = ('外壳', '云雾白·细砂哑光'), ('按键', '曜石黑·高光'), ('外壳', '香槟金·阳极拉丝'), ('外壳', '石墨灰·软触感')


def fat(tag, dx):
    rp = json.loads((B / f'fatgrip_{tag}' / 'fatgrip_report.json').read_text())
    return dict(label=f'胖握把 {tag}', dir=B / f'fatgrip_{tag}' / 'parts', dx=dx,
                parts={'FRONT_SHELL': SHELL, 'REAR_SHELL': REAR, 'PARTING_RING': RING, 'KEY_L': KEY, 'KEY_R': KEY, 'KEY_V': KEY, 'KEY_S': KEY},
                keys={k: v['o'] for k, v in rp['keys'].items()})


VERS = {'orig': dict(label='原版', dir=B / 'v03k_BT1.6' / 'parts', dx=-190.0,
                     parts={'FRONT_SHELL': SHELL, 'REAR_SHELL': REAR, 'KEY_LEFT_LINK': KEY, 'KEY_RIGHT_LINK': KEY, 'KEY_V_BACK': KEY, 'KEY_S_BACK': KEY},
                     keys={k: v['o'] for k, v in BR['back_keys'].items()}),
        'v1': fat('v1', 0.0), 'v2': fat('v2', 190.0)}


def read_step(p):
    s = Part.Shape(); s.read(str(p)); return s


def unit(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)


def rot(axis, deg):
    a = unit(axis); t = math.radians(deg); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


def rotvec(r):
    n = np.linalg.norm(r)
    return np.eye(3) if n < 1e-9 else rot(r / n, math.degrees(n))


# ---------------- 机身距离场 ----------------
class Polar:
    """一层截面的极坐标外形 ρ(θ)（每 1°），按包围盒中心；点取 0.08 mm 密，免得内外壁点交替让 ρ 抖。"""
    def __init__(self, shapes, y, c=None):
        pts = []
        for s in shapes:
            bb = s.BoundBox
            if bb.YMin < y < bb.YMax:
                for w in s.slice(V(0, 1, 0), y):
                    pts += [(p.x, p.z) for p in w.discretize(Distance=0.08)]
        self.ok = len(pts) > 30; self.y = y
        if not self.ok:
            return
        P = np.array(pts)
        self.c = np.array([(P[:, 0].max() + P[:, 0].min()) / 2, (P[:, 1].max() + P[:, 1].min()) / 2]) if c is None else np.asarray(c)
        q = P - self.c; th = np.degrees(np.arctan2(q[:, 1], q[:, 0])); rr = np.hypot(q[:, 0], q[:, 1])
        bins = np.full(360, -1.0); np.maximum.at(bins, np.round(th).astype(int) % 360, rr)
        ok = bins > 0; idx = np.arange(360)
        self.rho = np.interp(idx, idx[ok], bins[ok], period=360)

    def r_at(self, th):
        return np.interp(np.asarray(th) % 360, np.arange(361), np.r_[self.rho, self.rho[0]])

    def pt(self, th, off=0.0):
        rr = float(self.r_at(th)) + off; t = math.radians(th)
        return np.array([self.c[0] + rr * math.cos(t), self.y, self.c[1] + rr * math.sin(t)])

    def theta_of(self, p):
        return math.degrees(math.atan2(p[2] - self.c[1], p[0] - self.c[0]))


class SDF:
    def __init__(self, shapes, cache):
        self.xs = np.arange(GX[0], GX[1] + 1e-9, RES); self.ys = np.arange(GY[0], GY[1] + 1e-9, RES); self.zs = np.arange(GZ[0], GZ[1] + 1e-9, RES)
        if cache.exists():
            self.d = np.load(cache)['sdf'].astype(float)
        else:
            XX, ZZ = np.meshgrid(self.xs, self.zs, indexing='ij')
            mask = np.zeros((len(self.ys), len(self.xs), len(self.zs)), bool)
            for iy, y in enumerate(self.ys):
                sec = Polar(shapes, float(y))
                if sec.ok:
                    R = np.hypot(XX - sec.c[0], ZZ - sec.c[1]); T = np.degrees(np.arctan2(ZZ - sec.c[1], XX - sec.c[0]))
                    mask[iy] = R < sec.r_at(T)
            ins = ndimage.distance_transform_edt(mask, sampling=RES); out = ndimage.distance_transform_edt(~mask, sampling=RES)
            self.d = np.where(mask, -(ins - RES / 2), out - RES / 2)
            np.savez_compressed(cache, sdf=self.d.astype(np.float32))
        self.g = np.gradient(self.d, RES)

    def _idx(self, P):
        P = np.atleast_2d(P)
        return np.array([(P[:, 1] - GY[0]) / RES, (P[:, 0] - GX[0]) / RES, (P[:, 2] - GZ[0]) / RES])

    def __call__(self, P):
        return ndimage.map_coordinates(self.d, self._idx(P), order=1, mode='constant', cval=60.0)

    def grad(self, P):
        I = self._idx(P)          # 网格顺序 (y, x, z) → 返回 (x, y, z)
        gy, gx, gz = (ndimage.map_coordinates(g, I, order=1, mode='nearest') for g in self.g)
        G = np.stack([gx, gy, gz], 1); n = np.linalg.norm(G, axis=1, keepdims=True)
        return G / np.maximum(n, 1e-9)

    def project(self, P, iters=3):
        P = np.array(P, float)
        for _ in range(iters):
            P = P - self.grad(P) * self(P)[:, None]
        return P


# ---------------- 手模与蒙皮 ----------------
def weld(H):
    P = H['P'] * 1000.0
    key = np.round(P / 1e-3).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    F = inv[H['F']]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    return P[first], F, H['J'][first], H['W'][first]


class Hand:
    def __init__(self, path, scale=1.0):
        H = glb_hand.load(path)
        self.names = H['joint_names']; self.ix = {n: i for i, n in enumerate(self.names)}
        self.P, self.F, self.J, self.W = weld(H)
        self.bp = H['bind'][:, :3, 3] * 1000.0
        if scale != 1.0:
            c = self.bp[self.ix['wrist']]
            self.P = c + (self.P - c) * scale; self.bp = c + (self.bp - c) * scale
        self.W = self.W / self.W.sum(1, keepdims=True)
        self.smooth_thumb_weights()
        self.dom = self.J[np.arange(len(self.J)), np.argmax(self.W, 1)]
        self.parent = {}
        for f in FINGERS:
            ch = [f'{f}-metacarpal', f'{f}-phalanx-proximal', f'{f}-phalanx-intermediate', f'{f}-phalanx-distal', f'{f}-tip']
            self.parent[ch[0]] = 'wrist'
            for a, b in zip(ch, ch[1:]):
                self.parent[b] = a
        tc = ['thumb-metacarpal', 'thumb-phalanx-proximal', 'thumb-phalanx-distal', 'thumb-tip']
        self.parent[tc[0]] = 'wrist'
        for a, b in zip(tc, tc[1:]):
            self.parent[b] = a
        self.order = ['wrist'] + [n for n in self.names if n != 'wrist']
        self.order.sort(key=lambda n: self.depth(n))
        # 掌面法向（指向掌心外）、指向、拇指侧
        i_m, p_m, w = self.bp[self.ix['index-finger-phalanx-proximal']], self.bp[self.ix['pinky-finger-phalanx-proximal']], self.bp[self.ix['wrist']]
        mid = self.bp[self.ix['middle-finger-phalanx-proximal']]
        self.f = unit(mid - w)
        n = unit(np.cross(p_m - i_m, w - i_m))
        if np.dot(n, self.bp[self.ix['thumb-tip']] - mid) < 0:
            n = -n
        self.n = unit(n - np.dot(n, self.f) * self.f)
        self.t = np.cross(self.f, self.n)                # 右手：拇指侧 = 指向 × 掌面法向
        self.right_hand = float(np.dot(self.t, self.bp[self.ix['thumb-metacarpal']] - mid)) > 0
        self.N0 = vnormals(self.P, self.F)
        tj = [self.ix[n] for n in ('thumb-metacarpal', 'thumb-phalanx-proximal', 'thumb-phalanx-distal', 'thumb-tip')]
        self.wthumb = (self.W * np.isin(self.J, tj)).sum(1)
        self.axes = {}
        for fn in FINGERS:
            for j, c in (('phalanx-proximal', 'phalanx-intermediate'), ('phalanx-intermediate', 'phalanx-distal'), ('phalanx-distal', 'tip')):
                a, b = self.bp[self.ix[f'{fn}-{j}']], self.bp[self.ix[f'{fn}-{c}']]
                self.axes[f'{fn}-{j}'] = unit(np.cross(unit(b - a), self.n))
        # 拇指屈曲轴：取模型放松姿势里拇指本身的弯向（近节 × 远节）。正角 = 往指腹那边弯（屈）
        s1 = self.bp[self.ix['thumb-phalanx-distal']] - self.bp[self.ix['thumb-phalanx-proximal']]
        s2 = self.bp[self.ix['thumb-tip']] - self.bp[self.ix['thumb-phalanx-distal']]
        a_t = unit(np.cross(s1, s2))
        self.axes['thumb-phalanx-proximal'] = a_t; self.axes['thumb-phalanx-distal'] = a_t
        self.addu = {}                                                   # 绑定姿势手指是张开的；握东西时并拢：绕掌面法向收 80%
        dm = self.bp[self.ix['middle-finger-phalanx-intermediate']] - self.bp[self.ix['middle-finger-phalanx-proximal']]
        dm = unit(dm - np.dot(dm, self.n) * self.n)
        for fn in FINGERS:
            d = self.bp[self.ix[f'{fn}-phalanx-intermediate']] - self.bp[self.ix[f'{fn}-phalanx-proximal']]; d = unit(d - np.dot(d, self.n) * self.n)
            ang = math.degrees(math.atan2(np.dot(np.cross(d, dm), self.n), np.dot(d, dm)))
            self.addu[fn] = rot(self.n, 0.8 * ang)
        mc, pp = self.bp[self.ix['thumb-metacarpal']], self.bp[self.ix['thumb-phalanx-proximal']]
        self.tAx = unit(pp - mc); a1 = self.axes['thumb-phalanx-proximal']
        self.tA1 = unit(a1 - np.dot(a1, self.tAx) * self.tAx); self.tA2 = np.cross(self.tAx, self.tA1)
        a, b = self.bp[self.ix['thumb-phalanx-distal']], self.bp[self.ix['thumb-tip']]; ax = unit(b - a)
        pal = unit(np.cross(self.axes['thumb-phalanx-distal'], ax))      # 远节的掌侧（屈的方向）
        dv = np.where(np.isin(self.dom, [self.ix['thumb-phalanx-distal'], self.ix['thumb-tip']]))[0]
        u = (self.P[dv] - a) @ ax / np.linalg.norm(b - a)
        mid = dv[(u > 0.25) & (u < 0.75)]
        self.thumb_pad = int(mid[np.argmax((self.P[mid] - a) @ pal)])     # 拇指指腹：远节中段最靠掌侧的那个皮肤点

    def smooth_thumb_weights(self, rings=6, it=26):
        """原模型拇指根部的蒙皮权重从 1 到 0 跳得很陡，拇指大角度摆动时虎口会挤出一道折痕。
        在拇指权重过渡带外扩几圈的范围里，把权重沿网格扩散平均，再取前 4 个。"""
        nV, nJ = len(self.P), len(self.names)
        Wd = np.zeros((nV, nJ)); np.add.at(Wd, (np.repeat(np.arange(nV), self.J.shape[1]), self.J.ravel()), self.W.ravel())
        tj = [self.names.index(n) for n in ('thumb-metacarpal', 'thumb-phalanx-proximal')]
        wt = Wd[:, tj].sum(1)
        E = np.unique(np.sort(np.vstack([self.F[:, [0, 1]], self.F[:, [1, 2]], self.F[:, [2, 0]]]), axis=1), axis=0)
        reg = (wt > 0.01) & (wt < 0.99)
        for _ in range(rings):
            g = reg.copy(); g[E[reg[E[:, 0]], 1]] = True; g[E[reg[E[:, 1]], 0]] = True; reg = g
        deg = np.zeros(nV); np.add.at(deg, E[:, 0], 1); np.add.at(deg, E[:, 1], 1)
        for _ in range(it):
            S = np.zeros_like(Wd); np.add.at(S, E[:, 0], Wd[E[:, 1]]); np.add.at(S, E[:, 1], Wd[E[:, 0]])
            avg = S / np.maximum(deg, 1)[:, None]
            Wd[reg] = 0.5 * Wd[reg] + 0.5 * avg[reg]
        k = self.J.shape[1]; top = np.argsort(-Wd, 1)[:, :k]
        self.J = top; self.W = np.take_along_axis(Wd, top, 1); self.W /= self.W.sum(1, keepdims=True)
        self.weights_smoothed = int(reg.sum())

    def depth(self, n):
        d = 0
        while n in self.parent:
            n = self.parent[n]; d += 1
        return d

    def deltas(self, R_local):
        """R_local: {关节名: 3×3（绑定空间，绕该关节点）}；返回每个关节的 4×4 增量变换（含祖先）。"""
        D = {}
        for n in self.order:
            M = np.eye(4)
            if n in R_local:
                p = self.bp[self.ix[n]]; M[:3, :3] = R_local[n]; M[:3, 3] = p - R_local[n] @ p
            D[n] = (D[self.parent[n]] @ M) if n in self.parent else M
        return np.array([D[n] for n in self.names])

    def pose(self, R_local, G, idx=None):
        Ds = self.deltas(R_local)
        J, W, P = (self.J, self.W, self.P) if idx is None else (self.J[idx], self.W[idx], self.P[idx])
        Ph = np.c_[P, np.ones(len(P))]
        out = np.zeros((len(P), 3))
        for k in range(J.shape[1]):
            M = Ds[J[:, k]]
            out += W[:, k:k + 1] * np.einsum('nij,nj->ni', M, Ph)[:, :3]
        return out @ G[:3, :3].T + G[:3, 3]

    def skin(self, Ds, G, idx):
        J, W, P = self.J[idx], self.W[idx], self.P[idx]
        Ph = np.c_[P, np.ones(len(P))]; out = np.zeros((len(P), 3))
        for k in range(J.shape[1]):
            out += W[:, k:k + 1] * np.einsum('nij,nj->ni', Ds[J[:, k]], Ph)[:, :3]
        return out @ G[:3, :3].T + G[:3, 3]

    def thumb_deltas(self, D0, Rt):
        D = D0.copy()
        for n in ('thumb-metacarpal', 'thumb-phalanx-proximal', 'thumb-phalanx-distal', 'thumb-tip'):
            M = np.eye(4)
            if n in Rt:
                p = self.bp[self.ix[n]]; M[:3, :3] = Rt[n]; M[:3, 3] = p - Rt[n] @ p
            D[self.ix[n]] = D[self.ix[self.parent[n]]] @ M
        return D

    def pose_n(self, R_local, G, idx):
        Ds = self.deltas(R_local); M = Ds[self.dom[idx]][:, :3, :3]
        return np.einsum('nij,nj->ni', M, self.N0[idx]) @ G[:3, :3].T

    def joint_world(self, R_local, G, name):
        Ds = self.deltas(R_local); p = np.r_[self.bp[self.ix[name]], 1.0]
        return (G[:3, :3] @ (Ds[self.ix[name]] @ p)[:3]) + G[:3, 3]


def finger_R(h, fn, ang):
    return {f'{fn}-phalanx-proximal': h.addu[fn] @ rot(h.axes[f'{fn}-phalanx-proximal'], ang[0]),
            f'{fn}-phalanx-intermediate': rot(h.axes[f'{fn}-phalanx-intermediate'], ang[1]),
            f'{fn}-phalanx-distal': rot(h.axes[f'{fn}-phalanx-distal'], ang[2])}


def thumb_R(h, x):
    """拇指：掌腕关节 = 屈伸 x0 · 外展 x1 · 轴向旋 x2（绕掌骨轴，限 ±25°）；掌指关节屈 x3；指间关节屈 x4。"""
    return {'thumb-metacarpal': rot(h.tA1, x[0]) @ rot(h.tA2, x[1]) @ rot(h.tAx, x[2]),
            'thumb-phalanx-proximal': rot(h.axes['thumb-phalanx-proximal'], x[3]),
            'thumb-phalanx-distal': rot(h.axes['thumb-phalanx-distal'], x[4])}


def place(h, sdf, sec_at, phi=None):
    phi = PHI if phi is None else phi
    """刚体摆位：掌面法向 → 指向机身，指向 → 绕向背面的切向，拇指侧 → 朝上；远侧掌横纹贴在 θ=PHI 的外形上。"""
    mid = h.bp[h.ix['middle-finger-phalanx-proximal']]; w = h.bp[h.ix['wrist']]
    q = mid + CREASE * unit(w - mid)
    palm = np.isin(h.dom, [h.ix[n] for n in ['wrist'] + [f'{f}-metacarpal' for f in FINGERS]]) & (h.wthumb < 0.5)
    cand = h.P[palm]; lat = cand - q; lat = lat - np.outer(lat @ h.n, h.n)
    sel = (np.linalg.norm(lat, axis=1) < 6.0) & ((cand - q) @ h.n > 0)
    qs = cand[sel][np.argmax((cand[sel] - q) @ h.n)]                    # 掌横纹处掌面皮肤点
    o = np.array([math.cos(math.radians(phi)), 0, math.sin(math.radians(phi))]); tdec = np.array([math.sin(math.radians(phi)), 0, -math.cos(math.radians(phi))])
    src = np.array([h.n, h.f - np.dot(h.f, h.n) * h.n, h.t]).T; src[:, 1] = unit(src[:, 1]); src[:, 2] = np.cross(src[:, 1], src[:, 0])
    dst = np.array([-o, tdec, np.cross(tdec, -o)]).T
    R = dst @ np.linalg.inv(src)
    G = np.eye(4); G[:3, :3] = R
    bi = h.bp[h.ix['index-finger-phalanx-proximal']]
    yc = Y_INDEX - (R @ (bi - qs))[1]
    for _ in range(3):                                                   # 掌横纹点贴在 yc 高度的外形上，调 yc 让食指根落在 Y_INDEX
        G[:3, 3] = sec_at(yc).pt(phi) - R @ qs
        yc += Y_INDEX - (R @ bi + G[:3, 3])[1]
    S0 = R @ qs + G[:3, 3]
    best = None
    for psi in np.arange(0.0, 36.1, 3.0):                                # 握把有收腰：掌面整片贴不上，手绕指向轴往外翻一点（拇指侧离开头部外扩）
        Rp = rot(tdec, psi) @ R
        for dy in np.arange(0.0, -18.01, -1.0):
            t = S0 - Rp @ qs + np.array([0, dy, 0])
            pen = -float(sdf(h.P[palm] @ Rp.T + t).min()); push = max(0.0, pen - SKIN)
            score = 3 * push + 0.3 * abs(dy) + 0.05 * psi
            if best is None or score < best[0]:
                best = (score, psi, dy, push, Rp, t)
    _, psi, dy, push, Rp, t = best
    G = np.eye(4); G[:3, :3] = Rp; G[:3, 3] = t + o * push
    return G, dict(phi_deg=float(phi), palm_crease_point=[round(float(v), 1) for v in (Rp @ qs + G[:3, 3])], tilt_deg=float(psi), moved_down_mm=round(-dy, 1),
                   palm_pushed_out_mm=round(push, 2), index_mcp_y=round(float((Rp @ h.bp[h.ix['index-finger-phalanx-proximal']] + G[:3, 3])[1]), 1))


def close_finger(h, sdf, G, fn, Rl):
    links = [h.ix[f'{fn}-phalanx-proximal'], h.ix[f'{fn}-phalanx-intermediate'], h.ix[f'{fn}-phalanx-distal']]
    tip = h.ix[f'{fn}-tip']; chain = links + [tip]
    wch = (h.W * np.isin(h.J, chain)).sum(1)                          # 受这根手指关节影响的皮肤点（含指根处被掌骨主导、但跟着弯的点）
    cand = np.where(wch > 0.3)[0]
    lk = np.array([min(chain.index(j), 2) if j in chain else 0 for j in h.dom[cand]])
    vsets = [cand[lk == 0], cand[lk == 1], cand[lk == 2]]
    allv = np.concatenate(vsets); cut = np.cumsum([len(s) for s in vsets])[:-1]
    ang = np.zeros(3); active = np.ones(3, bool); contact = [None, None, None]
    for _ in range(600):
        if not active.any():
            break
        trial = ang + SPEED * active
        for k in range(3):
            if trial[k] >= LIMITS[k]:
                trial[k] = LIMITS[k]; active[k] = False
        Rt = dict(Rl); Rt.update(finger_R(h, fn, trial))
        d = np.split(sdf(h.pose(Rt, G, allv)), cut)
        hit = [k for k in range(3) if d[k].size and d[k].min() < -SKIN]
        if hit:
            k = max(hit)
            trial[:k + 1] = np.where(active[:k + 1], ang[:k + 1], trial[:k + 1])
            for kk in range(k + 1):
                if contact[kk] is None:
                    contact[kk] = kk == k
            active[:k + 1] = False
        ang = trial
    return ang, contact


THUMB_LIM = ((0, -90, 90), (1, -90, 90), (2, -60, 60), (3, -5, 75), (4, -10, 80))   # 掌腕屈伸 / 外展 / 轴旋，掌指屈，指间屈（°）


def solve_thumb(h, sdf, G, Rl, key_pt, key_n, seed=0):
    """先只求够到（指腹压在键上、朝下），再一步步加大穿模惩罚；全程关节角在 THUMB_LIM 里。"""
    tv = np.where(h.wthumb > 0.05)[0]; pad = np.array([h.thumb_pad]); D0 = h.deltas(Rl)
    tgt = key_pt + 0.3 * key_n

    def parts(x):
        D = h.thumb_deltas(D0, thumb_R(h, x))
        P = h.skin(D, G, tv); d = sdf(P)
        pp = h.skin(D, G, pad)[0]; pn = (G[:3, :3] @ D[h.dom[pad[0]]][:3, :3] @ h.N0[pad[0]])
        lim = sum(max(0, lo - x[i]) ** 2 + max(0, x[i] - hi) ** 2 for i, lo, hi in THUMB_LIM)
        return float(np.linalg.norm(pp - tgt)), float(1 - np.dot(pn, -key_n)), float(np.sum(np.clip(-d - 0.3, 0, None) ** 2)), float(max(0, -d.min())), lim

    def f(x, w):
        c, a, pen, _, lim = parts(x)
        comfort = 0.003 * ((x[3] - 35) ** 2 + (x[4] - 20) ** 2) + 0.001 * x[2] ** 2     # 拇指别憋在关节极限上
        return c * c + 40 * a + w * pen + 5 * lim + comfort
    rng = np.random.default_rng(seed); starts = []
    for _ in range(12):
        x0 = np.array([rng.uniform(lo, hi) for _, lo, hi in THUMB_LIM])
        r = optimize.minimize(lambda x: f(x, 0.0), x0, method='Powell', options=dict(maxiter=2000, xtol=0.05, ftol=1e-5))
        starts.append((r.fun, r.x))
    best = None
    for _, x in sorted(starts, key=lambda t: t[0])[:3]:
        for w in (2.0, 10.0, 50.0, 300.0):
            x = optimize.minimize(lambda x: f(x, w), x, method='Powell', options=dict(maxiter=2500, xtol=0.02, ftol=1e-6)).x
        c, a, pen, mx, lim = parts(x); score = f(x, 300.0)
        if best is None or score < best[0]:
            best = (score, x, c, a, mx, lim)
    score, x, c, a, mx, lim = best
    return x, dict(cost=round(float(score), 3), pad_to_key_mm=round(c, 2), pad_facing=round(1 - a, 3), max_pen_mm=round(mx, 2),
                   reached=bool(c < 4.0 and mx < 1.0 and 1 - a > 0.5 and lim < 1.0))   # 指腹在键帽范围内（离键心 ≤ 4 mm）、指腹朝键不超过 60°


def loop_subdivide(Vt, F):
    nV, nF = len(Vt), len(F)
    E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    Eu, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel()
    opp = np.concatenate([F[:, 2], F[:, 0], F[:, 1]])
    so = np.zeros((len(Eu), 3)); np.add.at(so, inv, Vt[opp])
    bnd = cnt == 1
    EP = np.where(bnd[:, None], 0.5 * (Vt[Eu[:, 0]] + Vt[Eu[:, 1]]), 0.375 * (Vt[Eu[:, 0]] + Vt[Eu[:, 1]]) + 0.125 * so)
    nb = np.zeros((nV, 3)); val = np.zeros(nV)
    np.add.at(nb, Eu[:, 0], Vt[Eu[:, 1]]); np.add.at(nb, Eu[:, 1], Vt[Eu[:, 0]]); np.add.at(val, Eu[:, 0], 1); np.add.at(val, Eu[:, 1], 1)
    bnb = np.zeros((nV, 3)); bv = np.zeros(nV, bool)
    np.add.at(bnb, Eu[bnd, 0], Vt[Eu[bnd, 1]]); np.add.at(bnb, Eu[bnd, 1], Vt[Eu[bnd, 0]]); bv[Eu[bnd].ravel()] = True
    beta = np.where(val > 3, 3.0 / (8.0 * np.maximum(val, 1)), 3.0 / 16.0)
    VP = np.where(bv[:, None], 0.75 * Vt + 0.125 * bnb, (1 - val[:, None] * beta[:, None]) * Vt + beta[:, None] * nb)
    e01, e12, e20 = nV + inv[:nF], nV + inv[nF:2 * nF], nV + inv[2 * nF:]
    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    F2 = np.vstack([np.c_[a, e01, e20], np.c_[b, e12, e01], np.c_[c, e20, e12], np.c_[e01, e12, e20]])
    return np.vstack([VP, EP]), F2


def boundary_loops(F):
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = np.sort(E, axis=1); _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    B = E[cnt[inv.ravel()] == 1]; nxt = {int(a): int(b) for a, b in B}; loops = []; seen = set()
    for a in list(nxt):
        if a in seen:
            continue
        loop = [a]; seen.add(a); b = nxt[a]
        while b != a and b in nxt and b not in seen:
            loop.append(b); seen.add(b); b = nxt[b]
        loops.append(loop)
    return loops


def add_forearm(Vt, F, axis, length=115.0, rings=10, widen=0.42, drop=0.75):
    """手模在腕部是圆头封死的：在腕关节外约 8 mm 处垂直前臂切掉圆头，从切口拉出一段渐粗的前臂，末端圆头封口。
    竖着握东西时前臂是从下面斜着上来的：前臂方向从手的长轴逐渐弯到往下约 35°（drop），整段光滑过渡。"""
    pr = Vt @ axis
    F = F[pr[F].max(1) <= pr.max() - 14.0]
    ring = np.array(max(boundary_loops(F), key=len)); P0 = Vt[ring]; c0 = P0.mean(0); n = len(ring)
    off = P0 - c0; offp = off - np.outer(off @ axis, axis)
    ax2 = unit(axis + np.array([0, -drop, 0]))
    newV, faces, prev, c = [], [], ring, c0.copy()
    for k in range(1, rings + 1):
        t = k / rings; d = unit((1 - t) * axis + t * ax2); c = c + d * (length / rings)
        ang = math.degrees(math.acos(np.clip(np.dot(axis, d), -1, 1)))
        Rk = rot(np.cross(axis, d), ang) if ang > 1e-6 else np.eye(3)
        Pk = c + ((off * (1 - t) + offp * t) @ Rk.T) * (1 + widen * t)
        ids = len(Vt) + len(newV) + np.arange(n); newV += list(Pk)
        for i in range(n):
            a_, b_, a2, b2 = prev[i], prev[(i + 1) % n], ids[i], ids[(i + 1) % n]
            faces += [(b_, a_, a2), (b_, a2, b2)]
        prev = ids
    cid = len(Vt) + len(newV); newV.append(c + ax2 * 12.0)
    faces += [(prev[(i + 1) % n], prev[i], cid) for i in range(n)]
    return np.vstack([Vt, np.array(newV)]), np.vstack([F, np.array(faces)]), len(Vt)


def taubin(Vt, F, mask, it=25, lam=0.5, mu=-0.53):
    """只在 mask 区（拇指和虎口的蒙皮过渡带）做保体积平滑，抹掉大转角蒙皮挤出的折痕。"""
    E = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    deg = np.zeros(len(Vt)); np.add.at(deg, E[:, 0], 1); np.add.at(deg, E[:, 1], 1)
    for _ in range(it):
        for f in (lam, mu):
            S = np.zeros_like(Vt); np.add.at(S, E[:, 0], Vt[E[:, 1]]); np.add.at(S, E[:, 1], Vt[E[:, 0]])
            Lp = S / np.maximum(deg, 1)[:, None] - Vt
            Vt = Vt + f * Lp * mask[:, None]
    return Vt


def vnormals(Vt, F):
    fn = np.cross(Vt[F[:, 1]] - Vt[F[:, 0]], Vt[F[:, 2]] - Vt[F[:, 0]])
    N = np.zeros_like(Vt)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def push_out(sdf, Vt, margin=0.05, it=3):
    moved = 0.0
    for _ in range(it):
        d = sdf(Vt); bad = d < margin
        if not bad.any():
            break
        moved = max(moved, float((margin - d[bad]).max()))
        Vt[bad] += sdf.grad(Vt[bad]) * (margin - d[bad])[:, None]
    return Vt, moved


PHIS = (20.0, 35.0, 50.0)            # 三版用同一个握法：掌面贴在 θ=20°（这时三版拇指都按得到 R 键）；够不到才往正面再转


def grasp(h, sdf, sec_at, key_pt, key_n):
    tried = []
    for phi in PHIS:
        G, pinfo = place(h, sdf, sec_at, phi)
        Rl = {}; fingers = {}
        for fn in FINGERS:
            ang, contact = close_finger(h, sdf, G, fn, Rl)
            Rl.update(finger_R(h, fn, ang)); fingers[fn] = dict(flex_deg=[round(float(a), 1) for a in ang], contact_link=contact)
        res = [(solve_thumb(h, sdf, G, Rl, kp, key_n[kn]), kn) for kn, kp in key_pt.items()]
        (tx, tinfo), kn = min(res, key=lambda r: (not r[0][1]['reached'], r[0][1]['cost']))
        tinfo = dict(tinfo, key=kn, angles=[round(float(a), 1) for a in tx], other={k: dict(pad_to_key_mm=r[1]['pad_to_key_mm'], reached=r[1]['reached']) for r, k in res})
        R2 = dict(Rl); R2.update(thumb_R(h, tx))
        tried.append((G, R2, pinfo, fingers, tinfo))
        print('  phi', phi, 'thumb', kn, tinfo['pad_to_key_mm'], 'reached', tinfo['reached'], 'pen', tinfo['max_pen_mm'], 'facing', tinfo['pad_facing'], 'ang', tinfo['angles'], flush=True)
        if tinfo['reached']:
            break
    G, Rl, pinfo, fingers, tinfo = next((t for t in tried if t[4]['reached']), min(tried, key=lambda t: t[4]['cost']))
    pinfo = dict(pinfo, phi_tried=[t[2]['phi_deg'] for t in tried])
    return G, Rl, pinfo, fingers, tinfo


def pad_point(h, sdf, G, Rl, fn):
    idx = np.where(np.isin(h.dom, [h.ix[f'{fn}-phalanx-distal'], h.ix[f'{fn}-tip']]))[0]
    P = h.pose(Rl, G, idx); d = sdf(P); k = int(np.argmin(d))
    return sdf.project(P[k:k + 1])[0], float(d[k])


def along_surface(shapes, y0, th0, y1, th1, off=0.9, n=14):
    return [Polar(shapes, y0 + (y1 - y0) * t).pt(th0 + (th1 - th0) * t, off) for t in np.linspace(0, 1, n)]


def capsule(a, b, r):
    a, b = V(*map(float, a)), V(*map(float, b)); d = b - a
    out = [Part.makeSphere(r, a), Part.makeSphere(r, b)]
    if d.Length > 1e-3:
        out.append(Part.makeCylinder(r, d.Length, a, d.normalize()))
    return out


def write_obj(path, Vt, F, N):
    with open(path, 'w') as fo:
        fo.write('# hand_real.py 摆好姿势的右手（mm，模型坐标，已平移到场景位置）\n')
        fo.write(''.join(f'v {x:.4f} {y:.4f} {z:.4f}\n' for x, y, z in Vt))
        fo.write(''.join(f'vn {x:.5f} {y:.5f} {z:.5f}\n' for x, y, z in N))
        fo.write(''.join(f'f {a + 1}//{a + 1} {b + 1}//{b + 1} {c + 1}//{c + 1}\n' for a, b, c in F))


rep = dict(hand_model='W3C immersive-web webxr-input-profiles · generic-hand/right.glb（W3C Software and Document License）',
           params=dict(PHI=PHI, Y_INDEX=Y_INDEX, CREASE=CREASE, SKIN=SKIN, LIMITS=LIMITS), versions={})
items = []
for vk in ONLY:
    vd = VERS[vk]
    shapes = [read_step(vd['dir'] / f'{n}.step') for n in vd['parts']]
    shells = [s for n, s in zip(vd['parts'], shapes) if 'SHELL' in n or n == 'PARTING_RING']
    sdf = SDF(shapes, OUTD / f'sdf_{vk}.npz')
    secs = {}

    def sec_at(y, shapes=shapes):
        k = round(float(y) * 2) / 2
        if k not in secs:
            secs[k] = Polar(shapes, k)
        return secs[k]
    # L 键帽顶面中心：沿键法向找距离场零点
    key_L, key_N = {}, {}
    for kn in ('L', 'R'):                                                # 头顶 L / R 键帽顶面中心
        kp = [n for n in vd['parts'] if n in ('KEY_L', 'KEY_LEFT_LINK')] if kn == 'L' else [n for n in vd['parts'] if n in ('KEY_R', 'KEY_RIGHT_LINK')]
        bb = shapes[list(vd['parts']).index(kp[0])].BoundBox
        top = np.array([(bb.XMin + bb.XMax) / 2, bb.YMax + 3, (bb.ZMin + bb.ZMax) / 2]); ss = np.linspace(0, 12, 481)
        d = sdf(top - np.outer(ss, [0, 1, 0])); p0 = top - np.array([0, ss[np.argmax(d <= 0)], 0])
        key_N[kn] = sdf.grad(p0[None])[0]; key_L[kn] = sdf.project(p0[None])[0]
    h = Hand(GLB)
    G, Rl, pinfo, fingers, tinfo = grasp(h, sdf, sec_at, key_L, key_N)
    Pw = h.pose(Rl, G)
    pre_pen = float(max(0.0, -sdf(Pw).min()))
    Vt, F = Pw.copy(), h.F.copy()
    E1 = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    web = (h.wthumb > 0.03) & (h.wthumb < 0.97)                        # 拇指 / 虎口蒙皮过渡带，再扩一圈
    grow = web.copy(); grow[E1[web[E1[:, 0]], 1]] = True; grow[E1[web[E1[:, 1]], 0]] = True
    Vt = taubin(Vt, F, grow.astype(float))
    fa = G[:3, :3] @ unit(h.bp[h.ix['wrist']] - h.bp[h.ix['middle-finger-phalanx-proximal']])
    Vt, F, n_hand = add_forearm(Vt, F, fa)
    pr = Vt @ fa; seam = np.zeros(len(Vt)); seam[np.abs(pr - (Pw @ fa).max() + 14.0) < 25.0] = 1.0        # 腕口接缝附近再抹一下
    Vt = taubin(Vt, F, seam, it=15)
    Vt, moved0 = push_out(sdf, Vt)
    for _ in range(2):
        Vt, F = loop_subdivide(Vt, F)
    Vt, moved1 = push_out(sdf, Vt)
    final_pen = float(max(0.0, -sdf(Vt).min()))
    fr = {}
    for fn in FINGERS:
        pad, dmin = pad_point(h, sdf, G, Rl, fn)
        sec = sec_at(pad[1]); info = dict(fingers[fn], pad=[round(float(v), 1) for v in pad], pad_theta_deg=round(sec.theta_of(pad), 1),
                                          pad_gap_mm=round(dmin, 2), mcp_y=round(float(h.joint_world(Rl, G, f'{fn}-phalanx-proximal')[1]), 1))
        if fn in TARGET:
            kc = np.array(vd['keys'][TARGET[fn]]); ks = sec_at(kc[1]); k_th = ks.theta_of(kc)
            pth = ks.theta_of(np.array([pad[0], kc[1], pad[2]]))
            dth = (pth - k_th + 180) % 360 - 180
            arc = dth * math.pi / 180 * float(ks.r_at(k_th))
            info.update(key=TARGET[fn], key_center=[round(float(v), 1) for v in kc], dy_mm=round(float(pad[1] - kc[1]), 1),
                        arc_mm=round(arc, 1), dist_mm=round(float(np.linalg.norm(pad - kc)), 1))
        fr[fn] = info
    # 两档手型：只算落点
    sizes = {}
    for sc in (() if '--quick' in sys.argv else (0.92, 1.08)):
        h2 = Hand(GLB, sc); G2, R2, _, _, _ = grasp(h2, sdf, sec_at, key_L, key_N); sz = {}
        for fn in TARGET:
            pad, _ = pad_point(h2, sdf, G2, R2, fn); kc = np.array(vd['keys'][TARGET[fn]]); ks = sec_at(kc[1])
            dth = (ks.theta_of(np.array([pad[0], kc[1], pad[2]])) - ks.theta_of(kc) + 180) % 360 - 180
            sz[CN[fn]] = dict(dy_mm=round(float(pad[1] - kc[1]), 1), arc_mm=round(dth * math.pi / 180 * float(ks.r_at(ks.theta_of(kc))), 1))
        sizes[f'x{sc}'] = sz
    rep['versions'][vk] = dict(label=vd['label'], placement=pinfo, thumb=tinfo, fingers={CN[k]: v for k, v in fr.items()}, sizes=sizes,
                               right_hand=h.right_hand, penetration=dict(before_mm=round(pre_pen, 2), skin_flattened_mm=round(max(moved0, moved1), 2),
                                                                         final_mm=round(final_pen, 3)), key_tops={k: [round(float(x), 1) for x in v] for k, v in key_L.items()})
    print(vk, json.dumps(rep['versions'][vk], ensure_ascii=False), flush=True)
    # 导出：机身 STEP、手 OBJ、标注 STEP（整体平移 dx）
    mv = A.Matrix(); mv.move(V(vd['dx'], 0, 0)); off = np.array([vd['dx'], 0, 0])
    for nm, (grp, mat) in vd['parts'].items():
        s2 = read_step(vd['dir'] / f'{nm}.step'); s2.transformShape(mv)
        p = OUTD / 'parts' / f'{vk}_{nm}.step'; s2.exportStep(str(p))
        items.append(dict(name=f'{vk}_{nm}', label=f"{vd['label']} · {nm}", group=f"{vd['label']}·{grp}",
                          color={'云雾白·细砂哑光': '#e5e7ea', '石墨灰·软触感': '#3d4045', '香槟金·阳极拉丝': '#dbbd8c'}.get(mat, '#0a0b0d'), material=mat, step=str(p)))
    p = OUTD / 'parts' / f'{vk}_HAND.obj'; write_obj(p, Vt + off, F, vnormals(Vt, F))
    items.append(dict(name=f'{vk}_HAND', label=f"{vd['label']} · 右手", group=f"{vd['label']}·手", color='#c99a82', material='手模·肤色', obj=str(p)))
    for i, fn in enumerate(TARGET):
        f = fr[fn]; kc = np.array(f['key_center']); pad = np.array(f['pad']); ks = sec_at(kc[1])
        pth = ks.theta_of(np.array([pad[0], kc[1], pad[2]])); path = along_surface(shapes, float(kc[1]), ks.theta_of(kc), float(pad[1]), pth)
        segs = [Part.makeSphere(2.4, V(*map(float, kc)))]
        for a, b in zip(path, path[1:]):
            segs += capsule(a, b, 0.75)
        nrm = unit(sdf.grad(pad[None])[0])
        for nm, mat, shp in ((f'{CN[fn]}→{TARGET[fn]}·键中心与连线', '标注·红', Part.makeCompound(segs)),
                             (f'{CN[fn]}→{TARGET[fn]}·指腹落点', '标注·蓝', Part.makeCompound([Part.makeSphere(1.8, V(*map(float, pad))), Part.makeTorus(5.2, 0.75, V(*map(float, pad)), V(*map(float, nrm)))]))):
            shp.transformShape(mv); p = OUTD / 'parts' / f'{vk}_MARK_{i}_{mat[-1]}.step'; shp.exportStep(str(p))
            items.append(dict(name=p.stem, label=f"{vd['label']} · {nm}", group=f"{vd['label']}·误差标注", color='#d8261c' if '红' in mat else '#1f6fe0', material=mat, step=str(p)))
CMFSRC = json.loads((B / 'fatgrip_v2' / 'manifest.json').read_text())['materials']
mats = {k: v for k, v in CMFSRC.items() if k != '内部参考'}
mats['手模·肤色'] = dict(base=[0.83, 0.64, 0.55], metallic=0.0, roughness=0.5, sheen=0.4, spec='真实手模（W3C generic-hand/right.glb）')
mats['标注·红'] = dict(base=[0.86, 0.10, 0.08], metallic=0.0, roughness=0.35, spec='误差标注：键帽中心、键到指腹的连线')
mats['标注·蓝'] = dict(base=[0.10, 0.40, 0.92], metallic=0.0, roughness=0.35, spec='误差标注：指腹落点')
(OUTD / 'manifest.json').write_text(json.dumps(dict(source='hand_real.py', parts=items, materials=mats, hide_layers=[], z_up=True, ground_altitude=-45.0), ensure_ascii=False, indent=1))
(OUTD / 'hand_report.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
print('done', OUTD, flush=True)
