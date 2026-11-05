"""Place native reference attributes near their actual component, by face.
Conservative text rectangles are proposal geometry; Gerber glyph review is required.
"""
from pathlib import Path
import json,math,itertools
from shapely.geometry import Point,LineString,Polygon,box
from shapely.ops import unary_union
from shapely.affinity import rotate,translate,scale
from shapely.prepared import prep
import check_geometry as g
from audit_copper_connectivity import pad_shape
from audit_bottom_pour import points
P=Path(__file__).resolve().parents[1]
S=json.loads(Path('/tmp/main-r7-20261101-before.json').read_text())['result']
A=json.loads(Path('/tmp/main-r7-silkscreen-reopened-attrs.json').read_text())['result']['attributes']
cache=Path('/tmp/pack-v03-footprints-assembly.json')
if cache.exists():g._footprint_cache.update(json.loads(cache.read_text()))
components={d['component']['primitiveId']:d['component']for d in S['devices']}
bodies={};fixed={1:[],2:[]}
for cid,c in components.items():
 f=g.load_footprint(c);assert f['header']['uuid']==c['footprint']['uuid'];shapes=[]
 for h,b in f['records']:
  typ=h['type'];lay=b.get('layerId')
  if typ=='PAD':
   s=g.transform(pad_shape(b),c);shapes.append(s)
   for l in ([1,2]if lay==12 else[c['layer']]):fixed[l].append(s.buffer(.25))
  if typ=='POLY'and lay==48:shapes.append(g.transform(g.pathshape(b['path']),c))
  if lay in(3,4)and typ in('POLY','FILL'):
   paths=b['path']if typ=='FILL'else[b['path']]
   for a in paths:
    if a[0]=='CIRCLE':s=Point(a[1]*.0254,a[2]*.0254).buffer(a[3]*.0254,64).boundary.buffer(b['width']*.0254/2)
    elif a[0]=='R':
     # Conservative rectangle envelope covers both vertical-origin conventions.
     x,y,w,hh=[v*.0254 for v in a[1:5]];s=box(x,y-hh,x+w,y+hh).buffer(b['width']*.0254/2)
    else:
     xy=[(x*.1,y*.1)for x,y in points(a)]
     s=Polygon(xy)if typ=='FILL'else LineString(xy).buffer(b['width']*.0254/2)
    fixed[c['layer']].append(g.transform(s,c).buffer(.15))
 body=unary_union(shapes);bodies[c['designator']]=body;fixed[c['layer']].append(body.buffer(.2))
for l in(1,2):fixed[l]+=[Point(x,y).buffer(2.5)for x,y in[(5,14.5),(19,14.5),(12,72.5)]]
allowed=g.OUTLINE.buffer(-.3);obs={l:prep(unary_union(fixed[l]))for l in(1,2)}
attrs=[a for a in A if a['key']=='Designator'];placed={1:[],2:[]};plan=[];failed=[]
# Label tight parts first; IC labels last can use larger nearby clear areas.
attrs.sort(key=lambda a:(a['value'].startswith('U'),bodies[a['value']].area,-len(a['value'])))
for a in attrs:
 c=components[a['parentPrimitiveId']];ref=a['value'];body=bodies[ref];x0,y0,x1,y1=body.bounds;cx,cy=(x0+x1)/2,(y0+y1)/2;l=c['layer'];candidates=[]
 for font in(60,):
  height=font*.0254*(.8244445-.2555555)+.1524+.02;width=len(ref)*font*.0254*.70+.1524+.02
  for rot in(0,90):
   w,h=(width,height)if rot==0 else(height,width)
   for offset in [0,.25,-.25,.5,-.5,.75,-.75,1,-1,1.5,-1.5,2,-2,2.5,-2.5,3,-3]:
    for extra in(0,.5,1,1.5,2):
     for x,y in[(cx+offset,y1+.25+h/2+extra),(cx+offset,y0-.25-h/2-extra),(x1+.25+w/2+extra,cy+offset),(x0-.25-w/2-extra,cy+offset)]:
      rect=box(x-w/2,y-h/2,x+w/2,y+h/2)
      if not allowed.covers(rect)or obs[l].intersects(rect)or any(rect.distance(o)<.2 for o in placed[l]):continue
      own=rect.distance(body);others=min((rect.distance(bodies[cc['designator']])for cc in components.values()if cc['layer']==l and cc['designator']!=ref),default=100)
      score=own+math.hypot(x-cx,y-cy)*.12+max(0,own-others)*3+(0.2 if rot else 0)+(0.5 if font==40 else 0)
      candidates.append((score,x,y,rot,font,rect))
 if not candidates:failed.append(ref);continue
 _,x,y,rot,font,rect=min(candidates,key=lambda z:z[0]);placed[l].append(rect)
 # Native LEFT_BOTTOM anchor; guard rectangle includes half-stroke on all sides.
 hw=len(ref)*font*.0254*.70+.1524;hh=font*.0254*1.08
 vx,vy=(hw/2,hh/2)if rot==0 else(-hh/2,hw/2)
 ox,oy=x-(-vx if l==2 else vx),y-vy # Native bottom silk mirrors the rotated glyph about world X.
 plan.append(dict(id=a['primitiveId'],ref=ref,before=a,property=dict(x=ox/.0254,y=oy/.0254,fontSize=font,lineWidth=6,rotation=rot,alignMode=3),bounds_mm=list(rect.bounds),font_height_mm=font*.0254,side=l))
result=dict(snapshot='main-r7-20261101-before.json',scope='Silkscreen attribute proposal; no component/pad/net changes. Conservative box screen only; native/Gerber readback still required.',source='https://www.jlc.com/portal/q6i10417.html',changes=plan,failed=failed)
(P/'snapshots/main-r7-silkscreen-plan-r2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print('placed',len(plan),'failed',failed,flush=True)
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,axs=plt.subplots(1,2,figsize=(9,16))
for l,ax in enumerate(axs,1):
 ax.plot(*g.OUTLINE.exterior.xy,color='black')
 for c in components.values():
  if c['layer']!=l:continue
  body=bodies[c['designator']]
  for poly in (list(body.geoms)if hasattr(body,'geoms')else[body]):
   if poly.geom_type=='Polygon':ax.fill(*poly.exterior.xy,color='#a6cebe',alpha=.65)
 for a in plan:
  if a['side']!=l:continue
  x0,y0,x1,y1=a['bounds_mm'];ax.text((x0+x1)/2,(y0+y1)/2,a['ref'],ha='center',va='center',fontsize=9,rotation=a['property']['rotation']);ax.plot([x0,x1,x1,x0,x0],[y0,y0,y1,y1,y0],color='#aaa',lw=.3)
 ax.set_aspect('equal');ax.set_xlim(-1,25);ax.set_ylim(-1,101);ax.set_title(('A / TOP','B / BOTTOM (XY projection)')[l-1])
fig.suptitle('R7 reference-label proposal — native coordinates; not an EDA screenshot')
fig.savefig(P/'demonstration/main-r7-silkscreen-proposal-r2.png',dpi=160);plt.close(fig)
