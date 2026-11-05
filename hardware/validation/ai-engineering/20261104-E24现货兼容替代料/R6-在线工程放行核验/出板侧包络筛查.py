from pathlib import Path
import sys,json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib');import FreeCAD as A,Part
r=Path('hardware/validation/ai-engineering/20261104-E24现货兼容替代料/R6-在线工程放行核验');base=Path('hardware/validation/ai-engineering/20261029-pack-v03-printable');outer=Part.read(str((base/'outer-reference.brep').resolve()));cavity=Part.read(str((base/'inner-cavity.brep').resolve()));V=A.Vector;report=[]
for length in [0.5,1,1.5,2,3,4,6,8]:
 g=Part.makeBox(length,10.2,5.6,V(-11.6-length,51.15,-6.2));report.append({'length':length,'outside_outer_mm3':round(g.cut(outer).Volume,3),'outside_cavity_mm3':round(g.cut(cavity).Volume,3)})
(r/'插头出板侧空间扫描.json').write_text(json.dumps(report,indent=2));print(report)
