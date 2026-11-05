import sys,json,pathlib,itertools,collections,argparse
from shapely.geometry import Point,LineString,box
from shapely.affinity import rotate,translate,scale
P=pathlib.Path.cwd()/'hardware/validation/ai-engineering/20261029-pcb-layout-v03';sys.path.insert(0,str(P/'scripts'));import check_geometry as g
ap=argparse.ArgumentParser();ap.add_argument('--snapshot',default='snapshots/u8-footprint-main-reopened-after-reload.json');ap.add_argument('--plan',default='snapshots/u8-power-plan.json');ap.add_argument('--report',default='reports/U8电源布线预检.json');args=ap.parse_args()
D=json.loads((P/args.snapshot).read_text())['result'];plan=json.loads((P/args.plan).read_text());obstacles=[];pads=[]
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
  obj=(ref+'.'+p['num'],nets.get(p['num'],''),{1,2}if p['layerId']==12 else{c['layer']},g.transform(shape,c),'pad');pads.append(obj);obstacles.append(obj)
for l in D['source'].splitlines():
 if'||'not in l:continue
 h,v=l.split('||',1);h=json.loads(h);v=json.loads(v.rstrip('|'))
 if h.get('id') in plan.get('remove_primitive_ids',plan.get('remove_line_ids',[])):continue
 if h['type']=='LINE':obstacles.append((h['id'],v['netName'],{v['layerId']},LineString([(v['startX']*.0254,v['startY']*.0254),(v['endX']*.0254,v['endY']*.0254)]).buffer(v['width']*.0254/2,32),'line'))
 if h['type']=='VIA':obstacles.append((h['id'],v['netName'],{1,2},Point(v['centerX']*.0254,v['centerY']*.0254).buffer(v['viaDiameter']*.0254/2,32),'via'))
proposed=[('L'+str(i),v['net'],{v['layer']},LineString([v['a'],v['b']]).buffer(v['width']/2,32),'line')for i,v in enumerate(plan['lines'])]+[('V'+str(i),v['net'],{1,2},Point(*v['xy']).buffer(v['diameter']/2,32),'via')for i,v in enumerate(plan['vias'])]
def conflicts(a,b):
 n,net,lay,shape,typ=a;m,n2,l2,s2,t2=b
 if net!=n2 and lay&l2:
  dist=shape.distance(s2)
  if dist<.152-1e-5:return {'new':n,'net':net,'other':m,'other_net':n2,'other_kind':t2,'gap_mm':round(dist,6)}
r={'against_existing':[],'among_new':[],'via_in_pad':[],'edge_or_mount':[]}
for v in proposed:
 for b in obstacles:
  q=conflicts(v,b)
  if q:r['against_existing'].append(q)
 if not g.OUTLINE.buffer(-.3+1e-5).covers(v[3]):r['edge_or_mount'].append([v[0],'edge'])
 for name,x,y in [('H1',5,14.5),('H2',19,14.5),('H3',12,72.5)]:
  if v[3].intersects(Point(x,y).buffer(2.5,64)):r['edge_or_mount'].append([v[0],name])
 if v[4]=='via':
  for b in pads:
   if v[3].intersects(b[3]):r['via_in_pad'].append([v[0],b[0]])
for a,b in itertools.combinations(proposed,2):
 q=conflicts(a,b)
 if q:r['among_new'].append(q)
for region in plan.get('keepouts',[]):
 from shapely.geometry import Polygon
 shape=Polygon(region['polygon_mm'])
 for v in proposed:
  if region['layer']in v[2] and shape.intersects(v[3]):r['edge_or_mount'].append([v[0],region['ref'],'manufacturer_keepout'])
r['pass']=not any(r.values());(P/args.report).write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps(r,ensure_ascii=False,indent=2))
if not r['pass']:sys.exit(1)
