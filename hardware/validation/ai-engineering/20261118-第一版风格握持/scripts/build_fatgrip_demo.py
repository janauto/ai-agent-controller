"""胖握把示范版（外形 + CMF）：第一版（PACK V0.3）头部原样，握把段胖成圆鼓鼓的一团；键位同 V0.3K（头顶 L/R、背面 V/S）。

用户 2026-11-18：「再做一版造型比较圆滚胖一点的作为示范案例」→「那个胖的模型要胖得像个球，并且表面需要做光照渲染以及表面CMF工艺处理」
→「它上面的头部正常，主要是握手处可以做胖一点」。
2026-11-20：「完全几乎变成一个球的手柄，在犀牛里演示」→ --var ball：只留头顶键面（y≥106.2，L/R 键与键孔同第一版），
     往下整段做成真球面：过头顶键面边沿（半径约 25）和底部 Ø32 站立面的球，R≈57，最胖约 114 mm。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python build_fatgrip_demo.py <V03K 的 FCStd> [--var v1|v2|ball] [--out 目录]
做法：y<94 的截面环按归一化坐标映射到更大的半宽 W / 正面 F / 背面 B（只外推不内缩，所以第一版里放得下的件这里也放得下），
     再往正圆推一半；环之间按 Catmull-Rom 每 2 mm 插一圈，直纹放样（和第一版同一种放样，布尔稳定）。y≥94 的头部截面原样。
只是外形与 CMF 示范：内部支架、柱位、键座、传力没有跟着做；内部件按 V0.3K 原位放进去核对装得下。
"""
from pathlib import Path
import sys, json, math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part   # noqa: E402
import numpy as np           # noqa: E402

HERE = Path(__file__).resolve().parent; TASK = HERE.parent
P0 = TASK.parent / '20261029-pack-v03-printable'
SRC_FC = sys.argv[1]
OUTD = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else TASK / 'out' / 'fatgrip_demo'
(OUTD / 'parts').mkdir(parents=True, exist_ok=True)
V = A.Vector
src = json.loads((P0 / 'source-rings.json').read_text()); rings, ys = src['rings'], src['ys']
KC = json.loads((P0 / 'key-contours.json').read_text())

HEAD_KEEP = 94.0
#        y:   0     5     12    24    38    50    60    68    74    78    82    86    90    94(头部原样起点)
ENV_Y = [0.0, 5.0, 12.0, 24.0, 38.0, 50.0, 60.0, 68.0, 74.0, 78.0, 82.0, 86.0, 90.0]


def ball_variant(y_rim=106.2, r_rim=25.0, r_base=16.0):
    """球形：过头顶键面边沿 (r_rim, y_rim) 和底部站立面 (r_base, 0) 的球，球心在机身轴线（x=0, z=0，与头部同轴）。"""
    yc = (r_rim ** 2 + y_rim ** 2 - r_base ** 2) / (2 * y_rim); R = math.hypot(r_base, yc)
    yy = [y for y in ys if y < y_rim - 1.0]
    W = [math.sqrt(max(R * R - (y - yc) ** 2, 0.0)) for y in yy]
    return dict(W=W, F=W, B=[-w for w in W], y=yy, head_keep=y_rim, round=1.0, sphere=dict(R=round(R, 2), yc=round(yc, 2), r_base=r_base, y_rim=y_rim))


VARIANTS = {   # v1：最胖约 57（用户看后「握手还可以再胖一点」）；v2：最胖约 63
    'v1': dict(W=[19.0, 24.0, 26.6, 28.0, 28.4, 27.6, 25.6, 23.2, 21.2, 20.2, 19.8, 19.9, 20.3],
               F=[15.0, 21.0, 24.0, 25.4, 25.9, 25.0, 22.2, 18.4, 14.6, 12.4, 11.4, 12.0, 13.8],
               B=[-20.0, -26.0, -29.0, -30.4, -30.9, -30.0, -27.6, -24.6, -22.2, -20.6, -19.6, -19.3, -19.4]),
    'v2': dict(W=[21.0, 26.8, 29.8, 31.4, 31.8, 30.8, 28.4, 25.4, 22.6, 21.0, 20.2, 20.1, 20.4],
               F=[16.6, 23.4, 26.8, 28.4, 28.9, 27.8, 24.6, 20.2, 15.8, 13.0, 11.8, 12.2, 13.9],
               B=[-21.6, -28.6, -32.0, -33.6, -34.1, -33.0, -30.2, -26.6, -23.4, -21.2, -19.9, -19.4, -19.4]),
}
VARIANTS['ball'] = ball_variant()
VAR = sys.argv[sys.argv.index('--var') + 1] if '--var' in sys.argv else 'v2'
ENV_W, ENV_F, ENV_B = VARIANTS[VAR]['W'], VARIANTS[VAR]['F'], VARIANTS[VAR]['B']
ENV_Y = VARIANTS[VAR].get('y', ENV_Y); HEAD_KEEP = VARIANTS[VAR].get('head_keep', HEAD_KEEP)
ROUND = VARIANTS[VAR].get('round', 0.5)
WALL, GAP, RING_W = 2.2, 0.2, 1.0


