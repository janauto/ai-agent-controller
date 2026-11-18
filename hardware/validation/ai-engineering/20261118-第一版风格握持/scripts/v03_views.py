"""第一版（PACK V0.3）打印件多视图：外壳 + 现有键位，用来定新的按键布局。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python v03_views.py → out/v03/第一版现状多视图.png
STL 在主检出目录 hardware/validation/ai-engineering/20261029-pack-v03-printable/print/（不进 Git）。
坐标（V0.3）：Y 沿长轴向上，+Z 手指侧（前壳），−Z 掌心侧（后壳）。
"""
import sys, pathlib, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'out' / 'v03'; OUT.mkdir(parents=True, exist_ok=True)
MAIN = pathlib.Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘')
PR = MAIN / 'hardware/validation/ai-engineering/20261029-pack-v03-printable/print'
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'
font = lambda s, b=False: ImageFont.truetype(FONT, s, index=1 if b else 0)


def stl(path):
    b = path.read_bytes()
    if b[:5] == b'solid' and b'facet' in b[:300]:
        pts = [list(map(float, l.split()[1:4])) for l in b.decode(errors='ignore').splitlines() if l.strip().startswith('vertex')]
        V = np.array(pts)
    else:
        n = struct.unpack('<I', b[80:84])[0]
        a = np.frombuffer(b[84:84 + n * 50], dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]))
        V = a['v'].reshape(-1, 3).astype(float)
    return V, np.arange(len(V)).reshape(-1, 3)


PARTS = {'FRONT_SHELL': (214, 210, 202), 'REAR_SHELL': (196, 192, 184), 'MAIN_PCB': (40, 110, 70)}
KEYS = {n: (220, 90, 40) for n in ('KEY_L', 'KEY_R', 'KEY_V', 'KEY_S', 'KEY_V_CAP', 'KEY_S_CAP', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK')}
MESH = {}
for n, c in {**PARTS, **KEYS}.items():
    p = PR / f'{n}.stl'
    if p.exists():
        V, T = stl(p); MESH[n] = (V, T, np.tile(c, (len(T), 1)))


def look(eye, target, up):
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    return r, u, f


def render(names, eye, target, up, scale, W, H, alpha_shell=False):
    eye = np.asarray(eye, float); tgt = np.asarray(target, float)
    r, u, f = look(eye, tgt, np.asarray(up, float))
    zb = np.full((H, W), np.inf); img = np.full((H, W, 3), (246, 244, 240), float)
    idb = np.full((H, W), -1, int); nb = np.zeros((H, W, 3))
    L = np.array([-0.4, 0.6, 0.7]); L /= np.linalg.norm(L)
    for idx, n in enumerate(names):
        Vv, T, C = MESH[n]
        q = Vv - tgt; sx = W / 2 + (q @ r) * scale; sy = H / 2 - (q @ u) * scale; dz = (Vv - eye) @ f
        a, b, c = Vv[T[:, 0]], Vv[T[:, 1]], Vv[T[:, 2]]
        nrm = np.cross(b - a, c - a); ln = np.linalg.norm(nrm, axis=1); ok = ln > 1e-12; nrm[ok] /= ln[ok, None]
        nrm[(nrm @ f) > 0] *= -1
        shade = 0.45 + 0.55 * np.clip(nrm @ L, 0, 1) + 0.1 * np.clip(nrm @ -f, 0, 1)
        X = sx[T]; Y = sy[T]; Z = dz[T]
        x0 = np.clip(np.floor(X.min(1)).astype(int), 0, W - 1); x1 = np.clip(np.ceil(X.max(1)).astype(int), 0, W - 1)
        y0 = np.clip(np.floor(Y.min(1)).astype(int), 0, H - 1); y1 = np.clip(np.ceil(Y.max(1)).astype(int), 0, H - 1)
        for i in np.where(ok & (x1 >= x0) & (y1 >= y0))[0]:
            PX, PY = np.meshgrid(np.arange(x0[i], x1[i] + 1) + 0.5, np.arange(y0[i], y1[i] + 1) + 0.5)
            (ax_, bx_, cx_), (ay_, by_, cy_) = X[i], Y[i]
            den = (by_ - cy_) * (ax_ - cx_) + (cx_ - bx_) * (ay_ - cy_)
            if abs(den) < 1e-12:
                continue
            w0 = ((by_ - cy_) * (PX - cx_) + (cx_ - bx_) * (PY - cy_)) / den
            w1 = ((cy_ - ay_) * (PX - cx_) + (ax_ - cx_) * (PY - cy_)) / den
            w2 = 1 - w0 - w1; m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any():
                continue
            z = w0 * Z[i, 0] + w1 * Z[i, 1] + w2 * Z[i, 2]
            sub = zb[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1]; upd = m & (z < sub)
            if upd.any():
                sub[upd] = z[upd]
                img[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][upd] = np.clip(C[i] * shade[i], 0, 255)
                idb[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][upd] = idx
                nb[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][upd] = nrm[i]
    edge = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (1, 0)):
        a_ = idb[:H - dy, :W - dx]; b_ = idb[dy:, dx:]
        e = (a_ != b_) | (np.abs(np.nan_to_num(zb[:H - dy, :W - dx] - zb[dy:, dx:], posinf=99, neginf=99)) > 1.5) | \
            (((nb[:H - dy, :W - dx] * nb[dy:, dx:]).sum(-1) < 0.80) & (a_ >= 0))
        edge[:H - dy, :W - dx] |= e
    img[edge] *= 0.4
    return Image.fromarray(img.astype(np.uint8)), (eye, r, u, f, tgt, scale, W, H)


if __name__ == '__main__':
    tgt = (0, 58, 0); D = 400; sc = 4.2; W, H = 520, 600
    names = [n for n in ('FRONT_SHELL', 'REAR_SHELL') if n in MESH] + [n for n in KEYS if n in MESH]
    views = [('手指侧（+Z，前壳）', (0, 58, D), (0, 1, 0)), ('左侧（−X）', (-D, 58, 0), (0, 1, 0)), ('掌心侧（−Z，后壳）', (0, 58, -D), (0, 1, 0)),
             ('右侧（+X）', (D, 58, 0), (0, 1, 0)), ('顶面（+Y）', (0, 58 + D, 0.01), (0, 0, 1)), ('3/4（手指侧、左上）', (-D * 0.6, 58 + D * 0.45, D * 0.65), (0, 1, 0))]
    sheet = Image.new('RGB', (W * 3, (H + 40) * 2 + 80), (246, 244, 240)); d = ImageDraw.Draw(sheet)
    d.text((20, 20), '第一版（PACK V0.3）现状：外壳 + 现在的四个键（橙色）', font=font(30, True), fill=(30, 30, 30))
    for i, (lab, eye, up) in enumerate(views):
        im, _ = render(names, eye, tgt, up, sc, W, H)
        x0, y0 = (i % 3) * W, 80 + (i // 3) * (H + 40)
        sheet.paste(im, (x0, y0)); d.text((x0 + 14, y0 + H + 6), lab, font=font(22), fill=(60, 60, 60))
        print(lab, flush=True)
    sheet.save(OUT / '第一版现状多视图.png'); print('ok')
