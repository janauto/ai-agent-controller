"""Native copper topology, with explicit required local connections.

Checks drawn copper continuity, not current capacity, impedance or hardware.
Rounded pad corners and sampled saved pours are included. Every net and every
copper component is reported. Local requirements are not a board release gate.
Native disconnected-component representatives are reconciled with geometry.
"""
import argparse,collections,json,pathlib,hashlib
from shapely.geometry import Point,LineString,box
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
import check_geometry as g
from audit_bottom_pour import geometry as pour_geometry
P=pathlib.Path(__file__).resolve().parents[1]
CONTACT_TOLERANCE_MM=.0001
MIN_CONTACT_WIDTH_MM=.076

def robust_contact(a,b,width=MIN_CONTACT_WIDTH_MM):
    """Reject point/corner contacts by eroding a local union by half the width.

    This is a minimum-neck screen on sampled geometry, not a current rating.
    The 0.1-um tolerance only covers sampling/quantization; a 1-um gap fails.
    """
    if a.distance(b)>CONTACT_TOLERANCE_MM:return False
    ax,ay,bx,by=a.bounds;cx,cy,dx,dy=b.bounds
    window=box(max(ax,cx)-2*width,max(ay,cy)-2*width,min(bx,dx)+2*width,min(by,dy)+2*width)
    aa=a.intersection(window);bb=b.intersection(window)
    ca=aa.buffer(-width/2);cb=bb.buffer(-width/2)
    if ca.is_empty or cb.is_empty:return False
    core=aa.union(bb).buffer(CONTACT_TOLERANCE_MM).buffer(-width/2-CONTACT_TOLERANCE_MM)
    return any(part.intersects(ca) and part.intersects(cb) for part in (list(core.geoms) if hasattr(core,'geoms')else[core]))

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

def build_nodes(data):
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
    return nodes,aliases

