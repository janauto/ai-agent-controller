exec(open('/tmp/e20_geometry.py').read().split("if __name__")[0])
from shapely.strtree import STRtree
p=json.loads((C/'E20-VBUS-smoothed-plan.json').read_text());ids=set(v[0]for cc in p['conflicts']for v in cc);old={'4128982451431a2b','76c3ddb49493e3d6','d53004ed073c7767','1d0e2ae3fb9b9ebb'}
hard=[o for i,n,ls,o in obs if i not in old and(n!='GND'or i not in rows)]
hard+=[LineString(a['points']).buffer(.2)for a in p['routes']]+[Point(xy).buffer(.3)for xy in p['vias']]
hard+=[Point(5,17).buffer(2.5),Point(19,17).buffer(2.5)];tree=STRtree(hard)
viaPts=[(b['centerX']*.0254,b['centerY']*.0254)for i,(h,b)in rows.items()if h['type']=='VIA'and i not in ids];moves=[]
for i in sorted(ids):
 h,b=rows[i];assert h['type']=='VIA';x,y=b['centerX']*.0254,b['centerY']*.0254;candidates=[]
 for dx in range(-60,61):
  for dy in range(-60,61):candidates.append((math.hypot(dx,dy)+.5*abs(dy),(round(x+dx*.05,5),round(y+dy*.05,5))))
 for cost,xy in sorted(candidates):
  if not .5<xy[0]<23.5:continue
  if len(tree.query(Point(xy).buffer(.3+.16),predicate='intersects')):continue
  if any(math.dist(xy,v)<.605 for v in viaPts):continue
  viaPts.append(xy);moves.append({'id':i,'from':[x,y],'to':xy});break
 else:raise RuntimeError(i)
p['ground_moves']=moves;p['extra_ground']=[[9.2,16.3],[9.6,19.4]]
for xy in p['extra_ground']:assert not len(tree.query(Point(xy).buffer(.3+.16),predicate='intersects')),xy
print(moves);(C/'E20-VBUS-ground-plan.json').write_text(json.dumps(p,indent=2))
