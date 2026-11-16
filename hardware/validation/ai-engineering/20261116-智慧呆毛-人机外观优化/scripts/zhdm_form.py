"""智慧呆毛 人机外观优化：隐式形体 + 设计线条（三维纯几何）+ 分区。

坐标 mm：+X 右（掌侧），+Y 后（手指/背键侧），+Z 上；底面 Z=0。正面 = −Y（拇指与使用者一侧）。
形体 = 非对称超椭圆截面沿 Z 的扫掠（左右、前后半宽分别取值）∩ 倾斜椭球冠（顶部圆顶）∩ 底面平面，均为光滑布尔。
设计线条全部是形体与纯几何的交线：
  拇指弧 = 近似沿视线（Y 向）的圆柱面；背面包边 = 竖直平面；唇边 = 后倾平面；L/R 中缝 = 竖直平面。
三个候选只改人机参数（腰位与粗细、头部前倾/右倾、掌侧饱满、底面、背键落点），认可图的识别特征不变。
"""
import numpy as np
from scipy.interpolate import CubicSpline

f32 = np.float32


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def rot(rx=0.0, ry=0.0, rz=0.0):
    """依次绕 X、Y、Z 旋转（度），返回 3×3。"""
    rx, ry, rz = np.radians([rx, ry, rz])
    Rx = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    Ry = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    Rz = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


# ------------------------------------------------------------------ 候选参数
# 截面关键帧：z, 左半宽 al, 右半宽 ar（掌侧）, 前半深 bf, 后半深 bb, 中心 cx, cy, 指数 n
BASE_KEYS = [
    (0.0, 15.4, 15.6, 14.0, 14.6, 0.0, 0.3, 2.4),
    (14.0, 17.0, 16.9, 15.8, 15.6, 0.0, -0.2, 2.4),
    (34.0, 17.6, 17.0, 16.4, 15.0, 0.0, -0.8, 2.4),    # 腹部/掌心段（左前略鼓，前腹容纳电池）
    (56.0, 16.4, 17.0, 15.7, 14.0, 0.6, -1.4, 2.4),
    (74.0, 15.6, 18.4, 13.6, 13.6, 1.6, -2.2, 2.45),   # 颈部：左侧内收给食指挂点；右侧开始向虎口渐扩
    (88.0, 17.8, 20.4, 15.4, 14.8, 3.0, -3.0, 2.5),
    (101.0, 18.6, 21.2, 15.8, 15.2, 3.6, -3.4, 2.5),
    (122.0, 18.6, 21.2, 15.8, 15.2, 3.6, -3.4, 2.5),
]


def _mod(keys, f):
    return [f(*k) for k in keys]


CANDIDATES = {
    'A': dict(
        name='A 贴掌标准', short='贴掌',
        note='按认可图比例；腹部给掌心填充，颈部给食指挂点，头帽前倾 30°、向虎口悬出，键面迎向拇指。',
        keys=BASE_KEYS,
        cap=dict(c=(4.8, -5.2, 101.0), r=(25.0, 19.5, 13.5), rx=30.0, ry=12.0, rz=8.0, k=10.0, trim=103.0, lip=-2.4, split=-1.0),
        base_k=3.2,
        arc=dict(center=(107.9, 40.6), R=106.1, axis=(0.18, 1.0, -0.10)),
        back_plane=2.6,
        keys_back=dict(V=(-2.5, 66.0), S=(-2.5, 48.0), w=13.5, h=10.0, r=4.0),
        board=dict(x0=1.0, yB=-1.9, tilt=2.5, z0=2.4),
        battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
    ),
    'B': dict(
        name='B 纤握前倾', short='纤握',
        note='握持段收细约 2 mm（适合中小手）；头帽前倾 36°，键面更正对拇指，颈部略长。电池只能换薄款。',
        keys=_mod(BASE_KEYS, lambda z, al, ar, bf, bb, cx, cy, n: (
            z, al - (0.5 if z < 80 else 1.0), ar - (1.0 if z < 80 else 1.0), bf - (0.7 if z < 80 else 0.4),
            bb - (1.0 if z < 80 else 0.4), cx, cy - (0.8 if z > 80 else 0.0), n)),
        cap=dict(c=(4.6, -6.2, 102.5), r=(24.0, 19.0, 13.0), rx=36.0, ry=12.0, rz=8.0, k=10.0, trim=104.0, lip=-2.4, split=-1.0),
        base_k=3.2,
        arc=dict(center=(104.7, 41.7), R=103.5, axis=(0.18, 1.0, -0.10)),
        back_plane=2.2,
        keys_back=dict(V=(-2.5, 67.0), S=(-2.5, 49.0), w=12.5, h=9.5, r=3.8),
        board=dict(x0=1.0, yB=-1.9, tilt=3.0, z0=2.4),
        battery=dict(t=4.5, len=30.0, label='452030 约220mAh'),
    ),
    'C': dict(
        name='C 稳立宽底', short='稳立',
        note='底面与掌心段加宽，立放更稳、握感更实；头帽前倾收到 24°、过渡更圆，整体更像一颗卵石。',
        keys=_mod(BASE_KEYS, lambda z, al, ar, bf, bb, cx, cy, n: (
            z, al + (1.2 if z < 45 else 0.3), ar + (1.6 if z < 45 else 0.3), bf + (1.2 if z < 45 else 0.2),
            bb + (1.4 if z < 45 else 0.2), cx, cy, n - 0.05)),
        cap=dict(c=(4.8, -4.6, 100.0), r=(25.5, 20.0, 14.0), rx=24.0, ry=10.0, rz=6.0, k=12.0, trim=102.0, lip=-2.6, split=-1.0),
        base_k=2.4,
        arc=dict(center=(108.9, 40.9), R=106.1, axis=(0.18, 1.0, -0.10)),
        back_plane=3.0,
        keys_back=dict(V=(-2.5, 65.0), S=(-2.5, 47.0), w=14.0, h=10.5, r=4.2),
        board=dict(x0=1.0, yB=-1.9, tilt=2.0, z0=2.4),
        battery=dict(t=6.0, len=30.0, label='602030 约300mAh'),
    ),
}


