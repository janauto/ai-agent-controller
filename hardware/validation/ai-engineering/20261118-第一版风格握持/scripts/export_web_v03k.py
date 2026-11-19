"""V0.3K 试装动画网页的网格导出：给 scripts/v03k_assembly_web.html 用。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python export_web_v03k.py
只读 out/md/BT1.6 的 FCStd 和 build_report.json（打印件两种板厚相同），输出 out/web/v03k_mesh.json，
再由 build_web_v03k.py 嵌进单文件 HTML。

坐标：整机装配坐标（Y 沿长轴朝头部，+Z 前壳/手指侧，−Z 后壳/掌心侧），单位 mm，Int16 量化（步长 Q）。
每个零件导出整件 full，和剖开一半的 sec（只留 x ≤ 0 一侧，剖面是 CAD 求交得到的真实截面；整件都在 x > 0 的为 null）。
开关不用 CAD 里的「沾锡包络」，按目录外形重画：本体 6×3.5×3.5、按杆 3×1.5×0.8、两只细引脚；按杆单独一件才能动。
走线只导出折点（build_report 的 wire_paths），网页按折点实时画，零件移动时线跟着走。
"""
from pathlib import Path
import sys, json, base64
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as App   # noqa: E402
import Part             # noqa: E402
import numpy as np      # noqa: E402

V = App.Vector
HERE = Path(__file__).resolve().parent
TASK = HERE.parent
SRC = TASK / 'out' / 'md' / 'BT1.6'
OUT = TASK / 'out' / 'web'
OUT.mkdir(parents=True, exist_ok=True)
rep = json.loads((SRC / 'build_report.json').read_text())
doc = App.openDocument(str(SRC / 'PACK_V03K_BT1.6.FCStd'))
S = {o.Name: o.Shape.copy() for o in doc.Objects if o.TypeId == 'Part::Feature'}
App.closeDocument(doc.Name)
ST = rep['stack']; PT = ST['PT']
Q = 0.004
HALF = Part.makeBox(200, 300, 200, V(-200, -100, -100))       # x ≤ 0


def mesh(shape, tol):
    pts, tris = shape.tessellate(tol)
    p = np.array([[v.x, v.y, v.z] for v in pts], float)
    t = np.array(tris, np.int64).reshape(-1, 3)
    if len(t):
        a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
        if np.einsum('ij,ij->i', a, np.cross(b, c)).sum() < 0:
            t = t[:, [0, 2, 1]]
    qi = np.round(p / Q).astype(np.int16)
    assert np.abs(p).max() < 32000 * Q, np.abs(p).max()
    big = len(p) > 65535
    idx = t.astype(np.uint32 if big else np.uint16)
    return dict(p=base64.b64encode(qi.tobytes()).decode(), i=base64.b64encode(idx.tobytes()).decode(), v=int(len(p)), t=int(len(t)), i32=big)


def two(shape, tol):
    bb = shape.BoundBox
    if bb.XMax <= 1e-6:
        return dict(full=mesh(shape, tol), sec='same')
    out = dict(full=mesh(shape, tol), sec=None)
    if bb.XMin < -1e-6:
        c = shape.common(HALF)
        if c.Volume > 1e-6:
            out['sec'] = mesh(c, tol)
    return out


class Fr:
    def __init__(self, d):
        self.o, self.u, self.w, self.n = (np.asarray(d[k], float) for k in 'ouwn')

    def p(self, uu, ww, ss):
        return self.o + uu * self.u + ww * self.w + ss * self.n

    def box(self, u0, u1, w0, w1, s0, s1):
        b = Part.makeBox(u1 - u0, w1 - w0, s1 - s0, V(u0, w0, s0))
        m = App.Matrix(*self.u.tolist(), 0, *self.w.tolist(), 0, *self.n.tolist(), 0, 0, 0, 0, 1)
        m = App.Matrix(self.u[0], self.w[0], self.n[0], self.o[0], self.u[1], self.w[1], self.n[1], self.o[1],
                       self.u[2], self.w[2], self.n[2], self.o[2], 0, 0, 0, 1)
        b = b.copy(); b.transformShape(m); return b


