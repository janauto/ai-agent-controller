"""Check each physical pad; duplicate pin numbers must never overwrite one another."""
import json,hashlib,copy
from pathlib import Path
P=Path(__file__).resolve().parents[1]
s=json.loads((P/'snapshots/r5-r8-final-reopened.json').read_text())['result']['netlist']['components'];b=json.loads((P/'snapshots/main-r7-r8b-final-reopened.json').read_text())['result']['devices'];S={c['props']['Designator']:c for c in s.values()}
def audit(devices):
 rows=[]
 for d in devices:
  ref=d['component']['designator'];logical=S[ref]['pinInfoMap'];seen=set()
  for index,pad in enumerate(d['pads']):
   pin=pad['padNumber'];seen.add(pin);expected=logical.get(pin,{}).get('net')or'';actual=pad['net']or''
   rows.append({'ref':ref,'pin':pin,'physical_index':index,'physical_id':pad.get('primitiveId'),'logical_net':expected,'physical_net':actual,'pass':pin in logical and expected==actual})
  for pin in logical.keys()-seen:rows.append({'ref':ref,'pin':pin,'pass':False,'reason':'logical pin without physical pad'})
 return rows
rows=audit(b);errors=[x for x in rows if not x['pass']];test=copy.deepcopy(b);u=next(x for x in test if x['component']['designator']=='U1');dups=[x for x in u['pads']if x['padNumber']=='41'];assert len(dups)==9;dups[0]['net']='INJECTED_WRONG_NET_FOR_NEGATIVE_TEST';bad=[x for x in audit(test)if not x['pass']];assert len(bad)==1 and bad[0]['ref']=='U1'and bad[0]['pin']=='41'
report={'pass':not errors,'components':len(b),'logical_pin_groups':sum(len(set(v['padNumber']for v in x['pads']))for x in b),'physical_pads_checked':len(rows),'errors':errors,'rows':rows,'duplicate_groups':{'U1.41':9,'U3.3':4},'negative_test':{'modified_only_in_memory':True,'first_of_nine_U1_41_pads_wrong_net_detected':True,'failures':bad},'paused_external_refs':['SW1','SW2','SW3','SW4'],'source_sha256':{x:hashlib.sha256((P/x).read_bytes()).hexdigest()for x in ['snapshots/r5-r8-final-reopened.json','snapshots/main-r7-r8b-final-reopened.json']},'scope':'Each physical pad checked against schematic logical net. Geometric connectivity remains separately audited.'}
f=P/'reports/fable51-schematic-pcb-net-consistency.json'
if f.exists()and 'pin_pad_pairs'in json.loads(f.read_text()):(P/'reports/fable51-schematic-pcb-net-consistency-initial-logical-groups.json').write_bytes(f.read_bytes())
f.write_text(json.dumps(report,indent=2));print({k:v for k,v in report.items()if k not in ['rows','source_sha256']});assert report['pass']