def remap(y, P):
    x, yy, z = P[:, 0], P[:, 1], P[:, 2]
    W0 = (x.max() - x.min()) / 2; F0, B0 = z.max(), z.min(); zc0 = (F0 + B0) / 2; R0 = (F0 - B0) / 2
    W1 = max(W0, float(np.interp(y, ENV_Y, ENV_W))); F1 = max(F0, float(np.interp(y, ENV_Y, ENV_F))); B1 = min(B0, float(np.interp(y, ENV_Y, ENV_B)))
    if y > ENV_Y[-1]:                                  # 90→94 之间往头部原样过渡
        t = (y - ENV_Y[-1]) / (HEAD_KEEP - ENV_Y[-1])
        W1 = W1 * (1 - t) + W0 * t; F1 = F1 * (1 - t) + F0 * t; B1 = B1 * (1 - t) + B0 * t
    zc1 = (F1 + B1) / 2; R1 = (F1 - B1) / 2
    u = x / W0; v = (z - zc0) / R0; rho = np.hypot(u, v); th = np.arctan2(v, u)
    rr = ROUND * float(np.clip((HEAD_KEEP - y) / 10.0, 0, 1))
    rho1 = np.maximum(rho, (1 - rr) * rho + rr)
    return np.c_[W1 * rho1 * np.cos(th), yy, zc1 + R1 * rho1 * np.sin(th)], dict(y=round(y, 1), W=[round(W0, 1), round(W1, 1)], F=[round(F0, 1), round(F1, 1)], B=[round(B0, 1), round(B1, 1)])


mapped, prof = [], []
for y, r in zip(ys, rings):
    P = np.array(r, float)
    if y >= HEAD_KEEP:
        mapped.append((y, P)); continue
    Q, info = remap(y, P); mapped.append((y, Q)); prof.append(info)
# Catmull-Rom 每 2 mm 插一圈（只在握把段 y<94）
dense = []
for i in range(len(mapped) - 1):
    y0, P1 = mapped[i]; y1, P2 = mapped[i + 1]
    dense.append((y0, P1))                            # 头部截面也插密（点仍在原截面之间的样条上），去掉直纹放样的横向折痕
    Pm = mapped[i - 1][1] if i > 0 else P1; Pn = mapped[i + 2][1] if i + 2 < len(mapped) else P2
    n = max(1, int(round((y1 - y0) / (2.0 if y1 <= HEAD_KEEP else 0.8))))
    for k in range(1, n):
        t = k / n
        a = 2 * P1 + (P2 - Pm) * t + (2 * Pm - 5 * P1 + 4 * P2 - Pn) * t * t + (-Pm + 3 * P1 - 3 * P2 + Pn) * t ** 3
        dense.append((y0 + (y1 - y0) * t, 0.5 * a))
dense.append(mapped[-1])
print('rings', len(rings), '→', len(dense), flush=True)


def bwire(points):
    c = Part.BSplineCurve(); c.interpolate(Points=[V(*p) for p in points], PeriodicFlag=True); return Part.Wire(c.toShape())


def inner_of(pairs):
    out = []
    for y, r in pairs:
        if y < 2 or y > 108.1:
            continue
        zmin, zmax = r[:, 2].min(), r[:, 2].max(); cz = (zmin + zmax) / 2
        rx = (r[:, 0].max() - r[:, 0].min()) / 2; rz = (zmax - zmin) / 2
        slope = .2 * min(1, max(0, (y - 92) / (103.7 - 92))); rr = []
        for x, yy, z in r:
            nz = cz + (z - cz) * (rz - WALL) / rz; ny = yy + slope * (z - nz)
            if abs(y - 108.1) < 1e-6:
                ny -= .5
            rr.append([x * (rx - WALL) / rx, ny, nz])
        out.append(rr)
    return out


