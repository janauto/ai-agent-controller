"""E1-A MD 结构：公共参数、基准与 FreeCAD 几何工具。

用 FreeCAD 自带 Python 运行（需要 numpy，FreeCAD 1.1.3 自带 1.26）。
外形不在这里重新定义：直接读 ID 任务的 zhdm_cool3.SlimFrontKeys（E1-A）平面集，换算成世界坐标半空间，
保证结构件与用户认可的 E1-A 外形同源（结构不改造型）。

坐标：+X 掌侧、+Y 后、+Z 上，底面 Z=0，正面 −Y，单位 mm。板坐标 (bx, by, bz)：Gerber 原点，bz=0 为 B 面。
"""
import sys, json, math, pathlib, warnings
FC_LIB = '/Applications/FreeCAD.app/Contents/Resources/lib'
if FC_LIB not in sys.path:
    sys.path.append(FC_LIB)
import FreeCAD as App
import Part
from FreeCAD import Vector as V
import numpy as np

warnings.filterwarnings('ignore'); np.seterr(all='ignore')
HERE = pathlib.Path(__file__).resolve().parent
TASK = HERE.parent
OUT = TASK / 'out'
ID_SCRIPTS = TASK.parent / '20261116-智慧呆毛-人机外观优化' / 'scripts'
sys.path.insert(0, str(ID_SCRIPTS))
from zhdm_cool3 import COOL4            # noqa: E402
from layout import front_frame, ENV     # noqa: E402

PCB_STEP = pathlib.Path.home() / 'CodexLocal/智慧呆毛-MD交付-20261106/智慧呆毛-ID-MD-R1-试制包/08_REFERENCES/inputs/pcb.step'
PCB_STEP_SHA = '977e1b1c230ba0a8c6fac940cbd98e6a6f8ed435d92679037e99d384da72c4ff'

# ------------------------------------------------------------------ 参数（未冻结值都在这里，改这里重建）
P = dict(
    WALL=1.8,            # 名义壁厚（FDM/PLA 白模）
    FILLET=0.6,          # 外棱圆角（ID 隐式场 smax k=1.1 的 B-rep 近似；0.8 因两条 0.92 mm 短棱失败）
    BT=1.6,              # 板厚：订单 1.6 / STEP 1.2 未用卡尺闭环 → 两种都要核
    # 板位姿：比 ID 布置（yB −1.9）后移 0.8 mm，给前键座背面焊线让空间；仍为刚体摆放，不缩放不镜像
    board=dict(x0=1.0, yB=-1.1, tilt=8.0, z0=2.9),
    # 前键（拇指侧，E1-A）：x 由 ID 的 −8 右移到 −7，让开口离左前棱边 ≥1.3 mm
    keys_front=dict(L=(-7.0, 82.0), R=(-7.0, 68.0)),
    keys_back=dict(V=(-2.0, 66.0), S=(-2.0, 48.0)),
    cap_front=dict(w=10.0, h=10.0, r=2.2),
    cap_back=dict(w=12.0, h=9.0, r=1.5),
    cap_clear=0.15,      # 键帽与壳开口单边间隙
    flange=1.0,          # 键帽内翻边比开口宽出的单边量
    flange_t=0.8,
    # ALPS SKHLAJA010，Drawing No.1（目录 Update 2601）
    sw=dict(W=6.0, D=3.5, H_body=3.5, H_tot=4.3, H_tol=0.2, stem_w=3.0, stem_d=1.5,
            pitch=6.5, hole=1.25, lead_len=3.5, lead_trim=0.8, travel=0.25, force_N=2.55),
    plunger=0.4,         # 键帽中心压柱长度（压在 3×1.5 按杆上，压柱 2.4×1.0）
    gap=0.05,            # 静止时压柱与按杆的空程
    plate_t=1.6,         # 键座板厚（目录卡脚按 1.6 板设计；PLA 卡持力待首件确认）
    post=1.0,            # 键帽止挡柱截面
    ear_t=1.5, ear_rise=1.4,   # 键座螺钉耳：比板面向壳壁抬高 1.4，让螺钉头沉进去
    lip_t=0.9, lip_d=1.6, lip_gap=0.1,   # 后盖止口
    boss_od=4.6, pilot=1.6, clear_hole=2.3,
    usb_pocket=dict(w=12.6, h=6.8, r=1.6, mouth_gap=0.3),
    mic=dict(hole=0.8, sleeve_od=3.0, sleeve_id=1.0, socket=3.1, boss_od=4.6, depth=2.5, squeeze=0.4),
)

# ------------------------------------------------------------------ 外形：E1-A 平面集 → 世界坐标半空间
FORM_CLS = COOL4['E1A']


def form():
    F = FORM_CLS()
    F.P = dict(F.P, keys_front=P['keys_front'])
    return F


def world_planes(F):
    """每个平面 n·p + d ≤ 0 为内侧（n 为世界单位法线）。平面函数是仿射的，用原点和单位向量取值求系数。"""
    f32 = np.float32
    pts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], f32)
    d, _ = F.planes(pts[:, 0], pts[:, 1], pts[:, 2])
    out = {}
    for k, val in d.items():
        val = np.asarray(val, float)
        g = val[1:] - val[0]
        c = val[0]
        L = np.linalg.norm(g)
        out[k] = (g / L, c / L)
    return out


