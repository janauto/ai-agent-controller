"""第二轮：三个“炫酷”方向（用户否决第一轮：像生殖器，要求更炫酷）。

共同规则：不用圆截面直柱身配圆鼓头；硬朗截面、斜切/刃状头部、整体前倾站姿、深色撞色 CMF。
功能布局不变：拇指按头部正面 L/R，中指/无名指按背面 V/S，掌侧（+X）无键；E24-R7 刚体装入。
坐标同第一轮：+X 右（掌侧）、+Y 后、+Z 上，底面 Z=0，正面 = −Y。
"""
import numpy as np
from zhdm_form import smin, smax, rot

f32 = np.float32


def N(*v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def lin(c):
    c = np.asarray(c, f32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(f32)


def plane(x, y, z, n, p0):
    return (x - p0[0]) * n[0] + (y - p0[1]) * n[1] + (z - p0[2]) * n[2]


def rbox(lx, ly, lz, b, r):
    qx, qy, qz = np.abs(lx) - (b[0] - r), np.abs(ly) - (b[1] - r), np.abs(lz) - (b[2] - r)
    out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r


def to_local(x, y, z, c, R):
    qx, qy, qz = x - c[0], y - c[1], z - c[2]
    return (R[0, 0] * qx + R[1, 0] * qy + R[2, 0] * qz,
            R[0, 1] * qx + R[1, 1] * qy + R[2, 1] * qz,
            R[0, 2] * qx + R[1, 2] * qy + R[2, 2] * qz)


def groove(s, w=0.30, depth=0.65):
    return 1.0 - depth * np.exp(-(s / w) ** 2)


def rrect(u, w, cu, cw, hu, hw, r):
    du = np.abs(u - cu) - (hu - r)
    dw = np.abs(w - cw) - (hw - r)
    return np.sqrt(np.maximum(du, 0) ** 2 + np.maximum(dw, 0) ** 2) + np.minimum(np.maximum(du, dw), 0) - r


class CoolBase:
    P = {}

    @property
    def usb_xy(self):
        b = self.P['board']
        return (b['x0'], b['yB'] - 1.6)

    def common_details(self, p, n, holes, seam):
        """背键缝、USB、扬声器缝、麦克风孔（各方向共用）。"""
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        kb = self.P['keys_back']
        back = n[:, 1] > 0.3
        for (kx, kz) in (kb['V'], kb['S']):
            rr = rrect(x, z, kx, kz, kb['w'] / 2, kb['h'] / 2, kb['r'])
            seam *= np.where(back, groove(rr, 0.28, 0.6) * groove(rr + 1.4, 0.22, 0.25), 1.0)
        # USB-C 底面开口
        ux, uy = self.usb_xy
        usb = rrect(x, y, ux, uy, 4.6, 1.75, 1.6)
        bottom = n[:, 2] < -0.5
        holes = np.where((usb < 0) & bottom, f32(0.08), holes)
        holes = np.where((np.abs(usb) < 0.3) & bottom, np.minimum(holes, f32(0.5)), holes)
        # 扬声器：底面前部一排横向细缝
        for i in range(-2, 3):
            sl = rrect(x, y, ux + i * 2.2, uy - 7.5, 0.45, 2.6, 0.45)
            holes = np.where((sl < 0) & bottom, f32(0.08), holes)
        return holes, seam


# ============================================================ 方向 1：棱刃
class Blade(CoolBase):
    """棱面六棱身整体前倾 8°；头部是一道不对称的凿刃（迎拇指的刃面 + 后坡），
    正面两块棱面相交成一条斜向棱线（拇指弧的硬朗版本），棱线里嵌一道橙色。"""
    key = 'D1'
    P = dict(
        name='D1 棱刃', short='棱刃',
        note='六棱身整体前倾 8°，头部是一道斜凿刃，刃面就是 L/R 键；正面一条斜棱线嵌橙色，石墨金属 + 哑光黑。',
        board=dict(x0=1.0, yB=-1.9, tilt=8.0, z0=2.9),
        battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
        keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=13.0, h=9.5, r=1.6),
    )

    def __init__(self):
        self.t = np.tan(np.radians(8.0))
        p0 = (0.0, -17.6, 55.0)
        self.F1 = (N(-0.20, -1.0, 0.10), p0)        # 正面左棱面
        self.F2 = (N(0.24, -1.0, -0.06), p0)        # 正面右棱面
        self.VIS = (N(0.24, -0.78, 0.62), (3.0, -9.5, 104.0))   # 刃面（键）
        self.BT = (N(-0.30, 0.50, 0.81), (-2.0, 6.5, 114.0))    # 后坡
        self.TL = (N(-0.82, 0.0, 0.57), (-15.0, 0.0, 106.0))    # 左上切角
        self.P['split_x'] = 2.0
        vn = self.VIS[0]
        self.vu = N(*np.cross([0, 0, 1], vn))       # 刃面内横向
        self.vw = np.cross(vn, self.vu)             # 刃面内“向上”

    def planes(self, x, y, z):
        v = y + self.t * z
        s2 = f32(1 / np.sqrt(2))
        d = {
            'R': x - (16.6 + 0.022 * z),
            'L': -x - (16.4 + 0.018 * z),
            'B': v - 14.8,
            'F1': plane(x, v, z, *self.F1),
            'F2': plane(x, v, z, *self.F2),
            'CFL': (-x - v) * s2 - 19.6,
            'CFR': (x - v) * s2 - 20.2,
            'CBL': (-x + v) * s2 - 19.8,
            'CBR': (x + v) * s2 - 20.2,
            'VIS': plane(x, v, z, *self.VIS),
            'BT': plane(x, v, z, *self.BT),
            'TL': plane(x, v, z, *self.TL),
            'BASE': -z,
            'BF': (-v * 0.6 - z * 0.8) - 11.6,
            'BB': (v * 0.6 - z * 0.8) - 8.6,
        }
        return d, v

    def field(self, x, y, z):
        d, v = self.planes(x, y, z)
        vals = list(d.values())
        out = vals[0]
        for w in vals[1:]:
            out = smax(out, w, 1.1)
        # 背面食指凹鞍（颈部挂点）
        sad = np.sqrt((v - 39.0) ** 2 + (z - 83.0) ** 2) - 25.5
        out = smax(out, -sad, 5.0)
        return out

    def key_face_up(self):
        n = self.VIS[0]
        return round(float(np.degrees(np.arcsin(n[2] / np.linalg.norm(n)))), 1)

    def regions(self, p, n):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        d, v = self.planes(x, y, z)
        names = list(d.keys())
        A = np.stack([d[k] for k in names], 1)
        act = np.array(names)[np.argmax(A, 1)]
        GR, BK, TI, OR = lin((62, 65, 71)), lin((30, 31, 33)), lin((120, 124, 131)), lin((255, 104, 20))
        alb = np.tile(BK, (len(p), 1)); spec = np.full(len(p), 0.06, f32); gloss = np.full(len(p), 14.0, f32)
        gm = np.isin(act, ['L', 'F1', 'CFL', 'TL'])
        alb[gm] = GR; spec[gm] = 0.38; gloss[gm] = 70
        vm = act == 'VIS'
        alb[vm] = TI; spec[vm] = 0.5; gloss[vm] = 90
        seam = np.ones(len(p), f32); holes = np.ones(len(p), f32)
        # 斜棱线橙色嵌条
        front = np.isin(act, ['F1', 'F2'])
        cr = np.abs(d['F1'] - d['F2'])
        acc = front & (cr < 0.55) & (z > 6) & (z < 100)
        alb[acc] = OR; spec[acc] = 0.2
        # 刃面上的 L/R：横向坐标 u，中缝 V 槽；四周留 1.2 mm 缝框
        q = np.stack([x, v, z], 1) - np.array(self.VIS[1])
        u = q @ self.vu; w = q @ self.vw
        seam *= np.where(vm, groove(u - 0.0, 0.32, 0.7), 1.0)
        for mx, rows in ((-8.0, (0.0,)), (8.0, (-0.9, 0.9))):
            for dw in rows:
                ins = vm & (np.abs(u - mx) < 1.9) & (np.abs(w - (-2.0 + dw)) < 0.30)
                alb[ins] = OR
        # 麦克风孔：藏在橙色棱线里
        mic = front & (np.abs(z - 70.0) < 0.45) & (cr < 0.45)
        holes = np.where(mic, f32(0.2), holes)
        holes, seam = self.common_details(p, n, holes, seam)
        return alb, seam, holes, spec, gloss


# ============================================================ 方向 2：机甲
class Mech(CoolBase):
    """方圆截面核心 + 前探的棱角头盔（银色键面）+ 掌侧黑色护甲板 + 正面一道橙色导槽。"""
    key = 'D2'
    P = dict(
        name='D2 机甲', short='机甲',
        note='方圆截面核心前倾 4°，头部是前探的棱角面罩，只有键面是银色；掌侧黑色护甲带防滑槽，正面一道橙色导槽。',
        board=dict(x0=1.0, yB=-1.9, tilt=4.0, z0=2.65),
        battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
        keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=12.0, h=10.0, r=1.2),
    )

    def __init__(self):
        self.t = np.tan(np.radians(4.0))
        self.hc = np.array([0.6, -6.6, 100.0]); self.hb = (17.0, 16.0, 8.4); self.hR = rot(26.0, 0.0, 0.0)
        self.ac = np.array([16.0, -1.0, 48.0]); self.ab = (1.6, 10.5, 28.0); self.aR = rot(4.0, 0.0, 0.0)
        self.P['split_x'] = 1.5

    def core(self, x, y, z):
        v = y + self.t * z
        a = np.where(x < 0, f32(16.2), f32(16.4)); b = np.where(v < 0, f32(14.6), f32(14.6))
        n = 4.0
        ua, vb = np.abs(x) / a, np.abs(v) / b
        s = ua ** n + vb ** n + f32(1e-12)
        r = s ** (1 / n); g = s ** (1 / n - 1)
        gu, gv = g * ua ** (n - 1) / a, g * vb ** (n - 1) / b
        d = (r - 1) / (np.sqrt(gu * gu + gv * gv) + f32(1e-6))
        s2 = f32(1 / np.sqrt(2))
        d = smax(d, (-x - v) * s2 - 19.6, 0.8)   # 前两角竖向倒棱
        d = smax(d, (x - v) * s2 - 19.8, 0.8)
        d = smax(d, z - 96.0, 2.0)
        return d, v

    def head(self, x, y, z):
        lx, ly, lz = to_local(x, y, z, self.hc, self.hR)
        d = rbox(lx, ly, lz, self.hb, 1.6)
        d = smax(d, (-ly * 0.72 - lz * 0.69) - 12.6, 1.0)     # 面罩前下斜角
        d = smax(d, (np.abs(lx) * 0.7 + lz * 0.71) - 16.6, 1.0)  # 顶部两侧倒角
        return d, (lx, ly, lz)

    def armor(self, x, y, z):
        lx, ly, lz = to_local(x, y, z, self.ac, self.aR)
        return rbox(lx, ly, lz, self.ab, 0.9)

    def field(self, x, y, z):
        c, v = self.core(x, y, z)
        h, _ = self.head(x, y, z)
        d = smin(c, h, 0.8)                      # 头盔与机身硬接，接缝清楚
        d = smin(d, self.armor(x, y, z), 0.6)
        # 正面导槽（窄长凹槽）
        gl = rbox(x - 0.0, v + 14.9, z - 46.0, (0.9, 1.0, 30.0), 0.5)
        d = smax(d, -gl, 0.35)
        d = smax(d, -z, 1.6)
        d = smax(d, (-v * 0.6 - z * 0.8) - 9.6, 1.2)
        return d

    def key_face_up(self):
        nrm = self.hR @ np.array([0, 0, 1.0])
        return round(float(np.degrees(np.arcsin(nrm[2]))), 1)

    def regions(self, p, n):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        c, v = self.core(x, y, z)
        h, (lx, ly, lz) = self.head(x, y, z)
        a = self.armor(x, y, z)
        GM, BK, SV, OR = lin((72, 75, 81)), lin((28, 28, 30)), lin((182, 185, 190)), lin((255, 104, 20))
        alb = np.tile(GM, (len(p), 1)); spec = np.full(len(p), 0.36, f32); gloss = np.full(len(p), 60.0, f32)
        hm = (h < c) & (h < a)
        am = (a < c) & (a < h)
        alb[hm] = GM; spec[hm] = 0.40; gloss[hm] = 70
        keyface = hm & (lz > self.hb[2] - 1.2)
        alb[keyface] = SV; spec[keyface] = 0.55; gloss[keyface] = 95
        alb[am] = BK; spec[am] = 0.05; gloss[am] = 12
        back = (v > 9.0) & ~hm & ~am
        alb[back] = BK; spec[back] = 0.06; gloss[back] = 12
        seam = np.ones(len(p), f32); holes = np.ones(len(p), f32)
        seam *= groove(h - c, 0.35, 0.55)                    # 头盔与核心接缝
        seam *= groove(a - c, 0.30, 0.6)                     # 护甲板缝
        top = hm & (lz > self.hb[2] - 0.6)
        seam *= np.where(top, groove(lx - 0.0, 0.3, 0.7), 1.0)   # L/R 中缝
        seam *= np.where(hm & (lz > self.hb[2] - 0.6), groove(ly - 9.0, 0.3, 0.5), 1.0)
        for mx, rows in ((-8.0, (0.0,)), (8.0, (-0.9, 0.9))):
            for dy in rows:
                ins = top & (np.abs(lx - mx) < 1.9) & (np.abs(ly - (-6.0 + dy)) < 0.30)
                alb[ins] = OR
        # 正面导槽内橙色；头盔右侧一枚橙色状态标
        gl = rbox(x, v + 14.9, z - 46.0, (0.9, 1.0, 30.0), 0.5)
        og = (np.abs(gl) < 0.35) & (n[:, 1] > -0.95) & (z > 15) & (z < 77) & (v < -12.0)
        alb[og] = OR; spec[og] = 0.2
        for gz in (32.0, 38.0, 44.0, 50.0, 56.0, 62.0):          # 护甲横向防滑槽
            seam *= np.where(am, groove(z - gz, 0.35, 0.6), 1.0)
        tab = hm & (lx > self.hb[0] - 0.8) & (np.abs(ly + 2.0) < 4.0) & (np.abs(lz) < 1.0)
        alb[tab] = OR
        mic = (np.abs(x) < 0.5) & (np.abs(z - 80.0) < 0.5) & (n[:, 1] < -0.5)
        holes = np.where(mic, f32(0.2), holes)
        holes, seam = self.common_details(p, n, holes, seam)
        return alb, seam, holes, spec, gloss


