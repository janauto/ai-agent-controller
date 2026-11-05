"""Candidate responding to Claude C29-04/06; precheck before any native edit."""
import argparse,copy,json,pathlib
from audit_copper_connectivity import native_records
from pcb_validation_rules import apply_planned_moves
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--revision',default='r1');a=ap.parse_args()
source='usb-esd-ground-r1-reopened-readback.json';wrapper=json.loads((P/'snapshots'/source).read_text());d=wrapper['result'];records={h['id']:(h,b)for h,b in native_records(d)if h.get('id')}
plan={'source_snapshot':source,'scope':'Short C4/C6 supply branch; remove the VSYS crossing below U8 EP; direct A-face capacitor returns and external ground vias; R4 relocates within the approved board and height envelope. Not hardware acceptance.','lines':[],'vias':[],'remove_primitive_ids':[],'component_moves':[]}
def remove(*ids):
 for ident in ids:
  assert ident in records and records[ident][0]['type']in ['LINE','VIA'];plan['remove_primitive_ids'].append(ident)
def path(net,layer,width,*points):
 for start,end in zip(points,points[1:]):plan['lines'].append({'net':net,'layer':layer,'width':width,'a':list(start),'b':list(end)})
def via(net,x,y):plan['vias'].append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})
# R4's old 3V3 branch is explicitly disconnected before the planned move.
remove('1472aa135e1b9916','4cdbd15400ae9ab3','4c0b0aae22b8d55e','f32468b2b44caa2c','f9df8f345a850127','7b15b0203905e15f','94462726ce8d72bd')
c=next(v['component']for v in d['devices']if v['component']['designator']=='R4')
plan['component_moves'].append({'ref':'R4','id':c['primitiveId'],'from':{'x':c['x']*.0254,'y':c['y']*.0254,'rotation':c['rotation']},'to':{'x':4.5,'y':74.5,'rotation':180},'mechanical_note':'B support station DXF Y72.5 ±1.2; resistor body/pads start above Y74.09, nominal clearance >0.39 mm. Final MCAD must synchronize this pose.'})
path('3V3',2,.3,(6.5,74.5),(5.253364,74.5))
# Relocate C9 GND via to make room for the short VSYS branch.
remove('bc39a5bef734a9d7','3e3a53ebbf8ab1d1')
path('GND',1,.4,(3.50000062,62.20002292),(4.4,62.20002292),(4.5,62.30002292));via('GND',4.5,62.3)
# Remove the wide supply crossing below the exposed pad; retain R9 branch.
remove('767847001455ece0','960e08380e367b90','b5c31c5706575bf2','0238a2eb9d0da30c','002f32e512395eae','cb55d51bb95ccfbf')
path('VSYS',2,.5,(3.3,64.2),(2.75,63.65),(2.75,58.85),(3.300025,58.299975),(6.000001,58.299975))
# EN draws negligible current: connect outside the EP projection on B, freeing A.
remove('46343b072183589b','734628134fe44308','513b512597b6eea4','1a0d5b36b7ac1a04','92f58d9032ff8f5a')
path('VSYS',1,.2,(10.59997372,61.49502306),(10.59997372,62.39997372),(10.8,62.6));via('VSYS',10.8,62.6)
path('VSYS',2,.25,(10.8,62.6),(10.8,59.6),(9.5,58.3),(7.300001,58.3))
# Wider VIN escape and capacitor/EP connections, keeping solder pads unchanged.
remove('d19bb493f2c39273','14269d5a9043a5f6','89651387c2a36f50')
path('VSYS',1,.3,(13.3999732,61.49502306),(13.9,61.49502306))
path('VSYS',1,.3,(13.9,61.49502306),(14.6,62.19502306),(14.59999874,62.4000022))
path('GND',1,.5,(13.3,64.3992),(12.45,63.5492),(12.45,62.7))
path('GND',1,.4,(12.45,62.7),(13.25,62.7));via('GND',13.25,62.7)
via('GND',11.25,58.95);path('GND',1,.35,(11.25,58.95),(11.25,59.7))
path('GND',1,.4,(14,56.599976),(13.599976,57),(13,57),(12.100001,57.899999))
path('GND',1,.2,(9.75,61.501),(10.25597848,60.99502152),(10.59997372,60.99502152))
for ident in ['a2af8d5fda5022e0','24e9bd57350cc2e7','97e9c5bd90298c95','ac9bdfbf623973e5','43ea1d05400c1071','695fa22a0b884b1a']:
 _,b=records[ident];remove(ident);path('GND',1,.4,(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254))
# Short direct D2 escape, in parallel with the existing C11-ground path.
via('GND',7.1,61.65);path('GND',1,.2,(6.5999868,61.69999852),(6.95,61.69999852),(6.99999852,61.65),(7.1,61.65))
assert len(plan['remove_primitive_ids'])==len(set(plan['remove_primitive_ids']))
target=P/'snapshots'/('power-ground-revision-plan-'+a.revision+'.json');assert not target.exists();target.write_text(json.dumps(plan,ensure_ascii=False,indent=2))
candidate=copy.deepcopy(wrapper);apply_planned_moves(candidate['result'],plan['component_moves']);candidate['offline_candidate_only']=True
(P/'snapshots'/('power-ground-moved-components-'+a.revision+'.json')).write_text(json.dumps(candidate,ensure_ascii=False))
print(json.dumps({'plan':str(target),'lines':len(plan['lines']),'vias':len(plan['vias']),'removed':len(plan['remove_primitive_ids']),'native_write':False}))
