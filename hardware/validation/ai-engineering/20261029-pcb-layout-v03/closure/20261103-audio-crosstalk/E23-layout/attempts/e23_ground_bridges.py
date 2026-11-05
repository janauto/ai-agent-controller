import native_route_model as m
import scoped_connectivity as cc
from shapely.geometry import Point,LineString
from shapely.ops import unary_union,nearest_points
from shapely import contains_xy,prepare
import numpy as np,json
m.load('E23-H19-readback',ground_pours=True)
# Bridge existing disjoint ground pours using plated vias; no changes to rules or pours.
xs=np.arange(.6,23.4,.10);ys=np.arange(25.2,94.0,.10);X,Y=np.meshgrid(xs,ys)
forbidden=unary_union([g.buffer(.4022)for n,ll,g,id in m.obs if n!='GND']+[g.buffer(.3501)for n,ll,g,id in m.pads]+[g.buffer(.2501)for ll,g in m.a.special])
prepare(forbidden);valid=~contains_xy(forbidden,X,Y);log=[]
for attempt in range(30):
 gs=cc.groups('GND');found=[]
 for i,aa in enumerate(gs):
  A=[unary_union([g for n,ll,g,id in aa if l in ll])for l in (1,2)]
  for j,bb in enumerate(gs[:i]):
   B=[unary_union([g for n,ll,g,id in bb if l in ll])for l in (1,2)]
   geom=A[0].buffer(-.10).intersection(B[1].buffer(-.10)).union(A[1].buffer(-.10).intersection(B[0].buffer(-.10)))
   if geom.is_empty:continue
   prepare(geom);mask=contains_xy(geom,X,Y)&valid
   yy,xx=np.where(mask)
   if not len(yy):continue
   # Pick one existing overlap well away from foreign copper, prioritize largest disconnected plane.
   center=geom.representative_point();k=np.argmin((X[yy,xx]-center.x)**2+(Y[yy,xx]-center.y)**2);pt=(float(X[yy[k],xx[k]]),float(Y[yy[k],xx[k]]));found.append((sum(g.area for n,ll,g,id in aa),i,j,pt))
 if not found:break
 _,i,j,pt=max(found);q={'type':'via','net':'GND','layers':[1,2],'points':[pt],'diameter':.5};m.validate(q);m.obs.append(('GND',{1,2},Point(*pt).buffer(.25),'new_ground_'+str(attempt)));log.append({'from':len(gs),'groups':[i,j],'point':pt});print(log[-1],flush=True)
m.write_plan('E23-H20-ground-bridges','E23-H19-readback',{});(m.C/'E23-H20-ground-bridges-log.json').write_text(json.dumps(log,indent=2));print('groups remaining',len(cc.groups('GND')))
