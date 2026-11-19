"""出图：总装与键位、爆炸图、背键模块剖面、顶键模块剖面、走线与天线净空。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python draw_v03k.py [--bt 1.6] → out/md/BT*/drawings/*.png
渲染器同 v03_views.py（numpy z-buffer，正交投影）；几何直接取 FCStd 实体。
"""
from pathlib import Path
import sys, json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part   # noqa: E402
import numpy as np          # noqa: E402
from PIL import Image, ImageDraw   # noqa: E402

HERE = Path(__file__).resolve().parent; TASK = HERE.parent
sys.path.insert(0, str(HERE))
import v03_views as VV   # noqa: E402
from v03_views import render, font   # noqa: E402

BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else 1.6
TAG = f'BT{BT:.1f}'; OUTD = TASK / 'out' / 'md' / TAG; DR = OUTD / 'drawings'; DR.mkdir(exist_ok=True)
rep = json.loads((OUTD / 'build_report.json').read_text()); chk = json.loads((OUTD / 'check_report.json').read_text())
doc = A.openDocument(str(OUTD / f'PACK_V03K_{TAG}.FCStd'))
S = {o.Name: o.Shape.copy() for o in doc.Objects if o.TypeId == 'Part::Feature'}
A.closeDocument(doc.Name)
V = A.Vector
COL = dict(FRONT_SHELL=(214, 210, 202), REAR_SHELL=(190, 186, 178), KEY_LEFT_LINK=(70, 72, 78), KEY_RIGHT_LINK=(70, 72, 78),
           KEY_V_BACK=(70, 72, 78), KEY_S_BACK=(70, 72, 78), SEAT_V=(226, 196, 140), SEAT_S=(226, 196, 140), MAIN_PCB=(40, 110, 70),
           MAIN_PARTS=(60, 70, 74), PAD_JOINTS=(200, 140, 80), BAT=(70, 110, 190), SPK=(220, 140, 60), MOTOR=(140, 90, 170), BAT_TRAY=(170, 180, 172),
           RF_ANTENNA=(230, 110, 60))
for k in S:
    if k.startswith('SW_'):
        COL[k] = (44, 46, 52)
    elif k.startswith('TAIL_'):
        COL[k] = (205, 150, 80)
    elif k.startswith('WIRE_'):
        COL[k] = (215, 70, 50) if k in ('WIRE_L', 'WIRE_R', 'WIRE_V', 'WIRE_S') else (190, 150, 100)
    elif k.startswith(('M2x5', 'PCB_SCREW', 'CASE_SCREW')):
        COL[k] = (120, 126, 134)


def put(name, shape=None, tol=None, col=None, off=(0, 0, 0)):
    s = shape if shape is not None else S[name]
    v, t = s.tessellate(tol or (0.15 if 'SHELL' in name else 0.05))
    Vv = np.array([[p.x, p.y, p.z] for p in v]) + np.asarray(off, float); T = np.array(t)
    VV.MESH[name] = (Vv, T, np.tile(col or COL.get(name, (160, 160, 160)), (len(T), 1)))
    return name


def proj(cam, p):
    eye, r, u, f, tgt, sc, W, H = cam
    q = np.asarray(p, float) - tgt
    return W / 2 + float(q @ r) * sc, H / 2 - float(q @ u) * sc


def label(d, cam, p, txt, dx, dy, fs=20, col=(30, 30, 30)):
    x, y = proj(cam, p); tx, ty = x + dx, y + dy
    d.line([(x, y), (tx, ty)], fill=(90, 90, 90), width=2); d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(200, 60, 40))
    w = d.textlength(txt, font=font(fs)); ox = -w - 6 if dx < 0 else 6
    Wimg = d.im.size[0]; x0 = min(max(10, tx + ox), Wimg - w - 10)     # 文字不出图
    d.rectangle([x0 - 4, ty - fs * 0.7, x0 + w + 4, ty + fs * 0.7], fill=(255, 255, 255))
    d.text((x0, ty - fs * 0.62), txt, font=font(fs), fill=col)


