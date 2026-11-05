#!/usr/bin/env python3
"""Bounded independent geometry/connectivity check before adopting six trial nets."""
import argparse,collections,json,pathlib
from shapely.geometry import Point,LineString,box
from shapely.affinity import rotate,translate,scale
import check_geometry as g
P=pathlib.Path(__file__).resolve().parents[1]
N={'I2C_SDA','I2C_SCL','CHG_INT','IMU_INT','MCU_EN','BOOT_N'}
ap=argparse.ArgumentParser();ap.add_argument('--target',type=pathlib.Path);ap.add_argument('--baseline',type=pathlib.Path);ap.add_argument('--keepouts',type=pathlib.Path);ap.add_argument('--output',type=pathlib.Path);ap.add_argument('--approved-moves',type=pathlib.Path);ap.add_argument('--allow-added-power',action='store_true');args=ap.parse_args()
a=json.loads((args.baseline or P/'snapshots/control-routing-target-before.json').read_text())['result']
b=json.loads((args.target or P/'snapshots/router-trial-after-pour-readback.json').read_text())['result']
def records(d):
    for line in d['source'].splitlines():
        if '||' in line:
            h,v=line.split('||',1);yield json.loads(h),json.loads(v.rstrip('|'))
def power(d):
    out=[]
    for h,v in records(d):
        if h['type'] in ['LINE','VIA'] and v.get('netName') in ['3V3','GND']:
            v={k:round(x,5) if isinstance(x,float) else x for k,x in v.items() if k not in ['partitionId','groupId','zIndex']};out.append(json.dumps(v,sort_keys=True))
    return sorted(out)
if 'lines' not in b:
    b['lines']=[];b['vias']=[];b['components']=[v['component']for v in b['devices']]
    for h,v in records(b):
        if h['type']=='LINE':b['lines'].append({**v,'net':v['netName'],'layer':v['layerId'],'lineWidth':v['width']})
        if h['type']=='VIA':b['vias'].append({**v,'net':v['netName'],'x':v['centerX'],'y':v['centerY'],'diameter':v['viaDiameter']})
def pose(c):return (c['layer'],round(c['x'],4),round(c['y'],4),round(c['rotation']%360,4)%360,sorted((p['padNumber'],p['net'])for p in c['pads']))
ca={x['component']['designator']:x['component']for x in a['devices']};cb={x['designator']:x for x in b['components']}
approved=[]
if args.approved_moves:
    approved=json.loads(args.approved_moves.read_text())['component_moves']
    for move in approved:
        ref=move['ref'];c=dict(ca[ref])
        assert c['primitiveId']==move['id']
        assert abs(c['x']-move['old_x_mil'])<.0001 and abs(c['y']-move['old_y_mil'])<.0001
        c['x']=move['new_x_mil'];c['y']=move['new_y_mil'];ca[ref]=c
        if 'old_rotation' in move:
            assert abs(c['rotation']%360-move['old_rotation']%360)<.0001
            c['rotation']=move['new_rotation']
