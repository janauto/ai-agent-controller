from pathlib import Path
import json
R=Path(__file__).parent
exec((R/'route_j2.py').read_text().split('jobs=[')[0])
a.new=[];a.width=.5;a.route('VBAT',(8.2,57.2),(3.49988124,56.94996992),2,1)
a.width=.3;a.route('3V3',(8.8,48.3),(10.099,55.2),1,1)
p=(6.7,54.75)
for layer in [1,2]:
 print('NEAR',layer,sorted([(round(sh.distance(Point(*p)),3),n,i) for n,ll,sh,i in a.obs if n!='VSYS' and layer in ll])[:5])
a.width=.4
for net,u,v,ul,vl in [('VSYS',(8,46.8),p,1,1),('VSYS',p,(9.25,60.1),2,1)]:a.route(net,u,v,ul,vl)
a.new.append({'type':'via','net':'VSYS','layers':[1,2],'points':[p],'diameter':.5})
for n,p,q,l,m,w in [('VSYS',(7.5,58.7),(9.25,60.1),2,1,.4),('BAT_NTC',(8.2,53.2),(7.15,56.05),2,1,.16),('BUCK_VINA',(10.75,60.1),(10.1,59),1,1,.16)]:a.width=w;a.route(n,p,q,l,m)
(R/'J2-local-route-plan-v2.json').write_text(json.dumps({'source':'E24-bom-r5-J2-rotate.json','j2xy':[8.2,55.2],'r9xy':[10,60.1],'remove':remove,'routes':a.new,'native_applied':False},indent=2,default=int));print('PASS')
