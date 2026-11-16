"""第三轮：D1 棱刃家族的 6 个变体（用户选 D1 后要求「再制作多几版 ID 让我看一下」）。

每版都保留 D1 的识别特征：硬朗棱面截面、凿刃头部即 L/R 键面、整体前倾、深色 + 一道撞色。
每版只改一条识别轴（比例 / 头部 / 棱面 / 附加件 / CMF），方便挑和组合。
坐标同前：+X 右（掌侧）、+Y 后、+Z 上，底面 Z=0，正面 = −Y；v = y + tan(前倾)·z 为随前倾剪切的深度坐标。
"""
import numpy as np
from zhdm_form import smin, smax, rot
from zhdm_cool import N, lin, plane, rbox, to_local, groove, CoolBase

f32 = np.float32
S2 = f32(1 / np.sqrt(2))


def chain(vals, k):
    out = vals[0]
    for w in vals[1:]:
        out = smax(out, w, k)
    return out


def d1_planes(R=16.6, Rz=0.022, L=16.4, Lz=0.018, B=14.8, F=-17.6,
              F1=(-0.20, -1.0, 0.10), F2=(0.24, -1.0, -0.06), C=(19.6, 20.2, 19.8, 20.2),
              VIS=((0.24, -0.78, 0.62), (3.0, -9.5, 104.0)), BT=((-0.30, 0.50, 0.81), (-2.0, 6.5, 114.0)),
              TL=((-0.82, 0.0, 0.57), (-15.0, 0.0, 106.0)), BF=11.6, BB=8.6):
    """D1 棱刃的平面集（与 zhdm_cool.Blade 同值），各变体在此基础上改。"""
    p0 = (0.0, F, 55.0)
    return {
        'R': lambda x, v, z: x - (R + Rz * z),
        'L': lambda x, v, z: -x - (L + Lz * z),
        'B': lambda x, v, z: v - B,
        'F1': (N(*F1), p0), 'F2': (N(*F2), p0),
        'CFL': lambda x, v, z: (-x - v) * S2 - C[0],
        'CFR': lambda x, v, z: (x - v) * S2 - C[1],
        'CBL': lambda x, v, z: (-x + v) * S2 - C[2],
        'CBR': lambda x, v, z: (x + v) * S2 - C[3],
        'VIS': (N(*VIS[0]), VIS[1]), 'BT': (N(*BT[0]), BT[1]), 'TL': (N(*TL[0]), TL[1]),
        'BASE': lambda x, v, z: -z,
        'BF': lambda x, v, z: (-v * 0.6 - z * 0.8) - BF,
        'BB': lambda x, v, z: (v * 0.6 - z * 0.8) - BB,
    }


