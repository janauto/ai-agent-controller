from pathlib import Path
import json,math
from shapely.geometry import box,LineString,Point
R=Path(__file__).parent
exec((R/'route_j2.py').read_text().split('jobs=[')[0]);scope=box(4.8,54.3,7.6,57.5);rip=[]
for h,b in rows:
 if h['type']=='LINE' and b['netName']=='CHG_INT' and LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).intersects(scope):rip.append(h['id'])
a.obs=[q for q in a.obs if q[3] not in rip];remove+=rip
# Keep already screened VBAT and 3V3 paths; use explicit power-layer transitions outside switch keepouts.
old=json.loads((C/'E24-bom-r5-J2-route-plan.json').read_text());a.new=[q for q in old['routes'] if q['net'] in ['VBAT','3V3']]
a.width=.4
for p,layer in [((5.85,54.95),1),((5.85,54.95),2),((5.275,55.55),2),((5.275,55.55),1)]:print('NEAR',p,layer,sorted([(round(sh.distance(Point(*p)),3),n,i) for n,ll,sh,i in a.obs if n!='VSYS' and layer in ll])[:3])
for p,q,l,m in [((8,46.8),(5.85,54.95),1,1),((5.85,54.95),(5.275,55.55),2,2),((5.275,55.55),(9.25,60.1),1,1)]:a.route('VSYS',p,q,l,m)
for p in [(5.85,54.95),(5.275,55.55)]:a.new.append({'type':'via','net':'VSYS','layers':[1,2],'points':[p],'diameter':.5})
a.width=.4;a.route('VSYS',(7.5,58.7),(9.25,60.1),2,1)
for n,p,q,l,m in [('CHG_INT',(5.45,58.45),(3.95,55.05),1,1),('BAT_NTC',(8.2,53.2),(7.15,56.05),2,1),('BUCK_VINA',(10.75,60.1),(10.1,59),1,1)]:a.width=.16;a.route(n,p,q,l,m)
(R/'J2-local-route-plan-v2.json').write_text(json.dumps({'source':'E24-bom-r5-J2-rotate.json','j2xy':[8.2,55.2],'r9xy':[10,60.1],'remove':remove,'routes':a.new,'native_applied':False},indent=2,default=int));print('PASS')