KEYS = {}
for k in ('V', 'S'):
    f = Fr(rep['back_keys'][k]); smf = ST['S_MF']
    opn = f.w if k == 'V' else -f.w
    KEYS[k] = dict(fr=f, smf=smf, open=opn, tip_s=smf - PT - 0.8 if k == 'V' else smf - 3.5)   # V 的脚要剪到板背露 0.8
for k in ('L', 'R'):
    d = rep['top_keys']['KEY_' + k]; f = Fr(d); smf = d['n_mf']
    KEYS[k] = dict(fr=f, smf=smf, open=f.w, tip_s=smf - 3.5)

parts = {}
TOL = dict(REAR_SHELL=0.06, FRONT_SHELL=0.06, MAIN_PARTS=0.04, BAT=0.05, SPK=0.05, MOTOR=0.03, BAT_TRAY=0.03, MAIN_PCB=0.03)
NAMES = ['REAR_SHELL', 'FRONT_SHELL', 'MAIN_PCB', 'MAIN_PARTS', 'PAD_JOINTS', 'BAT', 'SPK', 'SPK_GASKET', 'MOTOR', 'BAT_TRAY',
         'MIC_DUCT_LOWER', 'MIC_DUCT_UPPER', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK', 'KEY_V_BACK', 'KEY_S_BACK', 'SEAT_V', 'SEAT_S',
         'M2x5_V_1', 'M2x5_V_2', 'M2x5_S_1', 'M2x5_S_2', 'PCB_SCREW_1', 'PCB_SCREW_2', 'PCB_SCREW_3',
         'CASE_SCREW_1', 'CASE_SCREW_2', 'CASE_SCREW_3', 'CASE_SCREW_4', 'RF_ANTENNA']
for nm in NAMES:
    parts[nm] = two(S[nm], TOL.get(nm, 0.012))
    print(nm, parts[nm]['full']['t'], flush=True)

keys = {}
for k, K in KEYS.items():
    f, smf = K['fr'], K['smf']
    body = f.box(-3, 3, -1.75, 1.75, smf, smf + 3.5)
    leads = [f.box(sg * 3.25 - 0.25, sg * 3.25 + 0.25, -0.4, 0.4, K['tip_s'], smf + 1.0) for sg in (-1, 1)]
    sw = body.fuse(leads[0]).fuse(leads[1]).removeSplitter()
    stem = f.box(-1.5, 1.5, -0.75, 0.75, smf + 3.5 - 0.01, smf + 4.3)
    tips = [f.p(sg * 3.25, 0, K['tip_s'] + 0.3) for sg in (-1, 1)]
    solder = Part.makeSphere(0.9, V(*tips[0])).fuse(Part.makeSphere(0.9, V(*tips[1])))
    parts['SWB_' + k] = two(sw, 0.004)
    parts['STEM_' + k] = two(stem, 0.004)
    parts['SOLDER_' + k] = two(solder, 0.02)
    keys[k] = dict(o=f.o.round(4).tolist(), u=f.u.round(4).tolist(), w=f.w.round(4).tolist(), n=f.n.round(4).tolist(),
                   smf=smf, open=np.round(K['open'], 4).tolist(), tips=[np.round(t, 3).tolist() for t in tips])

out = dict(source='out/md/BT1.6/PACK_V03K_BT1.6.FCStd', quant=Q, stack=ST, keys=keys, wires=rep['wire_paths'],
           checks=dict(rest_gap=0.05, travel=0.25, stop=0.30, antenna=15.28), parts=parts)
js = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
(OUT / 'v03k_mesh.json').write_text(js)
print('三角形总数', sum(v['full']['t'] + (v['sec']['t'] if isinstance(v['sec'], dict) else 0) for v in parts.values()), 'bytes', len(js))
