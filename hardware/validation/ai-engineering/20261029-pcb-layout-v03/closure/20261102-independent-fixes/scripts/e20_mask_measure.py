from pathlib import Path
import ast,json,sys
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';C=Path('/tmp/pack-v03-e20-cache');F=P/'manufacturing/20261102-main-r9-e20-candidate';sys.path.insert(0,str(P/'scripts'))
import check_geometry as g
from finish_silkscreen_cam import GerberFile,shape as primitive_shape,MM
from shapely.geometry import Point,Polygon,box,LineString
from shapely.affinity import rotate,translate,scale
from shapely import make_valid
repairs=[]
for n in ast.parse(Path('/tmp/e20_cam_audit.py').read_text()).body:
 if isinstance(n,ast.FunctionDef)and n.name in['geom','padshape','pathshape']:exec(compile(ast.Module(body=[n],type_ignores=[]),'<shape>','exec'))
m=geom(F/'cam-gerber/Gerber_TopSolderMaskLayer.GTS');parts=list(m.geoms)if hasattr(m,'geoms')else[m];r=json.loads((C/'E20C-marker-reopened-final.json').read_text())['result'];docs=json.loads((C/'E20C-clean-embedded-library.json').read_text());out=[]
for ref in ['U6','U10']:
 c=next(x for x in r['components']if x['designator']==ref)
 for h,b in docs[c['footprint']['uuid']]:
  if h['type']!='PAD':continue
  q=g.transform(padshape(b),c);hits=[x for x in parts if x.contains(q.centroid)];assert len(hits)==1,(ref,b['num'],len(hits));a=hits[0];qb=q.bounds;ab=a.bounds;exp=[qb[0]-ab[0],qb[1]-ab[1],ab[2]-qb[2],ab[3]-qb[3]];out.append({'ref':ref,'pin':b['num'],'source_topSolderExpansion_mil':b.get('topSolderExpansion'),'copper_bounds_mm':qb,'mask_bounds_mm':ab,'measured_axis_expansion_mm':exp,'missing_copper_opening_mm2':q.difference(a.buffer(.00002)).area})
report={'scope':'Measured actual final GTS against exact embedded copper pad, independent of default-rule interpretation','pads':out,'note':'U10 source 0 must not be described as automatic default without evidence; use measured GTS geometry'}
for p in[D,C]:(p/'E20C-measured-U6-U10-mask.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
for ref in ['U6','U10']:print(ref,sorted(set(round(x,6)for z in out if z['ref']==ref for x in z['measured_axis_expansion_mm'])))