outer = Part.makeLoft([bwire(r.tolist()) for _, r in dense], True, True)
cavity = Part.makeLoft([bwire(r) for r in inner_of(dense)], True, True)
outer0 = Part.makeLoft([bwire(r) for r in rings], True, True)
if 'sphere' in VARIANTS[VAR]:
    # 球形：放样近似球会在渲染里出横向光带 / 碎斑，改用真球面：截断球（y 0→键面边沿）+ 第一版头顶键面那一截（原截面放样），
    # 内腔 = 内球（壁厚 WALL）+ 第一版头部内腔（y≥100）
    sp = VARIANTS[VAR]['sphere']; R, yc, yr = sp['R'], sp['yc'], sp['y_rim']; BIG = 300.0
    ts = Part.makeSphere(R, V(0, yc, 0)).common(Part.makeBox(BIG, yr, BIG, V(-BIG / 2, 0, -BIG / 2)))
    ht = Part.makeLoft([bwire(np.array(r, float).tolist()) for y, r in zip(ys, rings) if y >= 103.7 - 1e-6], True, True)   # 从 103.7 起，和球体有一段体积重叠，合并才稳
    outer = ts.fuse(ht).removeSplitter()
    ic = Part.makeSphere(R - WALL, V(0, yc, 0)).common(Part.makeBox(BIG, yr - WALL, BIG, V(-BIG / 2, WALL, -BIG / 2)))
    hc = Part.makeLoft([bwire(r) for r in inner_of([(y, r) for y, r in dense if y >= 100.0])], True, True)
    cavity = ic.fuse(hc).removeSplitter()
shell = outer.cut(cavity)
print('outer', outer.isValid(), round(outer.Volume, 1), 'orig', round(outer0.Volume, 1), 'shell', round(shell.Volume, 1), flush=True)


def box(w, h, t, x, y, z):
    return Part.makeBox(w, h, t, V(x, y, z))


class Frame:
    def __init__(self, o, u, w, n):
        self.o, self.u, self.w, self.n = (np.asarray(a, float) for a in (o, u, w, n))

    def place(self, s):
        u, w, n, o = self.u, self.w, self.n, self.o
        m = A.Matrix(u[0], w[0], n[0], o[0], u[1], w[1], n[1], o[1], u[2], w[2], n[2], o[2], 0, 0, 0, 1)
        s = s.copy(); s.transformShape(m); return s


def rrect_prism(fr, hu, hw, r, s0, s1):
    r = min(r, hu - 1e-3, hw - 1e-3); pts = []
    for cx, cy, a0 in ((hu - r, hw - r, 0), (-hu + r, hw - r, 90), (-hu + r, -hw + r, 180), (hu - r, -hw + r, 270)):
        for k in range(7):
            a = math.radians(a0 + 15 * k); pts.append(V(cx + r * math.cos(a), cy + r * math.sin(a), s0))
    return fr.place(Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, s1 - s0)))


def surf_back(x, y, e=1.5):
    def hit(xx, yy):
        sec = outer.section(Part.makeLine(V(xx, yy, -70), V(xx, yy, 0)))
        return np.array(min((v.Point for v in sec.Vertexes), key=lambda p: p.z), float)
    c = hit(x, y); tx = hit(x + e, y) - hit(x - e, y); ty = hit(x, y + e) - hit(x, y - e)
    n = np.cross(tx, ty); n = n if n[2] < 0 else -n; n /= np.linalg.norm(n)
    u = np.array([1.0, 0, 0]); u -= (u @ n) * n; u /= np.linalg.norm(u)
    return Frame(c, u, np.cross(n, u), n)


doc0 = A.openDocument(SRC_FC)
S0 = {o.Name: o.Shape.copy() for o in doc0.Objects if o.TypeId == 'Part::Feature'}
A.closeDocument(doc0.Name)
parts = {'KEY_L': S0['KEY_LEFT_LINK'], 'KEY_R': S0['KEY_RIGHT_LINK']}          # 头部没动：顶键键帽与传力件照用 V0.3K
holes = []
for key in ('left', 'right'):
    kd = KC[key]; n = V(*kd['normal'])
    c = Part.BSplineCurve(); c.interpolate(Points=[V(*v) for v in kd['contour']], PeriodicFlag=True)
    holes.append(Part.Face(Part.Wire(c.toShape())).extrude(n * (-7)))
