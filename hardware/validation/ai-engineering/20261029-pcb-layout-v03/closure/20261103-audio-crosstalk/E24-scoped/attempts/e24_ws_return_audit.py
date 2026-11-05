import native_route_model as m,json,math
from shapely.ops import unary_union
out={}
for name in ['E24-resume-geometry','E24-WS-clean-geometry']:
 m.load(name,ground_pours=True);gnds={l:unary_union([g for n,ll,g,id in m.obs if n=='GND'and l in ll])for l in [1,2]};rr=[]
 for h,b in m.rows:
  if h['type']!='LINE'or b.get('netName')!='I2S_WS':continue
  pts=[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)];line=m.LineString(pts)
  if max(p[1]for p in pts)<65:continue
  l=b['layerId'];rr.append({'id':h['id'],'layer':l,'points_mm':pts,'length_mm':line.length,'opposite_GND_centerline_coverage_mm':line.intersection(gnds[3-l]).length,'opposite_non_GND_projection':[(id,n,round(line.intersection(g).length,4))for n,ll,g,id in m.obs if n not in ['GND','I2S_WS']and 3-l in ll and line.intersects(g)],'same_layer_ground_within_0p4_mm_length':line.intersection(gnds[l].buffer(.4)).length})
 out[name]=rr
(m.C/'E24-WS-return-coverage.json').write_text(json.dumps({'method':'Native poured copper geometry; centerline projected coverage is diagnostic, not impedance or HF return-current simulation','results':out},indent=2))
for name,rr in out.items():print(name,[(r['id'],round(r['length_mm'],2),round(r['opposite_GND_centerline_coverage_mm'],2),r['opposite_non_GND_projection'])for r in rr if r['length_mm']>1])
