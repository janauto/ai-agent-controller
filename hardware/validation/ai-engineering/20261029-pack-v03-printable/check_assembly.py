from pathlib import Path
import sys,json,itertools,time
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part,Mesh
P=Path(__file__).resolve().parent;doc=A.openDocument(str(P/'PACK_V03.FCStd'));meta=json.loads((P/'part-metadata.json').read_text());objects={k:doc.getObject(k).Shape for k in meta};report={'native_reopened':True,'invalid':[],'multi_solids':{},'stl':{},'collisions':[],'rf':[],'expected_contacts':[]}
for k,s in objects.items():
 if not s.isValid():report['invalid'].append(k)
 if meta[k]['printable']:
  if len(s.Solids)!=1:report['multi_solids'][k]=[{'volume':a.Volume,'bbox':[a.BoundBox.XMin,a.BoundBox.YMin,a.BoundBox.ZMin,a.BoundBox.XMax,a.BoundBox.YMax,a.BoundBox.ZMax]}for a in s.Solids]
  m=Mesh.Mesh(str(P/'print'/(k+'.stl')));report['stl'][k]={'solid':m.isSolid(),'facets':m.CountFacets,'bbox_mm':[m.BoundBox.XLength,m.BoundBox.YLength,m.BoundBox.ZLength]}
ant=objects['RF_ANTENNA']
for k,s in objects.items():
 if meta[k]['group'] in ['electronics','pcb','wires','fasteners','loads'] and k not in ['U1','MAIN_PCB']:
  report['rf'].append({'ref':k,'clearance_mm':ant.distToShape(s)[0]})
report['rf'].sort(key=lambda x:x['clearance_mm']);print('RF min',report['rf'][:8],flush=True)
keys=[k for k in objects if meta[k]['group'] not in ['rf','reference']]
# Native component/own PCB interface; screw threads deliberately bite plastic pilot holes.
def expected(a,b):
 if (a.startswith(('PCB_SCREW','CASE_SCREW'))and b=='REAR_SHELL')or(b.startswith(('PCB_SCREW','CASE_SCREW'))and a=='REAR_SHELL'):return 'thread engagement'
 return None
for i,(a,b)in enumerate(itertools.combinations(keys,2)):
 sa,sb=objects[a],objects[b]
 if not sa.BoundBox.intersect(sb.BoundBox):continue
 try:vol=sa.common(sb,1e-6).Volume
 except Exception as e:report['collisions'].append({'a':a,'b':b,'error':str(e)});continue
 if vol>.001:
  item={'a':a,'b':b,'volume_mm3':round(vol,5)};why=expected(a,b)
  if why:item['reason']=why;report['expected_contacts'].append(item)
  else:report['collisions'].append(item)
(P/'assembly-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['stl','rf']},ensure_ascii=False,indent=2),flush=True)
