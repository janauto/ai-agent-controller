exec(open('/tmp/e20_geometry.py').read().split("if __name__")[0])
import numpy as np,heapq,shapely
from shapely.ops import unary_union
net='VBUS_FUSED';clear=.2+.1524+.005
soft={i for i,n,ls,o in obs if n=='GND' and i!='1c01c6f271df3c2f' and rows.get(i,[{}])[0].get('type') in ['LINE','VIA']};hard=[(i,n,ls,o)for i,n,ls,o in obs if i not in soft and n!=net]
holes=unary_union([Point(5,17).buffer(2.5),Point(19,17).buffer(2.5)])
unions={l:unary_union([o.buffer(clear)for i,n,ls,o in hard if l in ls]+[holes.buffer(.2)])for l in [1,2]}
x0,y0,step=.5,12,.1;nx,ny=231,521;xx,yy=np.meshgrid(x0+np.arange(nx)*step,y0+np.arange(ny)*step);blocked={l:shapely.contains_xy(u,xx,yy)for l,u in unions.items()}
vunion=unary_union([o.buffer(.3+.1524+.005)for i,n,ls,o in hard]+[holes.buffer(.3)]);novia=shapely.contains_xy(vunion,xx,yy)
penalty={l:np.zeros(xx.shape)for l in [1,2]}
for lay in [1,2]:
 for names,cost in [({'USB_D_PLUS','USB_D_MINUS'},50),({'I2S_WS','I2S_BCLK','MIC_DOUT'},10)]:
  gg=unary_union([o.buffer(clear)for i,n,ls,o in hard if n in names and (3-lay) in ls]);penalty[lay]+=shapely.contains_xy(gg,xx,yy)*cost
start=(78,19,1);goal=(23,492,1);assert not blocked[1][19,78];assert not blocked[1][492,23]
q=[(0,0,start)];dist={start:0};prev={};dirs=[(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]
while q:
 _,cost,p=heapq.heappop(q)
 if cost!=dist[p]:continue
 if p==goal:break
 ns=[];b=blocked[p[2]]
 for dx,dy in dirs:
  v=(p[0]+dx,p[1]+dy,p[2]);
  if not(0<=v[0]<nx and 0<=v[1]<ny)or b[v[1],v[0]]:continue
  if dx and dy and(b[p[1],v[0]]or b[v[1],p[0]]):continue
  ns.append((v,math.hypot(dx,dy)*(1+penalty[p[2]][v[1],v[0]])))
 if not novia[p[1],p[0]]:ns.append(((p[0],p[1],3-p[2]),100))
 for v,c in ns:
  nc=cost+c
  if nc<dist.get(v,1e100):dist[v]=nc;prev[v]=p;heapq.heappush(q,(nc+math.dist(v[:2],goal[:2]),nc,v))
print('visited',len(dist),'found',goal in prev,flush=True);assert goal in prev
p=[goal]
while p[-1]!=start:p.append(prev[p[-1]])
p.reverse();groups=[];vias=[];g=[p[0]]
for a,b in zip(p,p[1:]):
 if a[2]!=b[2]:groups.append(g);vias.append([round(x0+a[0]*step,4),round(y0+a[1]*step,4)]);g=[b]
 else:g.append(b)
groups.append(g);out=[]
for g in groups:
 simple=[g[0]]
 for j in range(1,len(g)-1):
  if(g[j][0]-g[j-1][0],g[j][1]-g[j-1][1])!=(g[j+1][0]-g[j][0],g[j+1][1]-g[j][1]):simple.append(g[j])
 simple.append(g[-1]);pts=[(round(x0+x*step,4),round(y0+y*step,4))for x,y,l in simple];out.append({'layer':g[0][2],'points':pts});print(g[0][2],pts,flush=True)
print('vias',vias,flush=True);violations=[check(net,v['layer'],v['points'],.4,limit=.1524)for v in out];print('conflicts',violations,flush=True)
(C/'E20-VBUS-preserve-ground-route-plan.json').write_text(json.dumps({'routes':out,'vias':vias,'width_mm':.4,'via_diameter_mm':.6,'hole_diameter_mm':.3,'clearance_mm':.1524,'soft_ground_ids':sorted(soft),'conflicts':violations,'algorithm':'two-layer 0.1mm grid A*, 10mm per via; 50x opposite USB projection cost, 10x I2S projection; GND tracks/vias are ripup candidates only; manufacturer hole R2.5 keepouts; native DRC required'},indent=2))
