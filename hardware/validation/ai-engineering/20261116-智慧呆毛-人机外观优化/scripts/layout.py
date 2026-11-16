"""内部布置（MD 初排）与装入核对，以及 X 光渲染用的零件场景。

PCB 只做刚体摆放：A 面（ESP32/J3/J4）朝后、B 面（USB/SW5–7/声孔）朝前，长轴竖直并按候选前倾 2–3°，
与 MD-R1 的放置方向一致（板 X → 世界 −X，det=+1，不镜像不缩放）。
板上器件包络取自 docs/engineering/项目档案/20261116-外观优化约束清单/E24-R7两面器件包络.json；
板厚按订单页 1.6 mm 计（比 STEP 的 1.2 更保守）。电池、扬声器、马达、四个开关和 SH 插头是占位包络。
"""
import json, pathlib
import numpy as np

f32 = np.float32
HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[4]
ENV = json.load(open(REPO / 'docs/engineering/项目档案/20261116-外观优化约束清单/E24-R7两面器件包络.json'))
BT = 1.6          # 板厚（订单页值）
WALL = 1.8        # 名义壁厚
CLEAR = 0.4       # 装配间隙
MARGIN = WALL + CLEAR

COL = {
    'pcb': (0.16, 0.42, 0.26), 'module': (0.72, 0.74, 0.76), 'chip': (0.20, 0.20, 0.22), 'usb': (0.80, 0.80, 0.82),
    'conn': (0.93, 0.93, 0.88), 'battery': (0.22, 0.42, 0.78), 'speaker': (0.90, 0.52, 0.16),
    'motor': (0.55, 0.32, 0.70), 'switch': (0.12, 0.12, 0.13), 'cap': (0.62, 0.60, 0.57), 'plug': (0.95, 0.95, 0.95),
}


def front_frame(field, x, z):
    """正面 (x, z) 处的外表面点、外法线（世界坐标）和面内横向 u、向上 w。"""
    ys = np.linspace(-45, 30, 3001).astype(f32)
    d = field(np.full_like(ys, x), ys, np.full_like(ys, z))
    i = np.where(d < 0)[0][0]
    y0, y1, d0, d1 = ys[i - 1], ys[i], d[i - 1], d[i]
    pc = np.array([x, float(y0 + (y1 - y0) * d0 / (d0 - d1)), z])
    e = 0.05
    g = np.array([float(field(*(f32(pc + e * a))) - field(*(f32(pc - e * a)))) for a in np.eye(3)])
    nw = g / np.linalg.norm(g)
    u = np.cross([0.0, 0.0, 1.0], nw); u /= np.linalg.norm(u)
    w = np.cross(nw, u)
    return pc, nw, u, w