def saddle(F):
    vc, zc, r, k = F.SAD
    return dict(vc=vc, zc=zc, r=r, t=F.t)


# ------------------------------------------------------------------ 板位姿
def board_R():
    th = math.radians(P['board']['tilt']); c, s = math.cos(th), math.sin(th)
    return np.array([[-1, 0, 0], [0, -s, c], [0, c, s]], float).T   # 列 = bx, by, bz 轴在世界中的方向


def b2w(bx, by, bz):
    b = P['board']; th = math.radians(b['tilt']); c, s = math.cos(th), math.sin(th)
    return np.array([b['x0'] + 12.0 - bx, b['yB'] + bz * c - by * s, b['z0'] + by * c + bz * s])


def board_matrix():
    R = board_R(); t = b2w(0, 0, 0)
    return App.Matrix(R[0, 0], R[0, 1], R[0, 2], t[0], R[1, 0], R[1, 1], R[1, 2], t[1], R[2, 0], R[2, 1], R[2, 2], t[2], 0, 0, 0, 1)


# ------------------------------------------------------------------ 局部坐标系
class Frame:
    """o 原点；u、w 面内，n 外法线；(u, w, n) 右手系。s 沿 n 为正（向外）。"""

    def __init__(self, o, u, w, n):
        self.o, self.u, self.w, self.n = (np.asarray(a, float) for a in (o, u, w, n))
        assert abs(np.dot(np.cross(self.u, self.w), self.n) - 1) < 1e-6

    def p(self, uu, ww, ss):
        return self.o + uu * self.u + ww * self.w + ss * self.n

    def matrix(self):
        u, w, n, o = self.u, self.w, self.n, self.o
        return App.Matrix(u[0], w[0], n[0], o[0], u[1], w[1], n[1], o[1], u[2], w[2], n[2], o[2], 0, 0, 0, 1)

    def place(self, shape):
        s = shape.copy(); s.transformShape(self.matrix()); return s

    def dict(self):
        return {k: [round(float(x), 5) for x in getattr(self, k)] for k in ('o', 'u', 'w', 'n')}


def surface_frame(field, x, z, back=False):
    if not back:
        pc, nw, u, w = front_frame(field, x, z)
        return Frame(pc, u, w, nw)
    f32 = np.float32
    ys = np.linspace(40, -30, 2801).astype(f32)
    d = field(np.full_like(ys, x), ys, np.full_like(ys, z))
    i = np.where(d < 0)[0][0]
    y0, y1, d0, d1 = ys[i - 1], ys[i], d[i - 1], d[i]
    pc = np.array([x, float(y0 + (y1 - y0) * d0 / (d0 - d1)), z])
    e = 0.05
    g = np.array([float(field(*(f32(pc + e * a))) - field(*(f32(pc - e * a)))) for a in np.eye(3)])
    nw = g / np.linalg.norm(g)
    u = np.cross([0.0, 0.0, 1.0], nw); u /= np.linalg.norm(u)
    w = np.cross(nw, u)
    return Frame(pc, u, w, nw)


def plane_frame(plane, x, z):
    """平面 n·p + d = 0 上 (x, z) 处的局部系：n 外法线，u 水平，w 沿面向上。"""
    n, d = plane
    n = np.asarray(n, float)
    y = -(d + n[0] * x + n[2] * z) / n[1]
    u = np.cross([0.0, 0.0, 1.0], n); u /= np.linalg.norm(u)
    return Frame(np.array([x, y, z]), u, np.cross(n, u), n)


# ------------------------------------------------------------------ 几何工具
def halfspace(n, d, size=600.0):
    """n·p + d ≤ 0 的大盒近似半空间。"""
    n = np.asarray(n, float)
    p0 = -d * n
    z = V(*n)
    rot = App.Rotation(V(0, 0, 1), z)
    b = Part.makeBox(size, size, size, V(-size / 2, -size / 2, -size))
    b.Placement = App.Placement(V(*p0), rot)
    return b


def polytope(planes, offset=0.0, names=None):
    """平面集求交；offset>0 时每个面向内平移 offset（凸多面体的等厚内腔）。"""
    s = Part.makeBox(160, 160, 200, V(-80, -90, -20))
    for k, (n, d) in planes.items():
        if names is not None and k not in names:
            continue
        s = s.common(halfspace(n, d + offset))
    return s


def sheared_cylinder(sad, r_extra=0.0):
    """ID 凹鞍：剪切坐标 (x, v=y+t·z, z) 里沿 X 的圆柱，世界中是斜椭圆柱（transformGeometry → NURBS）。"""
    r = sad['r'] + r_extra
    cyl = Part.makeCylinder(r, 200, V(-100, sad['vc'], sad['zc']), V(1, 0, 0))
    t = sad['t']
    M = App.Matrix(1, 0, 0, 0, 0, 1, -t, 0, 0, 0, 1, 0, 0, 0, 0, 1)
    return cyl.transformGeometry(M)


