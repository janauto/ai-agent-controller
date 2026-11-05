"""智慧呆脑 D1 实体：md5_form 隐式形体放样 + 纯几何刀具分件。
拇指弧 = 沿拇指视线拉伸的圆柱；背面包边 = 竖直半空间；脸 = 脸平面半空间；中缝 = 竖直平面。"""
import sys, os, math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import numpy as np
import FreeCAD as App, Part
import md5_form as F
import md3_shape as M3
from BOPTools import SplitAPI
V = App.Vector
VARIANT = 'D1'
WALL = 1.6
BACK_KEY_PROUD = 0.35
NPT = 64


def _wire(pts):
    c = Part.BSplineCurve(); c.interpolate(Points=[V(*p) for p in pts], PeriodicFlag=True)
    return Part.Wire(c.toShape())


def body_solid(off=0.0):
    """放样。若初次放样体积为负，则把所有截面点序反向后重放样（不能用 reverse() 翻转：壳朝向标记会使布尔失效）。"""
    th = np.linspace(0, 2 * np.pi, NPT, endpoint=False)
    rings = []; last_o = None
    for (O, N, U, Wv) in F.section_planes(off=off, nth=NPT, rend=3.0):
        r = F.plane_radius(O, U, Wv, th, off)
        if r.min() < 0.2:
            continue
        if rings and np.linalg.norm(O - last_o) < 0.8:          # 截面最小间距 0.8：避免放样极点爆炸
            continue
        last_o = O.copy()
        rings.append(O[None, :] + r[:, None] * (np.cos(th)[:, None] * U[None, :] + np.sin(th)[:, None] * Wv[None, :]))
    sol = Part.makeLoft([_wire(q) for q in rings], True, False)
    if sol.Volume < 0:
        sol = Part.makeLoft([_wire(q[::-1]) for q in rings], True, False)
    return sol


def halfspace(p0, n, size=90.0, around=(13.0, 56.0, 1.0)):
    """n 指向的一侧为实体；以零件中心在平面上的投影为中心、有限尺度（过大尺度会引起布尔容差失误）。"""
    n = np.asarray(n, float); n /= np.linalg.norm(n)
    a = np.cross(n, [0, 1.0, 0]) if abs(n[1]) < 0.9 else np.cross(n, [1.0, 0, 0]); a /= np.linalg.norm(a); b = np.cross(n, a)
    p0 = np.asarray(p0, float); q = np.asarray(around, float)
    c = q - n * ((q - p0) @ n)
    pts = [c + (sa * a + sb * b) * size for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = Part.Face(Part.makePolygon([V(*q) for q in pts] + [V(*pts[0])]))
    return f.extrude(V(*(n * size * 1.2)))


def lens_cylinder():
    v, e1, e2, c2, R = F.arc_circle()
    centre = e1 * c2[0] + e2 * c2[1] - v * 200.0
    return Part.makeCylinder(R, 400.0, V(*centre), V(*v))


def grey_region():
    a0, n = F.rim_plane()
    return halfspace(a0, n).fuse(lens_cylinder()).removeSplitter()


def plane_face(p0, n, size=95.0, around=(13.0, 70.0, 5.0)):
    n = np.asarray(n, float); n /= np.linalg.norm(n)
    a = np.cross(n, [0, 1.0, 0]) if abs(n[1]) < 0.9 else np.cross(n, [1.0, 0, 0]); a /= np.linalg.norm(a); b = np.cross(n, a)
    q = np.asarray(around, float); c = q - n * ((q - np.asarray(p0, float)) @ n)
    pts = [c + (sa * a + sb * b) * size for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return Part.Face(Part.makePolygon([V(*p) for p in pts] + [V(*pts[0])]))


def split_by_planes(shape, planes, side_fn):
    """用平面剖分（slice，不做求差），按每块内部采样点的 side_fn 投票归类。返回 {标签: [solids]}。"""
    res = SplitAPI.slice(shape, [plane_face(p0, n) for p0, n in planes], 'Split')
    out = {}
    for q in res.Solids:
        votes = {}
        for F_ in q.Faces:
            u0, u1, v0, v1 = F_.ParameterRange; area = F_.Area
            for (fu, fv) in ((0.5, 0.5), (0.3, 0.6), (0.7, 0.4), (0.25, 0.25), (0.75, 0.75)):
                u = u0 + (u1 - u0) * fu; v = v0 + (v1 - v0) * fv
                pt = F_.valueAt(u, v)
                if not F_.isInside(pt, 1e-4, True):
                    continue
                pin = pt - F_.normalAt(u, v) * 0.3
                if not q.isInside(pin, 1e-4, False):
                    continue
                lab = side_fn(np.array([pin.x, pin.y, pin.z]))
                votes[lab] = votes.get(lab, 0.0) + area
        lab = max(votes, key=votes.get) if votes else None
        out.setdefault(lab, []).append(q)
    return out


def build_shells(with_keys=True):
    outer = body_solid(0.0); inner = body_solid(WALL)
    shell = outer.cut(inner)
    region = grey_region()
    rest, grey = M3.split_by_region(shell, region)
    fn = np.array(F.P['face_n'], float); fn /= np.linalg.norm(fn); fp = np.array(F.P['face_p'], float)
    parts = split_by_planes(rest, [(fp, fn)], lambda p: 'key' if (p - fp) @ fn > 0 else 'white')
    def comp(lst):
        lst = sorted(lst or [], key=lambda q: -q.Volume)
        return lst[0] if len(lst) == 1 else (Part.makeCompound(lst) if lst else Part.Shape())
    white, keys = comp(parts.get('white')), comp(parts.get('key'))
    out = dict(outer=outer, inner=inner, tool=region, white=white, grey=grey, cap=Part.Shape(),
               _frag={'white': [round(q.Volume, 2) for q in white.Solids], 'grey': [round(q.Volume, 2) for q in grey.Solids],
                      'keys': [round(q.Volume, 2) for q in keys.Solids]})
    if not with_keys:
        return out
    s0, sn = F.split_plane()
    gap = 0.175
    lr = split_by_planes(keys, [(s0 - sn * gap, sn), (s0 + sn * gap, sn)],
                         lambda p: 'L' if (p - s0) @ sn < -gap else ('R' if (p - s0) @ sn > gap else 'gap'))
    kL = Part.makeCompound(lr.get('L', [])); kR = Part.makeCompound(lr.get('R', []))
    out['key_L'] = max(kL.Solids, key=lambda q: q.Volume); out['key_R'] = max(kR.Solids, key=lambda q: q.Volume)
    out['visor_pieces'] = [[round(q.Volume, 1) for q in kL.Solids], [round(q.Volume, 1) for q in kR.Solids]]
    g = out['grey']
    for k, (kx, ky, hw, hh) in F.P['back_keys'].items():
        prism = M3.pebble((kx, ky), 2 * hw, 2 * hh, 5.0, 45.0)
        hole = M3.pebble((kx, ky), 2 * hw, 2 * hh, 5.0, 45.0, grow=0.15)
        out['key_' + k] = g.common(prism).translated(V(0, 0, -BACK_KEY_PROUD))
        g = g.cut(hole)
    out['grey'] = g
    return out
