from pathlib import Path
import itertools,time,json
R=Path(__file__).parent
exec((R/'route_j2.py').read_text().split('jobs=[')[0])
base=[('VBAT',(8.2,57.2),(3.49988124,56.94996992),2,1,.5),('VSYS',(8,46.8),(9.25,60.1),1,1,.3),('3V3',(8.8,48.3),(10.09899936,55.2),1,1,.3)]
extra=[('VSYS',(7.5,58.7),(9.25,60.1),2,1,.3),('VSYS',(8.6,59.4),(9.25,60.1),1,1,.3),('BAT_NTC',(8.2,53.2),(7.15,56.05),2,1,.16),('BUCK_VINA',(10.75,60.1),(10.1,59),1,1,.16)]
history=[]
for order in itertools.permutations(range(3)):
 a.new=[];case={'order':order,'start':time.time()}
 try:
  for n,p,q,l,m,w in [base[i] for i in order]+extra:a.width=w;a.route(n,p,q,l,m)
  case.update(passed=True,routes=a.new);history.append(case);(R/'J2-local-route-plan-v2.json').write_text(json.dumps({'source':'E24-bom-r5-J2-rotate.json','remove':remove,'routes':a.new,'native_applied':False},indent=2,default=int));break
 except Exception as e:case.update(passed=False,error=str(e),partial_routes=a.new);history.append(case);print('FAIL',order,e,flush=True)
(R/'J2-route-attempts.json').write_text(json.dumps(history,indent=2,default=int));print('DONE',[(q['order'],q['passed']) for q in history])
