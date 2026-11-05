"""Native copper topology, with explicit required local connections.

Checks drawn copper continuity, not current capacity, impedance or hardware.
Rounded pad corners and sampled saved pours are included. Contact tolerance
is 1 um for native coordinate quantization; native DRC is checked separately.
"""
import argparse,collections,json,pathlib
from shapely.geometry import Point,LineString,box
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
import check_geometry as g
from audit_bottom_pour import geometry as pour_geometry
P=pathlib.Path(__file__).resolve().parents[1]

def native_records(data):
    for line in data['source'].splitlines():
        if '||' in line:
            h,b=line.split('||',1)
            yield json.loads(h),json.loads(b.rstrip('|'))

def pad_shape(p):
    q=p['defaultPad'];kind=q['padType'];w=q.get('width',0)*.0254;h=q.get('height',0)*.0254
    if kind=='POLYGON':return g.pathshape(q['path'])
    if kind=='RECT':
        percent=q.get('radius',0);assert 0<=percent<=100
        r=percent*min(w,h)/200
        shape=box(-w/2,-h/2,w/2,h/2) if not r else box(-w/2+r,-h/2+r,w/2-r,h/2-r).buffer(r,32)
    elif kind=='ELLIPSE':shape=scale(Point(0,0).buffer(1,64),w/2,h/2,origin=(0,0))
    elif kind=='OVAL':shape=LineString([(-max(w-h,0)/2,-max(h-w,0)/2),(max(w-h,0)/2,max(h-w,0)/2)]).buffer(min(w,h)/2,64)
    else:raise ValueError('Unsupported pad shape '+kind)
    return translate(rotate(shape,p.get('padAngle',0),origin=(0,0)),p['centerX']*.0254,p['centerY']*.0254)

def analyze(data,requirements):
    nodes=collections.defaultdict(list);records=list(native_records(data));aliases=collections.defaultdict(list)
    for dv in data['devices']:
        c=dv['component'];nets={p['padNumber']:p['net']for p in c['pads']}
        footprint=g.load_footprint(c)['records'];counts=collections.Counter(p['num']for h,p in footprint if h['type']=='PAD');seen=collections.Counter()
        for h,p in footprint:
            if h['type']!='PAD' or not nets.get(p['num']):continue
            base=c['designator']+'.'+p['num'];seen[p['num']]+=1
            name=base+('['+str(seen[p['num']])+']'if counts[p['num']]>1 else'')
            aliases[base].append(name)
            nodes[nets[p['num']]].append((name,{1,2}if p['layerId']==12 else{c['layer']},g.transform(pad_shape(p),c),'pad'))
    pours={h['id']:b for h,b in records if h['type']=='POUR'}
    for h,b in records:
        if h['type']=='LINE':nodes[b['netName']].append((h['id'],{b['layerId']},LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2,32),'line'))
        elif h['type']=='VIA':
            center=Point(b['centerX']*.0254,b['centerY']*.0254)
            shape=center.buffer(b['viaDiameter']*.0254/2,64).difference(center.buffer(b['holeDiameter']*.0254/2,64))
            nodes[b['netName']].append((h['id'],{1,2},shape,'via'))
        elif h['type']=='POURED':
            parent=json.loads(h['id'])[1];meta=pours[parent]
            shape=unary_union([pour_geometry(f) for f in b['pourFill']])
            parts=list(shape.geoms)if hasattr(shape,'geoms')else[shape]
            for i,part in enumerate(sorted(parts,key=lambda s:-s.area)):
                nodes[meta['netName']].append(('pour.'+parent+'.'+str(i),{meta['layerId']},part,'pour'))
    groups_by_net={};report={'scope':__doc__.strip(),'contact_tolerance_mm':.001,'duplicate_pad_aliases':{k:v for k,v in aliases.items()if len(v)>1},'nets':{},'requirements':[]}
    for net,ns in nodes.items():
        parents=list(range(len(ns)))
        def root(i):
            while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
            return i
        for i,(_,la,sa,_) in enumerate(ns):
            for j,(_,lb,sb,_) in enumerate(ns[:i]):
                if la&lb and sa.distance(sb)<=.001:parents[root(i)]=root(j)
        byname={name:root(i)for i,(name,_,_,_) in enumerate(ns)};groups_by_net[net]=byname
        groups=collections.defaultdict(list)
        for name,_,_,kind in ns:
            if kind in ['pad','pour']:groups[byname[name]].append(name)
        report['nets'][net]={'pad_and_pour_groups':list(groups.values()),'drawn_nodes':len(ns),'all_pad_and_pour_groups_connected':len(groups)==1}
    for requirement in requirements:
        net=requirement['net'];names=[n for alias in requirement['nodes']for n in aliases.get(alias,[alias])];byname=groups_by_net.get(net,{})
        missing=[n for n in names if n not in byname]
        ok=not missing and len({byname[n]for n in names})==1
        report['requirements'].append({**requirement,'expanded_nodes':names,'missing':missing,'connected':ok})
    report['required_connections_pass']=bool(requirements)and all(r['connected']for r in report['requirements'])
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True);ap.add_argument('--requirements',required=True);ap.add_argument('--output',required=True);args=ap.parse_args()
    data=json.loads((P/args.snapshot).read_text())['result'];requirements=json.loads((P/args.requirements).read_text())
    report=analyze(data,requirements);report['snapshot']=args.snapshot
    (P/args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({'requirements_checked':len(report['requirements']),'failed_requirements':[r for r in report['requirements']if not r['connected']],'required_connections_pass':report['required_connections_pass']},ensure_ascii=False,indent=2))
    if not report['required_connections_pass']:raise SystemExit(1)
