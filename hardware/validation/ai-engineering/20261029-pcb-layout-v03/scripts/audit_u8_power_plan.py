import sys,json,pathlib,itertools,collections,argparse,hashlib
from shapely.geometry import Point,LineString,box
from shapely.affinity import rotate,translate,scale
P=pathlib.Path.cwd()/'hardware/validation/ai-engineering/20261029-pcb-layout-v03';sys.path.insert(0,str(P/'scripts'));import check_geometry as g
from pcb_validation_rules import DefaultClearance,native_keepouts,native_slots,fresh_skqg_keepouts,apply_planned_moves
from audit_copper_connectivity import pad_shape,native_records
from audit_bottom_pour import geometry as pour_geometry
from shapely.ops import unary_union
ap=argparse.ArgumentParser();ap.add_argument('--snapshot',default='snapshots/u8-footprint-main-reopened-after-reload.json');ap.add_argument('--plan',default='snapshots/u8-power-plan.json');ap.add_argument('--report',default='reports/U8电源布线预检.json');args=ap.parse_args()
D=json.loads((P/args.snapshot).read_text())['result'];plan=json.loads((P/args.plan).read_text());obstacles=[];pads=[]
rules=DefaultClearance(D);regions=native_keepouts(D)
apply_planned_moves(D,plan.get('component_moves',[]))
assert all(v['net'] in D['nets'] for v in plan['lines']+plan['vias']),'Candidate contains an unknown net'
slots=native_slots(D)
for slot in slots:obstacles.append((slot['id'],'',slot['layers'],slot['shape'],'slot'))
for dv in D['devices']:
 c=dv['component'];ref=c['designator'];f=g.load_footprint(c);nets={p['padNumber']:p['net']for p in c['pads']}
 assert f['header']['uuid']==c['footprint']['uuid'],ref
 for h,p in f['records']:
  if h['type']!='PAD':continue
  q=p['defaultPad'];w=q.get('width',0)*.0254;v=q.get('height',0)*.0254;k=q['padType']
  if k=='POLYGON':shape=g.pathshape(q['path'])
  else:
   if k=='RECT':shape=box(-w/2,-v/2,w/2,v/2)
   elif k=='ELLIPSE':shape=scale(Point(0,0).buffer(1,32),w/2,v/2,origin=(0,0))
   elif k=='OVAL':shape=LineString([(-max(w-v,0)/2,-max(v-w,0)/2),(max(w-v,0)/2,max(v-w,0)/2)]).buffer(min(w,v)/2,32)
   else:raise ValueError(k)
   shape=translate(rotate(shape,p.get('padAngle',0),origin=(0,0)),p['centerX']*.0254,p['centerY']*.0254)
  obj=(ref+'.'+p['num'],nets.get(p['num'],''),{1,2}if p['layerId']==12 else{c['layer']},g.transform(pad_shape(p),c),'th_pad'if p['layerId']==12 else'pad');pads.append(obj);obstacles.append(obj)
for l in D['source'].splitlines():
 if'||'not in l:continue
 h,v=l.split('||',1);h=json.loads(h);v=json.loads(v.rstrip('|'))
 if h.get('id') in plan.get('remove_primitive_ids',plan.get('remove_line_ids',[])):continue
 if h['type']=='LINE':obstacles.append((h['id'],v['netName'],{v['layerId']},LineString([(v['startX']*.0254,v['startY']*.0254),(v['endX']*.0254,v['endY']*.0254)]).buffer(v['width']*.0254/2,32),'line'))
 if h['type']=='VIA':obstacles.append((h['id'],v['netName'],{1,2},Point(v['centerX']*.0254,v['centerY']*.0254).buffer(v['viaDiameter']*.0254/2,32),'via'))
if plan.get('audit_only'):
 records=list(native_records(D));pours={h['id']:b for h,b in records if h['type']=='POUR'}
 for h,b in records:
  if h['type']=='POURED':
   parent=json.loads(h['id'])[1];meta=pours[parent]
   obstacles.append(('pour.'+parent,meta['netName'],{meta['layerId']},unary_union([pour_geometry(f)for f in b['pourFill']]),'pour'))
