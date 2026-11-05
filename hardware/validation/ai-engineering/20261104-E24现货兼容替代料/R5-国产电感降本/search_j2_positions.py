from pathlib import Path
import itertools,time,json
from shapely.affinity import translate
R=Path(__file__).parent
exec((R/'route_j2.py').read_text().split('jobs=[')[0]);orig_obs=a.obs[:];history=[];found=False
for cy in [54.4,54.6,54.8,55.0,55.4,55.6]:
 dy=cy-55.2;a.obs=[(n,ll,translate(sh,0,dy) if i.startswith('1c5d262786e9ffd5') else sh,i) for n,ll,sh,i in orig_obs]
 bad=[]
 for n,ll,sh,i in a.obs:
  if not i.startswith('1c5d262786e9ffd5'):continue
  for nn,lll,ssh,ii in a.obs:
   if nn!=n and ll&lll and sh.distance(ssh)<.152:bad.append((i,ii))
 if bad:history.append({'cy':cy,'geometry_reject':bad});print('PAD REJECT',cy,len(bad),flush=True);continue
 base=[('VBAT',(8.2,cy+2),(3.49988124,56.94996992),2,1,.5),('VSYS',(8,46.8),(9.25,60.1),1,1,.3),('3V3',(8.8,48.3),(10.09899936,55.2),1,1,.3)]
 extra=[('VSYS',(7.5,58.7),(9.25,60.1),2,1,.3),('VSYS',(8.6,59.4),(9.25,60.1),1,1,.3),('BAT_NTC',(8.2,cy-2),(7.15,56.05),2,1,.16),('BUCK_VINA',(10.75,60.1),(10.1,59),1,1,.16)]
 for order in [(0,1,2),(1,0,2),(2,0,1)]:
  a.new=[];case={'cy':cy,'order':order,'start':time.time()}
  try:
   for n,p,q,l,m,w in [base[i] for i in order]+extra:a.width=w;a.route(n,p,q,l,m)
   case.update(passed=True,routes=a.new);history.append(case);(R/'J2-local-route-plan-v2.json').write_text(json.dumps({'source':'E24-bom-r5-J2-rotate.json','j2xy':[8.2,cy],'r9xy':[10,60.1],'remove':remove,'routes':a.new,'native_applied':False},indent=2,default=int));found=True;break
  except Exception as e:case.update(passed=False,error=str(e),partial_routes=a.new);history.append(case);print('FAIL',cy,order,e,flush=True)
 if found:break
(R/'J2-position-attempts.json').write_text(json.dumps(history,indent=2,default=int));print('DONE',found)
