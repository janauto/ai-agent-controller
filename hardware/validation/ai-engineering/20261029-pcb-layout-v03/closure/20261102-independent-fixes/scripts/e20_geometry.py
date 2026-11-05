from pathlib import Path
import json,math
from shapely.geometry import Point,LineString,box,Polygon
from shapely.affinity import rotate,translate
C=Path('/tmp/pack-v03-e20-cache');r=json.loads((C/'E20-geometry-source.json').read_text())['result'];rows={};obs=[]
for l in r['source'].splitlines():
 h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'));rows[h.get('id','')]=[h,b];net=b.get('netName','')
 if h['type']=='LINE':obs.append((h['id'],net,{b['layerId']},LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2)))
 if h['type']=='VIA':obs.append((h['id'],net,{1,2},Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2)))
for pads in r['pins'].values():
 for p in pads:
  a=p['pad']
  if a[0]=='POLYGON':
   assert all(v=='L' for v in a[1]if isinstance(v,str));v=[v*.0254 for v in a[1]if isinstance(v,(int,float))];g=Polygon(list(zip(v[::2],v[1::2])));obs.append((p['primitiveId'],p['net'],{p['layer']},g));continue
  w=a[1]*.0254;hh=a[2]*.0254;g=box(-w/2,-hh/2,w/2,hh/2)
  if a[0]in['ELLIPSE','ROUND']:g=Point(0,0).buffer(max(w,hh)/2)
  g=translate(rotate(g,p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254);obs.append((p['primitiveId'],p['net'],{1,2}if p['layer']==12 else{p['layer']},g))
def check(net,layer,pts,width,exclude=set(),limit=.16):
 g=LineString(pts).buffer(width/2)if len(pts)>1 else Point(pts[0]).buffer(width/2)
 return [(i,n,round(g.distance(o),5))for i,n,ls,o in obs if i not in exclude and n!=net and layer in ls and g.distance(o)<limit]
if __name__=='__main__':
 for x in [2.3,2.5,2.7,2.9,3.1,3.3]:
  pts=[(2.8,61.2),(x,61.2-abs(x-2.8)),(x,29.9),(8.3,29.9-abs(8.3-x)),(8.3,13.9)];print(x,check('VBUS_FUSED',1,pts,.4))
 for xy in [(13,13.6),(15.1,13.5),(14.6,14.2),(12.5,13.5),(13.8,7.0),(15.5,7.7),(11.5,5.8),(11.5,6.0),(4.8,78.8),(5.8,77.5)]:print('ground via',xy,check('GND',1,[xy],.6)+check('GND',2,[xy],.6))
