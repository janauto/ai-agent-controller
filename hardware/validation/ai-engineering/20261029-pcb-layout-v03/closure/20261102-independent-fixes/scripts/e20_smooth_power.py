exec(open('/tmp/e20_geometry.py').read().split("if __name__")[0])
from shapely.strtree import STRtree
from shapely.ops import unary_union
p=json.loads((C/'E20-VBUS-preserve-ground-route-plan.json').read_text());soft=set(p['soft_ground_ids']);trees={l:STRtree([o for i,n,ls,o in obs if n!='VBUS_FUSED' and i not in soft and l in ls]+[Point(5,17).buffer(2.5),Point(19,17).buffer(2.5)])for l in [1,2]};usb=unary_union([o.buffer(.2+.1524)for i,n,ls,o in obs if n in ['USB_D_PLUS','USB_D_MINUS'] and 2 in ls])
for ai,a in enumerate(p['routes']):
 if ai==0:continue
 pts=a['points'];out=[pts[0]];k=0;l=a['layer']
 while k<len(pts)-1:
  chosen=None
  for j in range(len(pts)-1,k,-1):
   x,y=pts[k];xx,yy=pts[j];dx,dy=xx-x,yy-y;d=min(abs(dx),abs(dy));sx=1 if dx>=0 else-1;sy=1 if dy>=0 else-1
   for m in [(x+sx*d,y+sy*d),(xx-sx*d,yy-sy*d)]:
    cand=[pts[k],m,pts[j]];cand=[v for z,v in enumerate(cand)if z==0 or math.dist(v,cand[z-1])>1e-6];g=LineString(cand)
    if len(trees[l].query(g.buffer(.2+.1574),predicate='intersects')):continue
    old=LineString(pts[k:j+1]);
    if l==1 and g.intersection(usb).length>old.intersection(usb).length+.01:continue
    chosen=(j,cand);break
   if chosen:break
  if chosen is None:chosen=(k+1,[pts[k],pts[k+1]])
  k,cand=chosen;out.extend(cand[1:])
 a['points']=out
p['conflicts']=[check('VBUS_FUSED',a['layer'],a['points'],.4,limit=.1524)for a in p['routes']];p['length_mm']=sum(LineString(a['points']).length for a in p['routes']);print('length',p['length_mm']);print(p['routes']);print('conflicts',p['conflicts']);(C/'E20-VBUS-smoothed-plan.json').write_text(json.dumps(p,indent=2))
