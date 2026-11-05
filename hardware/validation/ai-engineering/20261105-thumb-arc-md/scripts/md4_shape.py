"""Thumb-Arc R4 实体：由 md4_form 的设计元素隐式形体取截面（身体水平、头部转向顶面）放样，再分件。
分件：白色主壳 / 灰色后壳（拇指弧为界）/ L、R 键（肩面键区，唇边以上）/ VOICE、DRAW 背键。"""
import sys, os, math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import numpy as np
import FreeCAD as App, Part
import md4_form as F
import md3_shape as M3                       # 复用已验证的通用函数（split_by_region、pebble、slit）
V = App.Vector
VARIANT = 'R4'
WALL = 1.6
BACK_KEY_PROUD = 0.35
NPT = 64
# 拇指弧（绕竖直内芯的极角，度）与背面分界
SEAM_TF = [(-12, 4), (0, 26), (12, 48), (28, 64), (45, 70), (60, 66), (72, 56), (82, 44), (88, 30), (96, 4), (106, -14), (140, -24)]
SEAM_TB = [(-12, 218), (140, 218)]
BACK_KEYS = {'VOICE': {'c': (14.0, 80.0), 'w': 15.2, 'h': 12.0}, 'DRAW': {'c': (11.2, 64.5), 'w': 14.4, 'h': 11.6}}
SPLIT_XY = [(12.6, 70.0), (12.6, 88.0), (14.0, 94.0), (16.4, 100.0), (19.6, 106.0), (23.4, 112.0), (28.0, 120.0)]


def lerp(tab, y):
    return float(np.interp(y, [a for a, _ in tab], [b for _, b in tab]))


def _wire(pts):
    c = Part.BSplineCurve(); c.interpolate(Points=[V(*p) for p in pts], PeriodicFlag=True)
    return Part.Wire(c.toShape())


def _slice(y, off, th):
    """水平截面：以该层内部点质心为极点，二分求各极角半径。"""
    xs = np.linspace(-25, 60, 86); zs = np.linspace(-30, 35, 66)
    X, Z = np.meshgrid(xs, zs)
    ins = F.field(X, np.full_like(X, y), Z) + off < 0
    if ins.sum() < 2:
        return None
    cx, cz = X[ins].mean(), Z[ins].mean()
    x0, z0 = F.P['xc'], F.P['zc']; F.P['xc'], F.P['zc'] = cx, cz
    r = F.section_radius(y, th, off)
    F.P['xc'], F.P['zc'] = x0, z0
    return np.stack([cx + r * np.cos(th), np.full_like(th, y), cz + r * np.sin(th)], -1), r


def body_solid(off=0.0):
    """外壳/内壁放样：使用转向截面平面族（间距随半径平滑变化），两端为极小平面收口。"""
    th = np.linspace(0, 2 * np.pi, NPT, endpoint=False)
    profs = []
    for (O, N, U, Wv) in F.section_planes(off=off, nth=NPT):
        r = F.plane_radius(O, U, Wv, th, off)
        if r.min() < 0.2:
            continue
        profs.append(_wire(O[None, :] + r[:, None] * (np.cos(th)[:, None] * U[None, :] + np.sin(th)[:, None] * Wv[None, :])))
    sol = Part.makeLoft(profs, True, False)
    if sol.Volume < 0:
        sol.reverse()
    return sol


def _seam_pt(y, ang_deg):
    r = F.section_radius(y, [math.radians(ang_deg)])[0]
    a = math.radians(ang_deg)
    return (F.P['xc'] + r * math.cos(a), F.P['zc'] + r * math.sin(a)), r


def grey_region(R=70.0, narc=24):
    ys = list(np.arange(-14.0, 128.0, 4.0))
    wires = []
    for y in ys:
        yy = min(max(y, -3.0), 104.0)
        tf = lerp(SEAM_TF, y); tb = lerp(SEAM_TB, y) - 360.0
        (pf, rf) = _seam_pt(yy, tf); (pb, rb) = _seam_pt(yy, tb)
        cx, cz = F.P['xc'], F.P['zc']
        dx, dz = pf[0] - pb[0], pf[1] - pb[1]; L = math.hypot(dx, dz) or 1; ux, uz = dx / L, dz / L
        pf = (pf[0] + ux * 3.0, pf[1] + uz * 3.0); pb = (pb[0] - ux * 3.0, pb[1] - uz * 3.0)
        pts = [V(pf[0], y, pf[1])]
        for i in range(narc):
            a = math.radians(tf + (tb - tf) * i / (narc - 1))
            pts.append(V(cx + R * math.cos(a), y, cz + R * math.sin(a)))
        pts.append(V(pb[0], y, pb[1]))
        wires.append(Part.makePolygon(pts + [pts[0]]))
    sol = Part.makeLoft(wires, True, False)
    if sol.Volume < 0:
        sol.reverse()
    return sol


def key_zone():
    xs = [(-25 + i * 2.0) for i in range(40)]
    pts = [V(x, F.P['lip_y0'] + F.P['lip_k'] * (x - F.P['xc']) ** 2, F.P['key_zb']) for x in xs]
    pts += [V(xs[-1], 170, F.P['key_zb']), V(xs[0], 170, F.P['key_zb'])]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, 70))


def build_shells(with_keys=True):
    outer = body_solid(0.0); inner = body_solid(WALL)
    shell = outer.cut(inner)
    region = grey_region()
    rest, grey = M3.split_by_region(shell, region)          # 区域外=白(含键区)，区域内=灰
    kz = key_zone()
    white, keys = M3.split_by_region(rest, kz)               # 键区从白色中分出（灰色优先）
    out = dict(outer=outer, inner=inner, tool=region, white=white, grey=grey, cap=Part.Shape(),
               _frag={'white': [round(q.Volume, 2) for q in white.Solids], 'grey': [round(q.Volume, 2) for q in grey.Solids]})
    if not with_keys:
        return out
    split = M3.slit_from_polyline(SPLIT_XY, 0.175, V(0, 0, 1), length=90.0, z0=0.0)
    poly = [V(x, y, -45) for (x, y) in SPLIT_XY] + [V(-80, SPLIT_XY[-1][1], -45), V(-80, SPLIT_XY[0][1], -45)]
    left = Part.Face(Part.makePolygon(poly + [poly[0]])).extrude(V(0, 0, 120))
    kL = keys.common(left).cut(split); kR = keys.cut(left).cut(split)
    out['key_L'] = max(kL.Solids, key=lambda q: q.Volume); out['key_R'] = max(kR.Solids, key=lambda q: q.Volume)
    out['visor_pieces'] = [[round(q.Volume, 1) for q in kL.Solids], [round(q.Volume, 1) for q in kR.Solids]]
    g = out['grey']
    for k, kd in BACK_KEYS.items():
        prism = M3.pebble(kd['c'], kd['w'], kd['h'], 5.0, 45.0)
        hole = M3.pebble(kd['c'], kd['w'], kd['h'], 5.0, 45.0, grow=0.15)
        out['key_' + k] = g.common(prism).translated(V(0, 0, -BACK_KEY_PROUD))
        g = g.cut(hole)
    out['grey'] = g
    return out