class Facet(CoolBase):
    """通用棱面体：若干组平面（组内 smax 求交、组间 smin 求并）+ 背面食指凹鞍 + 附加件。"""
    K = 1.1          # 棱边圆角
    GK = 0.7         # 组间（头部与机身）接合圆角
    SAD = (39.0, 83.0, 25.5, 5.0)
    PAL = dict(metal=(62, 65, 71), dark=(30, 31, 33), key=(120, 124, 131), accent=(255, 104, 20))
    SPEC = dict(metal=(0.38, 70), dark=(0.06, 14), key=(0.5, 90), accent=(0.2, 30))
    MAT = {'L': 'metal', 'F1': 'metal', 'CFL': 'metal', 'TL': 'metal'}
    KEYS = {'VIS': dict(split=0.0, marks=((-8.0, (0.0,)), (8.0, (-0.9, 0.9))), w0=-2.0)}
    RIDGE = None
    CREASES = (('F1', 'F2', 6.0, 100.0),)
    CREASE_HW = 1.15   # 撞色棱线半宽 mm
    MIC = ('F1', 'F2', 70.0)
    GROUPS = None

    def __init__(self):
        self.t = np.tan(np.radians(self.P['board']['tilt']))
        self.PL = self.define()
        self.names = list(self.PL)
        self.kf = {}
        for k in self.KEYS:
            n, p0 = self.PL[k]
            n = np.asarray(n, float)
            vu = N(*np.cross([0, 0, 1], n)); vw = np.cross(n, vu)
            self.kf[k] = (n, np.asarray(p0, float), vu, vw)

    def define(self):
        return d1_planes()

    # ---------------------------------------------------------------- 几何
    def planes(self, x, y, z):
        v = y + f32(self.t) * z
        d = {}
        for k, e in self.PL.items():
            d[k] = e(x, v, z) if callable(e) else plane(x, v, z, *e)
        return d, v

    def groups(self):
        return self.GROUPS or {'body': self.names}

    def parts(self, x, y, z, v):
        """附加件：[(名称, 场, 并入圆角, 材质)]"""
        return []

    def saddle(self, out, v, z):
        if not self.SAD:
            return out
        vc, zc, r, k = self.SAD
        return smax(out, -(np.sqrt((v - vc) ** 2 + (z - zc) ** 2) - r), k)

    def field(self, x, y, z):
        d, v = self.planes(x, y, z)
        out = None
        for g, names in self.groups().items():
            f = chain([d[k] for k in names], self.K)
            out = f if out is None else smin(out, f, self.GK)
        out = self.saddle(out, v, z)
        for _, f, k, _ in self.parts(x, y, z, v):
            out = smin(out, f, k)
        return out

    def key_faces(self):
        return {k: round(float(np.degrees(np.arcsin(n[2] / np.linalg.norm(n)))), 1) for k, (n, _, _, _) in self.kf.items()}

    def key_face_up(self):
        return round(float(np.mean(list(self.key_faces().values()))), 1)

    # ---------------------------------------------------------------- 材质与细节
    def regions(self, p, n):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        d, v = self.planes(x, y, z)
        G = self.groups(); gn = list(G)
        gf = np.stack([chain([d[k] for k in G[g]], self.K) for g in gn], 1)
        ag = np.argmin(gf, 1)
        idx = {k: i for i, k in enumerate(self.names)}
        act = np.zeros(len(p), int)
        for gi, g in enumerate(gn):
            m = ag == gi
            if m.any():
                A = np.stack([d[k][m] for k in G[g]], 1)
                act[m] = np.array([idx[k] for k in G[g]])[np.argmax(A, 1)]
        mats = list(self.PAL)
        mi = {m: i for i, m in enumerate(mats)}
        plane_mat = np.array([mi[self.MAT.get(k, 'dark')] for k in self.names])
        for k in self.KEYS:
            plane_mat[idx[k]] = mi['key']
        mat = plane_mat[act]
        body = self.saddle(gf.min(1), v, z)
        prts = self.parts(x, y, z, v)
        pact = np.full(len(p), -1)
        for j, (nm, f, k, mt) in enumerate(prts):
            m = f < body
            pact[m] = j; mat[m] = mi[mt]
            body = np.minimum(body, f)
        on = pact < 0          # 落在机身平面上的点
        alb = np.array([lin(self.PAL[m]) for m in mats])[mat]
        sp = np.array([self.SPEC[m] for m in mats], f32)[mat]
        spec, gloss = sp[:, 0].copy(), sp[:, 1].copy()
        seam = np.ones(len(p), f32); holes = np.ones(len(p), f32)
        ACC = lin(self.PAL['accent'])

        def isin(*ks):
            return on & np.isin(act, [idx[k] for k in ks])

        def ndiff(a, b):
            na, nb = (np.asarray(self.PL[c][0], float) for c in (a, b))
            return float(np.linalg.norm(na - nb))

        for a, b, z0, z1 in self.CREASES:
            cr = np.abs(d[a] - d[b]) / ndiff(a, b)
            m = isin(a, b) & (cr < self.CREASE_HW) & (z > z0) & (z < z1)
            alb[m] = ACC; spec[m] = 0.2
        if self.RIDGE:
            a, b = self.RIDGE
            seam *= np.where(isin(a, b), groove(d[a] - d[b], 0.32, 0.7), 1.0)
        for k, (nk, p0, vu, vw) in self.kf.items():
            m = isin(k)
            qx, qy, qz = x - p0[0], v - p0[1], z - p0[2]
            u = qx * vu[0] + qy * vu[1] + qz * vu[2]
            w = qx * vw[0] + qy * vw[1] + qz * vw[2]
            spec_k = self.KEYS[k]
            if spec_k.get('split') is not None:
                seam *= np.where(m, groove(u - spec_k['split'], 0.32, 0.7), 1.0)
            for mx, rows in spec_k['marks']:
                for dw in rows:
                    ins = m & (np.abs(u - mx) < 1.9) & (np.abs(w - (spec_k['w0'] + dw)) < 0.30)
                    alb[ins] = ACC
        if self.MIC:
            a, b, zm = self.MIC
            mic = isin(a, b) & (np.abs(z - zm) < 0.45) & (np.abs(d[a] - d[b]) < 0.45)
            holes = np.where(mic, f32(0.2), holes)
        self.extra_regions(x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes)
        holes, seam = self.common_details(p, n, holes, seam)
        return alb, seam, holes, spec, gloss

    def extra_regions(self, x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes):
        pass


