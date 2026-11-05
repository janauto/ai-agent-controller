import native_route_model as m
from shapely.geometry import Point
from collections import defaultdict
from audit_copper_connectivity import robust_contact
import json,sys

def groups(net):
 ns=[q for q in m.obs if q[0]==net];parents=list(range(len(ns)))
 def root(i):
  while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
  return i
 for i,(_,la,sa,_)in enumerate(ns):
  for j,(_,lb,sb,_)in enumerate(ns[:i]):
   if la&lb and sa.distance(sb)<.0001 and robust_contact(sa,sb):parents[root(i)]=root(j)
 gs=defaultdict(list)
 for i,q in enumerate(ns):gs[root(i)].append(q)
 return sorted(gs.values(),key=lambda gg:-sum(q[2].area for q in gg))
if __name__=='__main__':
 name=sys.argv[1];m.load(name,ground_pours=True);out={}
 for n in sorted({q[0]for q in m.obs}):
  gs=groups(n)
  if len(gs)>1:
   out[n]=[[{'id':q[3],'layers':list(q[1]),'bounds':q[2].bounds}for q in gg]for gg in gs]
   print(n,len(gs),[{'pads':[q[3].split('.')[0:2]for q in gg if'.'in q[3]and not q[3].startswith('pour')],'nodes':len(gg)}for gg in gs])
 (m.C/(name+'-connectivity.json')).write_text(json.dumps(out,indent=2))
