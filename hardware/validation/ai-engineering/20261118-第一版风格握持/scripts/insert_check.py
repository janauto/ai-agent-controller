"""侧推装开关的路径核对：沾锡的引脚（φ2.0 包络）+ 焊点 + 线根，沿开口槽从板边推到位，一路不碰键座；
开关本体抬 0.75 越过卡舌（卡舌高 0.7）推进去，也不碰。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python insert_check.py [--bt 1.6|1.2] → out/md/BT*/insert_check.json
背键 V/S 对独立键座板 SEAT_V/S；顶键 L/R 的键座并在前壳里，对 FRONT_SHELL。
推入方向：背键按 build_report 的帧（V 沿 +w、S 沿 −w 开口）；顶键开口朝前壳敞口一侧，取垂直于开关法线 n、指向世界 −Z 的方向。
"""
from pathlib import Path
import sys, json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as App   # noqa: E402
import Part             # noqa: E402
import numpy as np      # noqa: E402

V = App.Vector
HERE = Path(__file__).resolve().parent
BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else 1.6
OUTD = HERE.parent / 'out' / 'md' / f'BT{BT:.1f}'
doc = App.openDocument(str(OUTD / f'PACK_V03K_BT{BT:.1f}.FCStd'))
S = {o.Name: o.Shape for o in doc.Objects if o.TypeId == 'Part::Feature'}
rep = json.loads((OUTD / 'build_report.json').read_text())
LIFT, STEP, TOL = 0.75, 0.25, 0.01


def halfspace(n, s0, below=True, size=60.0):
    """沿 n 的半空间（s<s0 或 s>s0）用大盒子近似，盒子中心放在原点附近。"""
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, [1, 0, 0]); a = a if np.linalg.norm(a) > 1e-6 else np.cross(n, [0, 1, 0]); a /= np.linalg.norm(a); b = np.cross(n, a)
    o = s0 * n - (size * n if below else 0 * n) - size / 2 * a - size / 2 * b + np.array([0, 60.0, 0]) - (np.array([0, 60.0, 0]) @ n) * n
    pl = App.Placement(V(*o), App.Rotation(V(*a), V(*b), V(*n), 'ZXY'))
    bx = Part.makeBox(size, size, size); bx.Placement = pl
    return bx


def vol(a, b):
    c = a.common(b)
    return 0.0 if c.isNull() else c.Volume


out = {}
for k in ('V', 'S', 'L', 'R'):
    sw = S[f'SW_{k}_SKHLAJA010']; tail = S[f'TAIL_{k}']
    if k in ('V', 'S'):
        f = rep['back_keys'][k]; n = np.array(f['n']); w = np.array(f['w'])
        d_open = w if k == 'V' else -w
        seat = S[f'SEAT_{k}']
    else:
        n = np.array([0, 1, 0.2]); n /= np.linalg.norm(n)
        d_open = np.array([0, 0, -1.0]) - (np.array([0, 0, -1.0]) @ n) * n; d_open /= np.linalg.norm(d_open)
        seat = S['FRONT_SHELL']
    s_mf = min(np.dot([v.X, v.Y, v.Z], n) for v in sw.Vertexes)       # 开关安装面（本体底面）
    hs = halfspace(n, s_mf, below=True)
    lower = sw.common(hs).fuse(tail)                                    # 板里的沾锡引脚 + 板背以外的脚尾、焊点、线根
    upper = sw.cut(hs)                                                  # 本体、按杆、安装面以上的引脚
    sb = seat.BoundBox; reach = 0.0; d = 0.0
    while True:                                                         # 推到整个开关离开键座包围盒为止
        lb = lower.copy(); lb.translate(V(*(d_open * d)))
        if not lb.BoundBox.intersect(sb) and d > 0:
            break
        d += STEP; reach = d
        if d > 25: break
    worst_low, worst_up = [], []
    for i in range(int(round(reach / STEP)) + 1):
        dd = i * STEP
        lo = lower.copy(); lo.translate(V(*(d_open * dd)))
        up = upper.copy(); up.translate(V(*(d_open * dd + (n * LIFT if dd > 0 else 0))))
        vl = vol(lo, seat); vu = vol(up, seat)
        if vl > TOL: worst_low.append((round(dd, 2), round(vl, 4)))
        if vu > TOL: worst_up.append((round(dd, 2), round(vu, 4)))
    out[k] = dict(path_mm=round(reach, 2), steps=int(round(reach / STEP)) + 1, lead_tail_hits=worst_low[:8], body_lifted_hits=worst_up[:8],
                  ok=not worst_low and not worst_up)
    print(k, out[k], flush=True)
out['all_ok'] = all(v['ok'] for v in out.values() if isinstance(v, dict))
(OUTD / 'insert_check.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
print('all_ok', out['all_ok'])