# ============================================================ E1 纤刃：细握比例
class Slim(Facet):
    key = 'E1'
    P = dict(name='E1 纤刃', short='纤刃', axis='比例',
             note='D1 收窄收薄：宽减 4 mm、深减 3 mm，握持一圈约少 11 mm；刃面再抬高一点，配色同 D1。',
             board=dict(x0=1.0, yB=-1.9, tilt=8.0, z0=2.9), split_x=2.0,
             battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
             keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=12.0, h=9.0, r=1.5))
    SAD = (37.6, 83.0, 25.0, 5.0)

    def define(self):
        return d1_planes(R=15.6, Rz=0.02, L=14.0, Lz=0.016, B=13.6, F=-16.4, C=(17.6, 18.2, 17.8, 18.4),
                         VIS=((0.24, -0.72, 0.66), (3.0, -8.5, 104.0)), BT=((-0.30, 0.50, 0.81), (-2.0, 5.8, 114.0)),
                         TL=((-0.82, 0.0, 0.57), (-13.5, 0.0, 106.0)), BF=10.6, BB=7.8)


# ============================================================ E2 双刃：人字刃头
class Twin(Facet):
    key = 'E2'
    P = dict(name='E2 双刃', short='双刃', axis='头部',
             note='头部改成两道刃面相交的人字脊，L、R 各占一面，脊线偏向掌侧；钛银 + 黑，红色棱线。',
             board=dict(x0=1.0, yB=-1.9, tilt=8.0, z0=2.9), split_x=3.0,
             battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
             keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=13.0, h=9.5, r=1.6))
    PAL = dict(metal=(150, 154, 160), dark=(28, 29, 31), key=(64, 67, 73), accent=(225, 35, 45))
    SPEC = dict(metal=(0.45, 80), dark=(0.06, 14), key=(0.45, 85), accent=(0.25, 40))
    KEYS = {'VL': dict(split=None, marks=((-6.5, (0.0,)),), w0=-2.5),
            'VR': dict(split=None, marks=((5.0, (-0.9, 0.9)),), w0=-2.5)}
    RIDGE = ('VL', 'VR')

    def define(self):
        d = d1_planes()
        d.pop('VIS'); d.pop('TL')
        p0 = (3.0, -10.5, 108.5)
        d['VL'] = (N(-0.58, -0.56, 0.59), p0)
        d['VR'] = (N(0.60, -0.54, 0.58), p0)
        return d


