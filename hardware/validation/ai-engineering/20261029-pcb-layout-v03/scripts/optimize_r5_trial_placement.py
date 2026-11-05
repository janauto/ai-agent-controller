#!/usr/bin/env python3
"""Bounded placement search; preserves old routed copper, rules and layer count."""
import json,copy,math
from pathlib import Path
from shapely.geometry import Point,LineString
from shapely.ops import unary_union
import check_geometry as g
from audit_copper_connectivity import pad_shape,native_records
from pcb_validation_rules import DefaultClearance,native_keepouts,native_slots
P=Path(__file__).resolve().parents[1];snap='r5-main-trial-placement-readback.json';D=json.loads((P/'snapshots'/snap).read_text())['result'];rule=DefaultClearance(D);regions=native_keepouts(D);slots=native_slots(D);by={v['component']['designator']:v['component']for v in D['devices']}
movable=['C9','U10','C21','J5','R17','R18','C22','R19'];tracks=[];holes=[]
for h,b in native_records(D):
 if h['type']=='LINE':tracks.append((h['id'],b['netName'],{b['layerId']},LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2,16),'line'))
 if h['type']=='VIA':
  pt=Point(b['centerX']*.0254,b['centerY']*.0254);tracks.append((h['id'],b['netName'],{1,2},pt.buffer(b['viaDiameter']*.0254/2,16),'via'));holes.append((h['id'],pt.buffer(b['holeDiameter']*.0254/2,16)))
for s in slots:tracks.append((s['id'],'',s['layers'],s['shape'],'slot'))
def shapes(c):
 f=g.load_footprint(c);ns={p['padNumber']:p['net']for p in c['pads']};pads=[];body=[]
 for h,b in f['records']:
  if h['type']=='PAD':pads.append((c['designator']+'.'+b['num'],ns.get(b['num'],''),{1,2}if b['layerId']==12 else{c['layer']},g.transform(pad_shape(b),c),'th_pad'if b['layerId']==12 else'pad'))
  if h['type']=='POLY'and b.get('layerId')==48:body.append(g.transform(g.pathshape(b['path']),c))
 return pads,unary_union(body+[p[3]for p in pads]).convex_hull
fixed=[];bodies=[]
for ref,c in by.items():
 if ref in movable:continue
 ps,bd=shapes(c);fixed+=ps;bodies.append((ref,c['layer'],bd))
fixed+=tracks

def valid(c):
 ps,body=shapes(c);errors=[]
 for ref,l,bd in bodies:
  if c['layer']==l and body.distance(bd)<.25-1e-5:errors.append('body:'+ref)
 for r in regions:
  if c['layer']in r['layers'] and 'COMPONENT'in r['prohibit']and body.distance(r['shape'])<.1-1e-5:errors.append('body_keepout:'+r['id'])
 for p in ps:
  if not g.OUTLINE.buffer(-rule.get(p[4],'edge')+1e-5).covers(p[3]):errors.append('edge:'+p[0])
  for r in regions:
   if p[2]&r['layers'] and 'PAD'in r['prohibit']and p[3].intersects(r['shape']):errors.append('pad_keepout:'+r['id'])
  for ob in fixed:
   if p[2]&ob[2]and(not p[1]or p[1]!=ob[1])and p[3].distance(ob[3])<rule.get(p[4],ob[4])-1e-5:errors.append('copper:'+ob[0])
  for hid,hs in holes:
   if p[3].distance(hs)<rule.get('hole',p[4])-1e-5:errors.append('drill:'+hid)
  if c['designator']=='C9'and not any(t[1]==p[1]and t[2]&p[2]and t[3].intersects(p[3])for t in tracks):errors.append('C9_existing_connection:'+p[0])
 return sorted(set(errors)),ps,body
moves=[];before_errors={}
for ref in movable:
 c=by[ref];x0,y0=c['x']*.0254,c['y']*.0254;before_errors[ref]=valid(c)[0];candidates=[]
 seed={'U10':(21.8,57.8,90),'C21':(22,61.8,90)}.get(ref,(x0,y0,c['rotation']))
 radius=40 if ref in ['R17','R18','C22','R19'] else (30 if ref=='U10' else 16)
 for ix in range(-radius,radius+1):
  for iy in range(-radius,radius+1):
   x,y=seed[0]+ix*.1,seed[1]+iy*.1
   if ref=='C9'and(abs(iy)>.5 or abs(ix)>4):continue
   candidates.append((ix*ix+iy*iy,x,y))
 chosen=None
 if ref=='U10':
  for tx,ty in [(5.6,73.1),(7.4,73.7),(5,73.1)]:
   t=copy.deepcopy(c);t.update(x=tx/.0254,y=ty/.0254);print('probe',tx,ty,valid(t)[0],flush=True)
 for _,x,y in sorted(candidates):
  q=copy.deepcopy(c);q.update(x=x/.0254,y=y/.0254,rotation=seed[2]);errors,ps,body=valid(q)
  if not errors:chosen=q;break
 if chosen is None:raise RuntimeError('No bounded candidate for '+ref+'; baseline conflicts '+str(before_errors[ref]))
 moves.append({'ref':ref,'id':c['primitiveId'],'from':{'x':x0,'y':y0,'rotation':c['rotation']},'to':{'x':chosen['x']*.0254,'y':chosen['y']*.0254,'rotation':chosen['rotation']}});fixed+=ps;bodies.append((ref,chosen['layer'],body));print(ref,moves[-1]['to'],flush=True)
plan={'source_snapshot':snap,'scope':'R5 trial placement clearance repair; no new routes, no copper deletion or rule relaxation','component_moves':moves,'lines':[],'vias':[],'original_detected_conflicts':before_errors};(P/'snapshots/r5-placement-repair-plan-r2.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n')
print('bounded placement candidates found; native DRC and independent full audit still required')
