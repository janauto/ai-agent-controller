"""打印 STL 检查：封闭、非流形、包围盒。→ out/md/BT*/print/stl_check.json"""
from pathlib import Path
import sys, json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD  # noqa: F401,E402
import Mesh     # noqa: E402
HERE = Path(__file__).resolve().parent
BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else 1.6
D = HERE.parent / 'out' / 'md' / f'BT{BT:.1f}' / 'print'
rep = {}
for f in sorted(D.glob('*.stl')):
    m = Mesh.Mesh(str(f)); b = m.BoundBox
    rep[f.stem] = dict(closed=m.isSolid(), non_manifold=m.hasNonManifolds(), facets=m.CountFacets, size=[round(b.XLength, 1), round(b.YLength, 1), round(b.ZLength, 1)])
(D / 'stl_check.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
print(json.dumps(rep, ensure_ascii=False))
