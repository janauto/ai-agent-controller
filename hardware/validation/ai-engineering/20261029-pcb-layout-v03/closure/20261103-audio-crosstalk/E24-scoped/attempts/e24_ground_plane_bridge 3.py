import native_route_model as m,numpy as np,inspect
from scoped_connectivity import groups
from shapely.ops import unary_union
from shapely import contains_xy,prepare
m.load('E24-WS-amp-geometry',ground_pours=True);a=m.a;gs=groups('GND');a.width=.25
src=inspect.getsource(a.route).replace('targets=component(b,bl);sources=component(a,al)','targets=target_mask&~block;sources=source_mask&~block');exec(src,a.__dict__)
def mask(gg):
 out=[]
 for l in [1,2]:
  g=unary_union([q[2].buffer(-.025)for q in gg if l in q[1]]);prepare(g);out.append(contains_xy(g,a.X,a.Y))
 return np.array(out)
a.target_mask=mask(gs[0])
for i,point in [(2,(9.8,69.5)),(1,(17.3,55.2))]:
 a.source_mask=mask(gs[i]);print('island',i,flush=True);a.route('GND',point,(8.75,66.8),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-plane-bridges','E24-WS-amp-geometry',{})
