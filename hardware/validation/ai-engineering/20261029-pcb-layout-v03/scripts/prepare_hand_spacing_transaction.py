#!/usr/bin/env python3
"""Prepare a reversible placement revision and explicit removal of obsolete copper.

This intentionally does not assert routing completion. R6 and checkpoint 40 remain
the recovery sources. New routing and poured copper need independent validation.
"""
import copy, hashlib, json, pathlib
from shapely.geometry import LineString, Point
import check_geometry as g
from audit_copper_connectivity import native_records, pad_shape

P=pathlib.Path(__file__).resolve().parents[1]
g._footprint_cache.update(json.loads(pathlib.Path('/tmp/pack-v03-footprints-assembly.json').read_text()))
basepath=pathlib.Path('/tmp/main-r7-before-hand-spacing.json')
raw=basepath.read_bytes();before=json.loads(raw);after=copy.deepcopy(before)
plan=json.loads((P/'snapshots/main-r7-hand-solder-placement-proposal-r4.json').read_text())
old={v['component']['designator']:v['component'] for v in before['result']['devices']}
new={v['component']['designator']:v['component'] for v in after['result']['devices']}
for m in plan['component_moves']:
    a=old[m['ref']];b=new[m['ref']];f=m['from'];t=m['to']
    assert abs(a['x']*.0254-f['x'])<1e-5 and abs(a['y']*.0254-f['y'])<1e-5
    m['id']=a['primitiveId'];b.update(x=t['x']/.0254,y=t['y']/.0254,rotation=t['rotation'],layer=t['layer'])

def pads(components):
    out=[]
    for ref,c in components.items():
        nets={x['padNumber']:x['net'] for x in c['pads']}
        for h,b in g.load_footprint(c)['records']:
            if h['type']=='PAD':
                out.append((ref,b['num'],nets.get(b['num'],''),{1,2} if b['layerId']==12 else {c['layer']},g.transform(pad_shape(b),c)))
    return out

moved={m['ref'] for m in plan['component_moves']}
oldpads=[x for x in pads(old) if x[0] in moved]
newpads=pads(new)
private={'AMP_EN','AMP_SD','PA_GAIN','SPK_OUT_P','SPK_OUT_N','HAP_REG','MOTOR_OUT_P','MOTOR_OUT_N','BUCK_L1','BUCK_L2','BUCK_VINA'}
removals=[];kept=[]
for h,b in native_records(before['result']):
    typ=h['type']
    if typ not in ('LINE','VIA'):continue
    if typ=='LINE':
        shape=LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2,32);layers={b['layerId']}
    else:
        shape=Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2,64);layers={1,2}
    reasons=[];net=b['netName']
    if net in private:reasons.append('functional-block route requires rerouting')
    for ref,num,pnet,pl,ps in oldpads:
        if pl & layers and shape.distance(ps)<.0001:reasons.append('old moved pad '+ref+'.'+num)
    for ref,num,pnet,pl,ps in newpads:
        if pl & layers and net!=pnet and shape.distance(ps)<.2541:reasons.append('new foreign pad clearance '+ref+'.'+num)
        if typ=='VIA' and ref in moved and shape.intersects(ps):reasons.append('via in new solder pad '+ref+'.'+num)
    if reasons:removals.append({'id':h['id'],'type':typ,'net':net,'body':b,'reasons':sorted(set(reasons))})
    else:kept.append((h,b))
removeids={r['id'] for r in removals}
lines=[]
for line in before['result']['source'].splitlines():
    if '||' in line:
        h=json.loads(line.split('||',1)[0])
        if h.get('id') in removeids or h['type']=='POURED':continue
    lines.append(line)
after['result']['source']='\n'.join(lines)
after['result']['drc']=[]
after['evidence_kind']='OFFLINE placement/copper-removal proposal; no native routing or poured copper validation'
plan.update(status='PREPARED, NOT APPLIED',source_snapshot='main-r7-before-hand-spacing.json',source_sha256=hashlib.sha256(raw).hexdigest(),
            restore='40-main-r6-before-assembly-spacing-WIP.epro2',removals=removals,
            retained_lines=sum(h['type']=='LINE' for h,b in kept),retained_vias=sum(h['type']=='VIA' for h,b in kept),
            routing_status='All moved nets and power loops require revalidation; disconnected copper is expected')
(P/'snapshots/main-r7-hand-spacing-transaction-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
pathlib.Path('/tmp/main-r7-hand-spacing-copper-candidate.json').write_text(json.dumps(after,ensure_ascii=False,indent=2))
print(json.dumps({'moves':len(moved),'removed_lines':sum(x['type']=='LINE'for x in removals),'removed_vias':sum(x['type']=='VIA'for x in removals),'retained_lines':plan['retained_lines'],'retained_vias':plan['retained_vias']},ensure_ascii=False))
