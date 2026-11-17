"""E1-A MD R1 出图：总装外观、爆炸图、装配顺序、剖面（真实 slice 截面）、键机构细节。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python draw_md.py [--bt 1.2] [--only 03]
只读保存后的原生文件；渲染是 B-rep 网格的 z 缓冲光栅化，剖面是 Part.slice 的真实截面。
"""
import sys, json, time, math
sys.path.insert(0, __import__('os').path.dirname(__file__))
from md_common import *   # noqa
from PIL import Image, ImageDraw, ImageFont, ImageChops

BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else P['BT']
ONLY = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else None
TAG = f'BT{BT:.1f}'
OUTD = OUT / TAG; DR = OUTD / 'drawings'; DR.mkdir(exist_ok=True)
meta = json.loads((OUTD / 'build_meta.json').read_text())
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def font(sz, bold=False):
    return ImageFont.truetype(FONT, sz, index=1 if bold else 0)


t0 = time.time()
doc = App.openDocument(str(OUTD / f'ZHDM_E1A_MD_R1_{TAG}.FCStd'))
S = {o.Label: o.Shape.copy() for o in doc.Objects if o.TypeId == 'Part::Feature'}
App.closeDocument(doc.Name)
PCB_SOL = S['PCB_E24R7'].Solids

COL = {
    'ZHDM_E1A_001_前壳': (150, 154, 160), 'ZHDM_E1A_002_后盖': (78, 80, 85),        # 出图配色（比 CMF 浅，便于看结构）
    'ZHDM_E1A_010_键帽L': (210, 213, 218), 'ZHDM_E1A_011_键帽R': (210, 213, 218),
    'ZHDM_E1A_012_键帽V': (60, 60, 64), 'ZHDM_E1A_013_键帽S': (60, 60, 64),
    'ZHDM_E1A_020_前键座': (232, 140, 50), 'ZHDM_E1A_021_后键座': (232, 140, 50),
    '扬声器1510': (215, 120, 40), '扬声器泡棉': (240, 215, 80), '马达LD0832AA': (140, 82, 178), '马达胶垫': (240, 215, 80),
    '电池602030占位': (60, 108, 200), '电池泡棉': (240, 215, 80), '麦克风硅胶套': (210, 60, 50),
}
for k in S:
    if k.startswith('SW_'):
        COL[k] = (225, 225, 218)
    if k.startswith('M2'):
        COL[k] = (175, 180, 188)
NAME = {'ZHDM_E1A_001_前壳': '001 前壳', 'ZHDM_E1A_002_后盖': '002 后盖', 'ZHDM_E1A_010_键帽L': '010 键帽 L', 'ZHDM_E1A_011_键帽R': '011 键帽 R',
        'ZHDM_E1A_012_键帽V': '012 键帽 V', 'ZHDM_E1A_013_键帽S': '013 键帽 S', 'ZHDM_E1A_020_前键座': '020 前键座', 'ZHDM_E1A_021_后键座': '021 后键座'}
fr = {k: meta['frames'][k] for k in meta['frames']}
bz = np.asarray(meta['board_axes']['bz']); nF = np.asarray(fr['R']['n']); nB = np.asarray(fr['S']['n'])


# ================================================================== 网格与光栅化
_mesh = {}


def mesh(name, tol=None):
    if name in _mesh:
        return _mesh[name]
    if name == 'PCB':
        vs, ts, cs = [], [], []
        off_ = 0
        for i, s in enumerate(PCB_SOL):
            v, t = s.tessellate(0.25)
            if not t:
                continue
            vs.append(np.array([[p.x, p.y, p.z] for p in v])); ts.append(np.array(t) + off_); off_ += len(v)
            cs.append(np.tile((28, 110, 62) if i == 0 else (120, 124, 128), (len(t), 1)))
        _mesh[name] = (np.vstack(vs), np.vstack(ts), np.vstack(cs))
        return _mesh[name]
    s = S[name]
    v, t = s.tessellate(tol or (0.12 if 'ZHDM' in name else 0.08))
    V_ = np.array([[p.x, p.y, p.z] for p in v]); T_ = np.array(t)
    _mesh[name] = (V_, T_, np.tile(COL.get(name, (150, 150, 150)), (len(T_), 1)))
    return _mesh[name]


def look(eye, target, up=(0, 0, 1)):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    return eye, r, u, f


def orbit(target, yaw, pitch, dist):
    y, p = math.radians(yaw), math.radians(pitch)
    d = np.array([math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)])
    return np.asarray(target, float) + d * dist


