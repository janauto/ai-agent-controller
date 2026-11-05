exec(open('/tmp/e20_geometry.py').read().split("if __name__")[0])
import numpy as np,heapq,shapely
from shapely.ops import unary_union
# Use only copper pads/tracks/vias as broad-phase obstacles; native DRC remains final.
obs=[v for v in obs if not(v[1]=='GND' and rows.get(v[0],[{}])[0].get('type')=='LINE')]
net='I2S_WS';layer=1;clear=.1524+.08+.005
geoms=[o.buffer(clear)for i,n,ls,o in obs if n!=net and layer in ls]
# reserve the planned replacement power trunk
power=[(2.8,61.2),(.5,58.9),(.5,13.6),(3,11.1),(8.3,11.1),(8.3,13.9)]
geoms.append(LineString(power).buffer(.2+clear));union=unary_union(geoms)
x0,y0,step=.4,40.05,.1;nx,ny=233,310
xx,yy=np.meshgrid(x0+np.arange(nx)*step,y0+np.arange(ny)*step);blocked=shapely.contains_xy(union,xx,yy)
start=(27,260);goal=(102,15)
assert not blocked[start[1],start[0]],'start blocked';assert not blocked[goal[1],goal[0]],'goal blocked'
q=[(0,0,start)];dist={start:0};prev={};dirs=[(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]
while q:
 _,cost,p=heapq.heappop(q)
 if cost!=dist[p]:continue
 if p==goal:break
 for dx,dy in dirs:
  v=(p[0]+dx,p[1]+dy)
  if not(0<=v[0]<nx and 0<=v[1]<ny)or blocked[v[1],v[0]]:continue
  if dx and dy and(blocked[p[1],v[0]]or blocked[v[1],p[0]]):continue
  nc=cost+math.hypot(dx,dy)
  if nc<dist.get(v,1e100):dist[v]=nc;prev[v]=p;heapq.heappush(q,(nc+math.dist(v,goal),nc,v))
assert goal in prev,'NO ROUTE'
p=[goal]
while p[-1]!=start:p.append(prev[p[-1]])
p.reverse();simple=[p[0]]
for j in range(1,len(p)-1):
 if(p[j][0]-p[j-1][0],p[j][1]-p[j-1][1])!=(p[j+1][0]-p[j][0],p[j+1][1]-p[j][1]):simple.append(p[j])
simple.append(p[-1]);pts=[(3.1,66.05)]+[(round(x0+x*step,4),round(y0+y*step,4))for x,y in simple]
# greedy line of sight pruning only along legal 45/90 degree vectors
out=[pts[0]];k=0
while k<len(pts)-1:
 best=k+1
 for j in range(k+2,len(pts)):
  dx,dy=abs(pts[j][0]-pts[k][0]),abs(pts[j][1]-pts[k][1])
  if min(dx,dy)>1e-5 and abs(dx-dy)>1e-5:continue
  if not LineString([pts[k],pts[j]]).intersects(union):best=j
 out.append(pts[best]);k=best
print('segments',len(out)-1,'length',LineString(out).length,'pts',out)
print('narrowphase',check(net,1,out,.16))
(C/'E20-I2S_WS-route-plan.json').write_text(json.dumps({'points':out,'width_mm':.16,'layer':1,'clearance_mm':.1524,'algorithm':'8-neighbor A* at 0.1mm, extra 0.015mm margin, 45/90 line-of-sight pruning; source broad-phase only, native DRC required','excluded_own_net':'I2S_WS','length_mm':LineString(out).length},indent=2))
