import native_route_model as m,json
from scoped_connectivity import groups
from shapely.ops import unary_union,polylabel
m.load('E24-WS-amp-geometry',ground_pours=True);a=m.a;gs=groups('GND');out=[]
main={l:unary_union([g for n,ll,g,id in gs[0]if l in ll])for l in [1,2]}
blocked=unary_union([g.buffer(.4021)for n,ll,g,id in m.obs if n!='GND']+[g.buffer(.35)for n,ll,g,id in m.pads]+[g.buffer(.255)for ll,g in a.special])
for ix in [1,2]:
 for l in [1,2]:
  island=unary_union([g for n,ll,g,id in gs[ix]if l in ll]);overlap=island.buffer(-.04).intersection(main[3-l].buffer(-.04)).difference(blocked)
  polys=list(overlap.geoms)if hasattr(overlap,'geoms')else[overlap]
  for pp in sorted(polys,key=lambda x:-x.area)[:4]:
   if pp.is_empty or pp.geom_type!='Polygon':continue
   pt=polylabel(pp,tolerance=.001);q={'type':'via','net':'GND','layers':[1,2],'points':[[pt.x,pt.y]],'diameter':.5};out.append({'island':ix,'island_layer':l,'candidate':q,'area':pp.area,'margin':pt.distance(pp.boundary)})
print(json.dumps(out,indent=2));(m.C/'E24-ground-stitch-candidates.json').write_text(json.dumps(out,indent=2))