class Form:
    def __init__(self, key):
        self.key = key
        P = CANDIDATES[key]
        self.P = P
        K = np.array(P['keys'], float)
        self.zk = K[:, 0]
        self.sp = [CubicSpline(K[:, 0], K[:, i], bc_type='natural') for i in range(1, 8)]
        cp = P['cap']
        self.cap_c = np.array(cp['c'], float)
        self.cap_r = np.array(cp['r'], float)
        self.cap_R = rot(cp['rx'], cp['ry'], cp['rz'])  # 局部→世界
        P['split_x'] = float(self.cap_c[0] + cp['split'])  # 给布置脚本用的世界 x
        a = P['arc']
        ax = np.array(a['axis'], float)
        self.arc_axis = ax / np.linalg.norm(ax)
        self.arc_p0 = np.array([a['center'][0], 0.0, a['center'][1]])
        self.arc_R = a['R']

    # 截面参数
    def sec(self, z):
        zc = np.clip(z, self.zk[0], self.zk[-1])
        return [s(zc).astype(f32) for s in self.sp]

    def body(self, x, y, z):
        al, ar, bf, bb, cx, cy, n = self.sec(z)
        u = x - cx
        v = y - cy
        a = np.where(u < 0, al, ar)
        b = np.where(v < 0, bf, bb)
        ua = np.abs(u) / a
        vb = np.abs(v) / b
        s = ua ** n + vb ** n + f32(1e-12)
        r = s ** (1.0 / n)
        # 解析梯度（忽略截面随 z 的变化），把超椭圆隐函数近似成距离
        g = s ** (1.0 / n - 1.0)
        gu = g * ua ** (n - 1) / a
        gv = g * vb ** (n - 1) / b
        gm = np.sqrt(gu * gu + gv * gv) + f32(1e-6)
        return (r - 1.0) / gm

    def cap_local(self, x, y, z):
        R = self.cap_R
        qx, qy, qz = x - self.cap_c[0], y - self.cap_c[1], z - self.cap_c[2]
        lx = R[0, 0] * qx + R[1, 0] * qy + R[2, 0] * qz
        ly = R[0, 1] * qx + R[1, 1] * qy + R[2, 1] * qz
        lz = R[0, 2] * qx + R[1, 2] * qy + R[2, 2] * qz
        return lx, ly, lz

    def cap(self, x, y, z):
        """头帽：前倾、右端下垂的椭球；与颈部大半径光滑融合，不留硬唇边。"""
        lx, ly, lz = self.cap_local(x, y, z)
        rx, ry, rz = [f32(v) for v in self.cap_r]
        k0 = np.sqrt((lx / rx) ** 2 + (ly / ry) ** 2 + (lz / rz) ** 2)
        k1 = np.sqrt((lx / rx ** 2) ** 2 + (ly / ry ** 2) ** 2 + (lz / rz ** 2) ** 2) + f32(1e-9)
        return k0 * (k0 - 1.0) / k1

    def field(self, x, y, z):
        cp = self.P['cap']
        d = smax(self.body(x, y, z), z - cp['trim'], 6.0)
        d = smin(d, self.cap(x, y, z), cp['k'])
        d = smax(d, -z, self.P['base_k'])
        return d

    # ---------------------------------------------------------- 设计线条与分区
    def arc_s(self, p):
        """拇指弧圆柱：到轴线距离 − R（<0 在柱内 = 灰）。"""
        q = p - self.arc_p0
        a = self.arc_axis
        t = q[:, 0] * a[0] + q[:, 1] * a[1] + q[:, 2] * a[2]
        perp = q - t[:, None] * a
        return np.linalg.norm(perp, axis=1) - self.arc_R

    def regions(self, p, n):
        """返回 albedo 类别（0 白、1 灰）与线条/孔位暗化系数、标记。p、n 为 (N,3)。"""
        P = self.P
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        s_arc = self.arc_s(p)
        al, ar, bf, bb, cx, cy, nn = self.sec(z)
        s_back = y - (cy + P['back_plane'])
        gray = (s_arc < 0) | (s_back > 0)
        seam = np.ones(len(p), f32)

        def groove(s, w=0.32, depth=0.62):
            return 1.0 - depth * np.exp(-(s / w) ** 2)

        # 白/灰分界线：拇指弧 与 背面包边，只画实际作为边界的那一段
        on_arc = (s_back <= 0)
        seam *= np.where(on_arc, groove(s_arc), 1.0)
        on_back = (s_arc >= 0)
        seam *= np.where(on_back, groove(s_back), 1.0)

        # 头帽正面 L/R 键：头帽局部 z 高于唇边平面、局部 y 在前半
        cp = P['cap']
        lx, ly, lz = self.cap_local(x, y, z)
        white = (s_arc >= 0) & (s_back <= 0)
        capfront = (ly < 7.0) & (lz > cp['lip'] - 3.0)
        keyzone = capfront & (lz > cp['lip']) & white
        seam *= np.where(capfront & (ly < 6.0) & (s_arc >= -0.2) & (s_back <= 0.2), groove(lz - cp['lip']), 1.0)
        seam *= np.where(keyzone, groove(lx - cp['split'], 0.28), 1.0)       # L/R 中缝
        seam *= np.where((lz > cp['lip']) & (s_arc >= 0), groove(ly - 7.0, 0.3, 0.45), 1.0)  # 键帽后沿（后坡）

        # 键面标识「—」「=」（浅刻，沿头帽局部 x）
        mark = np.ones(len(p), f32)
        for mx, rows in ((cp['split'] - 9.0, (0.0,)), (cp['split'] + 8.0, (-0.9, 0.9))):
            for dy in rows:
                inside = keyzone & (np.abs(lx - mx) < 1.9) & (np.abs(ly - (-7.5 + dy)) < 0.30)
                mark = np.where(inside, f32(0.78), mark)

        # 背键：圆角矩形（在 x-z 平面投影，法线朝后）
        kb = P['keys_back']
        for (kx, kz) in (kb['V'], kb['S']):
            dx = np.abs(x - kx) - (kb['w'] / 2 - kb['r'])
            dz = np.abs(z - kz) - (kb['h'] / 2 - kb['r'])
            rr = np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dz, 0) ** 2) + np.minimum(np.maximum(dx, dz), 0) - kb['r']
            back = n[:, 1] > 0.25
            seam *= np.where(back, groove(rr, 0.30, 0.55), 1.0)

        # 麦克风孔：藏在拇指弧分界线上（PCB 声孔在 B 面，正面引出），Ø0.8
        holes = np.ones(len(p), f32)
        mz = 70.0
        mic = (np.abs(s_arc) < 0.9) & (np.abs(z - mz) < 0.5) & (n[:, 1] < -0.2)
        holes = np.where(mic & (np.sqrt(s_arc ** 2 + (z - mz) ** 2) < 0.45), f32(0.15), holes)
        # 扬声器：底部前缘一排 Ø0.7 微孔
        for i in range(-4, 5):
            hx = 1.0 + i * 2.0
            hz = 3.2
            dd = np.sqrt((x - hx) ** 2 + (z - hz) ** 2)
            holes = np.where((dd < 0.38) & (n[:, 1] < -0.2), f32(0.15), holes)
        # USB-C 开口（底面）
        bdx = np.abs(x - self.usb_xy[0]) - (4.6 - 1.6)
        bdy = np.abs(y - self.usb_xy[1]) - (1.75 - 1.6)
        usb = np.sqrt(np.maximum(bdx, 0) ** 2 + np.maximum(bdy, 0) ** 2) + np.minimum(np.maximum(bdx, bdy), 0) - 1.6
        holes = np.where((usb < 0) & (n[:, 2] < -0.5), f32(0.10), holes)
        holes = np.where((np.abs(usb) < 0.35) & (n[:, 2] < -0.5), np.minimum(holes, f32(0.55)), holes)
        return gray, seam * mark, holes

    @property
    def usb_xy(self):
        b = self.P['board']
        # USB 中心：板 X=12 → 世界 x0；B 面下 1.6（底装 H3.2 的一半）
        return (b['x0'], b['yB'] - 1.6)

def field_fn(form):
    return lambda x, y, z: form.field(x, y, z)
