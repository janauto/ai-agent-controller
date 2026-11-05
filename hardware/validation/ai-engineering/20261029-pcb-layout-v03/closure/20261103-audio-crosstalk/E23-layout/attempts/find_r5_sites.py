import native_route_model as m,json,math
from shapely.ops import unary_union
from shapely.affinity import translate
from shapely.geometry import Point
m.load('E23-H21-readback');a=m.a
rm={h['id']for h,b in m.rows if h['type']in('LINE','VIA')and(b['netName']=='PA_GAIN'or(h['id'].startswith('37558462')and 0x7ba<=int(h['id'][-8:],16)<=0x7d2))}
# Footprint body loader reused without running variant generation.
s=(m.C/'e23_layout_screen.py').read_text();ns={};exec(s[:s.index('variants=')],ns)
cs=m.r['components'];c=next(q for q in cs if q['designator']=='R5');b=ns['body'](c);otherb=unary_union([ns['body'](q)for q in cs if q['layer']==2 and q['designator']!='R5'and ns['body'](q)is not None]);pads=[q for q in m.pads if q[3].startswith('R5.')]
foreign={n:unary_union([g for nn,ll,g,id in m.obs if 2 in ll and nn!=n and not id.startswith('R5.')and id not in rm])for n in ['VSYS','PA_GAIN']};keep=unary_union([g for ll,g in a.special if 2 in ll]);found=[]
for ix in range(25,106):
 for iy in range(275,354):
  x,y=ix*.2,iy*.2;dx=x-c['x']*.0254;dy=y-c['y']*.0254;bb=translate(b,dx,dy)
  if bb.distance(otherb)<.9999 or bb.intersects(keep):continue
  if any(translate(g,dx,dy).distance(foreign[n])<.152 or translate(g,dx,dy).intersects(keep)for n,ll,g,id in pads):continue
  cost=math.dist((x,y),(11.5,64.8))
  if y>68.7:cost+=5
  found.append((cost,x,y))
found.sort();print(found[:30]);(m.C/'E23-R5-free-sites.json').write_text(json.dumps(found,indent=2))