# ============================================================ E3 折纸：多棱面 + 双棱线
class Origami(Facet):
    key = 'E3'
    P = dict(name='E3 折纸', short='折纸', axis='棱面',
             note='D1 的斜棱线展开成一条 5 mm 宽的黑色斜带，两侧各一道青线；右下前角、左后上角各再切一刀；午夜蓝 + 黑。',
             board=dict(x0=1.0, yB=-1.9, tilt=8.0, z0=2.9), split_x=2.0,
             battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
             keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=13.0, h=9.5, r=1.6))
    PAL = dict(metal=(28, 44, 78), dark=(26, 27, 30), key=(48, 70, 116), accent=(0, 205, 225))
    SPEC = dict(metal=(0.42, 75), dark=(0.06, 14), key=(0.55, 95), accent=(0.3, 40))
    MAT = {'L': 'metal', 'F1': 'metal', 'F3': 'metal', 'CFL': 'metal', 'TL': 'metal', 'SR': 'metal'}
    CREASES = (('F1', 'F2', 4.0, 104.0), ('F2', 'F3', 4.0, 104.0))
    CREASE_HW = 0.55
    MIC = ('F1', 'F2', 70.0)

    def define(self):
        d = d1_planes()
        d['F2'] = (N(0.02, -1.0, 0.02), (0.0, -17.0, 55.0))      # 中间窄棱面带
        d['F3'] = (N(0.24, -1.0, -0.06), (0.0, -17.6, 55.0))     # 同 D1 右棱面
        d['SR'] = (N(0.80, -0.35, -0.49), (17.0, -10.0, 12.0))
        d['BKL'] = (N(-0.60, 0.60, 0.53), (-14.0, 12.0, 100.0))
        return d


# ============================================================ E4 鹰首：前探眉檐
class Hook(Facet):
    key = 'E4'
    P = dict(name='E4 鹰首', short='鹰首', axis='头部侧影',
             note='刃面整体前探约 4 mm，下面收出一道眉檐，侧面像猛禽头盔；哑黑 + 枪灰，眉檐和斜棱线走荧光黄绿。',
             board=dict(x0=1.0, yB=-1.9, tilt=8.0, z0=2.9), split_x=2.0,
             battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
             keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=13.0, h=9.5, r=1.6))
    PAL = dict(metal=(78, 80, 84), dark=(26, 27, 29), key=(112, 116, 122), accent=(190, 235, 20))
    SPEC = dict(metal=(0.36, 65), dark=(0.05, 12), key=(0.5, 90), accent=(0.25, 40))
    MAT = {'L': 'metal', 'F1': 'metal', 'CFL': 'metal', 'TL': 'metal', 'HFL': 'metal', 'HFR': 'metal'}
    CREASES = (('F1', 'F2', 6.0, 86.0), ('VH', 'CHIN', 80.0, 100.0))
    CREASE_HW = 0.8
    KEYS = {'VH': dict(split=-1.0, marks=((-9.0, (0.0,)), (7.0, (-0.9, 0.9))), w0=-1.5)}

    def define(self):
        d = d1_planes()
        d.pop('VIS')
        d['TOP'] = lambda x, v, z: z - 91.0      # 机身顶藏进头部，避免右前角露出机身楔块
        d['HFL'] = lambda x, v, z: (-x - v) * S2 - 20.6     # 左前只比机身多出约 1.4 mm，眉檐不在左侧鼓成台阶
        d['HFR'] = lambda x, v, z: (x - v) * S2 - 23.6
        d['VH'] = (N(0.22, -0.80, 0.56), (3.0, -13.5, 103.0))
        d['CHIN'] = (N(0.0, -0.50, -0.866), (0.0, -19.5, 90.0))
        d['HBOT'] = lambda x, v, z: 80.0 - z
        return d

    def groups(self):
        body = ['R', 'L', 'B', 'F1', 'F2', 'CFL', 'CFR', 'CBL', 'CBR', 'BT', 'TL', 'BASE', 'BF', 'BB', 'TOP']
        head = ['R', 'L', 'B', 'CBL', 'CBR', 'HFL', 'HFR', 'VH', 'BT', 'TL', 'CHIN', 'HBOT']
        return {'body': body, 'head': head}