# ============================================================ 方向 3：疾风
class Stream(CoolBase):
    """后圆前尖的水滴截面，正面是一条锐利龙骨线，沿高度扭转 14°（拇指弧的动感版本）；
    头部被一刀迎拇指的斜面切开。午夜蓝金属 + 黑，龙骨线嵌青色。"""
    key = 'D3'
    P = dict(
        name='D3 疾风', short='疾风',
        note='后圆前尖的水滴截面，正面一条锐利龙骨线自下而上扭转 20°；头部一刀斜切成键面。午夜蓝金属 + 黑，龙骨嵌青色。',
        board=dict(x0=1.0, yB=-1.9, tilt=6.0, z0=2.8),
        battery=dict(t=4.5, len=30.0, label='452030 约220mAh'),
        keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0), w=12.5, h=10.0, r=4.2),
    )

    def __init__(self):
        self.t = np.tan(np.radians(6.0))
        self.VIS = (N(0.20, -0.66, 0.73), (2.5, -7.0, 106.0))
        self.BT = (N(-0.22, 0.42, 0.88), (0.0, 7.0, 113.5))
        self.P['split_x'] = 2.0
        vn = self.VIS[0]
        self.vu = N(*np.cross([0, 0, 1], vn)); self.vw = np.cross(vn, self.vu)

    def sec(self, x, y, z):
        v = y + self.t * z
        th = np.radians(20.0) * np.clip((z - 55.0) / 55.0, -1, 1)
        c, s = np.cos(th), np.sin(th)
        u = c * x + s * v
        w = -s * x + c * v
        return u, w, v

    def field(self, x, y, z):
        u, w, v = self.sec(x, y, z)
        a = np.where(u < 0, f32(17.6), f32(18.9))
        bf, bb = f32(22.5), f32(15.4)
        b = np.where(w < 0, bf, bb)
        n = np.where(w < 0, f32(1.45), f32(2.3))
        ua, wb = np.abs(u) / a, np.abs(w) / b
        sm = ua ** n + wb ** n + f32(1e-12)
        r = sm ** (1 / n); g = sm ** (1 / n - 1)
        gu, gw = g * ua ** (n - 1) / a, g * wb ** (n - 1) / b
        d = (r - 1) / (np.sqrt(gu * gu + gw * gw) + f32(1e-6))
        d = smax(d, plane(x, v, z, *self.VIS), 1.4)
        d = smax(d, plane(x, v, z, *self.BT), 3.0)
        d = smax(d, -z, 2.4)
        sad = np.sqrt((v - 40.0) ** 2 + (z - 83.0) ** 2) - 26.0
        d = smax(d, -sad, 5.0)
        return d

    def key_face_up(self):
        n = self.VIS[0]
        return round(float(np.degrees(np.arcsin(n[2]))), 1)

    def regions(self, p, n):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        u, w, v = self.sec(x, y, z)
        BL, BK, CY = lin((28, 44, 78)), lin((26, 27, 30)), lin((0, 205, 225))
        alb = np.tile(BK, (len(p), 1)); spec = np.full(len(p), 0.06, f32); gloss = np.full(len(p), 14.0, f32)
        fm = w < 1.5
        alb[fm] = BL; spec[fm] = 0.42; gloss[fm] = 75
        vis = np.abs(plane(x, v, z, *self.VIS)) < 0.25
        alb[vis] = lin((40, 60, 104)); spec[vis] = 0.55; gloss[vis] = 95
        seam = np.ones(len(p), f32); holes = np.ones(len(p), f32)
        keel = (np.abs(u) < 0.5) & (w < -5) & ~vis & (z > 5)
        alb[keel] = CY; spec[keel] = 0.3
        seam *= np.where(np.abs(w - 1.5) < 2, groove(w - 1.5, 0.3, 0.5), 1.0)  # 蓝黑分缝
        q = np.stack([x, v, z], 1) - np.array(self.VIS[1])
        uu = q @ self.vu; ww = q @ self.vw
        seam *= np.where(vis, groove(uu, 0.3, 0.7), 1.0)
        for mx, rows in ((-7.5, (0.0,)), (7.5, (-0.9, 0.9))):
            for dw in rows:
                ins = vis & (np.abs(uu - mx) < 1.9) & (np.abs(ww - (-1.0 + dw)) < 0.30)
                alb[ins] = CY
        mic = keel & (np.abs(z - 70.0) < 0.45)
        holes = np.where(mic, f32(0.2), holes)
        holes, seam = self.common_details(p, n, holes, seam)
        return alb, seam, holes, spec, gloss


COOL = {'D1': Blade, 'D2': Mech, 'D3': Stream}
