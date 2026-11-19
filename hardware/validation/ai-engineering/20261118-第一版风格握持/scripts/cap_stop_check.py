"""背键键帽止挡框核对：按到底时止挡落在键座板实处的面积（含键帽在孔里横向晃 ±0.15），
按下全程离后壳最近距离，打印姿态（键面贴床）的悬空面积。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python cap_stop_check.py [--bt 1.6|1.2] → out/md/BT*/cap_stop_check.json
背景：四根 1×1 止挡细柱打印太脆（用户 11-19 装配反馈），改成一圈止挡框（build_v03k.py 的 FRAME_OUT / FRAME_IN）。
"""
from pathlib import Path
import sys, json, math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as App   # noqa: E402
import MeshPart         # noqa: E402
import numpy as np      # noqa: E402

V = App.Vector
HERE = Path(__file__).resolve().parent
BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else 1.6
OUTD = HERE.parent / 'out' / 'md' / f'BT{BT:.1f}'
doc = App.openDocument(str(OUTD / f'PACK_V03K_BT{BT:.1f}.FCStd'))
S = {o.Name: o.Shape for o in doc.Objects if o.TypeId == 'Part::Feature'}
rep = json.loads((OUTD / 'build_report.json').read_text())
PRESS, DIP = 0.30, 0.05      # 止挡行程；再压 0.05 看止挡面落在哪
out = {}
for k in ('V', 'S'):
    f = rep['back_keys'][k]; o, u, w, n = (np.array(f[x]) for x in 'ouwn')
    cap = S[f'KEY_{k}_BACK']; seat = S[f'SEAT_{k}']; rear = S['REAR_SHELL']
    land = {}
    for du, dw in ((0, 0), (0.15, 0), (-0.15, 0), (0, 0.15), (0, -0.15)):
        c = cap.copy(); c.translate(V(*(-n * (PRESS + DIP) + u * du + w * dw)))
        land[f'{du:+.2f},{dw:+.2f}'] = round(c.common(seat).Volume / DIP, 1)
    gap = {}
    for t in (0.15, 0.30, 0.35):
        c = cap.copy(); c.translate(V(*(-n * t)))
        gap[f'{t:.2f}'] = round(c.distToShape(rear)[0], 3)
    s = cap.copy(); rot = App.Rotation(V(*n), V(0, 0, -1)); s.rotate(V(0, 0, 0), rot.Axis, math.degrees(rot.Angle))
    m = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.15, Relative=False)
    P = np.array([[p.x, p.y, p.z] for p in m.Points]); F = np.array(m.Topology[1]); P[:, 2] -= P[:, 2].min()
    cr = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); ln = np.linalg.norm(cr, axis=1)
    nz = cr[:, 2] / np.maximum(ln, 1e-12); zmin = P[F].min(1)[:, 2]
    ov = (nz < -0.866) & (zmin >= 0.25)
    out[k] = dict(stop_on_solid_mm2=land, stop_min_mm2=min(land.values()), old_4_posts_mm2=4.0,
                  min_gap_to_rear_during_press=gap, print_overhang_mm2=round(float((ln[ov] / 2).sum()), 1),
                  print_overhang_z=[round(float(zmin[ov].min()), 2), round(float(P[F[ov]][:, :, 2].max()), 2)] if ov.any() else None,
                  height_mm=round(float(P[:, 2].max()), 2), volume_mm3=round(cap.Volume, 1))
    print(k, out[k], flush=True)
out['ok'] = all(out[k]['stop_min_mm2'] > 30 and min(out[k]['min_gap_to_rear_during_press'].values()) >= 0.1 for k in ('V', 'S'))
(OUTD / 'cap_stop_check.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
print('ok', out['ok'])