# ============================================================ E5 机甲刃：D1 + 掌侧护甲
class ArmorBlade(Facet):
    key = 'E5'
    P = dict(name='E5 机甲刃', short='机甲刃', axis='附加件',
             note='D1 刃头 + D2 的掌侧黑色护甲（横向防滑槽），掌侧金属面内收 1.2 mm 抵消护甲厚度；枪灰 + 黑 + 橙。',
             board=dict(x0=1.0, yB=-1.9, tilt=8.0, z0=2.9), split_x=2.0,
             battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
             keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=13.0, h=9.5, r=1.6))
    PAL = dict(metal=(72, 75, 81), dark=(30, 31, 33), key=(182, 185, 190), accent=(255, 104, 20), rubber=(20, 20, 22))
    SPEC = dict(metal=(0.36, 60), dark=(0.06, 14), key=(0.55, 95), accent=(0.2, 30), rubber=(0.03, 8))
    MAT = {'L': 'metal', 'F1': 'metal', 'CFL': 'metal', 'TL': 'metal', 'R': 'metal'}

    def __init__(self):
        super().__init__()
        self.aR = rot(8.0, 0.0, 0.0)
        zc = 50.0
        self.ac = np.array([16.6, -1.4 - self.t * zc, zc])
        self.ab = (1.6, 11.0, 30.0)

    def define(self):
        return d1_planes(R=15.4, Rz=0.02)

    def armor_local(self, x, y, z):
        return to_local(x, y, z, self.ac, self.aR)

    def parts(self, x, y, z, v):
        lx, ly, lz = self.armor_local(x, y, z)
        return [('护甲', rbox(lx, ly, lz, self.ab, 0.9), 0.5, 'rubber')]

    def extra_regions(self, x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes):
        lx, ly, lz = self.armor_local(x, y, z)
        am = pact == 0
        for gz in np.arange(-18.0, 19.0, 6.0):
            seam *= np.where(am, groove(lz - gz, 0.35, 0.6), 1.0)
        tab = am & (lz > self.ab[2] - 3.2) & (ly < -self.ab[1] + 3.0)
        alb[tab] = lin(self.PAL['accent'])


# ============================================================ E6 呆毛鳍：头顶一缕后掠鳍
class Ahoge(Facet):
    key = 'E6'
    P = dict(name='E6 呆毛鳍', short='呆毛鳍', axis='识别件',
             note='D1 头顶后坡长出一缕后掠的月牙鳍，呼应「智慧呆毛」的名字；鳍为橙色，可做软胶件。',
             board=dict(x0=1.0, yB=-1.9, tilt=8.0, z0=2.9), split_x=2.0,
             battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
             keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=13.0, h=9.5, r=1.6))
    FIN = dict(xf=0.5, A=(16.7, 108.8, 18.2), B=(34.4, 112.55, 23.4), hw=1.35)

    def parts(self, x, y, z, v):
        f = self.FIN
        dA = np.sqrt((v - f['A'][0]) ** 2 + (z - f['A'][1]) ** 2) - f['A'][2]
        dB = np.sqrt((v - f['B'][0]) ** 2 + (z - f['B'][1]) ** 2) - f['B'][2]
        hw = f['hw'] * np.clip(1.0 - (z - 112.0) / 40.0, 0.55, 1.0)
        fin = smax(smax(dA, -dB, 0.5), np.abs(x - f['xf']) - hw, 0.5)
        fin = smax(fin, 108.0 - z, 0.5)
        fin = smax(fin, -1.0 - v, 0.5)
        return [('呆毛鳍', fin, 1.6, 'accent')]


COOL3 = {c.key: c for c in (Slim, Twin, Origami, Hook, ArmorBlade, Ahoge)}


