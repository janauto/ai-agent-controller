from pathlib import Path
import json,math,itertools
from shapely.geometry import box,LineString,Point
R=Path(__file__).parent
exec((R/'route_j2.py').read_text().split('jobs=[')[0]);scope=box(4.8,54.3,7.6,57.5);endpoints={};rip=[]
for h,b in rows:
 if h['type']=='LINE' and b['netName'] in ['CHG_INT','BAT_NTC']:
  pts=[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]
  if LineString(pts).intersects(scope):rip.append(h['id']);endpoints.setdefault(b['netName'],[]).extend((p,b['layerId']) for p in pts)
a.obs=[q for q in a.obs if q[3] not in rip];remove+=rip
bounds={}
for net,pts in endpoints.items():
 unique=[]
 for p,l in pts:
  if any(math.dist(p,x)<.002 and l==ll for x,ll in unique):continue
  if any(n==net and l in ls and sh.distance(Point(*p))<.01 for n,ls,sh,i in a.obs):unique.append((p,l))
 bounds[net]=unique
print('RIP',len(rip),'BOUNDARIES',bounds,flush=True)
history=[]
base=[('VBAT',(8.2,57.2),(3.49988124,56.94996992),2,1,.5),('VSYS',(8,46.8),(9.25,60.1),1,1,.4),('3V3',(8.8,48.3),(10.099,55.2),1,1,.3)]
for order in [(0,1,2),(0,2,1),(1,0,2),(2,0,1)]:
 a.new=[];case={'order':order}
 try:
  jobs=[base[i] for i in order]+[('VSYS',(7.5,58.7),(9.25,60.1),2,1,.4),('VSYS',(8.6,59.4),(9.25,60.1),1,1,.4),('BUCK_VINA',(10.75,60.1),(10.1,59),1,1,.16)]
  for n,p,q,l,m,w in jobs:a.width=w;a.route(n,p,q,l,m)
  for n,pts in bounds.items():
   p,l=pts[0]
   for q,m in pts[1:]:a.width=.16;a.route(n,p,q,l,m)
   if n=='BAT_NTC':a.width=.16;a.route(n,(8.2,53.2),p,2,l)
  case.update(passed=True,routes=a.new);history.append(case);(R/'J2-local-route-plan-v2.json').write_text(json.dumps({'source':'E24-bom-r5-J2-rotate.json','j2xy':[8.2,55.2],'r9xy':[10,60.1],'remove':remove,'routes':a.new,'native_applied':False},indent=2,default=int));print('PASS');break
 except Exception as e:case.update(passed=False,error=str(e),partial_routes=a.new);history.append(case);print('FAIL',order,e,flush=True)
(R/'J2-control-escape-attempts.json').write_text(json.dumps(history,indent=2,default=int))
