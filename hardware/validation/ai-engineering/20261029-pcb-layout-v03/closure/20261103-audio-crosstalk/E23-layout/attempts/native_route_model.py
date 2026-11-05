"""Current native geometry for scoped repairs. Offline model never substitutes native DRC."""
import route_audio as a
import json,sys,math
from pathlib import Path
from shapely.geometry import Point,LineString,Polygon,box
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
from shapely import contains_xy,prepare
C=Path('/tmp/pack-v03-e21-cache')
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03')
sys.path.insert(0,str(P/'scripts'))
from audit_bottom_pour import geometry as pour_geometry
base_masks=a.masks

def load(name,ignore=(),ground_pours=False):
 global r,rows,pads,obs
 r=json.loads((C/(name+'.json')).read_text())['result'];a.r=r
 rows=[tuple(json.loads(v)for v in s.split('||',1))for s in r['source'].split('|\n')if s.strip()];obs=[];pads=[]
 for h,b in rows:
  if h.get('id')in ignore:continue
  if h['type']=='LINE':obs.append((b['netName'],{b['layerId']},LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
  if h['type']=='VIA':obs.append((b['netName'],{1,2},Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),h['id']))
 for ref,pp in r['pins'].items():
  for p in pp:
   ap=p['pad'];typ=ap[0]
   if typ=='POLYGON':g=a.pathpoly(ap[1])
   else:
    w,hh=ap[1]*.0254,ap[2]*.0254;g=box(-w/2,-hh/2,w/2,hh/2)
    if typ in ['ELLIPSE','ROUND']:g=scale(Point(0,0).buffer(1),w/2,hh/2)
    if typ=='OVAL':g=LineString([(-max(w-hh,0)/2,-max(hh-w,0)/2),(max(w-hh,0)/2,max(hh-w,0)/2)]).buffer(min(w,hh)/2)
    if typ=='RECT'and len(ap)>3 and ap[3]:
     rad=ap[3]*min(w,hh)/200;g=box(-w/2+rad,-hh/2+rad,w/2-rad,hh/2-rad).buffer(rad,32)
    g=translate(rotate(g,p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254)
   row=(p['net'],{1,2}if p['layer']==12 else{p['layer']},g,ref+'.'+p['padNumber']+'.'+p['primitiveId']);obs.append(row);pads.append(row)
 if ground_pours:
  metas={h['id']:b for h,b in rows if h['type']=='POUR'}
  for h,b in rows:
   if h['type']=='POURED':
    parent=json.loads(h['id'])[1];meta=metas[parent];g=unary_union([pour_geometry(f)for f in b['pourFill']]);assert g.bounds[2]<24.01 and g.bounds[3]<94.51
    for i,gg in enumerate(g.geoms if hasattr(g,'geoms')else[g]):obs.append((meta['netName'],{meta['layerId']},gg,'pour.'+parent+'.'+str(i)))
 a.obs=obs;a.new=[];a.special=[]
 for h,b in rows:
  if h['type']=='REGION'and 'TRACK'in b.get('prohibitType',[]):
   for path in b['path']:a.special.append(({1,2}if b['layerId']==12 else{b['layerId']},a.pathpoly(path)))
 for xy in [(12,72.5),(5,14.5),(19,14.5)]:a.special.append(({1,2},Point(*xy).buffer(2.5)))
 # Native slot-to-track clearance is0.30mm, measured from0.20mm-radius acoustic hole.
 a.special.append(({1,2},Point(4.71032332,68.50001286).buffer(.50)))
 def masks(n):
  blocked,vias=base_masks(n);pg=unary_union([g.buffer(.35)for nn,ll,g,id in pads]);prepare(pg);vias|=contains_xy(pg,a.X,a.Y);return blocked,vias
 a.masks=masks
 return r

def validate(q):
 net=q['net'];ls=set(q['layers']);g=LineString(q['points']).buffer(q['width']/2)if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
 obstacles=list(obs)
 for i,p in enumerate(a.new):
  gg=LineString(p['points']).buffer(p['width']/2)if p['type']=='line'else Point(p['points'][0]).buffer(p.get('diameter',.5)/2)
  obstacles.append((p['net'],set(p['layers']),gg,'new'+str(i)))
 bad=[(id,n,g.distance(gg))for n,ll,gg,id in obstacles if n!=net and ls&ll and g.distance(gg)<.15199 and not id.startswith('pour.')]
 bad+=[('keepout','',0)for ll,gg in a.special if ls&ll and g.intersects(gg)]
 if q['type']=='via':bad +=[(id,'via-pad gap',g.distance(gg))for n,ll,gg,id in pads if g.distance(gg)<.09999]
 if bad:raise RuntimeError(bad)
 a.new.append(q)

def write_plan(name,source,remove):
 result={'source':source+'.json','remove':remove,'routes':a.new,'native_applied':False,'native_drc':'NOT_RUN'};(C/(name+'-plan.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=int));return result
