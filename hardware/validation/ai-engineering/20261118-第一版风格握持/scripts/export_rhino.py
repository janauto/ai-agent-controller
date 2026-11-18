"""把一份 FreeCAD 装配（FCStd）按零件导出 STEP + 清单，给 Rhino 后台脚本（rhino_import.py）分图层上色存 .3dm。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python export_rhino.py <FCStd> <part_meta.json 或 -> <输出目录> [--skip 名称,名称]
清单 manifest.json：每件的 name、label（中文名）、group（图层）、color、step 路径。
"""
import sys, json, pathlib
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part   # noqa: E402

fc, meta_p, outd = sys.argv[1:4]
skip = set(sys.argv[sys.argv.index('--skip') + 1].split(',')) if '--skip' in sys.argv else set()
outd = pathlib.Path(outd); (outd / 'parts').mkdir(parents=True, exist_ok=True)
meta = json.loads(pathlib.Path(meta_p).read_text()) if meta_p != '-' else {}
GROUP_CN = dict(housing='外壳', keys='按键', switch='开关', wires='线束', pcb='主板', electronics='主板器件', loads='电池扬声器马达',
                structure='结构件', acoustic='声学件', fasteners='螺钉', rf='天线参考', reference='参考')
doc = A.openDocument(fc)
items = []
for o in doc.Objects:
    if o.TypeId != 'Part::Feature' or o.Name in skip or o.Shape.isNull():
        continue
    m = meta.get(o.Name, {})
    p = outd / 'parts' / f'{o.Name}.step'
    Part.export([o], str(p))
    items.append(dict(name=o.Name, label=m.get('label', o.Label), group=GROUP_CN.get(m.get('group', 'reference'), m.get('group', '参考')),
                      color=m.get('color', '#9aa0a6'), step=str(p)))
A.closeDocument(doc.Name)
(outd / 'manifest.json').write_text(json.dumps(dict(source=fc, parts=items), ensure_ascii=False, indent=1))
print(len(items), 'parts →', outd)
