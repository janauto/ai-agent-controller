"""第一版外形不动：头顶 L/R 保持原样；V、S 从正面（前壳）挪到背面（后壳，−Z）；正面原来的 V/S 开口补平。
用户 2026-11-18：「这个圈起来的按键放在背面，台面上的按键不变」。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python v03_layout2.py → out/v03/新键位方案-背键.png、新键位-背键.json
深度数字取自 v03_back_depth.py（out/v03/背面深度.json）。
"""
import sys, json, numpy as np
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD  # noqa: F401,E402
import Mesh     # noqa: E402
from v03_views import MESH, PR, OUT, render, font   # noqa: E402
from v03_back_depth import depth, need              # noqa: E402
from PIL import Image, ImageDraw                    # noqa: E402

RE = Mesh.Mesh(str(PR / 'REAR_SHELL.stl'))
KEY = dict(w=9.0, h=10.0, t=1.2)                     # 背键露出面：沿 X 9、沿 Y 10


def hit(x, y):
    h = RE.nearestFacetOnRay((x, y, -60.0), (0.0, 0.0, 1.0))
    return np.array(min(h.values(), key=lambda p: p[2]), float)


def surf(x, y, e=1.5):
    c = hit(x, y)
    tx = hit(x + e, y) - hit(x - e, y); ty = hit(x, y + e) - hit(x, y - e)
    n = np.cross(tx, ty); n = n if n[2] < 0 else -n
    return c, n / np.linalg.norm(n)


def key_mesh(c, n, col):
    w = np.array([0.0, 1.0, 0.0]); w -= (w @ n) * n; w /= np.linalg.norm(w)
    u = np.cross(w, n); hu, hw, t = KEY['w'] / 2, KEY['h'] / 2, KEY['t']
    P = [c + su * hu * u + sw * hw * w + sn * t * n for sn in (0.0, 1.0) for sw in (-1, 1) for su in (-1, 1)]
    F = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    V = np.array([P[i] for f in F for i in f]); return V, np.arange(len(V)).reshape(-1, 3), np.tile(col, (len(F), 1))


POS = dict(V=(0.0, 58.0), S=(1.0, 41.0))
keys = {}
for nm, (x, y) in POS.items():
    c, n = surf(x, y)
    z0, d, who = depth(x, y)
    keys[nm] = dict(center=[round(float(v), 2) for v in c], normal=[round(float(v), 3) for v in n], depth=d, depth_limit=who,
                    fits_trimmed=d >= need['剪脚'], fits_untrimmed=d >= need['不剪'])
    MESH['NEW_' + nm] = key_mesh(c, n, (64, 66, 70))
keys['_need'] = need
(OUT / '新键位-背键.json').write_text(json.dumps(keys, ensure_ascii=False, indent=1))
print(json.dumps(keys, ensure_ascii=False))

names = [n for n in ('FRONT_SHELL', 'REAR_SHELL', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK', 'NEW_V', 'NEW_S') if n in MESH]
tgt = np.array([0, 60, -2]); D = 400; sc = 4.6; W, H = 560, 640
views = [('背面（后壳，-Z）', (0, 60, -D)), ('3/4：背面偏侧', (D * 0.55, 60 + D * 0.2, -D * 0.8)), ('侧面', (D, 60, 0)), ('正面：V、S 原开口补平', (0, 60, D))]
sheet = Image.new('RGB', (W * 4, H + 260), (246, 244, 240)); d = ImageDraw.Draw(sheet)
d.text((20, 18), '第一版外形不动：头顶 L/R 不变，V、S 挪到背面', font=font(30, True), fill=(30, 30, 30))
d.text((20, 62), '橙色 = 头顶 L/R（原样）；深灰 = 背面的 V（上）、S（下）；正面原来 V、S 的两个开口改模型时补平（图上还是现状）。', font=font(21), fill=(80, 80, 80))
for i, (lab, eye) in enumerate(views):
    im, cam = render(names, eye, tgt, (0, 1, 0), sc, W, H)
    sheet.paste(im, (i * W, 100)); d.text((i * W + 14, 100 + H + 4), lab, font=font(22), fill=(60, 60, 60))
V_, S_ = keys['V'], keys['S']
d.text((20, 100 + H + 50), f"V 中心 Y{POS['V'][1]:.0f}、S 中心 Y{POS['S'][1]:.0f}，相距 {POS['V'][1] - POS['S'][1]:.0f}（约一个手指宽）；露出面约 {KEY['h']:.0f}×{KEY['w']:.0f}。"
       f"S 下面是扬声器（Y22–36），V 上面是中间那根螺钉柱（Y75）。", font=font(21), fill=(60, 60, 60))
d.text((20, 100 + H + 86), f"背面里面能用的深度：S {S_['depth']}（够，脚不剪也够）；V {V_['depth']}（卡在主板背面 {V_['depth_limit']}）。"
       f"需要：剪过脚 {need['剪脚']:.1f}、脚没剪 {need['不剪']:.1f}。", font=font(21), fill=(170, 70, 30))
d.text((20, 100 + H + 122), 'V 能不能放这么高，取决于你焊好的开关脚剪没剪、焊点有多大。示意图，未建模、未实握；焊点 φ1.6、线 φ1.4 是假设值。',
       font=font(19), fill=(120, 120, 120))
sheet.save(OUT / '新键位方案-背键.png'); print('ok')