class Layout:
    def __init__(self, form):
        self.form = form
        b = form.P['board']
        self.x0, self.yB, self.z0 = b['x0'], b['yB'], b['z0']
        self.th = np.radians(b['tilt'])
        self.boxes = []   # (名称, 类别, 中心(3), 半尺寸(3), 旋转 3×3 局部→世界, 颜色, 余量要求)
        self._build()

    # 板坐标 → 世界
    def b2w(self, bx, by, bz):
        c, s = np.cos(self.th), np.sin(self.th)
        X = self.x0 + 12.0 - bx
        Y = self.yB + bz * c - by * s
        Z = self.z0 + by * c + bz * s
        return np.array([X, Y, Z])

    def board_R(self):
        c, s = np.cos(self.th), np.sin(self.th)
        # 局部轴：bx→(−1,0,0)，by→(0,−s,c)，bz→(0,c,s)
        return np.array([[-1, 0, 0], [0, -s, c], [0, c, s]], float).T

    def add_board_box(self, name, kind, bx0, bx1, by0, by1, bz0, bz1, col=None, margin=MARGIN):
        cen = self.b2w((bx0 + bx1) / 2, (by0 + by1) / 2, (bz0 + bz1) / 2)
        half = np.array([abs(bx1 - bx0) / 2, abs(by1 - by0) / 2, abs(bz1 - bz0) / 2])
        self.boxes.append((name, kind, cen, half, self.board_R(), col or COL[kind], margin))

    def add_world_box(self, name, kind, cen, size, R=None, col=None, margin=MARGIN):
        self.boxes.append((name, kind, np.asarray(cen, float), np.asarray(size, float) / 2,
                           np.eye(3) if R is None else R, col or COL[kind], margin))

    def surf_y(self, x, z, back=True):
        """在 (x,z) 处沿 Y 找外表面（背面或正面）。"""
        ys = np.linspace(-40, 40, 1601).astype(f32)
        d = self.form.field(np.full_like(ys, x), ys, np.full_like(ys, z))
        inside = np.where(d < 0)[0]
        return float(ys[inside[-1]] if back else ys[inside[0]])

    def _build(self):
        # PCB 板体（底端 9.5 mm 段宽 20）
        self.add_board_box('PCB', 'pcb', 0, 24, 9.5, 94.5, 0, BT)
        self.add_board_box('PCB 底段', 'pcb', 2, 22, 0, 9.5, 0, BT)
        for des, c in ENV['components'].items():
            x0, y0, x1, y1 = c['bbox_xy']
            h = max(c['height_mm'], 0.0)
            if c.get('pad_only'):
                h = 1.2  # 焊线点 + 线头
                x0 -= 0.6; x1 += 0.6; y0 -= 0.6; y1 += 0.6
            if h <= 0.01:
                continue
            kind = 'module' if des == 'U1' else 'usb' if des == 'J1' else 'conn' if des in ('J3', 'J4') else 'chip'
            if c['side'] == 'A':
                self.add_board_box(des, kind, x0, x1, y0, y1, BT, BT + h)
            else:
                self.add_board_box(des, kind, x0, x1, y0, y1, -h, 0)
        # SH 插头（推断开口朝 −Y 板向；本体 + 出线弯）
        self.add_board_box('J3 插头', 'plug', 10.0, 14.0, 46.0, 51.5, BT, BT + 2.9)
        self.add_board_box('J4 插头', 'plug', 17.5, 21.5, 46.0, 51.5, BT, BT + 2.9)
        # 扬声器 1510（含两端凸耳预留 10.2×20×3.8 + 0.3 垫），竖放在 USB 前方，前腔导声到底部前缘微孔
        self.add_board_box('扬声器 1510', 'speaker', 6.9, 17.1, 1.0, 21.0, -8.0, -3.9)
        # 电池占位（含保护板，容量为按体积估算的推断值），贴 B 面，2.0 mm 垫高越过 SW5–7（1.55）
        bat = self.form.P['battery']
        self.add_board_box(f"电池 {bat['label']}", 'battery', 2.0, 22.0, 22.0, 22.0 + bat['len'], -2.0 - bat['t'], -2.0)
        # 马达 LD0832AA（Ø8 + 连接舌，厚 4.1），电池上方
        self.add_board_box('马达 LD0832AA', 'motor', 8.0, 19.8, 56.0, 64.0, -5.4, -1.3)
        # L/R 开关（SKHLAJA010，本体 6×3.5×4.3 + 剪短脚 1.5），头部正面、板 Y≤92（天线区以下）
        P = self.form.P
        if P.get('keys_front'):
            # 前键挪到拇指侧棱面：开关按压轴沿键面法线，外端面离外表面 MARGIN + 0.8（键帽 + 间隙）
            # keys_front_sw：开关装点与键帽不同（键帽在斜面上、开关仍朝前装，经斜向导杆传力）
            sw = P.get('keys_front_sw') or P['keys_front']
            for nm in ('L', 'R'):
                x, z = sw[nm]
                pc, nw, u, w = front_frame(self.form.field, x, z)
                R = np.stack([u, -nw, w], 1)
                self.add_world_box(f'{nm} 开关', 'switch', pc - nw * (MARGIN + 0.8 + 2.9), (6.0, 5.8, 3.5), R=R)
        else:
            for nm, kx in (('L 开关', P['split_x'] - 8.0), ('R 开关', P['split_x'] + 8.0)):
                byc = 89.0
                yf = self.b2w(12.0, byc, -0.8)[1] - 0.5
                zc = self.b2w(12.0, byc, 0)[2]
                self.add_world_box(nm, 'switch', (kx, yf - 2.9, zc), (6.0, 5.8, 3.5))
        # 背键开关：在背键中心正下方，贴近后壳（键帽 + 间隙 2.2 mm 由余量覆盖）
        kb = P['keys_back']
        for nm, (kx, kz) in (('V 背键开关', kb['V']), ('S 背键开关', kb['S'])):
            yb = self.surf_y(kx, kz, back=True)
            self.add_world_box(nm, 'switch', (kx, yb - MARGIN - 0.8 - 2.9, kz), (6.0, 5.8, 3.5))

    # ------------------------------------------------------------ 装入核对
    def samples(self, cen, half, R, step=1.2):
        pts = []
        axes = [np.linspace(-h, h, max(2, int(np.ceil(2 * h / step)) + 1)) for h in half]
        for i in range(3):
            for sgn in (-1, 1):
                a, b = [axes[j] for j in range(3) if j != i]
                A, B = np.meshgrid(a, b, indexing='ij')
                P = np.zeros((A.size, 3))
                idx = [j for j in range(3) if j != i]
                P[:, idx[0]] = A.ravel(); P[:, idx[1]] = B.ravel(); P[:, i] = sgn * half[i]
                pts.append(P)
        P = np.vstack(pts)
        return cen[None] + P @ R.T

    def fit_report(self):
        F = self.form.field
        dirs = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) != (0, 0, 0)], float)
        dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
        rows = []
        for (name, kind, cen, half, R, col, m) in self.boxes:
            P = self.samples(cen, half, R).astype(f32)
            d = F(P[:, 0], P[:, 1], P[:, 2])
            ok = np.ones(len(P), bool)
            for u in dirs:
                Q = (P + m * u).astype(f32)
                ok &= F(Q[:, 0], Q[:, 1], Q[:, 2]) < 0
            rows.append(dict(part=name, kind=kind, samples=int(len(P)), inside=bool((d < 0).all()),
                             margin_mm=m, pass_margin=bool(ok.all()), fail_points=int((~ok).sum()),
                             min_depth_mm=round(float(-d.max()), 2)))
        return rows

    # ------------------------------------------------------------ X 光场景
    def xray_fn(self):
        boxes = self.boxes

        def fn(o, d):
            N = len(o)
            tbest = np.full(N, np.inf, f32)
            col = np.zeros((N, 3), f32)
            nrm = np.zeros((N, 3), f32)
            for (name, kind, cen, half, R, c, m) in boxes:
                # 射线-OBB 相交（slab）
                lo = (o - cen) @ R
                ld = d @ R
                with np.errstate(divide='ignore', invalid='ignore'):
                    t1 = (-half - lo) / ld
                    t2 = (half - lo) / ld
                tn = np.nanmax(np.minimum(t1, t2), axis=1)
                tf = np.nanmin(np.maximum(t1, t2), axis=1)
                h = (tf >= np.maximum(tn, 0)) & (tn < tbest)
                if not h.any():
                    continue
                idx = np.where(h)[0]
                tbest[idx] = tn[idx]
                ax = np.argmax(np.minimum(t1, t2)[idx], axis=1)
                sg = -np.sign(ld[idx, ax])
                nl = np.zeros((len(idx), 3), f32); nl[np.arange(len(idx)), ax] = sg
                nrm[idx] = nl @ R.T
                col[idx] = c
            hit = np.isfinite(tbest)
            L = np.array([-0.5, -0.6, 0.62], f32); L /= np.linalg.norm(L)
            shade = 0.45 + 0.55 * np.clip((nrm * L).sum(1), 0, 1)
            rgb = col * shade[:, None]
            rgb = np.clip(rgb, 0, 1) ** 2.2  # 转线性
            return rgb.astype(f32), tbest, hit
        return fn
