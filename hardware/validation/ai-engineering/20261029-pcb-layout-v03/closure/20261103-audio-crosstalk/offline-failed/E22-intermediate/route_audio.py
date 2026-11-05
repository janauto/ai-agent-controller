from pathlib import Path
import json,math,heapq,time,uuid,sys
import numpy as np
from scipy.ndimage import distance_transform_edt
from shapely.geometry import Point,LineString,Polygon,box
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
from shapely import contains_xy,prepare
C=Path('/tmp/pack-v03-e21-cache');r=json.loads((C/'geometry.json').read_text())['result'];rows=[list(map(json.loads,l.split('||',1))) for l in r['source'].split('|\n')if l.strip()]
NETS={'I2S_WS','MIC_DOUT','I2S_BCLK'}; obs=[];special=[]
POWER_REMOVE={'2a940ea8905e2c25','0f57e87ecead82d5','d24b29a0e2c947a8'}
POWER_PATHS=[[(2.296,80),(.65,81.646),(.65,92),(1.8,92)],[(.65,84.3),(1.6,84.3)]]
def pathpoly(p):
 if p[0]=='CIRCLE':return Point(p[1]*.0254,p[2]*.0254).buffer(p[3]*.0254)
 a=[v*.0254 for v in p if isinstance(v,(int,float))];return Polygon(list(zip(a[::2],a[1::2])))
for h,b in rows:
 n=b.get('netName','');t=h['type']
 if h.get('id') in POWER_REMOVE:continue
 if t in ['LINE','VIA'] and n in NETS:continue
 if t=='LINE':obs.append((n,{b['layerId']},LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
 if t=='VIA':obs.append((n,{1,2},Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),h['id']))
 if t=='REGION' and 'TRACK'in b.get('prohibitType',[]):
  for p in b['path']:special.append(({1,2} if b['layerId']==12 else {b['layerId']},pathpoly(p)))
for i,pts in enumerate(POWER_PATHS):obs.append(('3V3',{2},LineString(pts).buffer(.3),'NEWPOWER'+str(i)))
for ref,ps in r['pins'].items():
 for p in ps:
  a=p['pad'];w=a[1]*.0254 if a[0]!='POLYGON'else 0;hh=a[2]*.0254 if a[0]!='POLYGON'else 0
  if a[0]=='POLYGON':g=pathpoly(a[1])
  else:
   g=box(-w/2,-hh/2,w/2,hh/2)
   if a[0] in ['ELLIPSE','ROUND']:g=scale(Point(0,0).buffer(1),w/2,hh/2)
   if a[0]=='OVAL':g=LineString([(-max(w-hh,0)/2,-max(hh-w,0)/2),(max(w-hh,0)/2,max(hh-w,0)/2)]).buffer(min(w,hh)/2)
   g=translate(rotate(g,p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254)
  obs.append((p['net'],{1,2}if p['layer']==12 else {p['layer']},g,ref+'.'+p['padNumber']))
for xy in [(12,72.5),(5,14.5),(19,14.5)]:special.append(({1,2},Point(*xy).buffer(2.5)))
# Offline screening target: >=0.508 mm USB clearance on both layers; not a vendor-specified native rule.
for n,ls,g,i in obs:
 if n.startswith('USB_D'):special.append(({1,2},g.buffer(.508)))
# keep audio away from class-D outputs and switching node, across both faces
for n,ls,g,i in obs:
 if n in ['SPK_OUT_P','SPK_OUT_N','SW']:special.append(({1,2},g.buffer(.4).difference(Point(8.5,42).buffer(6))))
S=.025; xs=np.arange(.4,23.451,S);ys=np.arange(25,94.101,S);X,Y=np.meshgrid(xs,ys); H,W=X.shape;SZ=H*W
new=[];width=.16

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

def pad(ref,n):
 p=next(p for p in r['pins'][ref]if p['padNumber']==str(n));return(p['x']*.0254,p['y']*.0254)
def line(n,l,pts):new.append({'type':'line','net':n,'layers':[l],'points':pts,'fixed':True})
def via(n,p,d=.6):new.append({'type':'via','net':n,'layers':[1,2],'points':[p],'diameter':d,'fixed':True})
def presets():
 line('I2S_BCLK',1,[pad('U1',4),(1.95,89.8906)]);via('I2S_BCLK',(1.95,89.8906),.5)
 line('I2S_BCLK',1,[pad('U3',4),(3.4,70.6)]);via('I2S_BCLK',(3.4,70.6))
 line('I2S_BCLK',1,[pad('U4',16),(10.2,43.025),(10.2,44)]);via('I2S_BCLK',(10.2,44))
 line('I2S_BCLK',2,[(10.2,44),(10.9,44.7),(10.9,45.3)]);via('I2S_BCLK',(10.9,45.3))
 line('I2S_WS',1,[pad('U3',1),(2.85,67.35),(2.85,67.3),(3.1,67.05),(4.1,67.05),(4.2,67.15)]);via('I2S_WS',(4.2,67.15))
 line('I2S_WS',1,[pad('U4',14),(10.25,41.65),(10.45,41.65),(10.6,41.5)])
 line('I2S_WS',1,[pad('U1',5),(1.95,88.6206)]);via('I2S_WS',(1.95,88.6206),.5)
 line('MIC_DOUT',1,[pad('U3',6),(2.5,68.3),(2.4,68.3),(2.1,68),(2.1,67.2),(2.7,66.6),(6.7,66.6),(7.1,67),(7.1,69.2),pad('R3',1)])
 line('MIC_DOUT',1,[pad('U1',6),(1.95,87.3506)]);via('MIC_DOUT',(1.95,87.3506),.5)
if __name__=='__main__':
 presets()
 for n,a,b,al,bl in [('I2S_BCLK',(1.95,89.8906),(3.4,70.6),2,2),('I2S_WS',(1.95,88.6206),(4.2,67.15),2,2),('MIC_DOUT',(1.95,87.3506),(7.1,69.2),2,1),('I2S_WS',(10.6,41.5),(4.2,67.15),1,2),('I2S_BCLK',(10.9,45.3),(3.4,70.6),1,2)]:route(n,a,b,al,bl)