# ============================================================ 第四轮：E1 前键挪到拇指侧（用户圈出 E1 左前上方：「按键尽量放在侧面，符合人体工学」）
from zhdm_cool import rrect          # noqa: E402
from layout import front_frame       # noqa: E402


class SlimThumbKeys(Slim):
    """E1 形体不变；L/R 从头顶刃面挪到右手拇指自然落点（正面左前、靠左边），上下排列顺着拇指弧线。
    头顶刃面保留钛色造型，不再是键。"""
    KEYS = {}
    MAT = dict(Facet.MAT, VIS='key')
    FK = dict(w=10.0, h=10.0, r=2.2)

    def __init__(self):
        super().__init__()
        self.fk = {nm: front_frame(self.field, *self.P['keys_front'][nm]) for nm in ('L', 'R')}

    def key_faces(self):
        """前键法线仰角（°）。"""
        return {nm: round(float(np.degrees(np.arcsin(nw[2]))), 1) for nm, (pc, nw, u, w) in self.fk.items()}

    def key_az(self):
        """前键法线从正前方（−Y）转向左侧（−X）的角度（°）。"""
        return {nm: round(float(np.degrees(np.arctan2(-nw[0], -nw[1]))), 1) for nm, (pc, nw, u, w) in self.fk.items()}

    def extra_regions(self, x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes):
        hw, hh, r = self.FK['w'] / 2, self.FK['h'] / 2, self.FK['r']
        KEY, ACC = lin(self.PAL['key']), lin(self.PAL['accent'])
        sk = self.SPEC['key']
        for nm, (pc, nw, u, w) in self.fk.items():
            qx, qy, qz = x - pc[0], y - pc[1], z - pc[2]
            uu = qx * u[0] + qy * u[1] + qz * u[2]
            ww = qx * w[0] + qy * w[1] + qz * w[2]
            nn = qx * nw[0] + qy * nw[1] + qz * nw[2]
            near = np.abs(nn) < 1.5
            rr = rrect(uu, ww, 0.0, 0.0, hw, hh, r)
            ins = near & (rr < 0)
            alb[ins] = KEY; spec[ins] = sk[0]; gloss[ins] = sk[1]
            seam *= np.where(near, groove(rr, 0.28, 0.6), 1.0)
            for dw in ((0.0,) if nm == 'L' else (-0.9, 0.9)):
                m = ins & (np.abs(uu) < 1.9) & (np.abs(ww - dw) < 0.30)
                alb[m] = ACC


class SlimFrontKeys(SlimThumbKeys):
    key = 'E1A'
    P = dict(Slim.P, name='E1-A 前棱键', short='前棱键', axis='前键位置',
             note='E1 形体不变；L/R 挪到正面左棱面、紧贴左边，上下排列顺着拇指弧线（L 上 R 下，中心距 14）；头顶刃面只作造型。',
             keys_front=dict(L=(-8.0, 82.0), R=(-8.0, 68.0)))


class SlimSideKeys(SlimThumbKeys):
    key = 'E1B'
    P = dict(Slim.P, name='E1-B 侧棱键', short='侧棱键', axis='前键位置',
             note='左前棱角加切一条斜面（朝左前 45°），L/R 竖排在斜面上，拇指指腹正对；开关仍朝前装，键帽经斜向导杆传力。',
             keys_front=dict(L=(-11.6, 82.0), R=(-11.0, 68.0)),
             keys_front_sw=dict(L=(-6.8, 82.0), R=(-5.0, 68.0)))   # 余量窗口很窄：L −7.2/R −5.5 就不过
    MAT = dict(SlimThumbKeys.MAT, KS='metal')
    FK = dict(w=7.0, h=10.5, r=2.6)

    def define(self):
        d = Slim.define(self)
        d['KS'] = lambda x, v, z: ((-x - v) * 0.70 + 0.10 * (z - 75.0)) / 0.995 - 14.2
        return d


COOL4 = {c.key: c for c in (Slim, SlimFrontKeys, SlimSideKeys)}
