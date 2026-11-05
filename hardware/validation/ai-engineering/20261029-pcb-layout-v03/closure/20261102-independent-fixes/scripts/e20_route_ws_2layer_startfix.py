exec(open('/tmp/e20_route_ws.py').read().split('start=(27,260)')[0])
unions={1:union,2:unary_union([o.buffer(clear)for i,n,ls,o in obs if n!=net and 2 in ls])};blocked={lay:shapely.contains_xy(g,xx,yy)for lay,g in unions.items()};viaobs=unary_union([o.buffer(.3+.1524+.005)for i,n,ls,o in obs if n!=net and ls.intersection({1,2})]+[LineString(power).buffer(.2+.3+.1524+.005)]);novia=shapely.contains_xy(viaobs,xx,yy)
novia[260,27]=False;start=(27,260,2);goal=(102,15,1);q=[(0,0,start)];dist={start:0};prev={};dirs=[(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]
while q:
 _,cost,p=heapq.heappop(q)
 if cost!=dist[p]:continue
 if p==goal:break
 neighbors=[]
 for dx,dy in dirs:
  v=(p[0]+dx,p[1]+dy,p[2]);b=blocked[p[2]]
  if not(0<=v[0]<nx and 0<=v[1]<ny)or b[v[1],v[0]]:continue
  if dx and dy and(b[p[1],v[0]]or b[v[1],p[0]]):continue
  neighbors.append((v,math.hypot(dx,dy)))
 if not novia[p[1],p[0]]:neighbors.append(((p[0],p[1],3-p[2]),100))
 for v,c in neighbors:
  nc=cost+c
  if nc<dist.get(v,1e100):dist[v]=nc;prev[v]=p;heapq.heappush(q,(nc+math.dist(v[:2],goal[:2]),nc,v))
print("visited",len(dist),"reachedgoal",goal in prev);assert goal in prev,'NO ROUTE'
p=[goal]
while p[-1]!=start:p.append(prev[p[-1]])
p.reverse();segments=[];vias=[];group=[p[0]]
for a,b in zip(p,p[1:]):
 if a[2]!=b[2]:segments.append(group);vias.append([round(x0+a[0]*step,4),round(y0+a[1]*step,4)]);group=[b]
 else:group.append(b)
segments.append(group);out=[]
for group in segments:
 simple=[group[0]]
 for j in range(1,len(group)-1):
  if(group[j][0]-group[j-1][0],group[j][1]-group[j-1][1])!=(group[j+1][0]-group[j][0],group[j+1][1]-group[j][1]):simple.append(group[j])
 simple.append(group[-1]);pts=[(round(x0+x*step,4),round(y0+y*step,4))for x,y,l in simple];result=[pts[0]];k=0;lay=group[0][2]
 while k<len(pts)-1:
  best=k+1
  for j in range(k+2,len(pts)):
   dx,dy=abs(pts[j][0]-pts[k][0]),abs(pts[j][1]-pts[k][1])
   if min(dx,dy)>1e-5 and abs(dx-dy)>1e-5:continue
   if not LineString([pts[k],pts[j]]).intersects(unions[lay]):best=j
  result.append(pts[best]);k=best
 out.append({'layer':lay,'points':result})
out[-1]['points'].append((10.6,41.5));print('segments',out,'vias',vias)
(C/'E20-I2S_WS-route-plan.json').write_text(json.dumps({'routes':out,'vias':vias,'width_mm':.16,'via_diameter_mm':.6,'hole_diameter_mm':.3,'clearance_mm':.1524,'algorithm':'2-layer 8-neighbor A* 0.1mm grid with 10mm via penalty and 0.015mm margin; 45/90 pruning; copper-only broadphase, native DRC required'},indent=2))
