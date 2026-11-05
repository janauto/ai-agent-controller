import runpy,math
from pathlib import Path
from shapely.geometry import LineString,Point
p=Path(__file__).resolve().parent
c=runpy.run_path(str(p/'reserve_r7_control_escapes.py'))
obs=c['obs'];rules=c['ctx']['rules'];allowed=c['allowed']
for net,xy,layer in [('SPK_DIN',(3.25,86.08),1),('SPK_DIN',(9.25,43.425),1)]:
 results=[]
 for ix in range(-18,19):
  for iy in range(-18,19):
   b=[round(xy[0]+ix*.1,4),round(xy[1]+iy*.1,4)]
   length=math.dist(xy,b)
   if not .7<length<1.8:continue
   line=LineString([xy,b]).buffer(.08,16);via=Point(*b).buffer(.3,32);hits=set();bad=False
   if not c['ctx']['g'].OUTLINE.buffer(-.3).covers(via):continue
   for oid,n,ls,s,k in obs:
    if k in ('pad','th_pad') and via.intersects(s):bad=True;break
    if n==net:continue
    if (layer in ls and line.distance(s)<rules.get('line',k)+.005) or via.distance(s)<rules.get('via',k)+.005:
     if k not in ('line','via') or n not in allowed:bad=True;break
     hits.add((oid,n))
   if not bad:results.append((len(hits),length,b,sorted(hits)))
 print('SITES',net,xy,sorted(results)[:10])
