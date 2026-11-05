from pathlib import Path
import json,sys,ast,copy
from shapely.geometry import Point,box,Polygon,LineString
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');sys.path.insert(0,str(P/'scripts'));import check_geometry as g
for node in ast.parse(Path('/tmp/e20_cam_audit.py').read_text()).body:
 if isinstance(node,ast.FunctionDef)and node.name in['padshape','pathshape']:exec(compile(ast.Module(body=[node],type_ignores=[]),'<shape>','exec'))
s=json.loads((C/'E20-SW5-keepout-via-fix2.json').read_text())['result']['source'];rows=[]
for l in s.splitlines():
 h,b=l.split('||',1);rows.append((json.loads(h),json.loads(b.rstrip('|'))))
changes=[];ob=[];maps={(1.3,51.7):(.8,51.7),(1.,52.):(.5,52.),(1.,54.2):(.5,54.2),(1.3,54.5):(.8,54.5)}
for h,b in rows:
 if h['type']=='LINE'and b.get('layerId')==1:
  if b.get('netName')=='VBUS_FUSED':
   n=copy.deepcopy(b);changed=False
   for pre in['start','end']:
    p=tuple(round(b[pre+a]*.0254,3)for a in['X','Y'])
    if p in maps:
     n[pre+'X']=maps[p][0]/.0254;n[pre+'Y']=maps[p][1]/.0254;changed=True
   if changed:changes.append({'id':h['id'],'old':b,'new':n})
  else:ob.append((h['id'],LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2)))
 if h['type']=='VIA'and h.get('id')!='dbb24dd0704116c4'and b['netName']!='VBUS_FUSED':ob.append((h['id'],Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2)))
r=json.loads((C/'E20-main-linked-allocation-reopened-check.json').read_text())['result'];docs=json.loads((C/'E20-final-embedded-library.json').read_text())
for c in r['components']:
 nets={p['padNumber']:p.get('net')for p in r['pins'][c['primitiveId']]}
 for h,b in docs[c['footprint']['uuid']]:
  if h['type']=='PAD'and(c['layer']==1 or b['layerId']==12)and nets.get(b['num'])!='VBUS_FUSED':ob.append((c['designator']+'.'+b['num'],g.transform(padshape(b),c)))
assert len(changes)==5,len(changes);checks=[]
for c in changes:
 b=c['new'];shape=LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2);near=min(((shape.distance(q),id)for id,q in ob));edge=shape.distance(g.OUTLINE.boundary);checks.append({'id':c['id'],'nearest':near,'edge_mm':edge,'pass':near[0]>=.15200122 and edge>=.29999})
report={'pass':all(c['pass']for c in checks),'changes':changes,'checks':checks,'scope':'Remove residual 2.2 mm power parallel projection; keep near-right-angle crossings'};(C/'E20-VBUS-projection-plan.json').write_text(json.dumps(report,indent=2));print(checks);print('PASS',report['pass'])