frames = {}
for nm, (x, y) in dict(V=(0.0, 58.0), S=(0.0, 42.5)).items():
    fr = surf_back(x, y); frames[nm] = fr
    cap = rrect_prism(fr, 5.0, 4.0, 1.5, -WALL, 3.0).common(outer)
    parts['KEY_' + nm] = cap.fuse(rrect_prism(fr, 6.0, 5.0, 2.5, -WALL - 0.8, -WALL)).removeSplitter()
    holes.append(rrect_prism(fr, 5.0 + GAP, 4.0 + GAP, 1.5 + GAP, -WALL - 1.0, 3.0))
steps = []


def safe_cut(sh, tool, name):
    try:
        r = sh.cut(tool, 1e-5); ok = (not r.isNull()) and r.isValid() and r.Volume > sh.Volume * 0.8
    except Exception:
        ok = False
    steps.append(dict(op=name, ok=ok)); return r if ok else sh


case = shell
for i, h in enumerate(holes):
    case = safe_cut(case, h, f'keyhole{i}')
case = safe_cut(case, box(14, 1.3, 8, -7, -.1, -13.45).fuse(box(10.0, 5, 3.6, -5, -.1, -11.25)), 'USB')
case = safe_cut(case, Part.makeCompound([Part.makeCylinder(.9, 75, V(xx, yy, -85)) for xx in [-6.4, -3.2, 0, 3.2, 6.4] for yy in [25.8, 29, 32.2]]), 'SPK_holes')
case = safe_cut(case, Part.makeCylinder(1.1, 75, V(-85, 71, -9.8), V(1, 0, 0)), 'MIC')        # 刀具加长到够得着球形外壁；v1/v2 多出的一段在壳外
for k in ('KEY_L', 'KEY_R'):
    case = safe_cut(case, parts[k], k)


def split(sh, z0, z1):
    s = sh.common(box(140, 170, z1 - z0, -70, -20, z0))
    if not s.Solids:                                            # 有时 common 会失败：退回用两刀减
        s = sh.cut(box(140, 170, 80, -70, -20, z1)).cut(box(140, 170, 80, -70, -20, z0 - 80))
    return s


parts['FRONT_SHELL'] = split(case, RING_W / 2, 60)
parts['REAR_SHELL'] = split(case, -60, -RING_W / 2)
parts['PARTING_RING'] = split(case, -RING_W / 2, RING_W / 2)
solids = {k: len(parts[k].Solids) for k in ('FRONT_SHELL', 'REAR_SHELL', 'PARTING_RING')}
print('cuts', steps, 'solids', solids, flush=True)
REF = ['MAIN_PCB', 'MAIN_PARTS', 'BAT', 'SPK', 'MOTOR', 'SW_L_SKHLAJA010', 'SW_R_SKHLAJA010', 'SW_V_SKHLAJA010', 'SW_S_SKHLAJA010', 'RF_ANTENNA']
fit = {}
housing = Part.makeCompound([parts['FRONT_SHELL'], parts['REAR_SHELL'], parts['PARTING_RING']])
for k in REF:
    parts[k] = S0[k]
    if k in ('MAIN_PCB', 'MAIN_PARTS', 'BAT', 'SPK', 'MOTOR'):
        s = S0[k]; ov = s.common(housing).Volume
        fit[k] = dict(overlap_mm3=round(ov, 4), inside_outer=abs(s.common(outer).Volume - s.Volume) < 1e-3, gap_to_wall=round(housing.distToShape(s)[0], 2))


def girth(solid, y):
    sec = solid.slice(V(0, 1, 0), y)
    return round(max(w.Length for w in sec), 1) if sec else None


def tight_bb(sh):                                              # 球面的 BoundBox 会按没裁剪的整球算，改用三角化后的点
    P = np.array([[v.x, v.y, v.z] for v in sh.tessellate(0.2)[0]])
    return type('BB', (), dict(XLength=float(np.ptp(P[:, 0])), YLength=float(np.ptp(P[:, 1])), ZLength=float(np.ptp(P[:, 2]))))


bb, bb0 = tight_bb(outer), tight_bb(outer0)
rep = dict(variant=VAR, head_kept_from_y=HEAD_KEEP, envelope=dict(y=ENV_Y, W=ENV_W, F=ENV_F, B=ENV_B), round=ROUND, sphere=VARIANTS[VAR].get('sphere'), profile=prof, fit=fit, cuts=steps, solids=solids,
           size_mm=dict(fat=[round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)], orig=[round(bb0.XLength, 1), round(bb0.YLength, 1), round(bb0.ZLength, 1)]),
           girth_mm={f'y{y}': dict(fat=girth(outer, y), orig=girth(outer0, y)) for y in (20, 38, 55, 74, 86, 100)},
           equator_mm=dict(y=VARIANTS[VAR].get('sphere', {}).get('yc'), girth=girth(outer, round(VARIANTS[VAR]['sphere']['yc'], 1)) if 'sphere' in VARIANTS[VAR] else None),
           volume_mm3=dict(fat=round(outer.Volume, 1), orig=round(outer0.Volume, 1)),
           keys={k: dict(o=[round(float(v), 2) for v in f.o], n=[round(float(v), 3) for v in f.n]) for k, f in frames.items()},
           valid={k: s.isValid() for k, s in parts.items()})