def render(items, eye, target, scale, W, H, bg=(246, 244, 240), light=(-0.45, -0.55, 0.7), ortho=True):
    """items: [(name, offset_vec)]；正交投影，scale 像素/mm。"""
    eye, r, u, f = look(eye, target)
    tgt = np.asarray(target, float)
    zb = np.full((H, W), np.inf); img = np.zeros((H, W, 3)); img[:] = bg
    idb = np.full((H, W), -1, int); nb = np.zeros((H, W, 3))
    L = np.asarray(light, float); L /= np.linalg.norm(L)
    for idx, (name, offv) in enumerate(items):
        Vv, T, C = mesh(name)
        Vw = Vv + np.asarray(offv, float)
        q = Vw - tgt
        sx = W / 2 + (q @ r) * scale; sy = H / 2 - (q @ u) * scale; dz = (Vw - eye) @ f
        a, b, c = Vw[T[:, 0]], Vw[T[:, 1]], Vw[T[:, 2]]
        nrm = np.cross(b - a, c - a); ln = np.linalg.norm(nrm, axis=1); ok = ln > 1e-12
        nrm[ok] /= ln[ok, None]
        facing = (nrm @ f) > 0
        nrm[facing] *= -1
        shade = 0.42 + 0.58 * np.clip(nrm @ L, 0, 1) + 0.12 * np.clip(nrm @ -f, 0, 1)
        X = sx[T]; Y = sy[T]; Z = dz[T]
        x0 = np.clip(np.floor(X.min(1)).astype(int), 0, W - 1); x1 = np.clip(np.ceil(X.max(1)).astype(int), 0, W - 1)
        y0 = np.clip(np.floor(Y.min(1)).astype(int), 0, H - 1); y1 = np.clip(np.ceil(Y.max(1)).astype(int), 0, H - 1)
        for i in np.where(ok & (x1 >= x0) & (y1 >= y0))[0]:
            xs = np.arange(x0[i], x1[i] + 1) + 0.5; ys = np.arange(y0[i], y1[i] + 1) + 0.5
            PX, PY = np.meshgrid(xs, ys)
            (ax_, bx_, cx_), (ay_, by_, cy_) = X[i], Y[i]
            den = (by_ - cy_) * (ax_ - cx_) + (cx_ - bx_) * (ay_ - cy_)
            if abs(den) < 1e-12:
                continue
            w0 = ((by_ - cy_) * (PX - cx_) + (cx_ - bx_) * (PY - cy_)) / den
            w1 = ((cy_ - ay_) * (PX - cx_) + (ax_ - cx_) * (PY - cy_)) / den
            w2 = 1 - w0 - w1
            m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any():
                continue
            z = w0 * Z[i, 0] + w1 * Z[i, 1] + w2 * Z[i, 2]
            sub = zb[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1]
            upd = m & (z < sub)
            if upd.any():
                sub[upd] = z[upd]
                img[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][upd] = np.clip(C[i] * shade[i], 0, 255)
                idb[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][upd] = idx
                nb[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][upd] = nrm[i]
    # 轮廓线：零件边界 + 深度跳变 + 折痕
    edge = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (1, 0)):
        a_ = idb[:H - dy, :W - dx]; b_ = idb[dy:, dx:]
        za = zb[:H - dy, :W - dx]; zb_ = zb[dy:, dx:]
        na = nb[:H - dy, :W - dx]; nb2 = nb[dy:, dx:]
        e = (a_ != b_) | (np.abs(np.nan_to_num(za - zb_, posinf=99, neginf=99)) > 1.2) | (((na * nb2).sum(-1) < 0.82) & (a_ >= 0))
        edge[:H - dy, :W - dx] |= e
    img[edge] = img[edge] * 0.35
    return Image.fromarray(img.astype(np.uint8)), (eye, r, u, f, tgt, scale, W, H)


def proj(cam, p):
    eye, r, u, f, tgt, scale, W, H = cam
    q = np.asarray(p, float) - tgt
    return (W / 2 + float(q @ r) * scale, H / 2 - float(q @ u) * scale)


