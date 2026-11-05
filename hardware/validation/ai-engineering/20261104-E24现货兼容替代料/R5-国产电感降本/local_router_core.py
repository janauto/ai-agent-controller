from pathlib import Path
import json,math,heapq,time,uuid,sys
import numpy as np
from scipy.ndimage import distance_transform_edt
from shapely.geometry import Point,LineString,Polygon,box
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
from shapely import contains_xy,prepare
C=Path('/tmp/pack-v03-e21-cache')
def masks(net):
 blocked=[];via=[]
 for layer in [1,2]:
  parts=[g.buffer(.1521+width/2+.002)for n,ls,g,i in obs if n!=net and layer in ls]
  parts +=[g.buffer(width/2+.012)for ls,g in special if layer in ls]
  vg=[g.buffer(.1521+.25+.002)for n,ls,g,i in obs if n!=net and layer in ls]+[g.buffer(.25+.005)for ls,g in special if layer in ls]
  for q in new:
   if q['net']==net:continue
   g=LineString(q['points']).buffer(q.get('width',width)/2)if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
   if layer in q['layers']:parts.append(g.buffer(.16+width/2+.005));vg.append(g.buffer(.16+.25+.005))
  u=unary_union(parts);v=unary_union(vg);prepare(u);prepare(v);blocked.append(contains_xy(u,X,Y));via.append(contains_xy(v,X,Y))
 return np.array(blocked),np.logical_or(*via)

def node(pt,layer):return ((layer-1)*H+round((pt[1]-ys[0])/S))*W+round((pt[0]-xs[0])/S)
def decode(v):l,k=divmod(v,SZ);y,x=divmod(k,W);return l,y,x

def route(net,a,b,al=1,bl=1,point_mode=False):
 block,vm=masks(net);start=node(a,al);goal=node(b,bl);gl,gy,gx=decode(goal)
 dist=np.full(2*SZ,np.inf);prev=np.full(2*SZ,-1,dtype=np.int32);dist[start]=0
 candidates=[(q,LineString(q['points']).buffer(q.get('width',.16)/2) if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2))for q in new if q['net']==net]
 candidates += [({'layers':list(ls)},g) for n,ls,g,i in obs if n==net]
 def component(pt,lay):
  connected={i for i,(q,g)in enumerate(candidates)if lay in q['layers'] and g.distance(Point(*pt))<.08}
  while True:
   more={i for i,(q,g)in enumerate(candidates)if i not in connected and any(set(q['layers']).intersection(candidates[j][0]['layers'])and g.distance(candidates[j][1])<.005 for j in connected)}
   if not more:break
   connected|=more
  targets=np.zeros_like(block)
  for l in [0,1]:
   gs=[g.buffer(-.015)for i,(q,g)in enumerate(candidates)if i in connected and l+1 in q['layers']]
   if l+1==lay:gs.append(Point(*pt).buffer(.04))
   gg=unary_union(gs);prepare(gg);targets[l]=contains_xy(gg,X,Y)&~block[l]
  return targets
 targets=component(b,bl);sources=component(a,al)
 if point_mode:
  sources[:]=False;targets[:]=False
  sl,sy,sx=decode(start);tl,ty,tx=decode(goal)
  if block[sl,sy,sx] or block[tl,ty,tx]:raise RuntimeError((net,"forced waypoint blocked",a,b))
  sources[sl,sy,sx]=True;targets[tl,ty,tx]=True
 if not targets.any()or not sources.any():raise RuntimeError((net,'empty terminal mask'))
 ht=distance_transform_edt(~np.logical_or(*targets))*S
 def heuristic(l,y,x):return ht[y,x]
 q=[]
 for u in np.flatnonzero(sources):
  l,y,x=decode(int(u));dist[u]=0;heapq.heappush(q,(heuristic(l,y,x),0,int(u)))
 count=0;tt=time.time()
 while q:
  _,cost,u=heapq.heappop(q)
  if cost>dist[u]+1e-8:continue
  if targets[decode(u)]:goal=u;break
  l,y,x=decode(u);count+=1
  for dy,dx in [(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1)]:
   yy=y+dy;xx=x+dx
   if not(0<=yy<H and 0<=xx<W) or block[l,yy,xx]:continue
   if dy and dx and (block[l,y,xx]or block[l,yy,x]):continue
   v=(l*H+yy)*W+xx;nc=cost+S*(1.41421356237 if dx and dy else 1)*(1 if l==0 else 1.025)
   if nc<dist[v]-1e-8:dist[v]=nc;prev[v]=u;heapq.heappush(q,(nc+heuristic(l,yy,xx),nc,v))
  if not vm[y,x] and not block[1-l,y,x]:
   v=((1-l)*H+y)*W+x;nc=cost+2.5
   if nc<dist[v]-1e-8:dist[v]=nc;prev[v]=u;heapq.heappush(q,(nc+heuristic(1-l,y,x),nc,v))
 else:raise RuntimeError((net,'no route',count))
 path=[];u=goal
 while u!=-1:path.append(decode(u));u=prev[u]
 path.reverse();segments=[];startpt=(float(xs[path[0][2]]),float(ys[path[0][1]]));layer=path[0][0]+1;pts=[startpt];lastdir=None
 for p0,p1 in zip(path,path[1:]):
  l,y,x=p1;xy=(float(xs[x]),float(ys[y]));di=(l-p0[0],y-p0[1],x-p0[2])
  if di[0]:
   pts.append(xy);segments.append({'type':'line','net':net,'layers':[layer],'points':pts});segments.append({'type':'via','net':net,'layers':[1,2],'points':[xy]});layer=l+1;pts=[xy];lastdir=None
  else:
   if lastdir is not None and di!=lastdir:pts.append((float(xs[p0[2]]),float(ys[p0[1]])))
   lastdir=di
 pts.extend([(float(xs[path[-1][2]]),float(ys[path[-1][1]]))]);segments.append({'type':'line','net':net,'layers':[layer],'points':pts})
 for s in segments:
  if s['type']=='line':s['points']=[p for i,p in enumerate(s['points']) if not i or math.dist(p,s['points'][i-1])>1e-6]
  if s['type']=='line':s['width']=width
  if s['type']=='via'or len(s['points'])>1:new.append(s)
 print(net,'length',round(sum(LineString(s['points']).length for s in segments if s['type']=='line'and len(s['points'])>1),2),'vias',sum(s['type']=='via'for s in segments),'expanded',count,'sec',round(time.time()-tt,1),flush=True)
 (C/'latest-route-plan.json').write_text(json.dumps(new,indent=2,default=int))

