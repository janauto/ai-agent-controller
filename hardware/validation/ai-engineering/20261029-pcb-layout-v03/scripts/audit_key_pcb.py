"""Independent key-PCB geometry and connectivity checks. Does not certify hardware."""
import argparse,hashlib,json,itertools
from pathlib import Path
from shapely.geometry import Point,LineString,box
import check_geometry as g
from pcb_validation_rules import DefaultClearance
from audit_copper_connectivity import native_records,build_nodes,analyze
P=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser();a.add_argument('--snapshot',required=True);a.add_argument('--plan');a.add_argument('--output',required=True);args=a.parse_args();d=json.loads((P/args.snapshot).read_text())['result'];plan=json.loads((P/args.plan).read_text())if args.plan else None
records=list(native_records(d));outlines=[g.pathshape(v['path'])for h,v in records if h['type']=='POLY'and v['layerId']==11];assert len(outlines)==1;outline=outlines[0];parts={v['component']['designator']:v['component']for v in d['devices']};assert len(parts)==2
sw=next(k for k in parts if k.startswith('SW'));wire=next(k for k in parts if k.startswith('J'));h=9 if sw=='SW4'else 6.8;errors=[]
if outline.symmetric_difference(box(0,0,9,h)).area>1e-4:errors.append(['outline_dimensions',outline.bounds])
stack=sum(v['thickness']for k,v in records if k['type']=='LAYER_PHYS')*.0254
if abs(stack-.8)>.001:errors.append(['thickness',stack])
copper_layers=[v['layerId']for k,v in records if k['type']=='LAYER'and v['layerId']in ([1,2]+list(range(15,47)))and v['use']]
if set(copper_layers)!={1,2}:errors.append(['copper_layers',copper_layers])
assert parts[sw]['footprint']['uuid']in ['1b8e367c1bf5a038','00f8e6ff3db5d4dc'];assert parts[sw]['layer']==1 and parts[wire]['layer']==2
nodes,aliases=build_nodes(d);objs=[(name,net,layers,shape,kind)for net,nn in nodes.items()for name,layers,shape,kind in nn];rules=DefaultClearance(d)
if plan:
 assert not any(k['type']in ['LINE','VIA']for k,v in records),'Pre-route snapshot already has copper routes'
 objs += [('L'+str(i),r['net'],{r['layer']},LineString([r['a'],r['b']]).buffer(r['width']/2,32),'line')for i,r in enumerate(plan['lines'])]
 vias=plan['vias']
else:
 vias=[{'net':v['netName'],'xy':[v['centerX']*.0254,v['centerY']*.0254],'diameter':v['viaDiameter']*.0254,'drill':v['holeDiameter']*.0254}for k,v in records if k['type']=='VIA'];objs=[o for o in objs if o[4]!='via']
objs += [('V'+str(i),v['net'],{1,2},Point(*v['xy']).buffer(v['diameter']/2,64),'via')for i,v in enumerate(vias)]
keepouts=[g.transform(box(x1,-1.3,x2,1.3),parts[sw])for x1,x2 in [(-4,-1),(1,4)]]
for obj in objs:
 name,net,layers,shape,kind=obj
 if not outline.buffer(-rules.get(kind,'edge')+1e-5).covers(shape):errors.append(['copper_edge',name])
 if kind in ['line','via']and 1 in layers and any(shape.intersects(k)for k in keepouts):errors.append(['manufacturer_keepout',name])
for aa,bb in itertools.combinations(objs,2):
 if aa[2]&bb[2]and aa[1]!=bb[1] and aa[3].distance(bb[3])<rules.get(aa[4],bb[4])-1e-5:errors.append(['copper_spacing',aa[0],bb[0]])
for i,v in enumerate(vias):
 outer=Point(*v['xy']).buffer(v['diameter']/2,64);hole=Point(*v['xy']).buffer(v['drill']/2,64)
 for n,net,layer,shape,kind in objs:
  if kind=='pad' and outer.intersects(shape):errors.append(['via_in_pad',i,n])
  if kind=='pad' and hole.distance(shape)<rules.get('hole','pad')-1e-5:errors.append(['drill_to_pad',i,n])
other=[r for r in d['rules']['config']['Spacing']['Other Spacing'].values()if r['isSetDefault']];assert len(other)==1 and other[0]['unit']=='mm';hole_gap=other[0]['form']['hole2Hole']
for x,y in itertools.combinations(vias,2):
 if Point(*x['xy']).distance(Point(*y['xy']))-(x['drill']+y['drill'])/2<hole_gap-1e-5:errors.append(['drill_to_drill'])
checks=None
if not plan:
 sig=next(n for n in nodes if n!='GND');checks=analyze(d,[{'net':sig,'nodes':[sw+'.1',sw+'.2',wire+'.1']},{'net':'GND','nodes':[sw+'.3',sw+'.4',wire+'.2']}])
 if not checks['connectivity_release_pass']:errors.append(['native_or_connectivity_check_failed'])
report={'pass':not errors,'scope':'Geometry precheck'if plan else'Native PCB DRC and independent saved-copper check; mechanics, soldering and hardware remain separate','snapshot':args.snapshot,'snapshot_sha256':hashlib.sha256((P/args.snapshot).read_bytes()).hexdigest(),'plan':args.plan,'board_mm':[9,h,stack],'copper_layers':copper_layers,'manufacturer_keepouts':2,'no_via_in_pad':not any(e[0]=='via_in_pad'for e in errors),'errors':errors,'connectivity':checks,'native_drc':{x['name']:x['count']for x in d['drc']}}
(P/args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='connectivity'},ensure_ascii=False));raise SystemExit(0 if report['pass']else 1)
