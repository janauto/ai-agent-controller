from pathlib import Path
import sys,json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib');import FreeCAD as A,Part
r=Path('hardware/validation/ai-engineering/20261104-E24现货兼容替代料/R6-在线工程放行核验');base=Path('hardware/validation/ai-engineering/20261029-pack-v03-printable');doc=A.openDocument(str((base/'PACK_V03.FCStd').resolve()));V=A.Vector
# Board local to the PACK mechanical frame: x -12, y +2.5 and top at z=-6.2.
shapes={'body_with_0p25_design_allowance':Part.makeBox(8.4,10.7,5.85,V(-11.95,50.9,-6.2)),'left_mating_corridor_proxy_8mm':Part.makeBox(8,10.2,5.6,V(-19.6,51.15,-6.2))};res={}
for name,shape in shapes.items():
 record={}
 for obj in doc.Objects:
  key=obj.Name
  if not hasattr(obj,'Shape') or not hasattr(obj,'GroupName')or obj.GroupName not in ['structure','housing','acoustic','keys','loads','wires','rf','pcb']:continue
  if key=='MAIN_PCB':continue
  s=obj.Shape
  if s.isNull():continue
  dist=s.distToShape(shape)[0];intersection=shape.common(s).Volume if dist<.02 else 0;record[key]={'gap_mm':round(dist,4),'intersection_mm3':round(intersection,4),'category':obj.GroupName}
 res[name]=record
print([(k,[(name,info)for name,info in v.items()if info['gap_mm']<1])for k,v in res.items()]);(r/'PH2-装配实体交集.json').write_text(json.dumps({'placement_board_local_mouth':[.4,53.75],'source':'PACK_V03.FCStd','record':res,'mating_proxy':'8 mm provisional longitudinal envelope; actual plug, cable bends and end stops unverified'},indent=2));A.closeDocument(doc.Name)