report={'scope':'Six control nets only; no power integrity, EMC, thermal or full manufacturing acceptance','input':str(args.target or 'router-trial-after-pour-readback.json'),'pose_net_parity':all(pose(ca[r])==pose(c)for r,c in cb.items()),'existing_power_geometry_unchanged':power(a)==power(b),'edge_or_mount_violations':[],'via_body_intersections':[],'nets':{},'unsupported':[]}
report['approved_component_moves']=approved
report['existing_power_geometry_preserved']=not bool(collections.Counter(power(a))-collections.Counter(power(b)))
report['allowed_power_additions']=args.allow_added_power
nodes=collections.defaultdict(list);bodies=[];new=[]
for c in cb.values():
    ref=c['designator'];f=g.load_footprint(c);nets={p['padNumber']:p['net']for p in c['pads']}
    for h,p in f['records']:
        if h['type']=='POLY' and p.get('layerId')==48:
            bodies.append((ref,g.transform(g.pathshape(p['path']),c)))
        if h['type']!='PAD' or nets.get(p['num'])not in N:continue
        pp=p['defaultPad'];w=pp.get('width',0)*.0254;v=pp.get('height',0)*.0254;k=pp['padType']
        if k=='POLYGON':shape=g.pathshape(pp['path'])
        else:
            if k=='RECT':shape=box(-w/2,-v/2,w/2,v/2)
            elif k=='ELLIPSE':shape=scale(Point(0,0).buffer(1,32),w/2,v/2,origin=(0,0))
            elif k=='OVAL':shape=LineString([(-max(w-v,0)/2,-max(v-w,0)/2),(max(w-v,0)/2,max(v-w,0)/2)]).buffer(min(w,v)/2,32)
            else:raise ValueError(k)
            shape=translate(rotate(shape,p.get('padAngle',0),origin=(0,0)),p['centerX']*.0254,p['centerY']*.0254)
        nodes[nets[p['num']]].append((ref+'.'+p['num'],{1,2}if p['layerId']==12 else {c['layer']},g.transform(shape,c),True))
for i,l in enumerate(b['lines']):
    if l['net'] not in N:continue
    shape=LineString([(l['startX']*.0254,l['startY']*.0254),(l['endX']*.0254,l['endY']*.0254)]).buffer(l['lineWidth']*.0254/2,24)
    name='line'+str(i);nodes[l['net']].append((name,{l['layer']},shape,False));new.append((name,shape))
for i,v in enumerate(b['vias']):
    if v['net'] not in N:continue
    shape=Point(v['x']*.0254,v['y']*.0254).buffer(v['diameter']*.0254/2,32);name='via'+str(i)
    nodes[v['net']].append((name,{1,2},shape,False));new.append((name,shape))
    for ref,body in bodies:
        if body.intersects(shape):report['via_body_intersections'].append({'via':name,'net':v['net'],'ref':ref,'xy_mm':[v['x']*.0254,v['y']*.0254]})
for name,shape in new:
    if not g.OUTLINE.buffer(-.3+1e-5).covers(shape):report['edge_or_mount_violations'].append([name,'edge',shape.distance(g.OUTLINE.boundary)])
    for hole,x,y in [('H1',5,14.5),('H2',19,14.5),('H3',12,72.5)]:
        if shape.intersects(Point(x,y).buffer(2.5,64)):report['edge_or_mount_violations'].append([name,hole])
for net,ns in nodes.items():
    parents=list(range(len(ns)))
    def root(i):
        while parents[i]!=i:i=parents[i]
        return i
    for i,(_,li,gi,_) in enumerate(ns):
        for j,(_,lj,gj,_) in enumerate(ns[:i]):
            if li&lj and gi.distance(gj)<.002:parents[root(i)]=root(j)
    groups=collections.defaultdict(list)
    for i,(name,_,_,ispad) in enumerate(ns):
        if ispad:groups[root(i)].append(name)
    report['nets'][net]={'pad_groups':list(groups.values()),'all_pads_connected':len(groups)==1,'route_nodes':len(ns)}
report['manufacturer_keepout_violations']=[]
if args.keepouts:
    from shapely.geometry import Polygon
    for r in json.loads(args.keepouts.read_text()):
        region=Polygon(r['polygon_mm'])
        for net,ns in nodes.items():
            for name,layers,shape,is_pad in ns:
                if not is_pad and r['layer'] in layers and shape.intersects(region):report['manufacturer_keepout_violations'].append([r['ref'],net,name])
report['baseline']=str(args.baseline or 'control-routing-target-before.json')
power_ok=report['existing_power_geometry_unchanged'] or (args.allow_added_power and report['existing_power_geometry_preserved'])
report['pass']=report['pose_net_parity'] and power_ok and not report['edge_or_mount_violations'] and not report['manufacturer_keepout_violations'] and all(v['all_pads_connected']for v in report['nets'].values())
(args.output or P/'reports/控制信号自动布线独立复核.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
if not report['pass']:raise SystemExit(1)
