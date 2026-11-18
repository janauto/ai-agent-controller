"""第一版外形不动，只改键位：L/R 从头顶挪到拇指侧（+X）颈部，头顶两个键孔补平；V（食指扳机）、S（中指）位置不变。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python v03_layout.py → out/v03/新键位方案.png、out/v03/新键位.json
键位用射线在前壳 STL 上找外表面点和法线；天线距离按 layout-v03.json 的天线保守体（18×6.5×1.0，中心 (0,100.05,-5.7)）算。
"""
import sys, json, numpy as np
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')   # FreeCAD 自带 Python 要手动加库路径
import FreeCAD  # noqa: F401,E402
import Mesh     # noqa: E402
from FreeCAD import Vector as Vc
from v03_views import MESH, PR, OUT, render, font, stl
from PIL import Image, ImageDraw

FR = Mesh.Mesh(str(PR / 'FRONT_SHELL.stl'))
ANT_C, ANT_H = np.array([0, 100.05, -5.7]), np.array([9.0, 3.25, 0.5])
KEY = dict(w=8.0, h=10.0, t=1.2)            # 键帽露出面：沿 Z 8、沿 Y 10


def hit(y, z):
    (fi, p), = FR.nearestFacetOnRay((40.0, y, z), (-1.0, 0.0, 0.0)).items()
    return np.array(p, float)


def surf(y, z, e=1.5):
    """外表面点 + 用邻近四点差分求的法线（单个三角面法线太噪）。"""
    c = hit(y, z)
    ty = hit(y + e, z) - hit(y - e, z); tz = hit(y, z + e) - hit(y, z - e)
    n = np.cross(ty, tz); n = n if n[0] > 0 else -n
    return c, n / np.linalg.norm(n)


def box_dist(p):
    d = np.maximum(np.abs(p - ANT_C) - ANT_H, 0.0)
    return float(np.linalg.norm(d))


def key_mesh(c, n, col):
    w = np.array([0.0, 1.0, 0.0]); w -= (w @ n) * n; w /= np.linalg.norm(w)
    u = np.cross(w, n)
    hu, hw, t = KEY['w'] / 2, KEY['h'] / 2, KEY['t']
    P = [c + su * hu * u + sw * hw * w + sn * t * n for sn in (0.0, 1.0) for sw in (-1, 1) for su in (-1, 1)]
    F = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    V = np.array([P[i] for f in F for i in f]); T = np.arange(len(V)).reshape(-1, 3)
    return V, T, np.tile(col, (len(T), 1))


keys = {}
for nm, (y, z) in dict(L=(77.0, 3.4), R=(64.0, 3.4)).items():
    c, n = surf(y, z)
    # 开关在键面以内约 3–7.4 处（键帽 + 压柱 + 开关），取最靠天线的点算距离
    sw_pts = [c - n * s + np.array([0, dy, dz]) for s in (3.0, 7.4) for dy in (-3.0, 3.0) for dz in (-1.75, 1.75)]
    keys[nm] = dict(center=[round(float(v), 2) for v in c], normal=[round(float(v), 3) for v in n],
                    face_from_side_deg=round(float(np.degrees(np.arctan2(n[2], n[0]))), 1),
                    antenna_dist_cap=round(box_dist(c), 1), antenna_dist_switch=round(min(box_dist(p) for p in sw_pts), 1))
    MESH['NEW_' + nm] = key_mesh(c, n, (64, 66, 70))
