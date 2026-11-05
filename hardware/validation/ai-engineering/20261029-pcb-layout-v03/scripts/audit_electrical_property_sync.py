"""Verify saved SCH/PCB values, physical pads, copper, rules and net topology."""
import collections,hashlib,json
from pathlib import Path
from audit_copper_connectivity import native_records
P=Path(__file__).resolve().parents[1]
def read(name):return json.loads((P/'snapshots'/name).read_text())['result']
a=read('main-r7-20261101-copper-clean-reopened.json')
b=read('main-r7-20261101-supplier-fixed-reopened.json')
s=read('r5-20261101-final-reopened.json')
oldsch=read('r5-20261101-electrical-before-fixes.json')
before={d['component']['designator']:d for d in a['devices']}
after={d['component']['designator']:d for d in b['devices']}
sch={d['component']['designator']:d for page in s['pages'] for d in page['parts']}
report={'components':len(after),'native_pcb_drc':b['drc'],'violations':[]}
def norm(v):
    if isinstance(v,float):return round(v,10)
    if isinstance(v,dict):return {k:norm(x) for k,x in v.items()}
    if isinstance(v,list):return [norm(x) for x in v]
    return v
keys=('primitiveId','uniqueId','x','y','rotation','layer','footprint','pads','addIntoBom')
for ref,device in after.items():
    x=before[ref];c=device['component'];o=x['component']
    for k in keys:
        if norm(c.get(k))!=norm(o.get(k)):report['violations'].append([ref,'physical change',k])
    if norm(device['pads'])!=norm(x['pads']):report['violations'].append([ref,'physical pad change'])
    if ref in sch:
        t=sch[ref]['component']
        for k in ('manufacturerId','supplierId','name'):
            if c.get(k)!=t.get(k):report['violations'].append([ref,'SCH-PCB mismatch',k,c.get(k),t.get(k)])
        if any(c['footprint'][k]!=t['footprint'][k] for k in ('uuid','name')):report['violations'].append([ref,'Footprint UUID/name mismatch'])
        if c['otherProperty'].get('Value')!=t['otherProperty'].get('Value'):report['violations'].append([ref,'Value mismatch'])
types=('LINE','VIA','PAD','PAD_NET','POLY','POUR','POURED','REGION','LAYER_PHYS','RULE','RULE_SELECTOR','ATTR')
for kind in types:
    get=lambda d:{h['id']:v for h,v in native_records(d) if h['type']==kind}
    if get(a)!=get(b):report['violations'].append(['native geometry/rule/silk changed',kind])
def topology(netlist):return {v['props']['Designator']:v['pinInfoMap'] for v in netlist['components'].values()}
if topology(s['netlist'])!=topology(oldsch['netlist']):report['violations'].append(['SCH pin-net topology changed'])
report['comparison_notes']='PCB uses project-cached footprint namespace; SCH uses original library namespace. UUID/name and all original PCB physical pads preserved. Round numeric representations to 10 decimals to remove -90.00000000000001 vs -90 serialization noise.'
report['corrected_parts']={r:{k:after[r]['component'].get(k) for k in ('manufacturerId','supplierId','name','otherProperty')} for r in ('C11','D1','R17','R18','C9')}
report['schematic_drc']=s['pages'][0]['drc']
report['physical_layers']=[{'id':h['id'],**v} for h,v in native_records(b) if h['type']=='LAYER_PHYS']
report['stack_total_mm']=sum(v['thickness']*.0254 for h,v in native_records(b) if h['type']=='LAYER_PHYS')
report['pass']=not report['violations'] and not b['drc']
(P/'reports/main-r7-20261101-electrical-sync-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
evidence={'snapshot':'snapshots/main-r7-20261101-supplier-fixed-reopened.json','native_identity':b['identity'],'scope':'Saved native R7 after R5b electrical corrections, 40 nets routed; physical tests not performed','components':[]}
for ref,device in sorted(after.items()):
    c=device['component'];evidence['components'].append({'ref':ref,'part':c['manufacturerId'],'supplier':c['supplierId'],'value':c['otherProperty'].get('Value'),'footprint':c['footprint']['name'],'rating':c['otherProperty'].get('Voltage Rating'),'side':c['layer'],'x_mm':c['x']*.0254,'y_mm':c['y']*.0254,'pins':{p['padNumber']:p['net'] for p in c['pads']}})
(P/'reports/main-r7-r6-electrical-evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2))
print(json.dumps({'pass':report['pass'],'violations':report['violations'],'stack_total_mm':report['stack_total_mm']},ensure_ascii=False));assert report['pass']