proposed=[('L'+str(i),v['net'],{v['layer']},LineString([v['a'],v['b']]).buffer(v['width']/2,32),'line')for i,v in enumerate(plan['lines'])]+[('V'+str(i),v['net'],{1,2},Point(*v['xy']).buffer(v['diameter']/2,32),'via')for i,v in enumerate(plan['vias'])]
def conflicts(a,b):
 n,net,lay,shape,typ=a;m,n2,l2,s2,t2=b
 if (not net or net!=n2) and lay&l2:
  dist=shape.distance(s2)
  required=rules.get(typ,t2)
  if dist<required-1e-5:return {'new':n,'net':net,'other':m,'other_net':n2,'other_kind':t2,'gap_mm':round(dist,6),'required_mm':required}
r={'against_existing':[],'among_new':[],'via_in_pad':[],'edge_or_mount':[]};measurements=[]
r['drill_to_slot']=[]
r['drill_to_drill']=[]
# Drill clearance applies even when both holes have the same electrical net.
# This is a mechanical rule under Other Spacing, not the copper spacing matrix.
existing_drills=[]
def pad_drill_envelope(b):
 hole=b['hole'];assert hole['holeType'] in ('ROUND','SLOT'),'Unsupported native drill shape'
 # A slot is conservatively enclosed in its circumscribed circle. This cannot
 # miss a collision, and avoids assuming the library relativeAngle convention.
 # Reported slot-envelope gaps are bounds, not measured distances to a slot.
 return Point(b['centerX']*.0254,b['centerY']*.0254).buffer(max(hole['width'],hole['height'])*.0254/2,32)
removed=set(plan.get('remove_primitive_ids',plan.get('remove_line_ids',[])))
for h,b in native_records(D):
 if h.get('id') in removed:continue
 if h['type']=='VIA':existing_drills.append((h['id'],Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['holeDiameter']*.0254/2,32)))
 if h['type']=='PAD' and b.get('hole'):
  existing_drills.append((h['id'],pad_drill_envelope(b)))
for dv in D['devices']:
 c=dv['component']
 for h,b in g.load_footprint(c)['records']:
  if h['type']=='PAD' and b.get('hole'):
   existing_drills.append((c['designator']+'.'+h['id'],g.transform(pad_drill_envelope(b),c)))
new_drills=[]
for i,via in enumerate(plan['vias']):
 shape=Point(*via['xy']).buffer(via['drill']/2,32)
 for name,other in existing_drills+new_drills:
  gap=shape.distance(other)
  if gap<rules.get('hole','hole')-1e-5:r['drill_to_drill'].append({'via':'V'+str(i),'other':name,'gap_mm':round(gap,6),'required_mm':rules.get('hole','hole')})
 new_drills.append(('V'+str(i),shape))
for i,via in enumerate(plan['vias']):
 for slot in slots:
  gap=Point(*via['xy']).buffer(via['drill']/2,32).distance(slot['shape'])
  if gap<rules.get('hole','slot')-1e-5:r['drill_to_slot'].append({'via':'V'+str(i),'slot':slot['id'],'gap_mm':gap,'required_mm':rules.get('hole','slot')})
if plan.get('component_moves'):
 r['moved_pad_conflicts']=[]
 moved={m['ref']for m in plan['component_moves']}
 for v in [pad for pad in pads if pad[0].split('.')[0]in moved]:
  for b in obstacles:
   if b[0]==v[0]:continue
   q=conflicts(v,b)
   if q:r['moved_pad_conflicts'].append(q)
  if not g.OUTLINE.buffer(-rules.get(v[4],'edge')+1e-5).covers(v[3]):r['edge_or_mount'].append([v[0],'moved_pad_edge'])
  for region in regions:
   if any(k in region['prohibit'] for k in ['COMPONENT','PAD']) and v[2]&region['layers'] and v[3].intersects(region['shape']):r['edge_or_mount'].append([v[0],region['id'],'moved_pad_keepout'])
