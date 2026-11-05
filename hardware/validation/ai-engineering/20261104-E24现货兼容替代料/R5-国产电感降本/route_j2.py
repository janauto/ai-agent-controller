from pathlib import Path
import json,math
import numpy as np
from shapely.geometry import Point,LineString,Polygon,box
from shapely.affinity import rotate,translate,scale
import local_router_core as a
C=Path('/tmp/pack-v03-e21-cache');R=Path(__file__).parent
r=json.loads((C/'E24-bom-r5-J2-rotate.json').read_text())['result'];g=json.loads((C/'E24-bom-r5-geometry.json').read_text())['result']
rows=[(json.loads(h),json.loads(b.rstrip('|'))) for l in r['source'].splitlines() if '||' in l for h,b in [l.split('||',1)]]
remove=['5bad30ffcaaf2c98','06ae3aa6a034da53','22ed9bca2e0a51df','4bda4c7effeee298','9202a9d223a47b50','0f05c87271e6345b']
# Include the short link between the two existing 3V3 segments.
for h,b in rows:
 if h['type']=='LINE' and b['netName']=='3V3' and abs(b['startX']-346.4567)<.02 and abs(b['endX']-346.4567)<.02 and 2117<b['startY']<2123 and 2117<b['endY']<2123:remove.append(h['id'])
a.obs=[];a.special=[];a.new=[]
for h,b in rows:
 if h.get('id') in remove:continue
 if h['type']=='LINE':a.obs.append((b['netName'],{b['layerId']},LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
 if h['type']=='REGION' and 'TRACK' in b.get('prohibitType',[]):
  for pp in b['path']:
   if pp[0]=='CIRCLE':a.special.append(({1,2} if b['layerId']==12 else {b['layerId']},Point(pp[1]*.0254,pp[2]*.0254).buffer(pp[3]*.0254)));continue
   nums=[v*.0254 for v in pp if isinstance(v,(int,float))];a.special.append(({1,2} if b['layerId']==12 else {b['layerId']},Polygon(list(zip(nums[::2],nums[1::2])))))
 if h['type']=='VIA':a.obs.append((b['netName'],{1,2},Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),h['id']))
pins=[p for p in g['pins'] if p['parentComponentPrimitiveId']!='1c5d262786e9ffd5']+r['pins']
for p in pins:
 if p['parentComponentPrimitiveId']=='417519126d5a3bbf':p=dict(p,x=p['x']+1.0/.0254,y=p['y']+1.4/.0254)
 ap=p['pad'];typ=ap[0]
 if typ=='POLYGON':
  path=ap[1];nums=[v*.0254 for v in path if isinstance(v,(int,float))];sh=Polygon(list(zip(nums[::2],nums[1::2])))
 else:
  w,hh=ap[1]*.0254,ap[2]*.0254
  if typ in ['ELLIPSE','ROUND'] and w<.1 and hh>.5:w=hh # mixed-unit API; conservative circle; native source is authoritative
  sh=box(-w/2,-hh/2,w/2,hh/2)
  if typ in ['ELLIPSE','ROUND']:sh=scale(Point(0,0).buffer(1),w/2,hh/2)
  sh=translate(rotate(sh,p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254)
 a.obs.append((p['net'],{1,2} if p['layer']==12 else {p['layer']},sh,p['primitiveId']))
# Keep changes local. Through holes already permit new connector signals to exit either layer.
a.S=.025;a.xs=np.arange(.5,23.501,a.S);a.ys=np.arange(45.5,66.001,a.S);a.X,a.Y=np.meshgrid(a.xs,a.ys);a.H,a.W=a.X.shape;a.SZ=a.H*a.W
base_masks=a.masks
from shapely.ops import unary_union
from shapely import prepare,contains_xy
def safe_masks(net):
 block,vm=base_masks(net)
 no_via=[sh.buffer(.36) for n,ls,sh,i in a.obs if any(p['primitiveId']==i for p in pins)]
 no_via +=[Point(b['centerX']*.0254,b['centerY']*.0254).buffer(.61) for h,b in rows if h['type']=='VIA' and h['id'] not in remove]
 no_via +=[Point(*q['points'][0]).buffer(.61) for q in a.new if q['type']=='via']
 v=unary_union(no_via);prepare(v);vm|=contains_xy(v,a.X,a.Y)
 return block,vm
a.masks=safe_masks
jobs=[('VSYS',(8,46.8),(8,58.4),1,1,.4),('3V3',(8.8,48.3),(10.09899936,55.2000),1,1,.3),('VBAT',(8.2,57.2),(3.49988124,56.94996992),2,1,.5),('BAT_NTC',(8.2,53.2),(7.15,56.05),2,1,.16)]
jobs=[jobs[2],('VSYS',(8,46.8),(9.25,60.1),1,1,.3),('VSYS',(7.5,58.7),(9.25,60.1),2,1,.3),('VSYS',(8.6,59.4),(9.25,60.1),1,1,.3),jobs[1],jobs[3],('BUCK_VINA',(10.75,60.1),(10.1,59),1,1,.16)]
jobs=[jobs[0],jobs[4],jobs[1],jobs[2],jobs[3],jobs[5],jobs[6]]
for n,p,q,l,m,w in jobs:
 a.width=w;a.route(n,p,q,l,m)
plan={'source':'E24-bom-r5-J2-rotate.json','remove':remove,'routes':a.new,'native_applied':False};(R/'J2-local-route-plan.json').write_text(json.dumps(plan,indent=2,default=int));print('PLAN',len(a.new))