def saddle_profile(F, B=None, z0=40.0, z1=106.0, step=0.5, x=0.0):
    """从 ID 隐式场在 x 处取背面凹鞍截面：返回 [(z, 深度 d)]，d = B 面 v 值 − 实际 v。
    ID 用 smax(…, −鞍, k=5) 融合，比尖切圆柱更深更宽（实测深 1.79、跨 z 65.5–101，圆柱只有 1.0、z 76–90）。"""
    f32 = np.float32
    B = F.P.get('B_v', 13.6) if B is None else B
    vs = np.linspace(B + 6, B - 6, 6001).astype(f32)
    out = []
    for z in np.arange(z0, z1 + 1e-6, step):
        y = (vs - F.t * z).astype(f32)
        dd = F.field(np.full_like(vs, x), y, np.full_like(vs, z))
        i = np.where(dd < 0)[0][0]
        v = float(vs[i - 1] + (vs[i] - vs[i - 1]) * dd[i - 1] / (dd[i - 1] - dd[i]))
        out.append((float(z), B - v))
    return out


def saddle_cutter(F, extra=0.0, dmin=0.05, B=13.6):
    """按 ID 截面曲线沿 X 拉伸的切刀（世界坐标）。extra：向内再偏（内腔用壁厚换算的 v 偏移）。"""
    prof = [(z, d) for z, d in saddle_profile(F, B) if d >= dmin and z < 104.0]
    t = F.t
    pts = [V(-40.0, (B - d - extra) - t * z, z) for z, d in prof]
    cur = Part.BSplineCurve(); cur.interpolate(pts)
    za, zb = prof[0][0], prof[-1][0]
    pa = V(-40.0, (B + 6) - t * za, za); pb = V(-40.0, (B + 6) - t * zb, zb)
    e = [cur.toShape(), Part.LineSegment(pts[-1], pb).toShape(), Part.LineSegment(pb, pa).toShape(), Part.LineSegment(pa, pts[0]).toShape()]
    face = Part.Face(Part.Wire(e))
    return face.extrude(V(80.0, 0, 0))


def rrect_wire(hu, hw, r):
    """中心在原点的圆角矩形线框（局部 XY）。r 必须 < min(hu, hw)，避免退化微边（KB：FreeCAD 小坑）。"""
    r = min(r, min(hu, hw) - 0.05)
    pts = [(-hu + r, -hw), (hu - r, -hw), (hu, -hw + r), (hu, hw - r), (hu - r, hw), (-hu + r, hw), (-hu, hw - r), (-hu, -hw + r)]
    P3 = [V(x, y, 0) for x, y in pts]
    e = []
    e.append(Part.LineSegment(P3[0], P3[1]).toShape())
    e.append(Part.Arc(P3[1], V(hu - r + r * math.cos(-math.pi / 4), -hw + r + r * math.sin(-math.pi / 4), 0), P3[2]).toShape())
    e.append(Part.LineSegment(P3[2], P3[3]).toShape())
    e.append(Part.Arc(P3[3], V(hu - r + r * math.cos(math.pi / 4), hw - r + r * math.sin(math.pi / 4), 0), P3[4]).toShape())
    e.append(Part.LineSegment(P3[4], P3[5]).toShape())
    e.append(Part.Arc(P3[5], V(-hu + r + r * math.cos(3 * math.pi / 4), hw - r + r * math.sin(3 * math.pi / 4), 0), P3[6]).toShape())
    e.append(Part.LineSegment(P3[6], P3[7]).toShape())
    e.append(Part.Arc(P3[7], V(-hu + r + r * math.cos(-3 * math.pi / 4), -hw + r + r * math.sin(-3 * math.pi / 4), 0), P3[0]).toShape())
    return Part.Wire(e)


def rrect_prism(fr, cu, cw, hu, hw, r, s0, s1):
    """在局部系 fr 中、中心 (cu, cw)、半宽 hu×hw、圆角 r，沿 n 从 s0 到 s1 的柱体。"""
    face = Part.Face(rrect_wire(hu, hw, r))
    face.translate(V(cu, cw, s0))
    return fr.place(face.extrude(V(0, 0, s1 - s0)))


def box_local(fr, u0, u1, w0, w1, s0, s1):
    return fr.place(Part.makeBox(u1 - u0, w1 - w0, s1 - s0, V(u0, w0, s0)))


def cyl_local(fr, cu, cw, r, s0, s1):
    return fr.place(Part.makeCylinder(r, s1 - s0, V(cu, cw, s0), V(0, 0, 1)))


def fuse_all(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out.fuse(s)
    return out


def single_solid(shape, name):
    sol = shape.Solids
    if len(sol) != 1:
        vols = sorted((round(s.Volume, 3) for s in sol), reverse=True)
        raise RuntimeError(f'{name}: {len(sol)} 个实体，体积 {vols[:6]}')
    return sol[0]


def line_of_planes(a, b, z):
    """两平面在高度 z 的交点。"""
    (na, da), (nb, db) = a, b
    A = np.array([na, nb, [0, 0, 1.0]]); rhs = -np.array([da, db, -z])
    return np.linalg.solve(A, rhs)