def label(d, cam, p, text, dxy, fs=22, col=(30, 30, 30)):
    x, y = proj(cam, p); tx, ty = x + dxy[0], y + dxy[1]
    d.line([(x, y), (tx, ty)], fill=(90, 90, 90), width=2); d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(200, 60, 40))
    bb = d.textbbox((tx, ty), text, font=font(fs))
    ox = -(bb[2] - bb[0]) - 6 if dxy[0] < 0 else 6
    d.rectangle([tx + ox - 4, ty - 4 - fs // 2, tx + ox + (bb[2] - bb[0]) + 4, ty + fs // 2 + 6], fill=(255, 255, 255))
    d.text((tx + ox, ty - fs // 2), text, font=font(fs), fill=col)


def sheet(title, sub, panels, cols, out, foot=None):
    """panels: [(Image, caption)]"""
    w = max(im.width for im, _ in panels); h = max(im.height for im, _ in panels)
    rows = (len(panels) + cols - 1) // cols
    SH = Image.new('RGB', (w * cols, 130 + rows * (h + 90) + (50 if foot else 0)), (246, 244, 240)); d = ImageDraw.Draw(SH)
    d.text((30, 22), title, font=font(36, True), fill=(30, 30, 30)); d.text((30, 76), sub, font=font(21), fill=(90, 90, 90))
    for i, (im, cap) in enumerate(panels):
        x = (i % cols) * w; y = 130 + (i // cols) * (h + 90)
        SH.paste(im, (x, y)); d.text((x + 24, y + h + 12), cap, font=font(22), fill=(60, 60, 60))
    if foot:
        d.text((30, SH.height - 44), foot, font=font(19), fill=(120, 120, 120))
    SH.save(out)


ALL_MADE = [k for k in S if k.startswith('ZHDM')]
BUYS = [k for k in S if k.startswith(('SW_', 'M2', '扬声器', '马达', '电池', '麦克风'))]
LIDG = ['ZHDM_E1A_002_后盖', 'ZHDM_E1A_012_键帽V', 'ZHDM_E1A_013_键帽S', 'ZHDM_E1A_021_后键座', 'SW_V_SKHLAJA010', 'SW_S_SKHLAJA010', '马达LD0832AA', '马达胶垫', 'M2x5_键座后_1', 'M2x5_键座后_2']
PCBG = ['PCB', 'M2x6_PCB_1', 'M2x6_PCB_2', 'M2x6_PCB_3']
FRONTSEAT = ['ZHDM_E1A_020_前键座', 'SW_L_SKHLAJA010', 'SW_R_SKHLAJA010', 'M2x5_键座前_1', 'M2x5_键座前_2']
INNERS = ['扬声器1510', '扬声器泡棉', '电池602030占位', '电池泡棉', '麦克风硅胶套']
TGT = np.array([1.0, -2.0, 58.0])
FOOT = f'MD R1（{TAG}，板厚按 {BT}）· 渲染与剖面都来自 FreeCAD 原生 B-rep；外购件为按资料尺寸的工程包络；未打印、未试装。'


def want(k):
    return ONLY is None or k in ONLY


# ================================================================== 01 总装外观
if want('01'):
    items = [(k, (0, 0, 0)) for k in ALL_MADE]
    a, cam_a = render(items, orbit(TGT, -28, 13, 400), TGT, 6.0, 760, 1000)
    b, cam_b = render(items, orbit(TGT, 152, 14, 400), TGT, 6.0, 760, 1000)
    c, cam_c = render(items, orbit(TGT + [0, 0, -40], 200, -38, 400), TGT + [0, 0, -40], 6.0, 760, 1000)
    dc = ImageDraw.Draw(c)
    label(dc, cam_c, [meta['bottom_screw'][0], meta['bottom_screw'][1], 0], '底锁 M2×6（藏在底面）', (-120, -60))
    label(dc, cam_c, meta['frames']['usb']['o'], 'USB-C 胶壳通道 12.6×6.8', (-60, -230))
    sheet('E1-A MD R1 · 总装外观（原生 B-rep）', '外形同 ID 认可的 E1-A；分模线全部落在原有棱线上（左右后棱、背面顶棱、底面），没有新增外观线。',
          [(a, '前 3/4（拇指侧，L/R 在左前棱面）'), (b, '后 3/4（后盖 + V/S 背键）'), (c, '底面（USB、出声缝、底锁）')], 3, DR / '01-总装外观.png', FOOT)
    print('01', round(time.time() - t0, 1), flush=True)

# ================================================================== 02 爆炸图
if want('02'):
    items = [('ZHDM_E1A_001_前壳', (0, 0, 0))]
    items += [(k, nF * 12) for k in ('ZHDM_E1A_010_键帽L', 'ZHDM_E1A_011_键帽R')]
    items += [(k, bz * 14) for k in FRONTSEAT + INNERS]
    items += [(k, bz * 30) for k in PCBG]
    items += [(k, bz * 48) for k in LIDG]
    items += [(k, bz * 48 + nB * 12) for k in ('ZHDM_E1A_012_键帽V', 'ZHDM_E1A_013_键帽S')]
    items = [it for it in items if not (it[0] in ('ZHDM_E1A_012_键帽V', 'ZHDM_E1A_013_键帽S') and np.allclose(it[1], bz * 48))]
    tg = TGT + bz * 22
    im, cam = render(items, orbit(tg, 128, 16, 500), tg, 4.6, 1500, 1100)
    d = ImageDraw.Draw(im)
    label(d, cam, np.asarray(fr['R']['o']) + bz * 14 - nF * 8, '020 前键座 + SKHLAJA010 ×2（卡脚卡进 φ1.25 孔）', (-80, -260), )
    label(d, cam, np.asarray(meta['frames']['battery']['o']) + bz * 14, '电池 602030 占位 + 泡棉', (-260, 60))
    label(d, cam, np.asarray(meta['frames']['speaker']['o']) + bz * 14, '扬声器 1510 + 密封泡棉', (-240, 80))
    label(d, cam, b2w(12, 60, 1.6) + bz * 30, 'E24-R7 PCB + M2×6 ×3（从 B 面锁）', (160, -40))
    label(d, cam, np.asarray(fr['S']['o']) + bz * 48, '002 后盖 + 021 后键座 + SKHLAJA010 ×2', (150, 60))
    label(d, cam, np.asarray(fr['V']['o']) + bz * 48 + nB * 12, '012/013 键帽 V/S', (120, -80))
    tgf = TGT + np.array([-4.0, -6.0, 18.0])
    imf, camf = render([('ZHDM_E1A_001_前壳', (0, 0, 0))] + [(k, nF * 14) for k in ('ZHDM_E1A_010_键帽L', 'ZHDM_E1A_011_键帽R')],
                       orbit(tgf, -55, 14, 400), tgf, 7.0, 900, 1100)
    df = ImageDraw.Draw(imf)
    label(df, camf, np.asarray(fr['L']['o']) + nF * 14, '010 键帽 L（10×10）', (-40, -120))
    label(df, camf, np.asarray(fr['R']['o']) + nF * 14, '011 键帽 R', (-60, 110))
    label(df, camf, np.asarray(fr['R']['o']) + np.asarray(fr['R']['w']) * 7, '开口 10.3×10.3（单边 0.15）', (-120, -230))
    sheet('E1-A MD R1 · 爆炸图', '沿板法线展开：前壳 ← 壳内件 ← PCB ← 后盖组件（马达贴在后盖内壁，被 PCB 挡住）；前键帽沿键面法线向外，从壳内装入。',
          [(im, '后右上方看'), (imf, '前左方看：L/R 键帽与开口')], 2, DR / '02-爆炸图.png', FOOT)
    print('02', round(time.time() - t0, 1), flush=True)

# ================================================================== 03 装配顺序
if want('03'):
    W3, H3, sc = 700, 900, 5.2
    tgb = TGT
    p1, _ = render([('ZHDM_E1A_001_前壳', (0, 0, 0)), ('ZHDM_E1A_010_键帽L', (0, 0, 0)), ('ZHDM_E1A_011_键帽R', (0, 0, 0))], orbit(tgb, 168, 12, 400), tgb, sc, W3, H3)
    p2, _ = render([('ZHDM_E1A_001_前壳', (0, 0, 0)), ('ZHDM_E1A_010_键帽L', (0, 0, 0)), ('ZHDM_E1A_011_键帽R', (0, 0, 0))] + [(k, (0, 0, 0)) for k in FRONTSEAT], orbit(tgb, 168, 12, 400), tgb, sc, W3, H3)
    p3, _ = render([('ZHDM_E1A_001_前壳', (0, 0, 0))] + [(k, (0, 0, 0)) for k in FRONTSEAT + INNERS + ['ZHDM_E1A_010_键帽L', 'ZHDM_E1A_011_键帽R']], orbit(tgb, 168, 12, 400), tgb, sc, W3, H3)
    p4, _ = render([(k, (0, 0, 0)) for k in LIDG], orbit(tgb, 20, 10, 400), tgb, sc, W3, H3)
    p5, _ = render([(k, (0, 0, 0)) for k in ['ZHDM_E1A_001_前壳'] + FRONTSEAT + INNERS] + [(k, bz * 26) for k in LIDG + PCBG], orbit(tgb + bz * 13, 100, 8, 420), tgb + bz * 13, 4.4, W3, H3)
    p6, _ = render([(k, (0, 0, 0)) for k in ALL_MADE], orbit(TGT + [0, 0, -40], 200, -38, 400), TGT + [0, 0, -40], sc, W3, H3)
    sheet('E1-A MD R1 · 装配顺序', '先装前壳一侧、再装后盖一侧，接好线后整组沿板法线推入；拆开顺序相反（卸底锁，后盖下端往后拉，卡扣退出）。',
          [(p1, '① 键帽 L/R 从壳内放进开口\n   （翻边挡住，掉不出去）'), (p2, '② 开关卡进前键座 φ1.25 孔，键座用 M2×5 ×2 锁上；\n   试按合格后再剪脚、在板背焊线（见 07 图）'),
           (p3, '③ 扬声器 + 泡棉、电池 + 泡棉（粘牢，\n   不压 SW5）、麦克风硅胶套'), (p4, '④ 后盖：V/S 键帽、后键座（开关卡入）、\n   马达贴内壁定位环'),
           (p5, '⑤ PCB 用 M2×6 ×3 锁到后盖柱；焊线 L/R→J5/J6、\n   V/S→J7/J8、电池→J2，插扬声器 J3、马达 J4'), (p6, '⑥ 整组沿板法线推入，上端两侧卡扣到位，\n   底面 M2×6 锁紧')],
          3, DR / '03-装配顺序.png', FOOT)
    print('03', round(time.time() - t0, 1), flush=True)


# ================================================================== 剖面
def section(plane_n, plane_d, e1, e2, names, bounds, scale, title_items=None, extra=None):
    """bounds=(a0, a1, b0, b1) 在 (e1, e2) 平面坐标里；返回 PIL 图与坐标映射。"""
    a0, a1, b0, b1 = bounds
    Wp, Hp = int((a1 - a0) * scale), int((b1 - b0) * scale)
    img = Image.new('RGB', (Wp, Hp), (250, 250, 248)); d = ImageDraw.Draw(img)
    e1, e2 = np.asarray(e1, float), np.asarray(e2, float)

    def to_px(p):
        return ((float(p @ e1) - a0) * scale, (b1 - float(p @ e2)) * scale)
    for nm in names:
        shapes = PCB_SOL if nm == 'PCB' else [S[nm]]
        col = COL.get(nm, (150, 150, 150))
        for k_, sh in enumerate(shapes):
            c_ = ((28, 110, 62) if k_ == 0 else (130, 134, 138)) if nm == 'PCB' else col
            try:
                wires = sh.slice(V(*plane_n), float(plane_d))
            except Exception:
                continue
            if not wires:
                continue
            mask = np.zeros((Hp, Wp), bool)
            polys = []
            for wv in wires:
                pts = wv.discretize(Deflection=0.01)
                xy = [to_px(np.array([p.x, p.y, p.z])) for p in pts]
                if len(xy) < 3:
                    continue
                polys.append(xy)
                mk = Image.new('1', (Wp, Hp), 0); ImageDraw.Draw(mk).polygon(xy, fill=1)
                mask ^= np.array(mk, bool)
            arr = np.array(img); arr[mask] = c_; img = Image.fromarray(arr); d = ImageDraw.Draw(img)
            for xy in polys:
                d.line(xy + [xy[0]], fill=(25, 25, 25), width=2)
    return img, to_px


def sec_sheet(fname, title, sub, panels, cols=2):
    sheet(title, sub, panels, cols, DR / fname, FOOT)


SEC_ALL = ALL_MADE + BUYS + ['PCB']

if want('04'):
    # A：过 L/R 键中心、垂直于键面横向 u 的竖剖（看键叠层 + 后盖 + 底锁）
    u = np.asarray(fr['R']['u']); o = np.asarray(fr['R']['o'])
    e2 = np.array([0, 0, 1.0]); e1 = np.cross(e2, u); e1 /= np.linalg.norm(e1)
    imA, mA = section(u, float(u @ o), e1, e2, SEC_ALL, (float(e1 @ o) - 4, float(e1 @ o) + 44, -2, 124), 8.0)
    dA = ImageDraw.Draw(imA)
    # B：z=48 横剖（S 键、电池、J3 插头区、侧壁止口）
    e1b, e2b = np.array([1.0, 0, 0]), np.array([0, -1.0, 0])
    imB, mB = section(np.array([0, 0, 1.0]), 48.0, e1b, e2b, SEC_ALL, (-20, 22, -9, 23), 14.0)
    # C：x=1 竖剖（USB 通道、扬声器前腔与出声缝、PCB 上柱）
    e1c, e2c = np.array([0, -1.0, 0]), np.array([0, 0, 1.0])
    imC, mC = section(np.array([1.0, 0, 0]), 1.0, e1c, e2c, SEC_ALL, (-16, 34, -2, 124), 8.0)
    # D：z=92 横剖（上端卡扣）
    imD, mD = section(np.array([0, 0, 1.0]), 92.0, e1b, e2b, SEC_ALL, (-20, 22, -4, 28), 14.0)
    sec_sheet('04-剖面.png', 'E1-A MD R1 · 剖面（Part.slice 真实截面）',
              '灰=前壳，黑=后盖，橙=键座，白=开关，绿=PCB，蓝=电池，橙棕=扬声器，紫=马达，红=麦克风硅胶套，银=螺钉。',
              [(imA, 'A：过 L/R 键中心竖剖（键叠层、后盖、底锁）'), (imC, 'C：x=1 竖剖（USB 通道、扬声器前腔、PCB 上柱）'),
               (imB, 'B：z=48 横剖（S 键、电池、侧壁止口）'), (imD, 'D：z=92 横剖（上端两侧卡扣）')], 4)
    print('04', round(time.time() - t0, 1), flush=True)

if want('05'):
    # 键机构细节：每个键三刀——过按杆、过两只卡脚、过一对止挡柱；s 沿键面外法线
    st = meta['stack']
    for key, fname in (('R', '05-前键机构.png'), ('S', '06-后键机构.png')):
        f_ = fr[key]; o = np.asarray(f_['o']); n = np.asarray(f_['n']); w = np.asarray(f_['w']); u = np.asarray(f_['u'])
        rot = key in ('V', 'S')
        lead_ax, short_ax = (w, u) if rot else (u, w)          # 卡脚方向、按杆短边方向
        sc = 55.0
        ex0, ex1 = float(-n @ o) - 1.2, float(-n @ o) + 13.0
        cuts = [
            ('过按杆中心（看压柱、空程、按杆）', lead_ax, 0.0, short_ax),
            ('过两只卡脚（看卡脚穿键座板 φ1.25 孔）', short_ax, 0.0, lead_ax),
            ('过一对止挡柱（看 0.30 止挡间隙）', (short_ax if not rot else short_ax), 2.9, lead_ax),
        ]
        panels = []
        for cap_txt, cut_n, off_, e2 in cuts:
            c0 = o + cut_n * off_
            im, mp = section(cut_n, float(cut_n @ c0), -n, e2, SEC_ALL, (ex0, ex1, float(e2 @ o) - 9.0, float(e2 @ o) + 9.0), sc)
            d = ImageDraw.Draw(im)
            for s_val, col_ in ((0.0, (200, 60, 40)), (st['S_STEM'], (200, 60, 40)), (st['S_POST'], (40, 90, 200)), (st['S_MF'], (40, 90, 200))):
                x, _ = mp(o + n * s_val)
                d.line([(x, 0), (x, im.height)], fill=col_, width=1)
            panels.append((im, cap_txt))
        legend = Image.new('RGB', (panels[0][0].width, panels[0][0].height), (250, 250, 248)); dl = ImageDraw.Draw(legend)
        rows = [('外表面（键帽面与壳面齐平）', 0.0), ('壳内壁 = 键帽翻边前面', st['S_CAP_IN']), ('翻边背面', st['S_FL']), ('压柱端', st['S_PL']),
                (f"按杆顶（空程 {P['gap']}）", st['S_STEM']), (f"止挡柱端（按下 {st['STOP']} 落到键座）", st['S_POST']),
                ('开关安装面 = 键座板前面', st['S_MF']), (f"键座板背面（板厚 {P['plate_t']}）", st['S_PB']),
                (f"卡脚剪后伸出（剪到 {P['sw']['lead_trim']}）", st['S_PB'] - P['sw']['lead_trim'])]
        dl.text((20, 20), '叠层（s，mm，沿键面外法线）', font=font(24, True), fill=(30, 30, 30))
        for i, (t_, v_) in enumerate(rows):
            dl.text((20, 70 + i * 40), f'{v_:>6.2f}   {t_}', font=font(21), fill=(50, 50, 50))
        y = 70 + len(rows) * 40 + 20
        for t_ in ['红线：外表面、按杆顶；蓝线：止挡柱端、安装面',
                   f"开关 SKHLAJA010：本体 6×3.5×3.5，按杆 3×1.5 高 0.8，",
                   f"  安装面上总高 4.3±0.2，行程 0.25，2.55 N；卡脚孔距 6.5",
                   '按下 0.05 碰按杆，0.30 开关走完行程、止挡柱落座，',
                   '开关不当止挡。', '首件：装好后用万用表试按，不按不响、按到底前咔一声导通；',
                   '开关矮的在开关下垫片，高的修短压柱（步骤见 07 图）。']:
            dl.text((20, y), t_, font=font(19), fill=(90, 90, 90)); y += 30
        panels.append((legend, ''))
        sheet(f'E1-A MD R1 · {"前键 L/R" if key == "R" else "后键 V/S"}机构（{key} 键，按 SKHLAJA010 实际尺寸）',
              '三刀剖面放大 55 px/mm：灰=壳，浅灰/深灰=键帽，白=开关，橙=键座板，银=螺钉，绿=PCB。',
              panels, 4, DR / fname, FOOT)
    print('05/06', round(time.time() - t0, 1), flush=True)


# ================================================================== 07 键模块装配（单个键模块沿自身法线展开 + 工作原理示意）
def frame_of(k):
    """build_meta 里的帧保留 5 位小数，重新正交化后再用。"""
    f_ = fr[k]; o = np.asarray(f_['o'], float); n = np.asarray(f_['n'], float); n /= np.linalg.norm(n)
    u = np.asarray(f_['u'], float); u -= (u @ n) * n; u /= np.linalg.norm(u)
    return Frame(o, u, np.cross(n, u), n)


def arrow(d, a, b, col=(200, 60, 40), w=3):
    d.line([a, b], fill=col, width=w)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for s_ in (-1, 1):
        d.line([b, (b[0] - 16 * math.cos(ang + s_ * 0.45), b[1] - 16 * math.sin(ang + s_ * 0.45))], fill=col, width=w)


def module_panel(key0, key1, shell, cap_names, sw_names, seat, screws, uv, eye_dir, labels, W7=1150, H7=1050, sc=17.0):
    """key0/key1：同一块键座上的两个键；uv=(u0,u1,w0,w1) 壳局部范围（key0 帧）；eye_dir 用 (u,w,n) 分量表示。"""
    f0, f1 = frame_of(key0), frame_of(key1)
    u0, u1, w0, w1 = uv
    S[shell + '局部'] = S[shell].common(box_local(f0, u0, u1, w0, w1, -6.6, 1.0))
    COL[shell + '局部'] = (150, 154, 160)              # 局部壳统一用浅灰，和深色键帽拉开对比
    EX = dict(cap=-8.0, sw=-17.0, seat=-28.0, scr=-39.0)
    items = [(shell + '局部', (0, 0, 0))] + [(c, f0.n * EX['cap']) for c in cap_names] + [(s_, f0.n * EX['sw']) for s_ in sw_names]
    items += [(seat, f0.n * EX['seat'])] + [(s_, f0.n * EX['scr']) for s_ in screws]
    wm = float((f1.o - f0.o) @ f0.w) / 2
    tgt = f0.p(0, wm, -18.0)
    e = eye_dir[0] * f0.u + eye_dir[1] * f0.w + eye_dir[2] * f0.n; e /= np.linalg.norm(e)
    im, cam = render(items, tgt + e * 400, tgt, sc, W7, H7)
    d = ImageDraw.Draw(im)
    # 装配方向：沿键面法线，从壳内往外
    for k_ in (f0, f1):
        a = proj(cam, k_.p(0, 0, EX['scr'] - 6)); b = proj(cam, k_.p(0, 0, -1.0))
        for i in range(0, 40):
            if i % 2 == 0:
                d.line([(a[0] + (b[0] - a[0]) * i / 40, a[1] + (b[1] - a[1]) * i / 40),
                        (a[0] + (b[0] - a[0]) * (i + 1) / 40, a[1] + (b[1] - a[1]) * (i + 1) / 40)], fill=(200, 60, 40), width=2)
    for p_, txt, dxy in labels(f0, f1, EX):
        label(d, cam, p_, txt, dxy, fs=21)
    return im


def state_panel(W7=1150, H7=1050):
    """工作原理示意（不按 / 碰按杆 / 按到底）：竖直方向的间隙放大画，数字是真实值。"""
    im = Image.new('RGB', (W7, H7), (250, 250, 248)); d = ImageDraw.Draw(im)
    sc = 22.0                     # px/mm（示意）
    G, ST = 0.5, 1.3              # 画出来的空程、止挡间隙（真实 0.05 / 0.30，放大画）
    cols = dict(wall=(150, 154, 160), cap=(205, 208, 214), sw=(238, 238, 230), stem=(110, 110, 116), seat=(232, 140, 50), lead=(175, 180, 188))

    def rect(x0, y0, x1, y1, c, ox, oy):
        d.rectangle([ox + x0 * sc, oy - y1 * sc, ox + x1 * sc, oy - y0 * sc], fill=c, outline=(30, 30, 30), width=2)

    def draw(ox, oy, press):
        # 坐标：x 横向（mm），y 沿键面外法线（mm，向上为外），外表面 y=0
        st_ = max(0.0, press - G)                                  # 按杆被压下的量
        rect(-6.2, -1.8, -5.15, 0, cols['wall'], ox, oy); rect(5.15, -1.8, 6.2, 0, cols['wall'], ox, oy)   # 壳壁（开口 10.3）
        y_ = -press
        rect(-5.0, y_ - 1.8, 5.0, y_, cols['cap'], ox, oy)              # 键帽本体
        rect(-6.0, y_ - 2.6, 6.0, y_ - 1.8, cols['cap'], ox, oy)        # 翻边
        rect(-1.2, y_ - 3.0, 1.2, y_ - 2.6, cols['cap'], ox, oy)        # 压柱
        mf = -3.0 - G - 4.3                                            # 键座板前面（示意）
        for sx in (-4.3, 4.3):
            rect(sx - 0.5, mf + ST + y_, sx + 0.5, y_ - 2.6, cols['cap'], ox, oy)   # 止挡柱
        rect(-3.0, mf, 3.0, mf + 2.9, cols['sw'], ox, oy)              # 开关本体（示意：按杆画长一些）
        rect(-1.5, mf + 2.9, 1.5, mf + 4.3 - st_, cols['stem'], ox, oy)  # 按杆
        rect(-5.8, mf - 1.6, 5.8, mf, cols['seat'], ox, oy)            # 键座板
        for sx in (-3.25, 3.25):
            rect(sx - 0.25, mf - 2.4, sx + 0.25, mf + 0.6, cols['lead'], ox, oy)   # 卡脚
        return mf, y_

    states = [(0.0, '① 不按'), (G, '② 按下 0.05'), (ST, '③ 按下 0.30（到底）')]
    for i, (pr, t_) in enumerate(states):
        ox = 170 + i * 385; oy = 150
        mf, y_ = draw(ox, oy, pr)
        d.text((ox - 150, 60), t_, font=font(26, True), fill=(30, 30, 30))
        if i == 0:
            yy = oy - (-3.0 - 0.0) * sc
            d.line([(ox + 1.6 * sc, yy), (ox + 6.4 * sc, yy)], fill=(200, 60, 40), width=1)
            d.text((ox + 6.6 * sc, yy - 26), '空 0.05', font=font(19), fill=(200, 60, 40))
            yy2 = oy - (mf + ST) * sc
            d.line([(ox + 4.9 * sc, yy2), (ox + 6.4 * sc, yy2)], fill=(40, 90, 200), width=1)
            d.text((ox + 6.6 * sc, yy2 - 6), '空 0.30', font=font(19), fill=(40, 90, 200))
        if i == 2:
            d.text((ox - 14, oy - (mf + 1.8) * sc - 16), '咔', font=font(26, True), fill=(200, 60, 40))
    for i, (pr, t_) in enumerate(states):
        if pr > 0:
            ox = 170 + i * 385
            arrow(d, (ox, 100), (ox, 146 + pr * sc), col=(60, 60, 60), w=3)
    y = 470
    lines = [
        ('键帽和开关之间没有任何连接：', True),
        ('  键帽只是「浮」在壳的开口里，靠开关按杆把它托住。', False),
        ('① 不按：键帽翻边贴在壳内壁上（翻边比开口大一圈，掉不出去）；', False),
        ('   压柱悬在按杆上方 0.05，不接触；四根止挡柱离键座板 0.30。', False),
        ('② 按下 0.05：压柱碰到按杆，开始推开关。', False),
        ('③ 按下 0.30：开关走完 0.25 行程「咔」一声导通，', False),
        ('   止挡柱同时顶到键座板——再用力也由键座和壳扛，压不坏开关。', False),
        ('松手：开关自带的弹簧（2.55 N）把按杆和键帽一起推回 ①。', False),
        ('', False),
        ('开关自己高 4.3±0.2，误差比 0.05 的空隙还大，', True),
        ('所以每颗键装好后都要试按一次、按需垫片或修压柱（见右图）。', True),
    ]
    for t_, b_ in lines:
        d.text((40, y), t_, font=font(22, b_), fill=(30, 30, 30) if b_ else (60, 60, 60)); y += 40
    d.text((40, H7 - 46), '示意图：竖直方向的空隙放大画，标注是真实尺寸（mm）。前键 L/R 与后键 V/S 同一套叠层。', font=font(18), fill=(120, 120, 120))
    return im


def check_panel(W7=1150, H7=1050):
    im = Image.new('RGB', (W7, H7), (250, 250, 248)); d = ImageDraw.Draw(im)
    y = 40
    blocks = [
        ('每颗键怎么确认能用（白模首件）', 28, True, (30, 30, 30)),
        ('1  装之前：卡尺量开关高 H（安装面到按杆顶，标准 4.3）', 23, True, (30, 30, 30)),
        ('   H < 4.22：开关底下垫 0.05–0.1 聚酰亚胺胶片（剪成 5.5×3.5，放在两只卡脚之间）', 20, False, (60, 60, 60)),
        ('   H > 4.38：用小锉把键帽压柱修短（H 减 4.30），压柱原长 0.4', 20, False, (60, 60, 60)),
        ('2  开关卡进键座 φ1.25 孔 → 键帽放进开口 → 键座用 M2×5 锁上', 23, True, (30, 30, 30)),
        ('   这一步先不剪脚、不焊线', 20, False, (60, 60, 60)),
        ('3  万用表打到通断档，表笔夹住开关两只卡脚，逐键试按：', 23, True, (30, 30, 30)),
        ('   不按就响                → 压柱再修 0.05', 20, False, (60, 60, 60)),
        ('   按到底不响、没有「咔」   → 开关底下再垫 0.05', 20, False, (60, 60, 60)),
        ('   垫了以后又变成不按就响   → 撤掉这层垫片，改为把键帽倒扣在砂纸上', 20, False, (60, 60, 60)),
        ('                              磨止挡柱 0.05（四根一起磨平）', 20, False, (60, 60, 60)),
        ('   不按不响、按下「咔」就响、松手不响 → 合格', 20, True, (30, 120, 60)),
        ('4  合格后拆下键座，卡脚剪到板背露 0.8，在板背焊 AWG30 线', 23, True, (30, 30, 30)),
        ('   烙铁一次 ≤2 秒，焊时按住开关；线贴着板背、从键座侧边引出', 20, False, (60, 60, 60)),
        ('   （线先焊再卡入做不到：焊点过不了 φ1.25 孔，也就没法再垫片）', 20, False, (60, 60, 60)),
        ('5  装回再试按一次，再把线焊到主板 B 面焊盘：', 23, True, (30, 30, 30)),
        ('   L→J5  R→J6  V→J7  S→J8；1 脚信号、2 脚地，开关两脚不分正负', 20, False, (60, 60, 60)),
        ('   J5/J6 正好在前键座背后，离键座板 2.7–3.5；键座 L 端外侧离板只有 0.6，', 20, False, (60, 60, 60)),
        ('   线从焊盘出来往 R 键（下端）方向走，从键座下端绕出，不压在 L 端背后', 20, False, (60, 60, 60)),
        ('   V/S 的线从板的两条长边绕到 B 面（板边离壳壁 1.6–2.5）', 20, False, (60, 60, 60)),
    ]
    for t_, fs, b_, c_ in blocks:
        d.text((40, y), t_, font=font(fs, b_), fill=c_); y += fs + (26 if b_ and fs > 22 else 18)
    d.text((40, H7 - 46), '记录填到 首件检查记录.csv 第 11–17 行；以上判断针对白模，量产要靠模具精度，不靠逐颗修。', font=font(18), fill=(120, 120, 120))
    return im


if want('07'):
    st = meta['stack']

    def lab_front(f0, f1, EX):           # f0 = R（下），f1 = L（上）
        return [
            (f1.p(-5.15, 4.0, -0.9), '壳上开口（键帽面和壳面齐平）', (-60, -150)),
            (f1.p(-6.0, -3.0, st['S_FL'] + 0.4) + f0.n * EX['cap'], '翻边：比开口大一圈，从里面挡住', (-170, -60)),
            (f0.p(0, 0, st['S_PL']) + f0.n * EX['cap'], '压柱：按下时压开关按杆', (-240, 40)),
            (f0.p(4.3, -2.9, st['S_POST']) + f0.n * EX['cap'], '止挡柱 ×4：到底时顶在键座板上', (-120, 230)),
            (f1.p(0, 0, st['S_STEM']) + f0.n * EX['sw'], '开关按杆（自带弹簧，松手自己弹回）', (60, -170)),
            (f0.p(3.25, 0, st['S_PB'] - 0.8) + f0.n * EX['sw'], '卡脚 ×2', (140, 110)),
            (f1.p(3.25, 0, st['S_MF']) + f0.n * EX['seat'], 'φ1.25 孔：卡脚插进来卡住', (110, -60)),
            (f0.p(0, -8.6, -5.95) + f0.n * EX['seat'], '螺钉耳', (-150, 90)),
            (f0.p(0, -8.6, -5.95), '壳上螺钉柱', (-200, -10)),
            (f0.p(0, -8.6, -7.45) + f0.n * EX['scr'], 'M2×5 ×2', (40, 90)),
        ]

    def lab_back(f0, f1, EX):            # f0 = S（下），f1 = V（上）
        return [
            (f1.p(6.15, 3.0, -0.9), '后盖开口', (80, -150)),
            (f1.p(0, 5.5, st['S_FL'] + 0.4) + f0.n * EX['cap'], '翻边（键帽外圈）', (40, -110)),
            (f0.p(0, 0, st['S_PL']) + f0.n * EX['cap'], '压柱', (-180, 60)),
            (f0.p(2.9, -4.3, st['S_POST']) + f0.n * EX['cap'], '止挡柱 ×4', (-160, 140)),
            (f1.p(0, 0, st['S_STEM']) + f0.n * EX['sw'], '开关竖放（卡脚上下排）', (90, -150)),
            (f1.p(0, 3.25, st['S_MF']) + f0.n * EX['seat'], 'φ1.25 孔', (140, -40)),
            (f0.p(7.0, 9.09, -7.45) + f0.n * EX['scr'], 'M2×5 ×2（两键之间左右各一）', (-30, 200)),
        ]

    pF = module_panel('R', 'L', 'ZHDM_E1A_001_前壳', ['ZHDM_E1A_010_键帽L', 'ZHDM_E1A_011_键帽R'], ['SW_L_SKHLAJA010', 'SW_R_SKHLAJA010'],
                      'ZHDM_E1A_020_前键座', ['M2x5_键座前_1', 'M2x5_键座前_2'], (-9.0, 9.0, -13.0, 27.0), (0.75, 0.12, -0.62), lab_front)
    pB = module_panel('S', 'V', 'ZHDM_E1A_002_后盖', ['ZHDM_E1A_012_键帽V', 'ZHDM_E1A_013_键帽S'], ['SW_V_SKHLAJA010', 'SW_S_SKHLAJA010'],
                      'ZHDM_E1A_021_后键座', ['M2x5_键座后_1', 'M2x5_键座后_2'], (-12.0, 12.0, -8.0, 25.0), (0.85, 0.12, -0.5), lab_back)
    sheet('E1-A MD R1 · 键模块：键帽怎么和开关配合、怎么装',
          '每个键 = 键帽 + SKHLAJA010 开关 + 键座板。键帽从壳里放进开口；开关卡在键座板上；键座板用两颗 M2×5 锁到壳上的柱子，把键帽关在里面。',
          [(pF, '前键 L/R 模块（从壳里面看，零件沿键面法线拉开；红虚线 = 装入方向）'),
           (pB, '后键 V/S 模块（装在后盖上，同样的结构）'),
           (state_panel(), '工作原理：按下时发生了什么'),
           (check_panel(), '装配与试按步骤')],
          2, DR / '07-键模块装配.png', FOOT + ' 键叠层与板厚无关，两种板厚通用此图。')
    print('07', round(time.time() - t0, 1), flush=True)

print('done', round(time.time() - t0, 1))