def analyze(data,requirements):
    nodes,aliases=build_nodes(data)
    groups_by_net={};report={'scope':__doc__.strip(),'contact_tolerance_mm':CONTACT_TOLERANCE_MM,'minimum_contact_width_screen_mm':MIN_CONTACT_WIDTH_MM,'duplicate_pad_aliases':{k:v for k,v in aliases.items()if len(v)>1},'nets':{},'requirements':[],'rejected_weak_contacts':[]}
    for net,ns in nodes.items():
        parents=list(range(len(ns)))
        def root(i):
            while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
            return i
        for i,(_,la,sa,_) in enumerate(ns):
            for j,(_,lb,sb,_) in enumerate(ns[:i]):
                if la&lb and sa.distance(sb)<=CONTACT_TOLERANCE_MM:
                    if robust_contact(sa,sb):parents[root(i)]=root(j)
                    else:report['rejected_weak_contacts'].append({'net':net,'nodes':[ns[i][0],ns[j][0]]})
        byname={name:root(i)for i,(name,_,_,_) in enumerate(ns)};groups_by_net[net]=byname
        groups=collections.defaultdict(list);all_groups=collections.defaultdict(list)
        for name,_,_,kind in ns:
            all_groups[byname[name]].append(name)
            if kind in ['pad','pour']:groups[byname[name]].append(name)
        pad_roots={byname[name]for name,_,_,kind in ns if kind=='pad'}
        report['nets'][net]={'pad_and_pour_groups':list(groups.values()),'all_copper_groups':list(all_groups.values()),'drawn_nodes':len(ns),'all_pad_and_pour_groups_connected':len(groups)==1,'all_copper_connected':len(all_groups)==1,'orphan_copper_groups':[v for k,v in all_groups.items()if k not in pad_roots]}
    for requirement in requirements:
        net=requirement['net'];names=[n for alias in requirement['nodes']for n in aliases.get(alias,[alias])];byname=groups_by_net.get(net,{})
        missing=[n for n in names if n not in byname]
        ok=not missing and len({byname[n]for n in names})==1
        report['requirements'].append({**requirement,'expanded_nodes':names,'missing':missing,'connected':ok})
    report['required_connections_pass']=bool(requirements)and all(r['connected']for r in report['requirements'])
    report['native_drc_counts']={s['name']:s['count']for s in data['drc']}
    native=collections.defaultdict(list)
    for section in data['drc']:
        if section['name']!='Connection Error':continue
        for group in section['list']:
            for error in group['list']:
                e=error['explanation']['errData'];name=e['obj1']
                if e.get('obj1Type') in ['SMD Pad','TH Pad']:
                    suffix=e['obj1Suffix'].split(': ',1)[1];ref,pin=suffix.rsplit('_',1);name=ref+'.'+pin
                expanded=aliases.get(name,[name]);roots={groups_by_net.get(group['name'],{}).get(n)for n in expanded}
                native[group['name']].append({'object':name,'native_id':e['obj1'],'geometry_roots':sorted(r for r in roots if r is not None),'unmapped':None in roots})
    reconciliation=[]
    for net,r in report['nets'].items():
        reps=native.get(net,[]);count=len(r['all_copper_groups']);expected=count if count>1 else 0
        roots=[x for e in reps for x in e['geometry_roots']]
        reconciliation.append({'net':net,'geometry_components':count,'native_representatives':reps,'expected_native_count':expected,'native_count':len(reps),'consistent':len(reps)==expected and not any(e['unmapped']for e in reps) and len(set(roots))==len(reps)})
    report['native_group_reconciliation']=reconciliation
    report['native_geometry_agree']=all(r['consistent']for r in reconciliation)
    report['all_nets_connected']=all(r['all_copper_connected']for r in report['nets'].values())
    report['connectivity_release_pass']=report['all_nets_connected'] and report['native_geometry_agree'] and not any(report['native_drc_counts'].values())
    report['release_scope']='Copper connectivity and native PCB DRC only; ERC, DFM, mechanics, load ratings and hardware tests remain separate.'
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True);ap.add_argument('--requirements',required=True);ap.add_argument('--output',required=True);ap.add_argument('--require-release',action='store_true');ap.add_argument('--wip-policy');ap.add_argument('--baseline-report');args=ap.parse_args()
    data=json.loads((P/args.snapshot).read_text())['result'];requirements=json.loads((P/args.requirements).read_text())
    report=analyze(data,requirements);report['snapshot']=args.snapshot
    report['snapshot_sha256']=hashlib.sha256((P/args.snapshot).read_bytes()).hexdigest()
    report['checker_sha256']=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
    policy=json.loads((P/args.wip_policy).read_text())if args.wip_policy else{'allowed_open_nets':{}}
    allowed=policy['allowed_open_nets'];assert all(isinstance(reason,str)and reason.strip()for reason in allowed.values())
    report['open_nets']={net:{'components':len(r['all_copper_groups']),'wip_reason':allowed.get(net)}for net,r in report['nets'].items()if not r['all_copper_connected']}
    report['unapproved_open_nets']=[net for net,r in report['open_nets'].items()if not r['wip_reason']]
    report['connectivity_regressions']=[]
    if args.baseline_report:
        previous=json.loads((P/args.baseline_report).read_text())
        for net,r in previous['nets'].items():
            current=report['nets'].get(net,{}).get('all_copper_groups',[])
            for group in r['pad_and_pour_groups']:
                pads={n for n in group if not n.startswith('pour.')}
                if pads and not any(pads.issubset(set(g))for g in current):report['connectivity_regressions'].append({'net':net,'previously_connected_pads':sorted(pads)})
    report['stage_gate_pass']=report['required_connections_pass'] and report['native_geometry_agree'] and not report['unapproved_open_nets'] and not report['connectivity_regressions'] and not any(r['orphan_copper_groups']for r in report['nets'].values()) and not any(v for k,v in report['native_drc_counts'].items()if k!='Connection Error')
    report['wip_policy']=args.wip_policy;report['baseline_report']=args.baseline_report
    (P/args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({'requirements_checked':len(report['requirements']),'failed_requirements':[r for r in report['requirements']if not r['connected']],'required_connections_pass':report['required_connections_pass'],'native_geometry_agree':report['native_geometry_agree'],'inconsistent_nets':[r['net']for r in report['native_group_reconciliation']if not r['consistent']],'stage_gate_pass':report['stage_gate_pass'],'connectivity_release_pass':report['connectivity_release_pass']},ensure_ascii=False,indent=2))
    if not report['stage_gate_pass'] or (args.require_release and not report['connectivity_release_pass']):raise SystemExit(1)
