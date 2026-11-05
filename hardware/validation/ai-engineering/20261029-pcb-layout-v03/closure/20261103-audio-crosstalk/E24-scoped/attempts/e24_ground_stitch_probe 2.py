import native_route_model as m,numpy as np,json
from scoped_connectivity import groups
from shapely.ops import unary_union
from shapely import contains_xy,prepare
from shapely.geometry import Point
m.load('E24-WS-amp-geometry',ground_pours=True);a=m.a;gs=groups('GND');bl,vm=a.masks('GND');main=unary_union([q[2]for q in gs[0]]).buffer(.16);prepare(main);near_main=contains_xy(main,a.X,a.Y);out=[]
for i,target in [(2,(9.8,69.5)),(1,(17.3,55.2))]:
 g=unary_union([q[2]for q in gs[i]]).buffer(.16);prepare(g);ok=contains_xy(g,a.X,a.Y)&near_main&~vm;yy,xx=np.where(ok);order=np.argsort((a.xs[xx]-target[0])**2+(a.ys[yy]-target[1])**2);print('group',i,'candidates',len(xx),flush=True)
 for k in order:
  pt=(float(a.xs[xx[k]]),float(a.ys[yy[k]]));q={'type':'via','net':'GND','layers':[1,2],'points':[pt],'diameter':.5}
  try:m.validate(q);out.append({'group':i,'xy':pt});break
  except RuntimeError:pass
print(out,flush=True);m.write_plan('E24-WS-ground-stitches','E24-WS-amp-geometry',{})