print(json.dumps(dict(size=rep['size_mm'], girth=rep['girth_mm'], fit=fit), ensure_ascii=False), flush=True)

CMF = {
    '云雾白·细砂哑光': dict(base=[0.70, 0.71, 0.73], metallic=0.0, roughness=0.45, clearcoat=0.15, clearcoat_roughness=0.55,   # 彩现里 0.9 会吹白，按 Rhino 里调过的值
                       spec='前壳 · PC/ABS · 云雾白 · 细砂纹 VDI 21 + 哑光 UV 漆（约 6 GU）'),
    '石墨灰·软触感': dict(base=[0.24, 0.25, 0.27], metallic=0.0, roughness=0.86, sheen=0.4,
                      spec='后壳（握持面）· PC + 软触感涂层 · 石墨灰 · 肤感哑光'),
    '香槟金·阳极拉丝': dict(base=[0.86, 0.74, 0.55], metallic=1.0, roughness=0.32, anisotropic=0.6,
                        spec='分模装饰环 · 6063 铝 · 阳极氧化香槟金 · 细拉丝'),
    '曜石黑·高光': dict(base=[0.035, 0.037, 0.042], metallic=0.0, roughness=0.10, clearcoat=1.0, clearcoat_roughness=0.05,
                     spec='键帽 L/R/V/S · PC · 曜石黑 · 高光喷涂 + 镭雕符号'),
    '内部参考': dict(base=[0.30, 0.55, 0.45], metallic=0.0, roughness=0.6, spec='内部参考件（渲染时隐藏）'),
}
META = dict(FRONT_SHELL=('前壳', '外壳', '云雾白·细砂哑光'), REAR_SHELL=('后壳（握持面）', '外壳', '石墨灰·软触感'),
            PARTING_RING=('分模装饰环', '外壳', '香槟金·阳极拉丝'),
            KEY_L=('L 键帽与传力件（顶，同第一版）', '按键', '曜石黑·高光'), KEY_R=('R 键帽与传力件（顶，同第一版）', '按键', '曜石黑·高光'),
            KEY_V=('V 键帽（背）', '按键', '曜石黑·高光'), KEY_S=('S 键帽（背）', '按键', '曜石黑·高光'),
            MAIN_PCB=('E24R7 主板（参考）', '内部参考', '内部参考'), MAIN_PARTS=('主板器件包络（参考）', '内部参考', '内部参考'),
            BAT=('电池占位（参考）', '内部参考', '内部参考'), SPK=('扬声器占位（参考）', '内部参考', '内部参考'), MOTOR=('马达占位（参考）', '内部参考', '内部参考'),
            SW_L_SKHLAJA010=('SW L（参考）', '内部参考', '内部参考'), SW_R_SKHLAJA010=('SW R（参考）', '内部参考', '内部参考'),
            SW_V_SKHLAJA010=('SW V（参考）', '内部参考', '内部参考'), SW_S_SKHLAJA010=('SW S（参考）', '内部参考', '内部参考'),
            RF_ANTENNA=('天线保守体（参考）', '内部参考', '内部参考'))
COLOR = {'云雾白·细砂哑光': '#e5e7ea', '石墨灰·软触感': '#3d4045', '香槟金·阳极拉丝': '#dbbd8c', '曜石黑·高光': '#0a0b0d', '内部参考': '#4d8c73'}
items = []
for k, s in parts.items():
    p = OUTD / 'parts' / f'{k}.step'; s.exportStep(str(p))
    lab, grp, mat = META[k]; items.append(dict(name=k, label=lab, group=grp, color=COLOR[mat], material=mat, step=str(p)))
(OUTD / 'manifest.json').write_text(json.dumps(dict(source='build_fatgrip_demo.py', parts=items, materials=CMF, hide_layers=['内部参考'], z_up=True),
                                               ensure_ascii=False, indent=1))
(OUTD / 'fatgrip_report.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
print('done', OUTD, flush=True)