if plan.get('audit_only'):
 r.update({'pour_to_pad_clearance':[],'pour_keepout':[],'pour_edge':[]})
 for v in [x for x in obstacles if x[4]=='pour']:
  for slot in [x for x in obstacles if x[4]=='slot']:
   q=conflicts(v,slot)
   if q:r['against_existing'].append(q)
  for pad in pads:
   if pad[0]in ['U8.6','U8.8','U8.10'] and v[2]&pad[2] and v[1]!=pad[1]:measurements.append({'pour':v[0],'pad':pad[0],'gap_mm':v[3].distance(pad[3]),'required_mm':rules.get('pour',pad[4])})
   q=conflicts(v,pad)
   if q:r['pour_to_pad_clearance'].append(q)
  if not g.OUTLINE.buffer(-rules.get('pour','edge')+1e-5).covers(v[3]):r['pour_edge'].append(v[0])
  for region in regions:
   if v[2]&region['layers'] and any(k in region['prohibit']for k in ['COPPER','PLANE','FILL']) and v[3].intersection(region['shape']).area>1e-7:r['pour_keepout'].append([v[0],region['id']])
for v in proposed:
 for b in obstacles:
  q=conflicts(v,b)
  if q:r['against_existing'].append(q)
 if not g.OUTLINE.buffer(-rules.get(v[4],'edge')+1e-5).covers(v[3]):r['edge_or_mount'].append([v[0],'edge'])
 for region in regions:
  if v[2]&region['layers'] and 'TRACK'in region['prohibit'] and v[3].intersects(region['shape']):r['edge_or_mount'].append([v[0],region['id'],'native_region'])
 if v[4]=='via':
  for b in pads:
   if v[3].intersects(b[3]):r['via_in_pad'].append([v[0],b[0]])
for a,b in itertools.combinations(proposed,2):
 q=conflicts(a,b)
 if q:r['among_new'].append(q)
for region in fresh_skqg_keepouts(D):
 from shapely.geometry import Polygon
 shape=Polygon(region['polygon_mm'])
 if plan.get('component_moves'):
  for v in [pad for pad in pads if pad[0].split('.')[0] in moved]:
   if region['layer'] in v[2] and shape.intersects(v[3]):r['edge_or_mount'].append([v[0],region['ref'],'moved_pad_manufacturer_keepout'])
 for v in proposed:
  if region['layer']in v[2] and shape.intersects(v[3]):r['edge_or_mount'].append([v[0],region['ref'],'manufacturer_keepout'])
r['pass']=not any(r.values())
r['coverage']={'default_spacing_rule':rules.rule['editName'],'native_regions':len(regions),'manufacturer_keepouts_recomputed':6,'saved_pour_clearance_checked':bool(plan.get('audit_only')),'proposed_route_note':'A proposed-route precheck excludes existing poured copper because it must be rebuilt. Audit the saved result afterwards.','native_drc_counts':{s['name']:s['count']for s in D['drc']},'scope':'Geometry precheck or saved route audit; NOT whole-board release. Native DRC is required separately.'}
if plan.get('audit_only') and any(s['count']for s in D['drc']if s['name']!='Connection Error'):r['pass']=False
r['provenance']={'snapshot':args.snapshot,'snapshot_sha256':hashlib.sha256((P/args.snapshot).read_bytes()).hexdigest(),'plan':args.plan,'plan_sha256':hashlib.sha256((P/args.plan).read_bytes()).hexdigest(),'checker_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'active_default_spacing':rules.rule,'native_primitive_counts':dict(collections.Counter(h['type']for h,b in native_records(D)))}
r['u8_left_pad_pour_measurements']=measurements
r['coverage']['physical_slots_including_footprints']=len(slots)
r['coverage']['drill_rule_source']='Other Spacing.hole2Hole; checked regardless of net; SLOT pad drills use conservative circumscribed-circle envelopes'
(P/args.report).write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps(r,ensure_ascii=False,indent=2))
if not r['pass']:sys.exit(1)