def sheet(title, sub, panels, cols, out, foot=''):
    W = max(p[0].width for p in panels); H = max(p[0].height for p in panels)
    rows = (len(panels) + cols - 1) // cols
    sh = Image.new('RGB', (W * cols, 130 + rows * (H + 50) + 50), (246, 244, 240)); d = ImageDraw.Draw(sh)
    d.text((30, 24), title, font=font(34, True), fill=(30, 30, 30)); d.text((30, 76), sub, font=font(21), fill=(90, 90, 90))
    for i, (im, cap) in enumerate(panels):
        x0, y0 = (i % cols) * W, 130 + (i // cols) * (H + 50)
        sh.paste(im, (x0, y0)); d.text((x0 + 20, y0 + H + 10), cap, font=font(21), fill=(60, 60, 60))
    d.text((30, sh.height - 40), foot or f'E24R7 板厚按 {BT}。实体渲染，未打样、未实握。', font=font(18), fill=(120, 120, 120))
    sh.save(out); print('saved', out.name, flush=True)


def cam_view(names, eye, tgt, up, sc, W, H):
    return render(names, eye, np.asarray(tgt, float), up, sc, W, H)


bk = rep['back_keys']
fr = {k: (np.array(v['o']), np.array(v['u']), np.array(v['w']), np.array(v['n'])) for k, v in bk.items()}
P = lambda k, uu, ww, ss: fr[k][0] + uu * fr[k][1] + ww * fr[k][2] + ss * fr[k][3]
st = rep['stack']

# ---------------------------------------------------------------- 01 总装与键位
names = [put(n) for n in ('FRONT_SHELL', 'REAR_SHELL', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK', 'KEY_V_BACK', 'KEY_S_BACK')]
tgt = (0, 58, -2); D = 400; W, H = 560, 660
views = [('背面（V 上、S 下）', (0, 58, -D), (0, 1, 0)), ('3/4 背面', (D * .55, 58 + D * .2, -D * .8), (0, 1, 0)),
         ('侧面', (D, 58, 0), (0, 1, 0)), ('正面（第一版的 V/S 口已补平）', (0, 58, D), (0, 1, 0))]
panels = []
for lab, eye, up in views:
    im, cam = cam_view(names, eye, tgt, up, 4.4, W, H); d = ImageDraw.Draw(im)
    if lab.startswith('背面'):
        label(d, cam, P('V', 0, 0, 0), 'V 语音', 120, -40); label(d, cam, P('S', 0, 0, 0), 'S 绘图', 120, 30)
        label(d, cam, (-8, 112, -6), '头顶 L/R（不变）', -40, -60)
    panels.append((im, lab))
sheet('第一版外形 · 改键位：头顶 L/R 不变，V/S 在背面', '外形由第一版同一份截面重新放样；正面不再开 V/S 口；背面开两个键孔（10×8），键面随后壳曲面。',
      panels, 4, DR / '01-总装与键位.png')

# ---------------------------------------------------------------- 02 爆炸图
ex = dict(FRONT_SHELL=(0, 0, 62), KEY_LEFT_LINK=(0, 16, 62), KEY_RIGHT_LINK=(0, 16, 62), SW_L_SKHLAJA010=(0, 0, 62), SW_R_SKHLAJA010=(0, 0, 62),
          MAIN_PCB=(0, 0, 30), MAIN_PARTS=(0, 0, 30), BAT_TRAY=(0, 0, 44), BAT=(0, 0, 44), MOTOR=(0, 0, 50),
          REAR_SHELL=(0, 0, 0), SPK=(0, 0, 0), SEAT_V=(0, 0, 14), SEAT_S=(0, 0, 14), SW_V_SKHLAJA010=(0, 0, 14), SW_S_SKHLAJA010=(0, 0, 14),
          M2x5_V_1=(0, 0, 21), M2x5_V_2=(0, 0, 21), M2x5_S_1=(0, 0, 21), M2x5_S_2=(0, 0, 21), KEY_V_BACK=(0, 0, -18), KEY_S_BACK=(0, 0, -18))
names = [put(n + '_ex', S[n], col=COL.get(n), off=o) for n, o in ex.items() if n in S]
im, cam = cam_view(names, (D, 60, 14), (0, 60, 22), (0, 1, 0), 6.0, 1600, 1100); d = ImageDraw.Draw(im)
for n, txt, dx, dy in (('KEY_LEFT_LINK', 'L/R 键帽 + 传力件（同第一版）', -60, -70), ('FRONT_SHELL', '前壳（顶键键座一体）', -60, 360),
                       ('MOTOR', '马达', -40, -330), ('BAT_TRAY', '电池托架', -30, 330), ('MAIN_PCB', 'E24R7 主板（线已焊在 J5–J8）', 40, -360),
                       ('M2x5_V_1', 'M2×5 ×4', 60, -180), ('SEAT_V', 'V/S 键座板（侧推式）', 60, -250), ('REAR_SHELL', '后壳', 60, 360),
                       ('KEY_V_BACK', 'V/S 背键键帽', 60, 300)):
    bb = S[n].BoundBox; c = np.array([bb.Center.x, bb.Center.y, bb.Center.z]) + np.asarray(ex[n], float)
    label(d, cam, c, txt, dx, dy)
sheet('爆炸图', '沿前后方向拉开（左 = 前壳一侧，右 = 背面）。前壳带顶键键座；后壳带背键孔和键座螺钉柱；主板 B 面朝后壳。', [(im, '从 +X 侧看')], 1, DR / '02-爆炸图.png')

# ---------------------------------------------------------------- 03 背键模块剖面（V，过两只脚、w≤0 半边）
k = 'V'; o, u, w, n = fr[k]
def halfbox(o, u, w, n, size=40):
    m = A.Matrix(u[0], w[0], n[0], o[0], u[1], w[1], n[1], o[1], u[2], w[2], n[2], o[2], 0, 0, 0, 1)
    b = Part.makeBox(size, size, size, V(-size / 2, -size, -size / 2)); b.transformShape(m); return b
cut = halfbox(o, u, w, n)
region = Part.makeBox(24, 22, 20, V(-12, 47, -24))
sec_names = []
for nm in ('REAR_SHELL', 'KEY_V_BACK', 'SW_V_SKHLAJA010', 'SEAT_V', 'TAIL_V', 'MAIN_PCB', 'MAIN_PARTS', 'PAD_JOINTS', 'M2x5_V_1', 'M2x5_V_2', 'WIRE_V'):
    s = S[nm].common(region).common(cut)
    if not s.isNull() and s.Volume > 1e-6:
        sec_names.append(put(nm + '_sec', s, tol=0.02, col=COL.get(nm)))
eye = o + w * 300; up = -n
im, cam = cam_view(sec_names, eye, o + n * -5.5, up, 30.0, 1500, 900); d = ImageDraw.Draw(im)
gap_t = chk['tails']['V']['gap_trimmed']
for p_, txt, dx, dy in (
        (P(k, 0, 0, -0.5), '背键键帽：键面随后壳曲面', 330, 40),
        (P(k, -5.6, 0, st['S_IN'] - 0.4), '翻边从里面挡住（壁局部减到 1.8）', -330, 40),
        (P(k, 0, 0, st['S_PL'] - 0.02), '压柱离按杆 0.05', 360, -10),
        (P(k, 5.2, 0, st['S_POST'] + 0.3), '止挡框（一圈 1.3–1.45 厚）离键座板 0.30', 250, -60),
        (P(k, -1.5, 0, st['S_MF'] + 2.0), 'SKHLAJA010（已焊线）', -340, -20),
        (P(k, 0, 0, st['S_MF'] - 0.6), '键座板 1.2（侧推式，槽宽 2.4 朝 +Y）', 360, -120),
        (P(k, -3.25, 0, st['S_PB'] - 1.0), f'脚尾（剪到板背 0.8）离主板背面器件 {gap_t:.2f}', -260, -130),
        (P(k, 8.6, 0, st['S_PB'] - 0.7), 'M2×5 锁到后壳柱', 180, -200)):
    label(d, cam, p_, txt, dx, dy)
sheet('背键模块剖面（V）', '剖面过两只脚；从 +Y 方向看，键面朝下。S 键同样的叠层，背后空间更深（脚不剪也够）。',
      [(im, f'V 键：不剪脚时脚尾会顶到主板背面器件（差 {-chk["tails"]["V"]["gap_untrimmed"]:.2f}），所以 V 的脚要剪；S 脚不剪也有 {chk["tails"]["S"]["gap_untrimmed"]:.2f}')], 1, DR / '03-背键模块剖面.png')

# ---------------------------------------------------------------- 04 顶键模块剖面（L，过按杆中心、沿 n–w 平面，u≤0 半边）
b = json.loads((TASK.parent / '20261029-pack-v03-printable' / 'layout-v03.json').read_text())['boards']['KEY_L']
T = b['matrix']; o2 = np.array(b['center']); u2 = np.array([T[0][0], T[1][0], T[2][0]]); w2 = np.array([T[0][1], T[1][1], T[2][1]]); n2 = np.array([T[0][2], T[1][2], T[2][2]])
m = A.Matrix(u2[0], w2[0], n2[0], o2[0], u2[1], w2[1], n2[1], o2[1], u2[2], w2[2], n2[2], o2[2], 0, 0, 0, 1)
half = Part.makeBox(40, 60, 60, V(-40, -30, -30)); half.transformShape(m)
region2 = Part.makeBox(30, 26, 26, V(-20, 88, 2))
names2 = []
for nm in ('FRONT_SHELL', 'KEY_LEFT_LINK', 'SW_L_SKHLAJA010', 'TAIL_L', 'WIRE_L'):
    s = S[nm].common(region2).common(half)
    if not s.isNull() and s.Volume > 1e-6:
        names2.append(put(nm + '_sec2', s, tol=0.02, col=COL.get(nm)))
eye2 = o2 + u2 * 300
im, cam = cam_view(names2, eye2, o2 + n2 * -1.5, n2, 30.0, 1100, 900); d = ImageDraw.Draw(im)
tk = rep['top_keys']['KEY_L']
q = lambda ww, nn: o2 + ww * w2 + nn * n2
for p_, txt, dx, dy in ((q(0, 2.4), '传力件压脚（同第一版）', 200, -60), (q(0, tk['n_stem'] + 0.02), '压脚离按杆 0.05', 220, 10),
                        (q(0, tk['n_mf'] + 1.5), 'SKHLAJA010（按杆朝上）', -230, -20), (q(0, tk['n_mf'] - 0.6), '键座：并在前壳上，开口朝壳里', 230, 70),
                        (q(4.0, tk['n_mf'] - 0.6), '从这一侧推进去（壳敞口方向）', -200, 120), (q(0, tk['n_mf'] - 3.0), '脚尾 + 焊点（不剪也够）', 200, 130)):
    label(d, cam, p_, txt, dx, dy)
sheet('顶键模块剖面（L）', '顶键键帽和偏置传力件沿用第一版；原来的键板 + 小开关换成 SKHLAJA010，按杆顶对准原来压脚下 0.05。',
      [(im, '从 -X 方向看 L 键（R 键对称）。键座和前壳一起打印。')], 1, DR / '04-顶键模块剖面.png')

# ---------------------------------------------------------------- 05 走线与天线
names3 = [put(n) for n in ('MAIN_PCB', 'MAIN_PARTS', 'SW_L_SKHLAJA010', 'SW_R_SKHLAJA010', 'SW_V_SKHLAJA010', 'SW_S_SKHLAJA010',
                           'SEAT_V', 'SEAT_S', 'WIRE_L', 'WIRE_R', 'WIRE_V', 'WIRE_S', 'RF_ANTENNA', 'PAD_JOINTS')]
panels = []
for lab, eye, up in (('正面方向看（壳隐藏）', (0, 70, D), (0, 1, 0)), ('从 +X 侧看', (D, 70, 0), (0, 1, 0)), ('背面方向看', (0, 70, -D), (0, 1, 0))):
    im, cam = cam_view(names3, eye, (0, 72, -3), up, 6.2, 620, 760); d = ImageDraw.Draw(im)
    if lab.startswith('正面'):
        label(d, cam, (0, 100, -5.7), f'天线保守体：线和金属件离它 ≥15（最近 {chk["antenna_min"][1]}）', 60, -60)
        label(d, cam, (-12.5, 83, 2), 'L 线走 -X 侧', -60, 0); label(d, cam, (11, 83, 2), 'R 线走 +X 侧', 60, 0)
    if lab.startswith('背面'):
        label(d, cam, (0, 79.2, -10.2), 'L 线从板背横穿到 J5', 70, 40); label(d, cam, (11, 73, -10.6), 'R 线从支承带下钻过到 J6', 60, 70)
        label(d, cam, (5, 59, -10), 'V → J7', -80, 10); label(d, cam, (-5, 41, -10), 'S → J8', 80, 10)
    panels.append((im, lab))
sheet('走线与天线净空', '红色 = 四颗开关的杜邦线（两根一组按 φ2.2 算）；橙色 = 天线保守体。线贴着壳内壁走，壳上开浅槽，剩余壁厚 ≥0.8。',
      panels, 3, DR / '05-走线与天线.png')
print('done')
