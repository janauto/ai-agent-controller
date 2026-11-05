from pathlib import Path
import json,hashlib,copy
C=Path('/tmp/pack-v03-e20-cache');D=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes')
def read(n):return json.loads((C/(n+'.json')).read_text())['result']
def source(s):
 out={}
 for l in s.splitlines():
  if not l.strip('|'):continue
  h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None;out[(h['type'],h.get('id',h['type']))]=b
 return {k:v for k,v in out.items()if v is not None}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
s=read('E20-schematic-offboard-allocation-P2')['netlist'];S={c['props']['Designator']:c for c in s['components'].values()};b=read('E20-main-linked-allocation-reopened-check');before=read('E20-U5-instance-reopened-check');refs={c['designator']for c in b['components']};expected_offboard={'SW1','SW2','SW3','SW4','J9','J10','J11','J12'};offboard=set(S)-refs;assert offboard==expected_offboard;assert {r for r,c in S.items()if c['props'].get('Convert to PCB')=='no'}==expected_offboard
rows=[];procurement=[]
for c in b['components']:
 ref=c['designator'];logical=S[ref]['pinInfoMap'];seen=set()
 for i,p in enumerate(b['pins'][c['primitiveId']]):
  n=p['padNumber'];seen.add(n);net=p.get('net')or'';expected=logical.get(n,{}).get('net')or'';rows.append(dict(ref=ref,pin=n,index=i,physical_id=p['primitiveId'],actual_net=net,expected_net=expected,passed=n in logical and net==expected))
 assert seen==set(logical),(ref,seen^set(logical))
 props=S[ref]['props'];procurement.append({'ref':ref,'mpn':c['manufacturerId'],'lcsc':c['supplierId'],'schematic_mpn':props.get('Manufacturer Part'),'schematic_lcsc':props.get('Supplier Part'),'passed':c['manufacturerId']==props.get('Manufacturer Part')and c['supplierId']==props.get('Supplier Part')})
assert len(rows)==269 and all(r['passed']for r in rows);assert all(r['passed']for r in procurement)
old=source(read('E20-main-before-instances-export')['source']);new=source(b['source']);types={'RULE','RULE_SELECTOR','RULE_TEMPLATE'};rule_old={str(k):v for k,v in old.items()if k[0]in types};rule_new={str(k):v for k,v in new.items()if k[0]in types};assert rule_old==rule_new
outline=lambda m:{str(k):v for k,v in m.items()if v.get('layerId')==11};assert outline(old)==outline(new)
instance=[]
for c in b['components']:
 if c['designator']not in ['U4','U5','U8','D1','SW5','SW6','SW7']:continue
 id=c['primitiveId'];oldpins={p['padNumber']:{k:v for k,v in p.items()if k!='primitiveId'}for p in before['pins'][id]};newpins={p['padNumber']:{k:v for k,v in p.items()if k!='primitiveId'}for p in b['pins'][id]};assert oldpins==newpins;assert c['footprint']['uuid']=='fee77b071a08564b_'+id;instance.append({'ref':c['designator'],'instance':c['footprint']['uuid'],'full_pad_geometry_and_net_equal_after_native_sync':True})
neg=copy.deepcopy(rows);u=next(x for x in neg if x['ref']=='U1'and x['pin']=='41');u['actual_net']='NEGATIVE_TEST_WRONG_NET';bad=[x for x in neg if x['actual_net']!=x['expected_net']];assert len(bad)==1
out={'pass':not b['drc'],'native_pcb_drc':b['drc'],'native_sch_before_allocation_zero':read('E20-schematic-reopened-native-verify')['drc']==[],'native_sch_allocation_export_zero':read('E20-schematic-allocation-save-close')['drc']==[],'main_component_count':len(refs),'system_component_count':len(S),'physical_pads_checked':len(rows),'offboard_scope':sorted(offboard),'rules_unchanged':True,'rules_sha256':digest(rule_new),'outline_unchanged':True,'instances':instance,'procurement':procurement,'pin_net_checks':rows,'negative_test_duplicate_U1_41_detected':True,'physical_tests_performed':False,'manufacturing_release_approved':False}
for p in[C,D]:(p/'E20-native-electrical-milestone.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print({k:v for k,v in out.items()if k not in['instances','procurement','pin_net_checks']})
