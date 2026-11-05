#!/usr/bin/env python3
"""R5 independent net/pin-model/identity regression. Not bench or USB compliance."""
import copy,json,hashlib,collections
from pathlib import Path
P=Path(__file__).resolve().parents[1]
new=json.loads((P/'snapshots/r5-complete-schematic-readback.json').read_text())['result']
old=json.loads((P/'snapshots/r4-erc-reopened-readback.json').read_text())['result']
expected={
'U1':{'8':'USB_VBUS_PRESENT','13':'USB_D_MINUS_MCU','14':'USB_D_PLUS_MCU'},
'R15':{'1':'USB_D_MINUS','2':'USB_D_MINUS_MCU'},'R16':{'1':'USB_D_PLUS','2':'USB_D_PLUS_MCU'},
'R17':{'1':'VBUS_FUSED','2':'USB_VBUS_SENSE'},'R18':{'1':'USB_VBUS_SENSE','2':'GND'},
'R19':{'1':'3V3','2':'USB_VBUS_PRESENT'},'C21':{'1':'3V3','2':'GND'},'C22':{'1':'USB_VBUS_SENSE','2':'GND'},
'U10':{'1':'USB_VBUS_PRESENT','2':'GND','3':'3V3','4':'','5':'USB_VBUS_SENSE','6':'3V3'},'C9':{'1':'VBUS_FUSED','2':'GND'}}
for a,b,net in [(5,9,'KEY_LEFT'),(6,10,'KEY_RIGHT'),(7,11,'KEY_VOICE'),(8,12,'KEY_DRAW')]:
 for n in [a,b]:expected['J'+str(n)]={'1':net,'2':'GND'}
def check(d):
 errors=[];cs=d['netlist']['components'];by={v['props']['Designator']:v for v in cs.values()};devs={v['component']['designator']:v for page in d['pages']for v in page['parts']};outs=collections.defaultdict(list)
 if len(cs)!=72 or len(by)!=72 or len(devs)!=72:errors.append('component_inventory')
 for uid,c in old['netlist']['components'].items():
  ref=c['props']['Designator']
  if uid not in cs or cs[uid]['props']['Designator']!=ref:errors.append('identity:'+ref);continue
  for num,p in c['pinInfoMap'].items():
   target=expected.get(ref,{}).get(num,p['net'])
   if cs[uid]['pinInfoMap'][num]['net']!=target:errors.append('net_regression:'+ref+'.'+num)
 for ref,pins in expected.items():
  for num,net in pins.items():
   if by[ref]['pinInfoMap'][num]['net']!=net:errors.append('interface:'+ref+'.'+num)
 for ref,dv in devs.items():
  for pin in dv['pins']:
   num=pin['pinNumber'];net=by[ref]['pinInfoMap'][num]['net'];kind=pin['pinType']
   if kind=='Undefined':errors.append('undefined:'+ref+'.'+num)
   if pin['noConnected'] and net:errors.append('nc_connected:'+ref+'.'+num)
   if kind=='Ground' and net!='GND':errors.append('ground_wrong_net:'+ref+'.'+num)
   if kind=='OUT' and net:outs[net].append(ref+'.'+num)
 for net,drivers in outs.items():
  if len(drivers)>1:errors.append('multiple_outputs:'+net)
 for pin in ['28','29','30']:
  p=next(p for p in devs['U1']['pins'] if p['pinNumber']==pin)
  if not p['noConnected']or by['U1']['pinInfoMap'][pin]['net']:errors.append('psram_reserved:'+pin)
 ct=next(p for p in devs['U10']['pins']if p['pinNumber']=='4')
 if not ct['noConnected']:errors.append('ct_not_explicit_nc')
 c9=by['C9']['props']
 if c9['Supplier Part']!='C364318'or c9['Manufacturer Part']!='CL21B225KAFNFNE':errors.append('C9_part')
 if any(e['type']!='warn' or e['rule']!='ATTRMATCHCODE' for e in d['pages'][0]['drc']):errors.append('unexpected_native_erc')
 return sorted(set(errors))
errors=check(new);assert not errors,errors
trials=[]
for name,ref,pin,wrong in [('USB_swap','U1','13','USB_D_PLUS_MCU'),('divider_ground_short','R18','1','GND'),('harness_reversal','J9','1','GND'),('C9_reversal','C9','1','GND')]:
 d=copy.deepcopy(new);c=next(c for c in d['netlist']['components'].values()if c['props']['Designator']==ref);c['pinInfoMap'][pin]['net']=wrong;e=check(d);assert e;trials.append({'name':name,'detected':e})
d=copy.deepcopy(new);next(v for p in d['pages']for v in p['parts']if v['component']['designator']=='U10')['pins'][0]['pinType']='Undefined';e=check(d);assert e;trials.append({'name':'undefined_supervisor_pin','detected':e})
report={'pass':True,'scope':'72-component system schematic identity, topology, pin models and intentional NC checks; not manufacturing, USB certification or physical test acceptance','component_count':72,'logical_pins':sum(len(v['pins'])for p in new['pages']for v in p['parts']),'native_erc_errors':0,'native_attribute_warnings':new['pages'][0]['drc'],'baseline_56_uid_preserved':True,'expected_interfaces':expected,'negative_controls':trials,'pending':['PCB update and routing','Custom footprint/supplier attribute reconciliation','C9 DC bias/aging effective capacitance','USB suspend firmware/current and unplug timing bench test','Four separate key PCB checks','Mechanical fit and final independent acceptance']}
(P/'reports/R5-schematic-topology-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:report[k]for k in ['pass','component_count','logical_pins','native_erc_errors']},ensure_ascii=False))
