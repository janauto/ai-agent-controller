"""每一路杜邦线在壳里要走的长度（线束中心线），和每颗开关从安装面往下允许的「脚 + 焊点 + 线」高度。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python harness_len.py [--bt 1.6] → out/md/BT*/harness.json
"""
from pathlib import Path
import sys, json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A   # noqa: E402
HERE = Path(__file__).resolve().parent; TASK = HERE.parent
BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else 1.6
OUTD = TASK / 'out' / 'md' / f'BT{BT:.1f}'
chk = json.loads((OUTD / 'check_report.json').read_text())
doc = A.openDocument(str(OUTD / f'PACK_V03K_BT{BT:.1f}.FCStd'))
S = {o.Name: o.Shape for o in doc.Objects}
out = {}
for k in ('L', 'R', 'V', 'S'):
    w = S['WIRE_' + k]
    # 线束体 = 圆柱 + 球：中心线长度 ≈ 圆柱段高度之和
    ln = sum(f.Surface.Radius and 0 or 0 for f in [])
    L = 0.0
    for sol in w.Solids:
        for f in sol.Faces:
            if f.Surface.__class__.__name__ == 'Cylinder':
                L += f.ParameterRange[3] - f.ParameterRange[2]
    PT, TAIL_TRIM, TAIL_RAW = 1.2, 2.5, 3.6     # 与 build_v03k.py 一致（焊点 φ2.0）
    t = chk['tails'][k]
    room = (t['gap_trimmed'] + TAIL_TRIM) if k == 'V' else (t['gap_untrimmed'] + TAIL_RAW)
    out[k] = dict(path_mm=round(L, 1), max_below_mount_face_mm=round(PT + room, 2))
(OUTD / 'harness.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
print(json.dumps(out, ensure_ascii=False))