for k in ('KEY_L', 'KEY_R', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK'):
    if k in MESH:
        V, T, C = MESH[k]; MESH[k] = (V, T, np.tile((214, 210, 202), (len(T), 1)))   # 顶键补平：画成壳色


def top_cover():
    """头顶补平示意：取两半壳朝上的顶面点，拟合平面，按凸包铺一层薄盖（壳色）。"""
    pts = []
    for nm in ('FRONT_SHELL', 'REAR_SHELL'):
        V, T, _ = MESH[nm]
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        n = np.cross(b - a, c - a); ln = np.linalg.norm(n, axis=1); n = n / np.maximum(ln, 1e-12)[:, None]
        m = (np.abs(n[:, 1]) > 0.95) & (a[:, 1] > 100)
        pts.append(np.vstack([a[m], b[m], c[m]]))
    P = np.vstack(pts)
    A = np.c_[P[:, 0], P[:, 2], np.ones(len(P))]
    k, *_ = np.linalg.lstsq(A, P[:, 1], rcond=None)          # y = k0·x + k1·z + k2
    xz = P[:, [0, 2]]
    ang = np.arctan2(xz[:, 1] - xz[:, 1].mean(), xz[:, 0] - xz[:, 0].mean())
    hull = []
    for a0 in np.linspace(-np.pi, np.pi, 72, endpoint=False):
        sel = np.abs(np.angle(np.exp(1j * (ang - a0)))) < np.pi / 72
        if sel.any():
            q = xz[sel]; hull.append(q[np.argmax(np.linalg.norm(q - xz.mean(0), axis=1))])
    hull = np.array(hull); c0 = xz.mean(0)
    hull = c0 + (hull - c0) * 0.985
    lift = float(np.max(P[:, 1] - (k[0] * P[:, 0] + k[1] * P[:, 2] + k[2])))   # 键孔里的台阶会把拟合面拉低，抬到最高的顶面点
    yy = lambda x, z: k[0] * x + k[1] * z + k[2] + lift + 0.05
    V = []
    for i in range(len(hull)):
        for q in (c0, hull[i], hull[(i + 1) % len(hull)]):
            V.append([q[0], yy(q[0], q[1]), q[1]])
    V = np.array(V); T = np.arange(len(V)).reshape(-1, 3)
    return V, T, np.tile((222, 218, 210), (len(T), 1))


(OUT / '新键位.json').write_text(json.dumps(keys, ensure_ascii=False, indent=1))
print(json.dumps(keys, ensure_ascii=False))

names = ['FRONT_SHELL', 'REAR_SHELL', 'KEY_L', 'KEY_R', 'KEY_V_CAP', 'KEY_S_CAP', 'KEY_V', 'KEY_S', 'NEW_L', 'NEW_R']
names = [n for n in names if n in MESH]
tgt = np.array([0, 60, 0]); D = 400; sc = 4.6; W, H = 560, 640
views = [('拇指侧（+X）', (D, 60, 0)), ('3/4：拇指侧偏前', (D * 0.72, 60 + D * 0.25, D * 0.62)), ('手指侧（+Z）', (0, 60, D)), ('顶面：这两个旧键孔改模型时补平', (0.01, 60 + D, 0.01))]
sheet = Image.new('RGB', (W * 4, H + 250), (246, 244, 240)); d = ImageDraw.Draw(sheet)
d.text((20, 18), '第一版外形不动，只改键位：L/R 从头顶挪到拇指侧颈部', font=font(30, True), fill=(30, 30, 30))
d.text((20, 62), '深灰 = 新的 L（上）/ R（下）；橙色 V（食指扳机）、S（中指）不动；头顶两个旧键孔改模型时补平（图上还是现状），顶面只剩平顶。', font=font(21), fill=(80, 80, 80))
for i, (lab, eye) in enumerate(views):
    up = (0, 0, 1) if lab.startswith('顶面') else (0, 1, 0)
    im, cam = render(names, eye, tgt, up, sc, W, H)
    sheet.paste(im, (i * W, 100)); d.text((i * W + 14, 100 + H + 4), lab, font=font(22), fill=(60, 60, 60))
L, R = keys['L'], keys['R']
d.text((20, 100 + H + 50), f"L 中心 Y{L['center'][1]:.0f}、R 中心 Y{R['center'][1]:.0f}，上下相距 13；键面从侧面朝前转 {L['face_from_side_deg']:.0f}° / {R['face_from_side_deg']:.0f}°；露出面约 {KEY['h']:.0f}×{KEY['w']:.0f}（第一版顶键约 24×19，侧面放不下那么大）。",
       font=font(21), fill=(60, 60, 60))
d.text((20, 100 + H + 86), f"离天线（保守体）：L 开关 {L['antenna_dist_switch']} / R 开关 {R['antenna_dist_switch']}，要求 ≥15；主板 J5/J6 焊盘就在这一侧 Y 69–78，线最短。",
       font=font(21), fill=(60, 60, 60))
d.text((20, 100 + H + 122), '键帽在前壳上、分模线（Z=0）以上，不跨缝。开关朝里装在侧推式键座里（带线也能装），键座和走线等你选好再细化。示意，未建模、未实握。',
       font=font(19), fill=(120, 120, 120))
sheet.save(OUT / '新键位方案.png'); print('ok')
